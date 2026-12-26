"""Pruebas rápidas de la medición (solo numpy; no hace falta torch ni datos).

    python guardia/probar_medicion.py
"""
import contextlib
import io
import json
import os
import sys
import tempfile
import types

import numpy as np
import sklearn.ensemble  # noqa: F401  (antes del torch simulado: scipy lo mira)

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import torch  # noqa: F401
except ImportError:  # las partes que se prueban acá no usan la red neuronal
    class _Falso(types.ModuleType):
        def __getattr__(self, n):
            if n.startswith("__"):
                raise AttributeError(n)
            return _Falso(n)

        def __call__(self, *a, **k):
            return a[0] if a and callable(a[0]) else self
    t, nn, fn = _Falso("torch"), _Falso("torch.nn"), _Falso("torch.nn.functional")
    nn.Module = type("Module", (), {})
    t.nn, nn.functional = nn, fn
    sys.modules.update({"torch": t, "torch.nn": nn, "torch.nn.functional": fn})
import guardia as g1
import guardia_conexiones as gc

rng = np.random.default_rng(0)

# AUC: con empates tiene que dar lo mismo que la definición (0,5 por empate)
n, a = rng.integers(0, 4, 300).astype(float), rng.integers(1, 5, 200).astype(float)
real = ((a[:, None] > n[None]) + 0.5 * (a[:, None] == n[None])).mean()
assert abs(g1.auc(n, a) - real) < 1e-9, (g1.auc(n, a), real)
assert g1.auc(np.zeros(50), np.zeros(70)) == 0.5

# reparto: ninguna conversación en dos partes, y no se pierde ninguna ventana limpia
grupos, limpio = rng.integers(0, 500, 5000), rng.random(5000) < 0.9
partes = gc.repartir(grupos, limpio, 3)
assert sum(m.sum() for m in partes) == limpio.sum()
g = [set(grupos[m]) for m in partes]
assert not (g[0] & g[1] or g[0] & g[2] or g[1] & g[2])

# límites: salen de la calibración; puertos con pocas ventanas usan el general
s_c, pu = np.r_[np.arange(1000.0), np.arange(10.0)], np.r_[np.full(1000, 80), np.full(10, 22)]
general, por_puerto = gc.limites(s_c, pu)
assert set(por_puerto) == {80} and abs((np.arange(1000) > por_puerto[80]).mean() - 0.01) < 1e-9


def falso_archivo(semilla):
    """Dos archivos con las MISMAS conversaciones normales; el segundo trae además un ataque."""
    r = np.random.default_rng(semilla)
    N = 40_000
    cli = r.integers(0, 400, N)
    ataque = (cli >= 390) & (semilla == 1)
    largo = np.where(ataque, 1400, r.integers(0, 300, N))
    return gc.armar_ventanas(np.arange(N), cli, np.full(N, 999), np.full(N, 80), np.full(N, 6), r.integers(0, 3, N),
                             r.random(N) < 0.5, largo, r.integers(0, 256, (N, 8)).astype(np.uint8), ataque,
                             np.where(ataque, "DoS", "benign"), 32)


# recorrido completo de main() con los modelos que no usan torch
v = falso_archivo(1)
x = gc.rasgos(v[0], v[6], v[5])
assert x.shape == (len(v[0]), 9) and np.isfinite(x).all()
cola = [falso_archivo(0), falso_archivo(1)]
gc.leer_archivo = lambda *a: cola.pop(0)
with tempfile.TemporaryDirectory() as d:
    sys.argv = ["x", "a", "b", "--salida", d, "--semillas", "2", "--modelos", "conexiones", "largo", "pares", "bosque"]
    salida = io.StringIO()
    with contextlib.redirect_stdout(salida):
        gc.main()
    res = json.load(open(os.path.join(d, "guardia_conexiones.json"), encoding="utf-8"))["resultados"]
assert "aparecen en más de un archivo: 400" in salida.getvalue()
assert len(res) == 8
bosque = [r for r in res if r["modelo"] == "bosque"]
assert all(r["auc"] > 0.95 for r in bosque), bosque
print(salida.getvalue()[-1500:])
print("TODO BIEN")
