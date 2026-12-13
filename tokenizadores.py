"""Las cuatro formas de cortar el texto en pedacitos que el modelo lee.

Todas son "sin pérdida": se puede volver al texto original exacto.

- palabra: cada palabra frecuente es un solo pedacito (las raras se deletrean en bytes).
- token:   BPE, como ChatGPT: pedazos de palabra aprendidos del texto (~2.000).
- byte:    cada byte del texto (UTF-8). Una letra común es 1 byte; "ñ" o "á" son 2.
- bit:     cada byte partido en sus 8 bits. El modelo solo ve 0 y 1.

Este archivo no necesita PyTorch: se puede probar en cualquier Python.
"""
import re
from collections import Counter, defaultdict

# Corta el texto en "trozos": palabra (con su espacio de adelante), signos, o espacios.
# Cubre todos los caracteres, así que no se pierde nada.
PATRON = re.compile(r" ?\w+| ?[^\w\s]+|\s+")


def trozos(texto):
    return PATRON.findall(texto)


class _PorBytes:
    """Base para los que traducen cada id a un pedazo de bytes."""

    def __init__(self, nombre):
        self.nombre = nombre
        self.pedazos = [bytes([i]) for i in range(256)]  # id -> bytes

    @property
    def tam_vocab(self):
        return len(self.pedazos)

    def decodificar(self, ids):
        return b"".join(self.pedazos[i] for i in ids).decode("utf-8", errors="replace")


class Byte(_PorBytes):
    def __init__(self):
        super().__init__("byte")

    def codificar(self, texto):
        return list(texto.encode("utf-8"))


class Bit:
    nombre = "bit"
    tam_vocab = 2

    def codificar(self, texto):
        salida = []
        for b in texto.encode("utf-8"):
            for k in range(7, -1, -1):
                salida.append((b >> k) & 1)
        return salida

    def decodificar(self, ids):
        crudo = bytearray()
        for i in range(0, len(ids) - 7, 8):
            v = 0
            for bit in ids[i:i + 8]:
                v = (v << 1) | int(bit)
            crudo.append(v)
        return bytes(crudo).decode("utf-8", errors="replace")


class Palabra(_PorBytes):
    """Las N palabras más frecuentes del texto de entrenamiento son un solo id.
    Las que no están en la lista se deletrean byte por byte (así nunca hay "palabra desconocida")."""

    def __init__(self, texto, max_palabras=8000):
        super().__init__("palabra")
        cuenta = Counter(trozos(texto))
        elegidas = [t for t, f in cuenta.most_common() if f >= 2 and len(t.encode("utf-8")) > 1]
        elegidas = elegidas[:max_palabras]
        self.indice = {}
        for t in elegidas:
            self.indice[t] = len(self.pedazos)
            self.pedazos.append(t.encode("utf-8"))

    def codificar(self, texto):
        salida = []
        for t in trozos(texto):
            i = self.indice.get(t)
            if i is None:
                salida.extend(t.encode("utf-8"))
            else:
                salida.append(i)
        return salida


class BPE(_PorBytes):
    """Tokenizador BPE a nivel de bytes (la misma idea que usa ChatGPT).
    Arranca con los 256 bytes y va pegando el par de pedazos más frecuente
    hasta llegar al tamaño pedido."""

    def __init__(self, texto, tam=2000):
        super().__init__("token")
        cuenta = Counter(trozos(texto))
        palabras = [list(t.encode("utf-8")) for t in cuenta]
        frec = list(cuenta.values())
        pares = Counter()
        donde = defaultdict(set)
        for i, w in enumerate(palabras):
            for p in zip(w, w[1:]):
                pares[p] += frec[i]
                donde[p].add(i)
        self.rango = {}  # (a, b) -> id nuevo (un id más chico = se pegó antes)
        while len(self.pedazos) < tam and pares:
            mejor = max(pares, key=pares.get)
            if pares[mejor] < 2:
                break
            a, b = mejor
            nuevo = len(self.pedazos)
            self.rango[mejor] = nuevo
            self.pedazos.append(self.pedazos[a] + self.pedazos[b])
            for i in list(donde[mejor]):
                w, f = palabras[i], frec[i]
                for p in zip(w, w[1:]):
                    pares[p] -= f
                    if pares[p] <= 0:
                        del pares[p]
                nw = _pegar(w, a, b, nuevo)
                palabras[i] = nw
                for p in zip(nw, nw[1:]):
                    pares[p] += f
                    donde[p].add(i)
            pares.pop(mejor, None)
            del donde[mejor]
        self._cache = {}

    def _codificar_trozo(self, t):
        w = list(t.encode("utf-8"))
        while len(w) > 1:
            candidatos = [(self.rango[p], p) for p in zip(w, w[1:]) if p in self.rango]
            if not candidatos:
                break
            nuevo, (a, b) = min(candidatos)
            w = _pegar(w, a, b, nuevo)
        return w

    def codificar(self, texto):
        salida = []
        for t in trozos(texto):
            w = self._cache.get(t)
            if w is None:
                w = self._codificar_trozo(t)
                self._cache[t] = w
            salida.extend(w)
        return salida


def _pegar(w, a, b, nuevo):
    nw, j = [], 0
    while j < len(w):
        if j < len(w) - 1 and w[j] == a and w[j + 1] == b:
            nw.append(nuevo)
            j += 2
        else:
            nw.append(w[j])
            j += 1
    return nw


def armar(nombre, texto_entreno, tam_bpe=2000, max_palabras=8000):
    if nombre == "palabra":
        return Palabra(texto_entreno, max_palabras)
    if nombre == "token":
        return BPE(texto_entreno, tam_bpe)
    if nombre == "byte":
        return Byte()
    if nombre in ("bit", "bit_ternario", "bit_parches", "bit_parches_ternario"):
        return Bit()
    raise ValueError(nombre)
