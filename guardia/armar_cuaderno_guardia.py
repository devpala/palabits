"""Arma guardia/guardia_colab.ipynb (PalaBits Guard en Colab).

    python guardia/armar_cuaderno_guardia.py
"""
import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)


def leer(ruta):
    return open(os.path.join(RAIZ, ruta), encoding="utf-8").read()


def md(t):
    return {"cell_type": "markdown", "metadata": {}, "source": t.strip().splitlines(keepends=True)}


def codigo(t):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": t.strip().splitlines(keepends=True)}


celdas = [
    md("""
# PalaBits Guard: detectar ataques leyendo los paquetes de red en bits

El modelo aprende **solo con tráfico normal** cómo "suena" un paquete, y después mide cuánto lo sorprende cada
paquete nuevo. Datos: CIC-IDS2017 (paquetes reales con ataques marcados). Solo defensa: mira y avisa.

Todo se guarda en `Mi unidad/palabits/guardia` de Google Drive.
"""),
    codigo("""
import os
from google.colab import drive
drive.mount("/content/drive")
SALIDA = "/content/drive/MyDrive/palabits/guardia"
os.makedirs(SALIDA, exist_ok=True)
os.makedirs("guardia", exist_ok=True)
!pip -q install nids-datasets
"""),
    codigo("%%writefile tokenizadores.py\n" + leer("tokenizadores.py")),
    codigo("%%writefile experimento.py\n" + leer("experimento.py")),
    codigo("%%writefile guardia/guardia.py\n" + leer("guardia/guardia.py")),
    md("## 1. Qué archivo tiene qué ataques"),
    codigo("""
import pandas as pd
from nids_datasets import DatasetInfo
pd.set_option("display.max_columns", 40, "display.width", 250)
info = DatasetInfo(dataset="CIC-IDS2017")
print(info.to_string())
"""),
    md("## 2. Bajar los paquetes (elegí los archivos mirando la tabla de arriba)"),
    codigo("""
ARCHIVOS = [10]   # números de archivo (Packet_Bytes_File_N)
from nids_datasets import Dataset
Dataset(dataset="CIC-IDS2017", subset=["Packet-Bytes"], files=ARCHIVOS).download()
import pyarrow.parquet as pq
RUTAS = [f"CIC-IDS2017/Packet-Bytes/Packet_Bytes_File_{n}.parquet" for n in ARCHIVOS]
pf = pq.ParquetFile(RUTAS[0])
print(pf.metadata.num_rows, "paquetes;", len(pf.schema_arrow.names), "columnas")
print(pf.schema_arrow.names[:12], "...", pf.schema_arrow.names[-5:])
"""),
    md("## 3. Entrenar y medir"),
    codigo('rutas = " ".join(RUTAS)\n!python guardia/guardia.py {rutas} --salida "{SALIDA}"'),
    codigo("""
from IPython.display import Markdown, display
display(Markdown(open(f"{SALIDA}/guardia.md", encoding="utf-8").read()))
"""),
]

cuaderno = {"cells": celdas,
            "metadata": {"accelerator": "GPU", "colab": {"provenance": [], "gpuType": "T4"},
                         "kernelspec": {"name": "python3", "display_name": "Python 3"},
                         "language_info": {"name": "python"}},
            "nbformat": 4, "nbformat_minor": 0}
with open(os.path.join(AQUI, "guardia_colab.ipynb"), "w", encoding="utf-8") as f:
    json.dump(cuaderno, f, ensure_ascii=False, indent=1)
print("Listo: guardia/guardia_colab.ipynb")
