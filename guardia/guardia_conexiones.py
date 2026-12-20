"""PalaBits Guard, versión 2: mirar conversaciones enteras, no paquetes sueltos.

La versión 1 medía la sorpresa de cada paquete por separado y no detectó nada: un intento
de contraseña es un paquete común; lo raro es que haya cientos seguidos.

Acá el modelo lee una VENTANA: hasta 32 paquetes seguidos (en orden) entre el mismo cliente
y el mismo servicio (misma máquina destino, mismo puerto). Cada paquete se escribe como:
  - dirección (cliente->servidor o al revés) y si abre una conexión nueva,
  - tamaño del contenido,
  - los primeros 8 bytes del contenido.
Al principio de la ventana va el puerto del servicio y el protocolo.
Las IP solo se usan para agrupar; el modelo no las ve.

Igual que antes: aprende solo con ventanas normales y avisa las que le sorprenden.

Compara:
  bit_parches : PalaBits (lee bits, en parches de 8)
  byte        : el mismo modelo leyendo bytes
  pares       : sin red neuronal: qué byte suele venir después de cuál
  conexiones  : sin aprender nada: cuántas conexiones nuevas hay en la ventana

    python guardia/guardia_conexiones.py ARCHIVO.parquet [...] --salida resultados
"""
import argparse
import json
import os
import sys

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.dirname(AQUI))

NORMAL = {"benign", "normal"}
CONTENIDO = 8                 # bytes de contenido que se miran de cada paquete
POR_PAQUETE = 3 + CONTENIDO   # dirección/nueva, tamaño (2), contenido
CABECERA = 3                  # puerto (2), protocolo


# ================================================================ ventanas (solo numpy)

def armar_ventanas(pid, cliente, servidor, puerto, proto, flujo, de_cliente, largo_contenido, contenido,
                   ataque, etiqueta, W):
    """Agrupa paquetes en ventanas de hasta W paquetes seguidos por (cliente, servidor, puerto, protocolo).

    Todos los argumentos son arreglos de largo N (contenido: [N, CONTENIDO] uint8).
    Devuelve (ventanas uint8 [V, CABECERA + W*POR_PAQUETE], largos [V], frac_ataque [V],
              etiqueta [V] (la del primer paquete de ataque, o la del primero), grupo [V], nuevas [V], paquetes [V]).
    """
    N = len(pid)
    # código único por grupo
    clave = np.stack([cliente, servidor, puerto, proto], 1)
    _, grupo = np.unique(clave, axis=0, return_inverse=True)
    grupo = grupo.ravel()
    orden = np.lexsort((pid, grupo))
    g = grupo[orden]
    inicio_grupo = np.r_[True, g[1:] != g[:-1]]
    idx_inicio = np.maximum.accumulate(np.where(inicio_grupo, np.arange(N), 0))
    pos = np.arange(N) - idx_inicio
    ranura = pos % W
    nueva_ventana = ranura == 0
    ventana = np.cumsum(nueva_ventana) - 1
    V = int(ventana[-1]) + 1 if N else 0

    f = flujo[orden]
    nueva_conexion = inicio_grupo | np.r_[True, f[1:] != f[:-1]]
    tam = np.minimum(largo_contenido[orden], 65535).astype(np.int64)

    paq = np.zeros((N, POR_PAQUETE), np.uint8)
    paq[:, 0] = 1 + 2 * de_cliente[orden].astype(np.uint8) + nueva_conexion.astype(np.uint8)
    paq[:, 1] = tam >> 8
    paq[:, 2] = tam & 255
    paq[:, 3:] = contenido[orden]

    salida = np.zeros((V, CABECERA + W * POR_PAQUETE), np.uint8)
    primeros = orden[nueva_ventana]
    salida[:, 0] = (puerto[primeros] >> 8) & 255
    salida[:, 1] = puerto[primeros] & 255
    salida[:, 2] = proto[primeros]
    col = CABECERA + ranura[:, None] * POR_PAQUETE + np.arange(POR_PAQUETE)[None]
    salida[ventana[:, None], col] = paq

    paquetes = np.bincount(ventana, minlength=V)
    largos = CABECERA + paquetes * POR_PAQUETE
    a = ataque[orden].astype(np.float64)
    frac = np.bincount(ventana, weights=a, minlength=V) / paquetes
    nuevas = np.bincount(ventana, weights=nueva_conexion.astype(np.float64), minlength=V)
    # etiqueta: la del primer paquete de ataque de la ventana; si no hay, la del primer paquete
    et = np.asarray(etiqueta)[orden]
    rango_ataque = np.where(ataque[orden], np.arange(N), N)
    primer_ataque = np.full(V, N)
    np.minimum.at(primer_ataque, ventana, rango_ataque)
    elegido = np.where(primer_ataque < N, primer_ataque, np.flatnonzero(nueva_ventana))
    return salida, largos, frac, et[elegido], g[nueva_ventana], nuevas, paquetes


