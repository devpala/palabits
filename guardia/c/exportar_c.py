"""Pasa un modelo bit_parches entrenado (modelo.pt de guardia_conexiones.py --guardar-modelo)
al formato del detector en C: pesos ternarios empaquetados a 2 bits, el resto en float32.

    python exportar_c.py CARPETA        # lee CARPETA/modelo.pt y CARPETA/ventanas.npz
escribe CARPETA/modelo.bin, CARPETA/ventanas.bin y CARPETA/esperado.bin
"""
import os
import struct
import sys

import numpy as np
import torch


def main():
    carpeta = sys.argv[1]
    ck = torch.load(os.path.join(carpeta, "modelo.pt"), map_location="cpu")
    e = {k: v.float().numpy() for k, v in ck["estado"].items()}
    a = ck["args"]
    ternario = bool(a["ternario"])
    largo = ck["largo"]
    capas, capas_local = a["capas"], 2
    out = bytearray(b"PBG1")
    out += struct.pack("<8i", largo, 8, a["dim"], capas, a["cabezas"], a["dim_local"], capas_local, 4)

    def f(nombre):
        out.extend(np.ascontiguousarray(e[nombre], np.float32).tobytes())

    def lin(nombre):
        w = e[nombre + ".weight"]
        if not ternario:
            out.append(0)
            out.extend(np.ascontiguousarray(w, np.float32).tobytes())
            return
        escala = max(float(np.abs(w).mean()), 1e-5)
        q = np.clip(np.round(w / np.float32(escala)), -1, 1).astype(np.int8).ravel()
        cod = np.where(q == 1, 1, np.where(q == -1, 2, 0)).astype(np.uint8)
        cod = np.pad(cod, (0, (-len(cod)) % 4)).reshape(-1, 4)
        empaquetado = cod[:, 0] | (cod[:, 1] << 2) | (cod[:, 2] << 4) | (cod[:, 3] << 6)
        out.append(1)
        out.extend(struct.pack("<f", escala))
        out.extend(empaquetado.astype(np.uint8).tobytes())

    def bloque(pre):
        f(pre + ".ln1.weight"); f(pre + ".ln1.bias")
        lin(pre + ".qkv"); lin(pre + ".proy")
        f(pre + ".mlp.ln.weight"); f(pre + ".mlp.ln.bias")
        lin(pre + ".mlp.a"); lin(pre + ".mlp.b")

    f("emb_bit.weight"); f("pos_local.weight")
    lin("a_global")
    f("inicio"); f("pos_global.weight")
    for c in range(capas):
        bloque(f"bloques.{c}")
    f("ln_g.weight"); f("ln_g.bias")
    lin("a_local")
    f("inicio_local")
    for c in range(capas_local):
        bloque(f"bloques_local.{c}")
    f("ln_l.weight"); f("ln_l.bias")
    f("salida.weight")
    with open(os.path.join(carpeta, "modelo.bin"), "wb") as fh:
        fh.write(out)

    v = np.load(os.path.join(carpeta, "ventanas.npz"))
    p, largos = v["p"].astype(np.uint8), v["largos"].astype(np.int32)
    with open(os.path.join(carpeta, "ventanas.bin"), "wb") as fh:
        fh.write(struct.pack("<2i", len(p), p.shape[1]))
        fh.write(largos.tobytes())
        fh.write(np.ascontiguousarray(p).tobytes())
    v["sorpresa"].astype(np.float32).tofile(os.path.join(carpeta, "esperado.bin"))
    print(f"modelo.bin: {len(out) / 1024:.1f} KB ({'ternario' if ternario else 'float32'}), {len(p)} ventanas de prueba")


if __name__ == "__main__":
    main()
