"""Simulador fotónico: ¿cuánto empeora cada modelo si sus cuentas las hace un chip de luz?

Un chip fotónico multiplica tablas de números con luz: muy rápido y gastando poco,
pero con dos defectos:
  - ruido: cada resultado sale "más o menos" (un poco de error al azar)
  - poca precisión: los números entran y salen con pocos niveles (4 a 8 bits),
    porque convertir de electricidad a luz y de vuelta (DAC/ADC) es lo caro.

Acá se simula eso en las capas grandes de cada modelo (todas las "Lineal", que son
casi todas las cuentas). Lo demás (normalizar, elegir el más probable) queda en
electrónica común, como en un equipo real mixto. No se reentrena nada: se toma el
modelo ya entrenado y se lo hace andar "en el chip de luz".

    python fotonica.py resultados               # todos los modelo_*.pt de esa carpeta
    python fotonica.py resultados --chars 20000
"""
import argparse
import glob
import json
import math
import os
import types

import torch

import experimento
import tokenizadores  # noqa: F401 (hace falta para leer los diccionarios guardados)

# (nombre, ruido relativo, bits de precisión o None)
CONDICIONES = [
    ("ideal", 0.0, None),
    ("ruido 1%", 0.01, None),
    ("ruido 2%", 0.02, None),
    ("ruido 5%", 0.05, None),
    ("ruido 10%", 0.10, None),
    ("ruido 20%", 0.20, None),
    ("ruido 30%", 0.30, None),
    ("8 bits", 0.0, 8),
    ("6 bits", 0.0, 6),
    ("4 bits", 0.0, 4),
    ("3 bits", 0.0, 3),
    ("chip realista (5% + 6 bits)", 0.05, 6),
    ("chip barato (10% + 4 bits)", 0.10, 4),
]

_CHIP = {"ruido": 0.0, "bits": None}
_forward_original = experimento.Lineal.forward


def _cuantizar(x, bits):
    """Redondea cada fila a 2^(bits-1)-1 niveles por lado (como un DAC/ADC de esos bits)."""
    niveles = 2 ** (bits - 1) - 1
    escala = x.abs().amax(dim=-1, keepdim=True).clamp(min=1e-8)
    return torch.round(x / escala * niveles) / niveles * escala


def _forward_fotonico(self, x):
    bits, ruido = _CHIP["bits"], _CHIP["ruido"]
    if bits:
        x = _cuantizar(x, bits)  # entrar a la luz
    y = _forward_original(self, x)
    if ruido:
        rms = y.float().pow(2).mean(dim=-1, keepdim=True).sqrt()
        y = y + (ruido * rms * torch.randn_like(y, dtype=torch.float32)).to(y.dtype)
    if bits:
        y = _cuantizar(y, bits)  # salir de la luz
    return y


experimento.Lineal.forward = _forward_fotonico


def chip(ruido=0.0, bits=None):
    _CHIP["ruido"], _CHIP["bits"] = ruido, bits


