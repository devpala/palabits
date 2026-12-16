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
    ap.add_argument("--modelos", nargs="+", default=["conexiones", "pares", "byte", "bit_parches"])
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

    resultados = []
    for tipo in args.modelos:
        print(f"=== {tipo} ===", flush=True)
        if tipo == "conexiones":
            # sin modelo: más conexiones nuevas por paquete = más sospechoso
            s_n = (nuevas / paquetes)[prueba_normal] + paquetes[prueba_normal] * 1e-3
            s_a = (nuevas / paquetes)[prueba_ataque] + paquetes[prueba_ataque] * 1e-3
            params, us = 0, 0.0
        elif tipo == "pares":
            m = g1.Pares(p[entreno], largos[entreno])
            s_n, us = m.sorpresa(p[prueba_normal], largos[prueba_normal])
            s_a, _ = m.sorpresa(p[prueba_ataque], largos[prueba_ataque])
            params = 257 * 256
        else:
            torch.manual_seed(0)
            modelo = g1.armar(tipo, largo, args).to(disp)
            params = sum(x.numel() for x in modelo.parameters())
            g1.entrenar(tipo, modelo, p[entreno], largos[entreno], args, disp)
            s_n, us = g1.sorpresa(tipo, modelo, p[prueba_normal], largos[prueba_normal], disp, lote=128)
            s_a, _ = g1.sorpresa(tipo, modelo, p[prueba_ataque], largos[prueba_ataque], disp, lote=128)
        det, corte = g1.detecta_con_falsas(s_n, s_a)
        fila = {"modelo": tipo + ("_ternario" if tipo == "bit_parches" and args.ternario else ""),
                "parametros": params, "microsegundos_por_ventana": round(us, 1),
                "auc": round(g1.auc(s_n, s_a), 4), "detecta_con_1pct_falsas": round(det, 4), "por_ataque": {}}
        et_a = etiquetas[prueba_ataque]
        pu_n, pu_a = puerto_v[prueba_normal], puerto_v[prueba_ataque]
        for t in tipos:
            sel = et_a == t
            if sel.sum() >= 5:
                fila["por_ataque"][t] = {"ventanas": int(sel.sum()), "auc": round(g1.auc(s_n, s_a[sel]), 4),
                                         "detecta_con_1pct_falsas": round(float((s_a[sel] > corte).mean()), 4)}
                # comparación justa: solo contra ventanas normales del mismo servicio (mismo puerto)
                puertos_t = np.unique(pu_a[sel])
                mismo = np.isin(pu_n, puertos_t)
                if mismo.sum() >= 20:
                    fila["por_ataque"][t]["normales_mismo_puerto"] = int(mismo.sum())
                    fila["por_ataque"][t]["auc_mismo_puerto"] = round(g1.auc(s_n[mismo], s_a[sel]), 4)
                    c_m = np.quantile(s_n[mismo], 0.99)
                    fila["por_ataque"][t]["detecta_mismo_puerto"] = round(float((s_a[sel] > c_m).mean()), 4)
        print(f"  AUC {fila['auc']:.3f} | con 1% de falsas alarmas detecta {det:.1%}\n", flush=True)
        resultados.append(fila)
        with open(os.path.join(args.salida, "guardia_conexiones.json"), "w", encoding="utf-8") as fh:
            json.dump({"archivos": [os.path.basename(a) for a in args.archivos], "ventana": args.ventana,
                       "resultados": resultados}, fh, ensure_ascii=False, indent=2)

    filas = ["| Modelo | Parámetros | AUC (1 = perfecto, 0,5 = azar) | Detecta (1% falsas alarmas) |",
             "|---|---|---|---|"]
    for r in resultados:
        filas.append(f"| {r['modelo']} | {r['parametros']:,} | {r['auc']:.3f} | {r['detecta_con_1pct_falsas']:.1%} |")
    ataques = sorted({t for r in resultados for t in r["por_ataque"]})
    filas2 = ["| Ataque | Ventanas | " + " | ".join(r["modelo"] for r in resultados) + " |",
              "|---|---|" + "---|" * len(resultados)]
    for t in ataques:
        n = next(r["por_ataque"][t]["ventanas"] for r in resultados if t in r["por_ataque"])
        filas2.append(f"| {t} | {n:,} | " + " | ".join(
            f"{r['por_ataque'][t]['detecta_con_1pct_falsas']:.0%} (AUC {r['por_ataque'][t]['auc']:.2f})"
            if t in r["por_ataque"] else "-" for r in resultados) + " |")
    filas3 = ["| Ataque | Normales del mismo puerto | " + " | ".join(r["modelo"] for r in resultados) + " |",
              "|---|---|" + "---|" * len(resultados)]
    for t in ataques:
        n = next((r["por_ataque"][t].get("normales_mismo_puerto") for r in resultados
                  if "normales_mismo_puerto" in r["por_ataque"].get(t, {})), None)
        if n is None:
            continue
        filas3.append(f"| {t} | {n:,} | " + " | ".join(
            f"{r['por_ataque'][t]['detecta_mismo_puerto']:.0%} (AUC {r['por_ataque'][t]['auc_mismo_puerto']:.2f})"
            if "auc_mismo_puerto" in r["por_ataque"].get(t, {}) else "-" for r in resultados) + " |")
    md = (f"Ventanas de hasta {args.ventana} paquetes seguidos entre el mismo cliente y servicio. "
          "Aprende solo con tráfico normal. Las IP no se le muestran al modelo. "
          f"Puerto del servicio visible para el modelo: {'no' if args.sin_puerto else 'sí'}.\n\n" + "\n".join(filas)
          + "\n\nPor tipo de ataque (detectado con 1% de falsas alarmas):\n\n" + "\n".join(filas2)
          + "\n\nComparación justa: cada ataque solo contra tráfico normal del MISMO servicio "
          "(1% de falsas alarmas medido en ese tráfico):\n\n" + "\n".join(filas3) + "\n")
    with open(os.path.join(args.salida, "guardia_conexiones.md"), "w", encoding="utf-8") as fh:
        fh.write(md)
    print(md)


if __name__ == "__main__":
    main()
