"""Arma router_colab.ipynb: el laboratorio del elegidor de skills en Colab.

    python router/armar_cuaderno_router.py
"""
import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)


def leer(ruta):
    return open(os.path.join(RAIZ, ruta), encoding="utf-8").read()


def md(texto):
    return {"cell_type": "markdown", "metadata": {}, "source": texto.strip().splitlines(keepends=True)}


def codigo(texto):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": texto.strip().splitlines(keepends=True)}


celdas = [
    md("""
# Elegidor de skills: ¿bytes, bits o búsqueda simple?

Un modelo chico tiene que elegir **qué skill usar** a partir de un pedido dictado por voz.
Elige de una **lista cerrada** (no inventa nombres) y siempre igual ante el mismo pedido.

Se prueba con pedidos **dichos de otra manera** que el modelo nunca vio.

Si querés las variantes `+base` (modelos que ya leyeron castellano), subí `modelo_byte.pt` y
`modelo_bit.pt` de la segunda vuelta a la carpeta `base/` (panel de archivos, a la izquierda).
"""),
    codigo("import os\nos.makedirs('router', exist_ok=True)\nos.makedirs('base', exist_ok=True)"),
    codigo("%%writefile tokenizadores.py\n" + leer("tokenizadores.py")),
    codigo("%%writefile experimento.py\n" + leer("experimento.py")),
    codigo("%%writefile router/datos_skills.py\n" + leer("router/datos_skills.py")),
    codigo("%%writefile router/similitud.py\n" + leer("router/similitud.py")),
    codigo("%%writefile router/elegir.py\n" + leer("router/elegir.py")),
    codigo("""
BASE = "--base base" if os.path.exists("base/modelo_byte.pt") else ""
!python router/elegir.py {BASE} --salida router/resultados
"""),
    codigo("""
from IPython.display import Markdown, display
display(Markdown(open("router/resultados/router.md", encoding="utf-8").read()))
"""),
    md("## Control de la página web\nPuntajes de referencia del modelo de bytes, para comparar con los que calcula `escribir_byte.html`."),
    codigo("""
import sys, torch, types
sys.path.insert(0, ".")
import experimento
if os.path.exists("base/modelo_byte.pt"):
    d = torch.load("base/modelo_byte.pt", map_location="cpu", weights_only=False)
    m = experimento.armar_modelo("byte", "transformer", d["tok"], types.SimpleNamespace(**d["config"]))
    m.load_state_dict(d["modelo"]); m.eval()
    ids = torch.tensor([list("En un lugar de la Mancha".encode())])
    with torch.no_grad():
        lg = m(ids)[0, -1]
    top = lg.topk(5)
    print([(bytes([i]).decode(errors='replace'), round(v, 4)) for v, i in zip(top.values.tolist(), top.indices.tolist())])
"""),
    codigo("""
import shutil
shutil.make_archive("router_resultados", "zip", "router", "resultados")
from google.colab import files
files.download("router_resultados.zip")
"""),
]

cuaderno = {
    "cells": celdas,
    "metadata": {"accelerator": "GPU", "colab": {"provenance": [], "gpuType": "T4"},
                 "kernelspec": {"name": "python3", "display_name": "Python 3"},
                 "language_info": {"name": "python"}},
    "nbformat": 4,
    "nbformat_minor": 0,
}

with open(os.path.join(AQUI, "router_colab.ipynb"), "w", encoding="utf-8") as f:
    json.dump(cuaderno, f, ensure_ascii=False, indent=1)
print("Listo: router/router_colab.ipynb")
