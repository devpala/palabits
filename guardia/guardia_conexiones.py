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
  conexiones  : sin aprender nada: cada cuánto cambia la conexión de un paquete al siguiente
  largo       : sin aprender nada: cuántos paquetes tiene la ventana (control de atajos)
  bosque      : IsolationForest sobre 9 números simples de la ventana (tamaños, direcciones, ...)
  *_ternario  : pesos -1/0/+1;  chico_ternario y mini_ternario: bit_parches más chicos

Versión 3 de la medición (2026-12-25):
  - una conversación que aparece en varios archivos es UNA sola (antes podía caer en entreno y en prueba);
  - los límites de alarma se fijan con tráfico normal de CALIBRACIÓN y las falsas alarmas se miden en
    otro tráfico normal, de PRUEBA (reparto por conversación: 70% / 15% / 15%);
  - cada semilla usa otro reparto; el desvío es el muestral (n-1).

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
              etiqueta [V] (la del primer paquete de ataque, o la del primero), clave [V, 4], nuevas [V], paquetes [V]).
    "nuevas" cuenta los paquetes cuya conexión difiere de la del paquete anterior de la ventana: con varias
    conexiones intercaladas la misma conexión cuenta más de una vez.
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
    return salida, largos, frac, et[elegido], clave[primeros], nuevas, paquetes


# ================================================================ leer el parquet

def leer_archivo(ruta, W, max_paquetes, ips_vistas):
    """ips_vistas: diccionario IP -> número compartido entre archivos (la misma máquina, el mismo número)."""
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
    codigos, unicas = pd.factorize(ips)
    codigos = np.array([ips_vistas.setdefault(ip, len(ips_vistas)) for ip in unicas], np.int64)[codigos]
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


# ================================================================ reparto, controles simples y límites (solo numpy)

def repartir(grupos, limpio, semilla):
    """Reparte conversaciones enteras: 70% entreno, 15% calibración, 15% prueba. Devuelve tres máscaras."""
    ids = np.unique(grupos[limpio])
    np.random.default_rng(semilla).shuffle(ids)
    a, b = int(len(ids) * 0.7), int(len(ids) * 0.85)
    return tuple(limpio & np.isin(grupos, x) for x in (ids[:a], ids[a:b], ids[b:]))


def rasgos(p, paquetes, nuevas):
    """9 números simples por ventana, sacados de los mismos bytes que lee el modelo (sin el puerto)."""
    W = (p.shape[1] - CABECERA) // POR_PAQUETE
    q = p[:, CABECERA:].reshape(len(p), W, POR_PAQUETE)
    hay = np.arange(W)[None] < paquetes[:, None]
    n = paquetes.astype(np.float64)
    tam = (q[:, :, 1].astype(np.float64) * 256 + q[:, :, 2]) * hay
    media = tam.sum(1) / n
    desvio = np.sqrt(np.maximum((tam ** 2).sum(1) / n - media ** 2, 0))
    cliente = ((((q[:, :, 0] - 1) & 2) > 0) & hay).sum(1) / n
    vacios = ((tam == 0) & hay).sum(1) / n
    ceros = ((q[:, :, 3:] == 0).sum(2) * hay).sum(1) / (n * CONTENIDO)
    distintos = np.array([len(np.unique(f[:k])) for f, k in zip(tam, paquetes)]) / n
    return np.stack([n, np.log1p(media), np.log1p(desvio), np.log1p(tam.max(1)), cliente, vacios, ceros,
                     distintos, nuevas / n], 1)


def limites(s_c, pu_c, falsas=0.01, minimo=200):
    """Límites de alarma sacados SOLO de la calibración: (general, {puerto: límite})."""
    general = float(np.quantile(s_c, 1 - falsas))
    return general, {int(pu): float(np.quantile(s_c[pu_c == pu], 1 - falsas))
                     for pu, k in zip(*np.unique(pu_c, return_counts=True)) if k >= minimo}