# ================================================================ leer el parquet

def leer_archivo(ruta, W, max_paquetes):
    import pandas as pd
    import pyarrow.parquet as pq
    pf = pq.ParquetFile(ruta)
    nombres = pf.schema_arrow.names
    cols_bytes = [c for _, c in sorted((int(c.rsplit("_", 1)[1]), c) for c in nombres
                                       if "byte" in c.lower() and c.rsplit("_", 1)[-1].isdigit())][:CONTENIDO]
    meta = ["packet_id", "flow_id", "source_ip", "source_port", "destination_ip", "destination_port",
            "protocol", "payload_length", "attack_label"]
    filas = min(max_paquetes, pf.metadata.num_rows)
    partes, leidas = [], 0
    for lote in pf.iter_batches(columns=meta + cols_bytes, batch_size=200_000):
        partes.append(lote.to_pandas())
        leidas += len(partes[-1])
        if leidas >= filas:
            break
    df = pd.concat(partes, ignore_index=True).iloc[:filas]
    print(f"{os.path.basename(ruta)}: {len(df):,} paquetes leídos (de {pf.metadata.num_rows:,})", flush=True)

    sp = df["source_port"].fillna(0).to_numpy(np.int64)
    dp = df["destination_port"].fillna(0).to_numpy(np.int64)
    de_cliente = dp <= sp                       # el servicio es el puerto más chico
    puerto = np.where(de_cliente, dp, sp)
    ips = pd.concat([df["source_ip"], df["destination_ip"]]).astype(str)
    codigos, _ = pd.factorize(ips)
    src, dst = codigos[:len(df)], codigos[len(df):]
    cliente = np.where(de_cliente, src, dst)
    servidor = np.where(de_cliente, dst, src)
    p = df["protocol"].astype(str).str.lower().to_numpy()
    proto = np.where(p == "tcp", 6, np.where(p == "udp", 17, 0)).astype(np.int64)
    contenido = np.clip(df[cols_bytes].to_numpy(np.float64, na_value=0), 0, 255).astype(np.uint8)
    if contenido.shape[1] < CONTENIDO:
        contenido = np.pad(contenido, ((0, 0), (0, CONTENIDO - contenido.shape[1])))
    etiqueta = df["attack_label"].astype(str).str.strip().to_numpy()
    ataque = np.array([e.lower() not in NORMAL for e in etiqueta])
    return armar_ventanas(df["packet_id"].to_numpy(np.int64), cliente, servidor, puerto, proto,
                          df["flow_id"].to_numpy(np.int64), de_cliente,
                          df["payload_length"].fillna(0).to_numpy(np.int64), contenido, ataque, etiqueta, W)


# ================================================================ principal

