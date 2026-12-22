"""Detector por equipo: mira lo que hace cada equipo de la red en cada tramo de tiempo, no cada conexión suelta.

Es una segunda capa, simple y sin red neuronal, pensada para lo que el modelo de bits no ve: un escaneo de
puertos son muchas conexiones cortas y vacías a puertos distintos, y eso solo se nota mirando al equipo entero.

Aprende de tráfico normal cuánto varía cada medida y avisa cuando alguna se va muy arriba.

    python por_equipo.py normal.csv.gz escaneo.csv.gz --segundos 60

Lee la salida de pcap_a_parquet.py (CSV o parquet) que tenga las columnas timestamp y tcp_flags.
"""
import argparse
import csv
import gzip
from collections import defaultdict

import numpy as np

MEDIDAS = ["conexiones nuevas", "puertos distintos a un mismo equipo", "conexiones vacías",
           "rechazos (RST) recibidos", "paquetes"]


def leer(ruta):
    abre = gzip.open if ruta.endswith(".gz") else open
    with abre(ruta, "rt", newline="") as fh:
        r = csv.reader(fh)
        h = next(r)
        c = {n: i for i, n in enumerate(h)}
        for x in r:
            yield (float(x[c["timestamp"]]), x[c["source_ip"]], int(x[c["source_port"]]), x[c["destination_ip"]],
                   int(x[c["destination_port"]]), x[c["protocol"]], int(x[c["payload_length"]]),
                   x[c["attack_label"]] != "normal", int(x[c["tcp_flags"]]))


def privada(ip):
    return ip.startswith(("192.168.", "10.", "172.16.", "172.17.", "172.18.", "172.19.", "172.2", "172.30.", "172.31."))


def tramos(ruta, segundos):
    """Devuelve {(equipo, tramo): medidas} y {(equipo, tramo): paquetes de ataque}."""
    paq = list(leer(ruta))
    t0 = min(p[0] for p in paq)
    conex = defaultdict(lambda: [0, 0])                     # (equipo, tramo, remoto, puerto, proto) -> [paquetes, bytes]
    puertos = defaultdict(set)                             # (equipo, tramo, remoto) -> puertos de servicio
    rst = defaultdict(int)
    total = defaultdict(int)
    ataque = defaultdict(int)
    for ts, so, sp, de, dp, proto, largo, es_ataque, banderas in paq:
        # el equipo local es el lado cliente (puerto más alto); el servicio es el puerto más chico
        if dp <= sp:
            equipo, remoto, servicio, de_equipo = so, de, dp, True
        else:
            equipo, remoto, servicio, de_equipo = de, so, sp, False
        if not privada(equipo):
            continue
        k = (equipo, int((ts - t0) // segundos))
        total[k] += 1
        ataque[k] += es_ataque
        c = conex[k + (remoto, servicio, proto)]
        c[0] += 1
        c[1] += largo
        puertos[k + (remoto,)].add((proto, servicio))
        if proto == "tcp" and not de_equipo and banderas & 0x04:
            rst[k] += 1
    nuevas, vacias, maxpuertos = defaultdict(int), defaultdict(int), defaultdict(int)
    for (e, t, r, s, p), (n, b) in conex.items():
        nuevas[(e, t)] += 1
        vacias[(e, t)] += (n <= 4 and b == 0)
    for (e, t, r), ps in puertos.items():
        maxpuertos[(e, t)] = max(maxpuertos[(e, t)], len(ps))
    claves = sorted(total)
    X = np.array([[nuevas[k], maxpuertos[k], vacias[k], rst[k], total[k]] for k in claves], np.float64)
    A = np.array([ataque[k] for k in claves])
    return claves, X, A


def auc(normal, ataque):
    return float(np.mean([(np.sum(normal < a) + 0.5 * np.sum(normal == a)) / len(normal) for a in ataque]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("normal")
    ap.add_argument("ataque")
    ap.add_argument("--segundos", type=int, default=60)
    ap.add_argument("--bloques", type=int, default=5, help="partes de la captura normal; cada una se prueba sin haberla visto")
    ap.add_argument("--equipo", default=None, help="mirar solo esta IP local")
    ap.add_argument("--min-ataque", type=int, default=10, help="paquetes de ataque para que el tramo cuente como ataque")
    args = ap.parse_args()

    kn, X, _ = tramos(args.normal, args.segundos)
    ka, Xa, A = tramos(args.ataque, args.segundos)
    if args.equipo:
        m = np.array([e == args.equipo for e, _ in kn])
        ma = np.array([e == args.equipo for e, _ in ka])
        kn, X, Xa, A = [k for k, si in zip(kn, m) if si], X[m], Xa[ma], A[ma]
    Xa = Xa[A >= args.min_ataque]
    t = np.array([k[1] for k in kn])
    bloque = np.minimum(t * args.bloques // (t.max() + 1), args.bloques - 1)

    falsas, detectados, aucs = 0, [], []
    for b in range(args.bloques):
        L = np.log1p(X[bloque != b])
        med = np.median(L, 0)
        esc = np.maximum(1.4826 * np.median(np.abs(L - med), 0), 0.25)

        def puntaje(x):
            return ((np.log1p(x) - med) / esc).max(1)

        limite = puntaje(X[bloque != b]).max()              # ninguna alarma en lo que aprendió
        pn, pa = puntaje(X[bloque == b]), puntaje(Xa)
        falsas += int((pn > limite).sum())
        detectados.append(int((pa > limite).sum()))
        aucs.append(auc(pn, pa))
    horas = (t.max() + 1) * args.segundos / 3600
    print(f"Tramos de {args.segundos} s, {args.equipo or 'todos los equipos'}: {len(X)} normales en {horas:.1f} h, {len(Xa)} de ataque")
    print(f"  falsas alarmas: {falsas} en {horas:.1f} h de captura")
    print(f"  tramos de ataque detectados, por bloque: {detectados} de {len(Xa)}")
    print(f"  AUC por bloque: {min(aucs):.3f} a {max(aucs):.3f}")


if __name__ == "__main__":
    main()