def alarmas(s, pu, general, por_puerto):
    """(alarma con un solo límite, alarma con límite por servicio) para cada ventana."""
    return s > general, s > np.array([por_puerto.get(int(x), general) for x in pu])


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

    V, L, FR, ET, CL, NU, PQ = [], [], [], [], [], [], []
    ips_vistas = {}
    for ruta in args.archivos:
        for lista, x in zip((V, L, FR, ET, CL, NU, PQ),
                            leer_archivo(ruta, args.ventana, args.max_por_archivo, ips_vistas)):
            lista.append(x)
    p, largos, frac, etiquetas = np.concatenate(V), np.concatenate(L), np.concatenate(FR), np.concatenate(ET)
    nuevas, paquetes = np.concatenate(NU), np.concatenate(PQ)
    _, grupos = np.unique(np.concatenate(CL), axis=0, return_inverse=True)
    grupos = grupos.ravel()
    por_archivo = [set(np.unique(x)) for x in np.split(grupos, np.cumsum([len(v) for v in V])[:-1])]
    vistos = [g for x in por_archivo for g in x]
    print(f"Conversaciones: {len(set(vistos)):,}; aparecen en más de un archivo: "
          f"{int((np.unique(vistos, return_counts=True)[1] > 1).sum()):,}")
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

    prueba_ataque = np.flatnonzero(es_ataque)
    pu_a, et_a = puerto_v[prueba_ataque], etiquetas[prueba_ataque]
    resultados = []
    # por semilla afuera: si la corrida se corta, queda una semilla completa de todos los modelos
    for semilla in range(args.semillas):
        m_e, m_c, m_p = repartir(grupos, limpio, semilla)
        rng = np.random.default_rng(1000 + semilla)
        entreno = rng.permutation(np.flatnonzero(m_e))[: args.entreno]
        calib = rng.permutation(np.flatnonzero(m_c))[: args.prueba_normal]
        prueba = rng.permutation(np.flatnonzero(m_p))[: args.prueba_normal]
        print(f"\n##### semilla {semilla}: aprende con {len(entreno):,} ventanas normales, calibra con {len(calib):,}, "
              f"prueba con {len(prueba):,} normales y {len(prueba_ataque):,} de ataque", flush=True)
        partes = (calib, prueba, prueba_ataque)
        for nombre in args.modelos:
            a = argparse.Namespace(**vars(args))
            a.ternario = args.ternario or nombre.endswith("_ternario")
            tipo = nombre.removesuffix("_ternario")
            if tipo in ("chico", "mini"):
                a.dim, a.dim_local = (64, 32) if tipo == "chico" else (32, 16)
                a.capas, tipo = 2, "bit_parches"
            if a.ternario and tipo in ("byte", "bit_parches") and not nombre.endswith("_ternario"):
                nombre += "_ternario"
            print(f"=== {nombre} (semilla {semilla}) ===", flush=True)
            params, us, kb = 0, 0.0, 0.0
            if tipo == "conexiones":
                S = [(nuevas / paquetes + paquetes * 1e-3)[i] for i in partes]
            elif tipo == "largo":
                S = [paquetes[i].astype(np.float64) for i in partes]
            elif tipo == "bosque":
                from sklearn.ensemble import IsolationForest
                m = IsolationForest(n_estimators=200, max_samples=4096, random_state=semilla, n_jobs=2)
                m.fit(rasgos(p[entreno], paquetes[entreno], nuevas[entreno]))
                S = [-m.score_samples(rasgos(p[i], paquetes[i], nuevas[i])) for i in partes]
            elif tipo == "pares":
                m = g1.Pares(p[entreno], largos[entreno])
                S = [m.sorpresa(p[i], largos[i])[0] for i in partes]
                params = 257 * 256
                kb = params * 2 / 1024
            else:
                torch.manual_seed(semilla)
                np.random.seed(semilla)
                modelo = g1.armar(tipo, largo, a).to(disp)
                params = sum(x.numel() for x in modelo.parameters())
                kb = tamano_kb(modelo)
                g1.entrenar(tipo, modelo, p[entreno], largos[entreno], a, disp)
                S, tiempos = zip(*[g1.sorpresa(tipo, modelo, p[i], largos[i], disp, lote=128) for i in partes])
                us = tiempos[1]
                if args.guardar_modelo and tipo == "bit_parches" and semilla == 0:
                    os.makedirs(args.guardar_modelo, exist_ok=True)
                    torch.save({"estado": modelo.state_dict(), "args": vars(a), "largo": largo},
                               os.path.join(args.guardar_modelo, "modelo.pt"))
                    i_n = rng.permutation(len(prueba))[:200]
                    i_a = rng.permutation(len(prueba_ataque))[:200]
                    np.savez(os.path.join(args.guardar_modelo, "ventanas.npz"),
                             p=np.concatenate([p[prueba[i_n]], p[prueba_ataque[i_a]]]),
                             largos=np.concatenate([largos[prueba[i_n]], largos[prueba_ataque[i_a]]]),
                             sorpresa=np.concatenate([S[1][i_n], S[2][i_a]]),
                             ataque=np.r_[np.zeros(len(i_n)), np.ones(len(i_a))])
            s_c, s_n, s_a = S
            general, por_puerto = limites(s_c, puerto_v[calib])
            fg, fs = alarmas(s_n, puerto_v[prueba], general, por_puerto)
            ag, as_ = alarmas(s_a, pu_a, general, por_puerto)
            fila = {"modelo": nombre, "semilla": semilla, "parametros": params, "kb": round(kb, 1),
                    "microsegundos_por_ventana": round(us, 1), "auc": round(float(g1.auc(s_n, s_a)), 4),
                    "detecta_general": round(float(ag.mean()), 4), "falsas_general": round(float(fg.mean()), 4),
                    "detecta_servicio": round(float(as_.mean()), 4), "falsas_servicio": round(float(fs.mean()), 4),
                    "por_ataque": {}}
            for t in tipos:
                sel = et_a == t
                if sel.sum() >= 5:
                    fila["por_ataque"][t] = {"ventanas": int(sel.sum()), "auc": round(float(g1.auc(s_n, s_a[sel])), 4),
                                             "detecta_general": round(float(ag[sel].mean()), 4),
                                             "detecta_servicio": round(float(as_[sel].mean()), 4)}
            print(f"  AUC {fila['auc']:.3f} | un solo límite: detecta {ag.mean():.1%} con {fg.mean():.2%} de falsas | "
                  f"por servicio: detecta {as_.mean():.1%} con {fs.mean():.2%} de falsas\n", flush=True)
            resultados.append(fila)
            np.savez_compressed(os.path.join(args.salida, f"puntajes_{nombre}_{semilla}.npz"),
                                s_c=np.float32(s_c), s_n=np.float32(s_n), s_a=np.float32(s_a))
            with open(os.path.join(args.salida, "guardia_conexiones.json"), "w", encoding="utf-8") as fh:
                json.dump({"version_medicion": 3, "archivos": [os.path.basename(x) for x in args.archivos],
                           "ventana": args.ventana, "sin_puerto": args.sin_puerto, "resultados": resultados},
                          fh, ensure_ascii=False, indent=2)

    def ms(vals, pct=True):
        v = np.array(vals, dtype=float)
        f = (lambda x: f"{x:.2%}" if x < 0.05 else f"{x:.1%}") if pct else (lambda x: f"{x:.3f}")
        return f(v.mean()) if len(v) == 1 else f"{f(v.mean())} ± {f(v.std(ddof=1))}"

    nombres = list(dict.fromkeys(r["modelo"] for r in resultados))
    de = {n: [r for r in resultados if r["modelo"] == n] for n in nombres}
    filas = ["| Modelo | Corridas | Parámetros | Tamaño (KB) | AUC | Detecta, un solo límite | Falsas reales "
             "| Detecta, límite por servicio | Falsas reales |", "|---|---|---|---|---|---|---|---|---|"]
    for n in nombres:
        rs = de[n]
        celdas = [ms([x[c] for x in rs]) for c in ("detecta_general", "falsas_general", "detecta_servicio", "falsas_servicio")]
        filas.append(f"| {n} | {len(rs)} | {rs[0]['parametros']:,} | {rs[0]['kb']:,.0f} | "
                     f"{ms([x['auc'] for x in rs], False)} | " + " | ".join(celdas) + " |")
    ataques = sorted({t for r in resultados for t in r["por_ataque"]})
    filas2 = ["| Ataque | Ventanas | " + " | ".join(nombres) + " |", "|---|---|" + "---|" * len(nombres)]
    for t in ataques:
        n_v = next(r["por_ataque"][t]["ventanas"] for r in resultados if t in r["por_ataque"])
        celdas = []
        for n in nombres:
            rs = [r["por_ataque"][t] for r in de[n] if t in r["por_ataque"]]
            celdas.append(f"{ms([x['detecta_servicio'] for x in rs])} (AUC {ms([x['auc'] for x in rs], False)})"
                          if rs else "-")
        filas2.append(f"| {t} | {n_v:,} | " + " | ".join(celdas) + " |")
    md = (f"Ventanas de hasta {args.ventana} paquetes seguidos entre el mismo cliente y servicio. "
          "Aprende solo con tráfico normal. Las IP no se le muestran al modelo. "
          f"Puerto del servicio visible para el modelo: {'no' if args.sin_puerto else 'sí'}. "
          "Límites fijados en calibración para 1% de falsas; se informan las falsas reales en prueba. "
          "Con varias corridas: promedio ± desvío muestral.\n\n" + "\n".join(filas)
          + "\n\nPor tipo de ataque (detectado con límite por servicio):\n\n"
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


if __name__ == "__main__":
    main()