def main():
    import torch
    import guardia as g1

    ap = argparse.ArgumentParser()
    ap.add_argument("archivos", nargs="+")
    ap.add_argument("--salida", default="resultados_guardia_conexiones")
    ap.add_argument("--ventana", type=int, default=32, help="paquetes por ventana")
    ap.add_argument("--max-por-archivo", type=int, default=4_000_000)
    ap.add_argument("--entreno", type=int, default=200_000, help="ventanas normales para aprender")
    ap.add_argument("--prueba-normal", type=int, default=100_000, help="ventanas normales para medir")
    ap.add_argument("--pasos", type=int, default=3000)
    ap.add_argument("--lote", type=int, default=32)
    ap.add_argument("--capas", type=int, default=4)
    ap.add_argument("--dim", type=int, default=128)
    ap.add_argument("--cabezas", type=int, default=4)
    ap.add_argument("--dim-local", type=int, default=64)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--ternario", action="store_true")
    ap.add_argument("--guardar-modelo", default=None,
                    help="carpeta donde guardar el primer bit_parches entrenado + ventanas de prueba (para el detector en C)")
    ap.add_argument("--modelos", nargs="+", default=["conexiones", "pares", "byte", "bit_parches"])
    ap.add_argument("--semillas", type=int, default=1, help="corridas por modelo neuronal (para ver cuánto varía)")
    ap.add_argument("--sin-puerto", action="store_true",
                    help="no mostrarle al modelo el puerto del servicio (para ver si hace trampa con eso)")
    args = ap.parse_args()
    os.makedirs(args.salida, exist_ok=True)
    disp = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    rng = np.random.default_rng(0)
    torch.manual_seed(0)

    V, L, FR, ET, GR, NU, PQ = [], [], [], [], [], [], []
    for n, ruta in enumerate(args.archivos):
        v, l, fr, et, gr, nu, pq_ = leer_archivo(ruta, args.ventana, args.max_por_archivo)
        V.append(v); L.append(l); FR.append(fr); ET.append(et); GR.append(gr + n * 10**9); NU.append(nu); PQ.append(pq_)
    p, largos, frac, etiquetas = np.concatenate(V), np.concatenate(L), np.concatenate(FR), np.concatenate(ET)
    grupos, nuevas, paquetes = np.concatenate(GR), np.concatenate(NU), np.concatenate(PQ)
    largo = p.shape[1]
    puerto_v = p[:, 0].astype(np.int64) * 256 + p[:, 1]
    if args.sin_puerto:
        p[:, :2] = 0

    es_ataque = frac >= 0.5
    grupos_con_ataque = np.unique(grupos[frac > 0])
    limpio = (frac == 0) & ~np.isin(grupos, grupos_con_ataque)
    print(f"\nVentanas: {len(p):,} (hasta {args.ventana} paquetes)  normales limpias {limpio.sum():,}  "
          f"de ataque {es_ataque.sum():,}")
    tipos, cuantos = np.unique(etiquetas[es_ataque], return_counts=True)
    for t, c in sorted(zip(tipos, cuantos), key=lambda x: -x[1]):
        print(f"  {t}: {c:,} ventanas")

    # una conversación entera va a entreno o a prueba, nunca a las dos
    ids = np.unique(grupos[limpio])
    rng.shuffle(ids)
    de_entreno = np.isin(grupos, ids[: int(len(ids) * 0.7)])
    entreno = np.flatnonzero(limpio & de_entreno)
    entreno = rng.permutation(entreno)[: args.entreno]
    prueba_normal = rng.permutation(np.flatnonzero(limpio & ~de_entreno))[: args.prueba_normal]
    prueba_ataque = np.flatnonzero(es_ataque)
    print(f"Aprende con {len(entreno):,} ventanas normales. Prueba: {len(prueba_normal):,} normales que no vio "
          f"y {len(prueba_ataque):,} de ataque.\n", flush=True)

    pu_n, pu_a = puerto_v[prueba_normal], puerto_v[prueba_ataque]
    et_a = etiquetas[prueba_ataque]
    resultados = []
    for tipo in args.modelos:
        semillas = range(args.semillas) if tipo in ("byte", "bit_parches") else [0]
        for semilla in semillas:
            print(f"=== {tipo} (semilla {semilla}) ===", flush=True)
            if tipo == "conexiones":
                # sin modelo: más conexiones nuevas por paquete = más sospechoso
                s_n = (nuevas / paquetes)[prueba_normal] + paquetes[prueba_normal] * 1e-3
                s_a = (nuevas / paquetes)[prueba_ataque] + paquetes[prueba_ataque] * 1e-3
                params, us, kb = 0, 0.0, 0.0
            elif tipo == "pares":
                m = g1.Pares(p[entreno], largos[entreno])
                s_n, us = m.sorpresa(p[prueba_normal], largos[prueba_normal])
                s_a, _ = m.sorpresa(p[prueba_ataque], largos[prueba_ataque])
                params = 257 * 256
                kb = params * 2 / 1024
            else:
                torch.manual_seed(semilla)
                np.random.seed(semilla)
                modelo = g1.armar(tipo, largo, args).to(disp)
                params = sum(x.numel() for x in modelo.parameters())
                kb = tamano_kb(modelo)
                g1.entrenar(tipo, modelo, p[entreno], largos[entreno], args, disp)
                s_n, us = g1.sorpresa(tipo, modelo, p[prueba_normal], largos[prueba_normal], disp, lote=128)
                s_a, _ = g1.sorpresa(tipo, modelo, p[prueba_ataque], largos[prueba_ataque], disp, lote=128)
                if args.guardar_modelo and tipo == "bit_parches" and semilla == 0:
                    os.makedirs(args.guardar_modelo, exist_ok=True)
                    torch.save({"estado": modelo.state_dict(), "args": vars(args), "largo": largo},
                               os.path.join(args.guardar_modelo, "modelo.pt"))
                    i_n = rng.permutation(len(prueba_normal))[:200]
                    i_a = rng.permutation(len(prueba_ataque))[:200]
                    np.savez(os.path.join(args.guardar_modelo, "ventanas.npz"),
                             p=np.concatenate([p[prueba_normal[i_n]], p[prueba_ataque[i_a]]]),
                             largos=np.concatenate([largos[prueba_normal[i_n]], largos[prueba_ataque[i_a]]]),
                             sorpresa=np.concatenate([s_n[i_n], s_a[i_a]]),
                             ataque=np.r_[np.zeros(len(i_n)), np.ones(len(i_a))])
            det, corte = g1.detecta_con_falsas(s_n, s_a)
            det_s, falsas_s, alarma_a = detecta_por_servicio(s_n, pu_n, s_a, pu_a)
            fila = {"modelo": tipo + ("_ternario" if tipo == "bit_parches" and args.ternario else ""),
                    "semilla": semilla, "parametros": params, "kb": round(kb, 1), "microsegundos_por_ventana": round(us, 1),
                    "auc": round(g1.auc(s_n, s_a), 4), "detecta_con_1pct_falsas": round(det, 4),
                    "detecta_limite_por_servicio": round(det_s, 4), "falsas_limite_por_servicio": round(falsas_s, 4),
                    "por_ataque": {}}
            for t in tipos:
                sel = et_a == t
                if sel.sum() >= 5:
                    fila["por_ataque"][t] = {"ventanas": int(sel.sum()), "auc": round(g1.auc(s_n, s_a[sel]), 4),
                                             "detecta_con_1pct_falsas": round(float((s_a[sel] > corte).mean()), 4),
                                             "detecta_limite_por_servicio": round(float(alarma_a[sel].mean()), 4)}
            print(f"  AUC {fila['auc']:.3f} | 1% de falsas (un solo límite): detecta {det:.1%} | "
                  f"límite por servicio: detecta {det_s:.1%} con {falsas_s:.2%} de falsas\n", flush=True)
            resultados.append(fila)
            with open(os.path.join(args.salida, "guardia_conexiones.json"), "w", encoding="utf-8") as fh:
                json.dump({"archivos": [os.path.basename(a) for a in args.archivos], "ventana": args.ventana,
                           "sin_puerto": args.sin_puerto, "resultados": resultados}, fh, ensure_ascii=False, indent=2)

    def ms(vals, pct=True):
        v = np.array(vals, dtype=float)
        f = (lambda x: f"{x:.1%}") if pct else (lambda x: f"{x:.3f}")
        return f(v.mean()) if len(v) == 1 else f"{f(v.mean())} ± {f(v.std())}"

    nombres = list(dict.fromkeys(r["modelo"] for r in resultados))
    de = {n: [r for r in resultados if r["modelo"] == n] for n in nombres}
    filas = ["| Modelo | Corridas | Parámetros | Tamaño (KB) | AUC (1 = perfecto, 0,5 = azar) | Detecta, un solo límite (1% falsas) "
             "| Detecta, límite por servicio (1% falsas) |", "|---|---|---|---|---|---|---|"]
    for n in nombres:
        rs = de[n]
        filas.append(f"| {n} | {len(rs)} | {rs[0]['parametros']:,} | {rs[0]['kb']:,.0f} | {ms([r['auc'] for r in rs], False)} | "
                     f"{ms([r['detecta_con_1pct_falsas'] for r in rs])} | {ms([r['detecta_limite_por_servicio'] for r in rs])} |")
    ataques = sorted({t for r in resultados for t in r["por_ataque"]})
    filas2 = ["| Ataque | Ventanas | " + " | ".join(nombres) + " |", "|---|---|" + "---|" * len(nombres)]
    for t in ataques:
        n_v = next(r["por_ataque"][t]["ventanas"] for r in resultados if t in r["por_ataque"])
        celdas = []
        for n in nombres:
            rs = [r["por_ataque"][t] for r in de[n] if t in r["por_ataque"]]
            celdas.append(f"{ms([x['detecta_limite_por_servicio'] for x in rs])} (AUC {ms([x['auc'] for x in rs], False)})"
                          if rs else "-")
        filas2.append(f"| {t} | {n_v:,} | " + " | ".join(celdas) + " |")
    md = (f"Ventanas de hasta {args.ventana} paquetes seguidos entre el mismo cliente y servicio. "
          "Aprende solo con tráfico normal. Las IP no se le muestran al modelo. "
          f"Puerto del servicio visible para el modelo: {'no' if args.sin_puerto else 'sí'}. "
          "Con varias corridas: promedio ± desvío.\n\n" + "\n".join(filas)
          + "\n\nPor tipo de ataque (detectado con límite por servicio, 1% de falsas alarmas):\n\n"
          + "\n".join(filas2) + "\n")
    with open(os.path.join(args.salida, "guardia_conexiones.md"), "w", encoding="utf-8") as fh:
        fh.write(md)
    print(md)


