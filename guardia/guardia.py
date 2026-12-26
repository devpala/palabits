"""PalaBits Guard: detectar ataques en el tráfico de red leyendo los paquetes en bits.

Idea: el modelo aprende SOLO con tráfico normal cómo "suena" un paquete. Después,
a cada paquete nuevo se le mide la sorpresa (bits por byte: cuánto le cuesta al modelo
adivinarlo). Si se sorprende mucho, alarma. No necesita ejemplos de ataques para aprender,
así que puede avisar de ataques que nunca vio.

Solo para defender: mira y avisa, no toca nada.

Datos: CIC-IDS2017 (Universidad de New Brunswick), paquetes reales con los ataques
marcados, en la versión por paquetes de rdpahalavan/CIC-IDS2017 (Hugging Face).

Para que el modelo no haga trampa, a cada paquete se le borran las direcciones IP
(en ese experimento los atacantes salen de pocas máquinas fijas: aprender la IP no es
detectar un ataque).

Compara:
  bit_parches : PalaBits (lee bits, en parches de 8)
  byte        : el mismo modelo leyendo bytes
  pares       : sin red neuronal: cuenta qué byte suele venir después de cuál

    python guardia/guardia.py ARCHIVO.parquet [ARCHIVO2.parquet ...] --salida resultados_guardia
"""
import argparse
import json
import math
import os
import re
import sys
import time
import types

import numpy as np
import torch
import torch.nn.functional as F

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(AQUI))
import experimento  # noqa: E402

NORMAL = {"benign", "normal"}


# ================================================================ datos

def columnas(nombres):
    etiqueta = next((c for c in nombres if c.lower() in ("attack_label", "label", "labels")), None) \
        or next((c for c in nombres if "label" in c.lower()), None)
    flujo = next((c for c in nombres if c.lower() in ("flow_id", "flow id")), None)
    con_num = [(int(m.group(1)), c) for c in nombres if "byte" in c.lower() and (m := re.search(r"(\d+)$", c))]
    bytes_ = [c for _, c in sorted(con_num)]
    return etiqueta, flujo, bytes_


def leer_paquetes(rutas, largo, max_por_archivo, semilla=0):
    """Devuelve (paquetes uint8 [N, largo], largos [N], etiquetas [N] str, flujos [N])."""
    import pyarrow.parquet as pq
    rng = np.random.default_rng(semilla)
    P, L, E, FL = [], [], [], []
    for ruta in rutas:
        pf = pq.ParquetFile(ruta)
        nombres = pf.schema_arrow.names
        etiqueta, flujo, cols_bytes = columnas(nombres)
        if etiqueta is None or not cols_bytes:
            raise SystemExit(f"No encontré etiqueta o bytes en {ruta}. Columnas: {nombres[:20]} ... ({len(nombres)})")
        usar = [etiqueta] + ([flujo] if flujo else []) + cols_bytes[:largo]
        print(f"{os.path.basename(ruta)}: {pf.metadata.num_rows:,} paquetes; etiqueta='{etiqueta}', "
              f"flujo='{flujo}', {len(cols_bytes)} columnas de bytes (uso {min(largo, len(cols_bytes))})", flush=True)
        guardados = 0
        prob = min(1.0, max_por_archivo / max(1, pf.metadata.num_rows))
        for lote in pf.iter_batches(columns=usar, batch_size=50_000):
            df = lote.to_pandas()
            elegir = rng.random(len(df)) < prob
            df = df[elegir]
            if not len(df):
                continue
            b = df[cols_bytes[:largo]].to_numpy(dtype=np.int32, na_value=-1)
            largos = (b >= 0).sum(1)
            b = np.clip(b, 0, 255).astype(np.uint8)
            if b.shape[1] < largo:
                b = np.pad(b, ((0, 0), (0, largo - b.shape[1])))
            P.append(b)
            L.append(largos)
            E.append(df[etiqueta].astype(str).to_numpy())
            FL.append(df[flujo].to_numpy() if flujo else np.full(len(df), -1))
            guardados += len(df)
            if guardados >= max_por_archivo:
                break
    paquetes = np.concatenate(P)
    largos = np.concatenate(L)
    paquetes[np.arange(paquetes.shape[1])[None, :] >= largos[:, None]] = 0
    return paquetes, largos, np.concatenate(E), np.concatenate(FL)


