"""Arma router_colab.ipynb: entrena los modelos de bytes y de bits (guardando en Drive),
arma la página web y corre el laboratorio del elegidor de skills.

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
# PalaBits: modelos base + elegidor de skills

1. Entrena el modelo de **bytes** y el de **bits** con el Quijote (se guardan en Google Drive, así un corte no borra nada).
2. Arma la página `escribir_byte.html` con el modelo de bytes.
3. Corre el **elegidor de skills**: bytes vs bits vs búsqueda simple, con pedidos dichos de otra manera.

Todo queda en `Mi unidad/palabits/` de Google Drive. Si Colab se corta, volvé a *Ejecutar todas*: sigue donde quedó.
"""),
    codigo("""
USAR_DRIVE = True
import os
os.makedirs("router", exist_ok=True); os.makedirs("web", exist_ok=True)
CARPETA = "palabits"
if USAR_DRIVE:
    from google.colab import drive
    drive.mount("/content/drive")
    CARPETA = "/content/drive/MyDrive/palabits"
BASE = f"{CARPETA}/base_quijote"
os.makedirs(BASE, exist_ok=True)
print("Todo se guarda en:", CARPETA)
"""),
    codigo("%%writefile tokenizadores.py\n" + leer("tokenizadores.py")),
    codigo("%%writefile experimento.py\n" + leer("experimento.py")),
    codigo("%%writefile exportar_web.py\n" + leer("exportar_web.py")),
    codigo("%%writefile web/plantilla.html\n" + leer("web/plantilla.html")),
    codigo("%%writefile router/datos_skills.py\n" + leer("router/datos_skills.py")),
    codigo("%%writefile router/similitud.py\n" + leer("router/similitud.py")),
    codigo("%%writefile router/elegir.py\n" + leer("router/elegir.py")),
    md("## 1. Modelos base (bytes y bits)"),
    codigo('!python experimento.py --variantes byte bit --pasos 5000 --salida "{BASE}"'),
    md("## 2. Página web"),
    codigo('!python exportar_web.py "{BASE}/modelo_byte.pt" "{CARPETA}/escribir_byte.html"'),
    codigo("""
import sys, torch, types
sys.path.insert(0, ".")
import experimento
d = torch.load(f"{BASE}/modelo_byte.pt", map_location="cpu", weights_only=False)
m = experimento.armar_modelo("byte", "transformer", d["tok"], types.SimpleNamespace(**d["config"]))
m.load_state_dict(d["modelo"]); m.eval()
ids = torch.tensor([list("En un lugar de la Mancha".encode())])
with torch.no_grad():
    lg = m(ids)[0, -1]
top = lg.topk(5)
ref = [(i, round(v, 4)) for v, i in zip(top.values.tolist(), top.indices.tolist())]
print("REFERENCIA", ref)
open(f"{CARPETA}/referencia_web.txt", "w").write(repr(ref))
"""),
    md("## 3. Elegidor de skills"),
    codigo('!python router/elegir.py --base "{BASE}" --salida "{CARPETA}/router"'),
    codigo("""
from IPython.display import Markdown, display
display(Markdown(open(f"{CARPETA}/router/router.md", encoding="utf-8").read()))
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
