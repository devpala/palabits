"""Arma palabits_fotonica.ipynb: entrena bits en parches (normal y ternario) más largo,
con bytes como vara, y después los hace andar en un chip de luz simulado.

    python armar_cuaderno_fotonica.py
"""
import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))


def leer(ruta):
    return open(os.path.join(AQUI, ruta), encoding="utf-8").read()


def md(texto):
    return {"cell_type": "markdown", "metadata": {}, "source": texto.strip().splitlines(keepends=True)}


def codigo(texto):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": texto.strip().splitlines(keepends=True)}


celdas = [
    md("""
# PalaBits: bits en parches + chip de luz simulado

1. **Prueba rápida** (1 minuto) para ver que todo anda.
2. **Entrena** 10.000 pasos con el Quijote: bytes (vara de comparación), bits en parches y bits en parches con pesos −1/0/+1 ("todo bits").
3. **Chip de luz simulado**: hace andar cada modelo con el ruido y la poca precisión de un chip fotónico, y mide cuánto empeora.

Todo se guarda en `Mi unidad/palabits/` de Google Drive. Si Colab se corta, volvé a *Ejecutar todas*: sigue donde quedó.
"""),
    codigo("""
PASOS = 10000
VARIANTES = "byte bit_parches bit_parches_ternario"
import os
from google.colab import drive
drive.mount("/content/drive")
SALIDA = f"/content/drive/MyDrive/palabits/parches_quijote_{PASOS}"
os.makedirs(SALIDA, exist_ok=True)
print("Todo se guarda en:", SALIDA)
"""),
    codigo("%%writefile tokenizadores.py\n" + leer("tokenizadores.py")),
    codigo("%%writefile experimento.py\n" + leer("experimento.py")),
    codigo("%%writefile fotonica.py\n" + leer("fotonica.py")),
    md("## 1. Prueba rápida"),
    codigo("""
!python experimento.py --pasos 20 --eval-cada 10 --informar-cada 10 --guardar-cada 0 --chars-muestra 20 --variantes bit_parches_ternario --salida prueba_rapida
!python fotonica.py prueba_rapida --chars 2000 --semillas 1 --muestra 20
"""),
    md("## 2. Entrenar"),
    codigo('!python experimento.py --pasos {PASOS} --variantes {VARIANTES} --salida "{SALIDA}"'),
    md("## 3. Chip de luz simulado"),
    codigo('!python fotonica.py "{SALIDA}"'),
    codigo("""
from IPython.display import Markdown, Image, display
display(Markdown(open(f"{SALIDA}/tabla.md", encoding="utf-8").read()))
display(Image(f"{SALIDA}/curvas.png"))
display(Markdown(open(f"{SALIDA}/fotonica.md", encoding="utf-8").read()))
display(Image(f"{SALIDA}/fotonica.png"))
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
with open(os.path.join(AQUI, "palabits_fotonica.ipynb"), "w", encoding="utf-8") as f:
    json.dump(cuaderno, f, ensure_ascii=False, indent=1)
print("Listo: palabits_fotonica.ipynb")
