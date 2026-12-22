"""Convierte una captura de red (.pcap o .pcapng) al formato que lee guardia_conexiones.py.

Solo usa la librería estándar + pandas/pyarrow. Toma IPv4 sobre Ethernet o IP "crudo".

    python pcap_a_parquet.py captura.pcapng normal.parquet
    python pcap_a_parquet.py ataque.pcapng ataque.parquet --etiqueta escaneo --ip-atacante 192.168.0.50

Con --ip-atacante solo se marcan como ataque los paquetes que van o vienen de esa IP;
el resto queda como "normal".
"""
import argparse
import struct

import numpy as np

CONTENIDO = 8


def paquetes(ruta):
    """Devuelve (tipo_de_enlace, segundos, bytes_del_paquete) de cada paquete."""
    with open(ruta, "rb") as fh:
        datos = fh.read()
    magia = datos[:4]
    if magia in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1", b"\xa1\xb2\xc3\xd4", b"\xa1\xb2\x3c\x4d"):
        e = "<" if magia in (b"\xd4\xc3\xb2\xa1", b"\x4d\x3c\xb2\xa1") else ">"
        enlace = struct.unpack(e + "I", datos[20:24])[0]
        i = 24
        while i + 16 <= len(datos):
            seg, us, incl = struct.unpack(e + "III", datos[i:i + 12])
            yield enlace, seg + us / 1e6, datos[i + 16:i + 16 + incl]
            i += 16 + incl
    elif magia == b"\x0a\x0d\x0d\x0a":                       # pcapng
        e, enlaces, i = "<", [], 0
        while i + 12 <= len(datos):
            if datos[i:i + 4] == b"\x0a\x0d\x0d\x0a":
                e = "<" if datos[i + 8:i + 12] == b"\x4d\x3c\x2b\x1a" else ">"
                enlaces = []
            tipo, largo = struct.unpack(e + "II", datos[i:i + 8])
            if largo < 12:
                break
            cuerpo = datos[i + 8:i + largo - 4]
            if tipo == 1:                                    # descripción de interfaz
                enlaces.append(struct.unpack(e + "H", cuerpo[:2])[0])
            elif tipo == 6:                                  # paquete
                interfaz, alto, bajo, incl = struct.unpack(e + "IIII", cuerpo[:16])
                yield (enlaces[interfaz] if interfaz < len(enlaces) else 1), ((alto << 32) | bajo) / 1e6, cuerpo[20:20 + incl]
            elif tipo == 3:                                  # paquete simple
                yield (enlaces[0] if enlaces else 1), 0.0, cuerpo[4:]
            i += largo
    else:
        raise SystemExit("No reconozco el formato: guardá la captura como .pcap o .pcapng")


def ip_txt(b):
    return ".".join(str(x) for x in b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("entrada")
    ap.add_argument("salida")
    ap.add_argument("--etiqueta", default="normal")
    ap.add_argument("--ip-atacante", default=None)
    ap.add_argument("--protocolo-ataque", default=None, help="tcp o udp: solo ese protocolo cuenta como ataque")
    ap.add_argument("--excluir-puertos", type=int, nargs="*", default=[],
                    help="puertos que siguen siendo normales aunque vayan a esa IP (ej. 53, el DNS del router)")
    args = ap.parse_args()

    filas, flujo_de, conexiones = [], {}, 0
    for n, (enlace, ts, pq) in enumerate(paquetes(args.entrada)):
        if enlace == 1:                                      # Ethernet (con VLAN opcional)
            tipo, j = struct.unpack(">H", pq[12:14])[0], 14
            while tipo == 0x8100 and len(pq) >= j + 4:
                tipo, j = struct.unpack(">H", pq[j + 2:j + 4])[0], j + 4
            if tipo != 0x0800:                               # pktmon en Wi-Fi: trama 802.11 + LLC/SNAP marcada como Ethernet
                k = pq.find(b"\xaa\xaa\x03\x00\x00\x00", 24, 40)
                if k >= 0 and len(pq) >= k + 8:
                    tipo, j = struct.unpack(">H", pq[k + 6:k + 8])[0], k + 8
            if tipo != 0x0800:
                continue
            ip = pq[j:]
        elif enlace in (101, 228):                           # IP crudo
            ip = pq
        else:
            continue
        if len(ip) < 20 or ip[0] >> 4 != 4:
            continue
        ihl = (ip[0] & 15) * 4
        proto = ip[9]
        origen, destino = ip_txt(ip[12:16]), ip_txt(ip[16:20])
        resto = ip[ihl:]
        total = struct.unpack(">H", ip[2:4])[0] - ihl        # tamaño real (la captura puede estar cortada)
        sp = dp = 0
        syn = False
        banderas = 0
        if proto == 6 and len(resto) >= 20:
            sp, dp = struct.unpack(">HH", resto[:4])
            off = (resto[12] >> 4) * 4
            banderas = resto[13]
            syn = bool(banderas & 0x02) and not banderas & 0x10
            carga = resto[off:]
            largo = total - off
            nombre = "tcp"
        elif proto == 17 and len(resto) >= 8:
            sp, dp = struct.unpack(">HH", resto[:4])
            carga = resto[8:]
            largo = total - 8
            nombre = "udp"
        else:
            carga = resto
            largo = total
            nombre = "other"
        clave = (proto,) + tuple(sorted([(origen, sp), (destino, dp)]))
        if clave not in flujo_de or syn:
            conexiones += 1
            flujo_de[clave] = conexiones
        if args.ip_atacante:
            es = args.ip_atacante in (origen, destino) and args.protocolo_ataque in (None, nombre) \
                and min(sp, dp) not in args.excluir_puertos
            et = args.etiqueta if es else "normal"
        else:
            et = args.etiqueta
        primeros = list(carga[:CONTENIDO]) + [0] * (CONTENIDO - min(len(carga), CONTENIDO))
        filas.append([n, flujo_de[clave], origen, sp, destino, dp, nombre, max(largo, 0), et] + primeros
                     + [round(ts, 6), banderas])

    columnas = ["packet_id", "flow_id", "source_ip", "source_port", "destination_ip", "destination_port",
                "protocol", "payload_length", "attack_label"] + [f"payload_byte_{i + 1}" for i in range(CONTENIDO)] \
        + ["timestamp", "tcp_flags"]
    try:
        import pandas as pd
    except ImportError:                                      # sin pandas: CSV comprimido, se pasa a parquet en Kaggle
        import csv
        import gzip
        salida = args.salida if args.salida.endswith(".csv.gz") else args.salida.rsplit(".", 1)[0] + ".csv.gz"
        with gzip.open(salida, "wt", newline="") as fh:
            w = csv.writer(fh)
            w.writerow(columnas)
            w.writerows(filas)
        print(f"{len(filas):,} paquetes IPv4 -> {salida} "
              f"({sum(f[8] != 'normal' for f in filas):,} marcados como ataque)")
        return
    df = pd.DataFrame(filas, columns=columnas)
    for c in [f"payload_byte_{i + 1}" for i in range(CONTENIDO)]:
        df[c] = df[c].astype(np.uint8)
    df.to_parquet(args.salida, index=False)
    print(f"{len(df):,} paquetes IPv4 -> {args.salida} ({(df['attack_label'] != 'normal').sum():,} marcados como ataque)")


if __name__ == "__main__":
    main()
