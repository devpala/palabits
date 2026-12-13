"""Convierte un modelo de bytes entrenado (modelo_byte.pt) en una página web que anda sola.

    python exportar_web.py resultados/modelo_byte.pt escribir.html

La página lleva los pesos adentro: se abre con doble clic, sin instalar nada y sin
internet. Solo sirve para modelos "byte" con forma transformer.
"""
import base64
import json
import os
import sys

import numpy as np
import torch

AQUI = os.path.dirname(os.path.abspath(__file__))


def main(entrada, salida):
    d = torch.load(entrada, map_location="cpu", weights_only=False)
    if d["variante"] != "byte" or d["arquitectura"] != "transformer":
        sys.exit("Por ahora la página solo sabe hacer andar el modelo de bytes (transformer).")
    cfg = d["config"]
    pesos = {}
    for nombre, t in d["modelo"].items():
        a = t.float().numpy().astype("<f4")
        pesos[nombre] = [list(a.shape), base64.b64encode(a.tobytes()).decode("ascii")]
    datos = {"capas": cfg["capas"], "dim": cfg["dim"], "cabezas": cfg["cabezas"], "ctx": cfg["ctx"],
             "corpus": cfg["corpus"], "pesos": pesos}
    plantilla = open(os.path.join(AQUI, "web", "plantilla.html"), encoding="utf-8").read()
    html = plantilla.replace("/*DATOS*/null", json.dumps(datos))
    with open(salida, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Listo: {salida} ({os.path.getsize(salida) / 1e6:.1f} MB)")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "escribir.html")