def borrar_ips(p):
    """Pone en cero las direcciones IPv4/IPv6 de origen y destino (y su checksum)."""
    p = p.copy()
    tipo_eth = p[:, 12].astype(np.int32) * 256 + p[:, 13]
    con_eth = (tipo_eth == 0x0800) | (tipo_eth == 0x86DD)  # Ethernet que lleva IPv4 o IPv6
    for desde, filas in ((14, con_eth), (0, ~con_eth)):  # con o sin encabezado Ethernet
        v = p[:, desde] >> 4
        v4 = filas & (v == 4)
        p[np.ix_(v4, np.arange(desde + 10, desde + 20))] = 0  # checksum + IP origen + IP destino
        v6 = filas & (v == 6)
        if p.shape[1] >= desde + 40:
            p[np.ix_(v6, np.arange(desde + 8, desde + 40))] = 0
    return p


# ================================================================ modelos

def a_bits(p):
    return np.unpackbits(p, axis=1)


def armar(tipo, largo, args):
    if tipo == "bit_parches":
        return experimento.ModeloParches(largo, 8, args.dim, args.capas, args.cabezas, args.dim_local,
                                         ternario=args.ternario)
    return experimento.Modelo(257, largo + 1, args.dim, args.capas, args.cabezas, ternario=args.ternario)


def lote_entrada(tipo, p):
    """p uint8 [B, largo] -> tensor que entiende nll()."""
    if tipo == "bit_parches":
        b = a_bits(p)
        return torch.from_numpy(np.concatenate([b, np.zeros((len(b), 1), np.uint8)], 1)).long()
    inicio = np.full((len(p), 1), 256, np.int64)  # un símbolo de "empieza el paquete"
    return torch.from_numpy(np.concatenate([inicio, p.astype(np.int64)], 1))


def nll_por_byte(tipo, modelo, x, largo):
    """Error por byte (nats), forma [B, largo]."""
    n = modelo.nll(x).float()
    if tipo == "bit_parches":
        n = n.view(n.shape[0], largo, 8).sum(-1)
    return n


def entrenar(tipo, modelo, normales, largos, args, disp):
    opt = torch.optim.AdamW(modelo.parameters(), lr=args.lr, betas=(0.9, 0.95), weight_decay=0.01)
    largo = normales.shape[1]
    t0 = time.time()
    modelo.train()
    for paso in range(1, args.pasos + 1):
        f = paso / 100 if paso <= 100 else 0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * (paso - 100) / max(1, args.pasos - 100)))
        for g in opt.param_groups:
            g["lr"] = args.lr * f
        i = np.random.randint(0, len(normales), args.lote)
        x = lote_entrada(tipo, normales[i]).to(disp)
        mascara = (torch.arange(largo, device=disp)[None] < torch.from_numpy(largos[i]).to(disp)[:, None]).float()
        n = nll_por_byte(tipo, modelo, x, largo)
        perdida = (n * mascara).sum() / mascara.sum()
        opt.zero_grad(set_to_none=True)
        perdida.backward()
        torch.nn.utils.clip_grad_norm_(modelo.parameters(), 1.0)
        opt.step()
        if paso % 250 == 0 or paso == args.pasos:
            print(f"  [{tipo}] paso {paso}/{args.pasos}  bits por byte en tráfico normal: "
                  f"{perdida.item() / math.log(2):.3f}  ({time.time() - t0:.0f} s)", flush=True)
    return time.time() - t0


