"""Base de comparación sin red neuronal: parecido por pedacitos de letras.

Corta cada pedido en grupos de 3 letras ("pre", "ren", "end"...), los pesa
según lo raros que son, y elige la skill del ejemplo más parecido.
No entrena nada: es lo que haría una búsqueda simple.
"""
import math
import unicodedata
from collections import Counter

from datos_skills import SKILLS, ejemplos


def normalizar(texto):
    texto = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in texto if unicodedata.category(c) != "Mn")


def trigramas(texto):
    t = f"  {normalizar(texto)}  "
    return Counter(t[i:i + 3] for i in range(len(t) - 2))


class Similitud:
    def __init__(self, con_descripcion=True):
        docs = list(ejemplos("entreno"))
        if con_descripcion:
            docs += [(d["desc"], s) for s, d in SKILLS.items()]
        conteo = Counter()
        bolsas = [trigramas(p) for p, _ in docs]
        for b in bolsas:
            conteo.update(b.keys())
        n = len(docs)
        self.idf = {g: math.log((1 + n) / (1 + c)) + 1 for g, c in conteo.items()}
        self.docs = [(self._vector(b), s) for b, (_, s) in zip(bolsas, docs)]

    def _vector(self, bolsa):
        v = {g: c * self.idf.get(g, 0.0) for g, c in bolsa.items()}
        norma = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {g: x / norma for g, x in v.items()}

    def puntajes(self, pedido):
        q = self._vector(trigramas(pedido))
        mejor = {}
        for v, s in self.docs:
            sim = sum(x * v.get(g, 0.0) for g, x in q.items())
            mejor[s] = max(mejor.get(s, 0.0), sim)
        return mejor

    def elegir(self, pedido):
        p = self.puntajes(pedido)
        return max(p, key=p.get)


def acierto(elegidor, parte):
    ej = ejemplos(parte)
    bien = sum(elegidor.elegir(p) == s for p, s in ej)
    return bien / len(ej), [(p, s, elegidor.elegir(p)) for p, s in ej]


if __name__ == "__main__":
    sim = Similitud()
    for parte in ("entreno", "prueba"):
        a, detalle = acierto(sim, parte)
        print(f"{parte}: {a:.0%} ({sum(e == s for _, s, e in detalle)}/{len(detalle)})")
    print("\nErrores en prueba:")
    for p, s, e in acierto(sim, "prueba")[1]:
        if s != e:
            print(f"  «{p}» → eligió {e}, era {s}")