def fraccion_en_luz(modelo):
    en_luz = sum(m.weight.numel() for m in modelo.modules() if isinstance(m, experimento.Lineal))
    total = sum(p.numel() for p in modelo.parameters())
    return en_luz / total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("carpeta")
    ap.add_argument("--chars", type=int, default=20000, help="texto nuevo para medir")
    ap.add_argument("--semillas", type=int, default=3, help="repeticiones con ruido distinto")
    ap.add_argument("--datos", default="datos")
    ap.add_argument("--muestra", type=int, default=300)
    args = ap.parse_args()
    disp = torch.device("cuda" if torch.cuda.is_available() else "cpu")

    rutas = sorted(glob.glob(os.path.join(args.carpeta, "modelo_*.pt")))
    if not rutas:
        raise SystemExit(f"No hay modelos en {args.carpeta}")
    resultados, texto_cache = [], {}
    for ruta in rutas:
        d = torch.load(ruta, map_location="cpu", weights_only=False)
        cfg = d["config"]
        nombre = os.path.basename(ruta)[len("modelo_"):-3]
        modelo = experimento.armar_modelo(d["variante"], d["arquitectura"], d["tok"], types.SimpleNamespace(**cfg))
        modelo.load_state_dict(d["modelo"])
        modelo.to(disp).eval()
        clave = (cfg["corpus"], cfg.get("mb"))
        if clave not in texto_cache:
            texto_cache[clave] = experimento.cargar_texto(types.SimpleNamespace(
                corpus=cfg["corpus"], mb=cfg.get("mb", 100), datos=args.datos))
        texto = texto_cache[clave]
        corte = int(len(texto) * 0.9)
        prueba = texto[corte:corte + args.chars]
        ids = torch.tensor(d["tok"].codificar(prueba), dtype=torch.long)
        luz = fraccion_en_luz(modelo)
        print(f"\n=== {nombre}: {luz:.0%} de los números pasan por el chip de luz ===", flush=True)
        fila = {"modelo": nombre, "fraccion_en_luz": round(luz, 3), "bpc": {}}
        for cond, ruido, bits in CONDICIONES:
            chip(ruido, bits)
            reps = args.semillas if ruido else 1
            valores = []
            for s in range(reps):
                torch.manual_seed(1000 + s)
                valores.append(experimento.bits_por_caracter(modelo, ids, len(prueba), disp, False))
            bpc = sum(valores) / len(valores)
            fila["bpc"][cond] = round(bpc, 4)
            base = fila["bpc"]["ideal"]
            print(f"  {cond:30s} {bpc:6.3f} bits por letra  ({(bpc / base - 1) * 100:+.1f}%)", flush=True)
        chip(0.05, 6)
        muestra, *_ = experimento.generar(modelo, d["tok"], args.muestra, disp)
        fila["muestra_chip_realista"] = experimento.INICIO_MUESTRA + muestra
        chip()
        resultados.append(fila)

    with open(os.path.join(args.carpeta, "fotonica.json"), "w", encoding="utf-8") as f:
        json.dump({"condiciones": [c[0] for c in CONDICIONES], "modelos": resultados}, f, ensure_ascii=False, indent=2)
    conds = [c[0] for c in CONDICIONES]
    filas = ["| Modelo | % en luz | " + " | ".join(conds) + " |", "|" + "---|" * (len(conds) + 2)]
    for r in resultados:
        base = r["bpc"]["ideal"]
        celdas = [f"{r['bpc']['ideal']:.3f}"] + [f"{r['bpc'][c]:.3f} ({(r['bpc'][c] / base - 1) * 100:+.0f}%)" for c in conds[1:]]
        filas.append(f"| {r['modelo']} | {r['fraccion_en_luz']:.0%} | " + " | ".join(celdas) + " |")
    md = ("Bits por letra en texto nuevo (menos es mejor); entre paréntesis, cuánto empeora contra el ideal.\n\n"
          + "\n".join(filas) + "\n\n")
    for r in resultados:
        md += f"### {r['modelo']} en un chip realista (ruido 5% + 6 bits)\n\n```\n{r['muestra_chip_realista']}\n```\n\n"
    with open(os.path.join(args.carpeta, "fotonica.md"), "w", encoding="utf-8") as f:
        f.write(md)
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ejes = plt.subplots(1, 2, figsize=(13, 5))
        ruidos = [(c, r) for c, r, b in CONDICIONES if b is None]
        precis = [("ideal", 16)] + [(c, b) for c, r, b in CONDICIONES if b and not r]
        for r in resultados:
            base = r["bpc"]["ideal"]
            ejes[0].plot([x * 100 for _, x in ruidos], [(r["bpc"][c] / base - 1) * 100 for c, _ in ruidos], marker="o", label=r["modelo"])
            ejes[1].plot([b for _, b in precis], [(r["bpc"][c] / base - 1) * 100 for c, _ in precis], marker="o", label=r["modelo"])
        ejes[0].set_xlabel("Ruido del chip de luz (%)")
        ejes[1].set_xlabel("Bits de precisión al entrar y salir de la luz")
        ejes[1].invert_xaxis()
        for ax in ejes:
            ax.set_ylabel("Cuánto empeora (%)")
            ax.grid(alpha=0.3)
            ax.legend()
        fig.tight_layout()
        fig.savefig(os.path.join(args.carpeta, "fotonica.png"), dpi=120)
    except Exception as e:
        print("No se pudo dibujar el gráfico:", e)
    print("\n" + md)


if __name__ == "__main__":
    main()