@torch.no_grad()
def sorpresa(tipo, modelo, p, largos, disp, lote=512):
    """Bits por byte de cada paquete (cuánto le sorprende al modelo)."""
    modelo.eval()
    largo = p.shape[1]
    salida = np.zeros(len(p), np.float32)
    t0 = time.time()
    for i in range(0, len(p), lote):
        x = lote_entrada(tipo, p[i:i + lote]).to(disp)
        n = nll_por_byte(tipo, modelo, x, largo)
        L = torch.from_numpy(largos[i:i + lote]).to(disp)
        mascara = (torch.arange(largo, device=disp)[None] < L[:, None]).float()
        salida[i:i + lote] = ((n * mascara).sum(1) / mascara.sum(1).clamp(min=1) / math.log(2)).cpu().numpy()
    if disp.type == "cuda":
        torch.cuda.synchronize()
    return salida, (time.time() - t0) / len(p) * 1e6


class Pares:
    """Sin red neuronal: probabilidad de cada byte según el anterior (cadena de Markov)."""

    def __init__(self, p, largos):
        c = np.ones((257, 256))
        prev = np.concatenate([np.full((len(p), 1), 256), p[:, :-1].astype(np.int64)], 1)
        m = np.arange(p.shape[1])[None] < largos[:, None]
        np.add.at(c, (prev[m], p[m]), 1)
        self.logp = np.log2(c / c.sum(1, keepdims=True))

    def sorpresa(self, p, largos):
        t0 = time.time()
        prev = np.concatenate([np.full((len(p), 1), 256), p[:, :-1].astype(np.int64)], 1)
        lp = -self.logp[prev, p]
        m = np.arange(p.shape[1])[None] < largos[:, None]
        s = (lp * m).sum(1) / np.maximum(m.sum(1), 1)
        return s.astype(np.float32), (time.time() - t0) / len(p) * 1e6


# ================================================================ medir

def auc(normal, ataque):
    """Probabilidad de que un ataque al azar sorprenda más que un paquete normal al azar."""
    todos = np.concatenate([normal, ataque])
    # rango promedio en los empates (si no, un puntaje con pocos valores distintos da un AUC falso)
    _, inv, cuantos = np.unique(todos, return_inverse=True, return_counts=True)
    fin = np.cumsum(cuantos)
    r = (fin - (cuantos - 1) / 2)[inv.ravel()][len(normal):].sum()
    return (r - len(ataque) * (len(ataque) + 1) / 2) / (len(normal) * len(ataque))


def detecta_con_falsas(normal, ataque, falsas=0.01):
    corte = np.quantile(normal, 1 - falsas)
    return float((ataque > corte).mean()), float(corte)