def tamano_kb(modelo):
    """Cuánto ocupa el modelo para usarlo: pesos ternarios a 2 bits, el resto a 16 bits (media precisión)."""
    import experimento
    bits, vistos = 0, set()
    for m in modelo.modules():
        if isinstance(m, experimento.Lineal) and m.ternario:
            for nombre, x in m.named_parameters(recurse=False):
                vistos.add(id(x))
                bits += x.numel() * (2 if nombre == "weight" or x.dim() == 2 else 16)
    bits += sum(x.numel() * 16 for x in modelo.parameters() if id(x) not in vistos)
    return bits / 8 / 1024


def detecta_por_servicio(s_n, pu_n, s_a, pu_a, falsas=0.01, minimo=200):
    """Un límite de alarma para cada servicio (puerto), puesto para que dé ~1% de falsas alarmas en su
    tráfico normal. Servicios con poco tráfico normal usan el límite general.
    Devuelve (fracción de ataques detectados, falsas alarmas reales, alarma por ventana de ataque)."""
    general = np.quantile(s_n, 1 - falsas)
    limite = {}
    for pu in np.unique(pu_n):
        m = pu_n == pu
        if m.sum() >= minimo:
            limite[int(pu)] = np.quantile(s_n[m], 1 - falsas)
    lim_n = np.array([limite.get(int(x), general) for x in pu_n])
    lim_a = np.array([limite.get(int(x), general) for x in pu_a])
    alarma_a = s_a > lim_a
    return float(alarma_a.mean()), float((s_n > lim_n).mean()), alarma_a


if __name__ == "__main__":
    main()
