"""Probar los modelos entrenados: vos escribís cómo empieza el texto y cada uno lo sigue.

    python probar.py resultados                 # pregunta en un bucle
    python probar.py resultados "En un lugar de la Mancha"

Ojo: no son ChatGPT. No contestan preguntas: continúan el texto como si fuera el Quijote.
"""
import glob
import os
import sys
import types

import torch

import experimento
import tokenizadores  # noqa: F401  (hace falta para leer los diccionarios guardados)


def cargar(carpeta):
    modelos = []
    for ruta in sorted(glob.glob(os.path.join(carpeta, "modelo_*.pt"))):
        d = torch.load(ruta, map_location="cpu", weights_only=False)
        args = types.SimpleNamespace(**d["config"])
        modelo = experimento.armar_modelo(d["variante"], d["arquitectura"], d["tok"], args)
        modelo.load_state_dict(d["modelo"])
        nombre = os.path.basename(ruta)[len("modelo_"):-3]
        modelos.append((nombre, modelo, d["tok"]))
    return modelos


def responder(modelos, inicio, n_chars=300, disp=None):
    disp = disp or torch.device("cuda" if torch.cuda.is_available() else "cpu")
    for nombre, modelo, tok in modelos:
        modelo.to(disp)
        texto, pasadas, _, seg = experimento.generar(modelo, tok, n_chars, disp, inicio=inicio, semilla=None)
        print(f"\n--- {nombre}  ({pasadas} pasadas, {seg:.1f} s) ---\n{inicio}{texto}")


if __name__ == "__main__":
    carpeta = sys.argv[1] if len(sys.argv) > 1 else "resultados"
    modelos = cargar(carpeta)
    if not modelos:
        sys.exit(f"No hay modelos guardados en {carpeta}")
    if len(sys.argv) > 2:
        responder(modelos, sys.argv[2])
    else:
        while True:
            inicio = input("\nEscribí cómo empieza el texto (Enter vacío para salir): ")
            if not inicio:
                break
            responder(modelos, inicio)