def por_flujo(s, flujos):
    """Promedia la sorpresa de los paquetes de cada conexión (flujo). Devuelve (sorpresas, ids)."""
    ids, inv = np.unique(flujos, return_inverse=True)
    suma = np.bincount(inv, weights=s)
    return suma / np.bincount(inv), ids


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archivos", nargs="+")
    ap.add_argument("--salida", default="resultados_guardia")
    ap.add_argument("--largo", type=int, default=128, help="bytes de cada paquete que se miran")
    ap.add_argument("--max-por-archivo", type=int, default=400_000)
    ap.add_argument("--entreno", type=int, default=200_000, help="paquetes normales para aprender")
    ap.add_argument("--pasos", type=int, default=3000)
    ap.add_argument("--lote", type=int, default=64)
    ap.add_argument("--capas", type=int, default=4)
    ap.add_argument("--dim", type=int, default=128)
    ap.add_argument("--cabezas", type=int, default=4)
    ap.add_argument("--dim-local", type=int, default=64)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--ternario", action="store_true", help="bit_parches con pesos -1/0/+1")
    ap.add_argument("--modelos", nargs="+", default=["pares", "byte", "bit_parches"])
    ap.add_argument("--dejar-ips", action="store_true", help="no borrar las IP (para ver cuánto ayudan a hacer trampa)")
    args = ap.parse_args()
    os.makedirs(args.salida, exist_ok=True)
    disp = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    np.random.seed(0)
    torch.manual_seed(0)

    p, largos, etiquetas, flujos = leer_paquetes(args.archivos, args.largo, args.max_por_archivo)
    if not args.dejar_ips:
        p = borrar_ips(p)
    es_normal = np.array([e.strip().lower() in NORMAL for e in etiquetas])
    print(f"\nPaquetes: {len(p):,}  normales {es_normal.sum():,}  ataques {(~es_normal).sum():,}")
    tipos, cuantos = np.unique(etiquetas[~es_normal], return_counts=True)
    for t, c in sorted(zip(tipos, cuantos), key=lambda x: -x[1]):
        print(f"  {t}: {c:,}")

    # los flujos normales se reparten enteros: un flujo no puede estar en entreno y en prueba
    idx_normal = np.where(es_normal)[0]
    if (flujos >= 0).any():
        ids_flujo = np.unique(flujos[idx_normal])
        np.random.shuffle(ids_flujo)
        de_entreno = set(ids_flujo[: int(len(ids_flujo) * 0.7)].tolist())
        en_entreno = np.array([f in de_entreno for f in flujos[idx_normal]])
    else:
        en_entreno = np.random.rand(len(idx_normal)) < 0.7
    entreno = idx_normal[en_entreno]
    entreno = entreno[np.random.permutation(len(entreno))[: args.entreno]]
    prueba_normal = idx_normal[~en_entreno]
    prueba_ataque = np.where(~es_normal)[0]
    print(f"Aprende con {len(entreno):,} paquetes normales. Prueba: {len(prueba_normal):,} normales que no vio "
          f"y {len(prueba_ataque):,} de ataques.\n")

    resultados = []
    for tipo in args.modelos:
        print(f"=== {tipo} ===", flush=True)
        if tipo == "pares":
            m = Pares(p[entreno], largos[entreno])
            s_n, us = m.sorpresa(p[prueba_normal], largos[prueba_normal])
            s_a, _ = m.sorpresa(p[prueba_ataque], largos[prueba_ataque])
            params, seg = 257 * 256, 0.0
        else:
            torch.manual_seed(0)
            modelo = armar(tipo, args.largo, args).to(disp)
            params = sum(x.numel() for x in modelo.parameters())
            seg = entrenar(tipo, modelo, p[entreno], largos[entreno], args, disp)
            s_n, us = sorpresa(tipo, modelo, p[prueba_normal], largos[prueba_normal], disp)
            s_a, _ = sorpresa(tipo, modelo, p[prueba_ataque], largos[prueba_ataque], disp)
            torch.save({"tipo": tipo, "config": vars(args), "modelo": {k: v.cpu() for k, v in modelo.state_dict().items()}},
                       os.path.join(args.salida, f"guardia_{tipo}.pt"))
        det, corte = detecta_con_falsas(s_n, s_a)
        fila = {"modelo": tipo + ("_ternario" if tipo in ("byte", "bit_parches") and args.ternario else ""),
                "parametros": params, "segundos_entreno": round(seg, 1),
                "microsegundos_por_paquete": round(us, 1),
                "auc": round(auc(s_n, s_a), 4), "detecta_con_1pct_falsas": round(det, 4),
                "sorpresa_normal": round(float(np.median(s_n)), 3), "sorpresa_ataque": round(float(np.median(s_a)), 3),
                "por_ataque": {}}
        # por conexión: un ataque de fuerza bruta son muchos paquetes "normales"; junta la sorpresa de toda la conexión
        if (flujos >= 0).any():
            f_n, _ = por_flujo(s_n, flujos[prueba_normal])
            f_a, ids_a = por_flujo(s_a, flujos[prueba_ataque])
            det_f, corte_f = detecta_con_falsas(f_n, f_a)
            fila["conexiones"] = {"normales": len(f_n), "ataques": len(f_a), "auc": round(auc(f_n, f_a), 4),
                                  "detecta_con_1pct_falsas": round(det_f, 4)}
            et_f = {}
            for f, e in zip(flujos[prueba_ataque], etiquetas[prueba_ataque]):
                et_f.setdefault(f, e)
            et_fa = np.array([et_f[i] for i in ids_a])
            print(f"  Por conexión ({len(f_n):,} normales, {len(f_a):,} de ataque): AUC {auc(f_n, f_a):.3f} | "
                  f"con 1% de falsas alarmas detecta {det_f:.1%}", flush=True)
        et_a = etiquetas[prueba_ataque]
        for t in tipos:
            sel = et_a == t
            if sel.sum() >= 50:
                fila["por_ataque"][t] = {"paquetes": int(sel.sum()), "auc": round(auc(s_n, s_a[sel]), 4),
                                         "detecta_con_1pct_falsas": round(float((s_a[sel] > corte).mean()), 4)}
                if "conexiones" in fila and (et_fa == t).sum() >= 5:
                    fila["por_ataque"][t]["conexiones"] = int((et_fa == t).sum())
                    fila["por_ataque"][t]["detecta_conexiones"] = round(float((f_a[et_fa == t] > corte_f).mean()), 4)
        print(f"  AUC {fila['auc']:.3f} | con 1% de falsas alarmas detecta {det:.1%} | "
              f"{us:.1f} µs por paquete | sorpresa normal {fila['sorpresa_normal']} vs ataque {fila['sorpresa_ataque']}\n",
              flush=True)
        resultados.append(fila)
        with open(os.path.join(args.salida, "guardia.json"), "w", encoding="utf-8") as f:
            json.dump({"archivos": [os.path.basename(a) for a in args.archivos], "ips_borradas": not args.dejar_ips,
                       "resultados": resultados}, f, ensure_ascii=False, indent=2)

    cab = ("| Modelo | Parámetros | AUC por paquete (1 = perfecto, 0,5 = azar) | Detecta por paquete (1% falsas) "
           "| AUC por conexión | Detecta por conexión (1% falsas) | µs por paquete |")
    filas = [cab, "|---|---|---|---|---|---|---|"]
    for r in resultados:
        c = r.get("conexiones", {})
        filas.append(f"| {r['modelo']} | {r['parametros']:,} | {r['auc']:.3f} | {r['detecta_con_1pct_falsas']:.1%} | "
                     f"{c.get('auc', float('nan')):.3f} | {c.get('detecta_con_1pct_falsas', float('nan')):.1%} | "
                     f"{r['microsegundos_por_paquete']} |")
    ataques = sorted({t for r in resultados for t in r["por_ataque"]})
    filas2 = ["| Ataque | Paquetes | " + " | ".join(r["modelo"] for r in resultados) + " |",
              "|---|---|" + "---|" * len(resultados)]
    for t in ataques:
        n = next(r["por_ataque"][t]["paquetes"] for r in resultados if t in r["por_ataque"])
        filas2.append(f"| {t} | {n:,} | " + " | ".join(
            (f"{r['por_ataque'][t]['detecta_con_1pct_falsas']:.0%} paq / "
             + (f"{r['por_ataque'][t]['detecta_conexiones']:.0%} con" if "detecta_conexiones" in r["por_ataque"][t] else "-"))
            if t in r["por_ataque"] else "-" for r in resultados) + " |")
    md = ("Aprende solo con tráfico normal; mide la sorpresa de cada paquete nuevo. "
          f"IPs borradas: {'sí' if not args.dejar_ips else 'no'}.\n\n" + "\n".join(filas)
          + "\n\nPor tipo de ataque (detectado con 1% de falsas alarmas, por paquete / por conexión):\n\n" + "\n".join(filas2) + "\n")
    with open(os.path.join(args.salida, "guardia.md"), "w", encoding="utf-8") as f:
        f.write(md)
    print(md)


if __name__ == "__main__":
    main()
