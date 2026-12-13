"""Arma experimento_colab.ipynb metiendo adentro los dos scripts, para que el
cuaderno de Colab no dependa de bajar nada más que el Quijote.

    python armar_cuaderno.py
"""
import json
import os

AQUI = os.path.dirname(os.path.abspath(__file__))


def leer(nombre):
    return open(os.path.join(AQUI, nombre), encoding="utf-8").read()


def md(texto):
    return {"cell_type": "markdown", "metadata": {}, "source": texto.strip().splitlines(keepends=True)}


def codigo(texto):
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": texto.strip().splitlines(keepends=True)}


celdas = [
    md("""
# ¿Por qué los modelos grandes no leen bits?

Este cuaderno entrena **el mismo modelo** varias veces. Lo único que cambia es **en qué pedacitos
se le corta el texto** (y, en dos variantes, la forma del modelo):

| Variante | Qué lee |
|---|---|
| `palabra` | palabras enteras |
| `token` | pedazos de palabra, como ChatGPT (~2.000 distintos) |
| `byte` | bytes (casi una letra por paso) |
| `bit` | ceros y unos sueltos (8 por letra) |
| `bit_ternario` | ceros y unos, y sus pesos solo valen -1, 0 o +1 (estilo BitNet) |
| `bit_parches` | ceros y unos agrupados en parches: un modelo grande mira parches y uno chiquito escribe bit por bit |
| `bit@lineal` | ceros y unos con un modelo de costo lineal (familia Mamba) |

**Paso a paso**
1. Arriba: *Entorno de ejecución → Cambiar tipo de entorno → T4 GPU* (gratis) o la placa que tengas.
2. En la celda de **Configuración** elegí qué correr. Si querés que los resultados sobrevivan a un corte
   de Colab, poné `USAR_DRIVE = True` (te va a pedir permiso para usar tu Google Drive).
3. *Entorno de ejecución → Ejecutar todas*.
4. Si Colab se corta, volvé a *Ejecutar todas*: con Drive, sigue desde el último guardado.
5. Al final se descarga `resultados.zip`: descomprimilo en la carpeta `llm-bits` de tu PC.
"""),
    codigo("""
# ---------------- Configuración ----------------
TAMANO = "chico"        # chico (~1 millón) | mediano (~14 millones) | grande (~38 millones)
CORPUS = "quijote"      # quijote (2 MB) | wikipedia (con MB de abajo)
MB = 100                # solo para wikipedia
PASOS = 5000
VARIANTES = "palabra token byte bit bit_ternario bit_parches bit@lineal"
EXTRA = ""              # opciones extra, por ejemplo "--parche 16" o "--amp" en placas A100/L4/H100
USAR_DRIVE = False      # True = guardar todo en Google Drive para poder seguir si se corta
"""),
    codigo("""
import torch, platform, os
os.makedirs("web", exist_ok=True)
print("PyTorch", torch.__version__, "| Python", platform.python_version())
print("Placa de video:", torch.cuda.get_device_name(0) if torch.cuda.is_available()
      else "NINGUNA (va a andar, pero mucho más lento: cambiá el tipo de entorno)")
SALIDA = "resultados"
if USAR_DRIVE:
    from google.colab import drive
    drive.mount("/content/drive")
    SALIDA = f"/content/drive/MyDrive/llm-bits/{TAMANO}_{CORPUS}_{PASOS}"
print("Los resultados van a:", SALIDA)
"""),
    codigo("%%writefile tokenizadores.py\n" + leer("tokenizadores.py")),
    codigo("%%writefile experimento.py\n" + leer("experimento.py")),
    codigo("%%writefile probar.py\n" + leer("probar.py")),
    codigo("%%writefile exportar_web.py\n" + leer("exportar_web.py")),
    codigo("%%writefile web/plantilla.html\n" + leer("web/plantilla.html")),
    md("## Entrenar\nSe va imprimiendo cómo aprende cada variante: en el texto con el que entrena y, cada 500 pasos, en texto que nunca vio."),
    codigo('!python experimento.py --tamano {TAMANO} --corpus {CORPUS} --mb {MB} --pasos {PASOS} --variantes {VARIANTES} --salida "{SALIDA}" {EXTRA}'),
    md("## Resultados"),
    codigo("""
from IPython.display import Markdown, Image, display
display(Markdown(open(f"{SALIDA}/tabla.md", encoding="utf-8").read()))
display(Image(f"{SALIDA}/curvas.png"))
display(Markdown(open(f"{SALIDA}/muestras.md", encoding="utf-8").read()))
"""),
    md("## Página para usar el modelo de bytes en tu PC\nArma `escribir_byte.html`: se abre con doble clic, sin instalar nada. Va adentro del zip."),
    codigo("""
if os.path.exists(f"{SALIDA}/modelo_byte.pt"):
    !python exportar_web.py "{SALIDA}/modelo_byte.pt" "{SALIDA}/escribir_byte.html"
"""),
    codigo("""
import shutil
shutil.make_archive("resultados", "zip", os.path.dirname(os.path.abspath(SALIDA)), os.path.basename(SALIDA))
try:
    from google.colab import files
    files.download("resultados.zip")
except ImportError:
    print("resultados.zip quedó en la carpeta actual")
"""),
    md("## Probalo vos\nEscribí cómo empieza un texto y cada variante lo sigue. **No es ChatGPT**: no contesta preguntas, continúa el texto como si fuera el Quijote. Probá con algo tipo *En un lugar de la Mancha* o *Respondió Sancho:*."),
    codigo("""
import probar
modelos = probar.cargar(SALIDA)
while True:
    inicio = input("Escribí cómo empieza el texto (Enter vacío para terminar): ")
    if not inicio:
        break
    probar.responder(modelos, inicio)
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

with open(os.path.join(AQUI, "experimento_colab.ipynb"), "w", encoding="utf-8") as f:
    json.dump(cuaderno, f, ensure_ascii=False, indent=1)
print("Listo: experimento_colab.ipynb")
