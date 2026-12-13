"""Experimento: el mismo modelo leyendo palabras, tokens, bytes o bits.

Todas las variantes usan el mismo tamaño de modelo, el mismo texto, la misma
ventana y la misma cantidad de pasos de entrenamiento. Lo que cambia es en qué
pedacitos se corta el texto y, opcionalmente, la forma del modelo.

Variantes (se pasan en --variantes; con "@" se elige la forma del modelo):
    palabra, token, byte, bit      el texto cortado de cada forma
    bit_ternario                   bits, y los pesos del modelo solo valen -1, 0 o +1
    bit_parches                    bits agrupados en parches de --parche bits: un modelo
                                   grande mira parches y uno chiquito escribe bit por bit
    bit_parches_ternario           lo mismo, con pesos de -1, 0 o +1 ("todo bits")
    bit@lineal, byte@lineal ...    modelo de costo lineal (tipo Mamba, hecho con minGRU)
    bit@mamba ...                  Mamba de verdad (necesita: pip install mamba-ssm causal-conv1d)

Uso:
    python experimento.py                                  # Quijote, modelo chico
    python experimento.py --pasos 50 --variantes byte bit  # prueba rápida
    python experimento.py --tamano mediano --corpus wikipedia --mb 100 --salida /content/drive/MyDrive/llm-bits

Si se corta a la mitad, volvé a correr lo mismo con la misma --salida: las variantes
terminadas no se repiten y la que estaba a medias sigue desde su último guardado.
"""
import argparse
import json
import math
import os
import time
import urllib.request
from array import array

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

import tokenizadores

URL_QUIJOTE = "https://www.gutenberg.org/cache/epub/2000/pg2000.txt"
VARIANTES = ["palabra", "token", "byte", "bit", "bit_ternario", "bit_parches", "bit@lineal"]
INICIO_MUESTRA = "Dijo don Quijote a Sancho: "

#            capas, dim, cabezas, dim_local, lr
TAMANOS = {
    "chico":   (4, 128, 4, 64, 2e-3),     # ~0,8 millones
    "mediano": (8, 384, 6, 128, 1e-3),    # ~14 millones
    "grande":  (12, 512, 8, 192, 6e-4),   # ~38 millones
}


# ================================================================ texto

def cargar_texto(args):
    os.makedirs(args.datos, exist_ok=True)
    if args.corpus == "quijote":
        ruta = os.path.join(args.datos, "quijote.txt")
        if not os.path.exists(ruta):
            print("Bajando el Quijote de Project Gutenberg...")
            urllib.request.urlretrieve(URL_QUIJOTE, ruta)
        texto = open(ruta, encoding="utf-8-sig").read().replace("\r\n", "\n")
        ini, fin = texto.find("*** START"), texto.find("*** END")
        if ini != -1 and fin != -1:
            texto = texto[texto.find("\n", ini) + 1:fin]
        return texto.strip()
    if args.corpus == "wikipedia":
        ruta = os.path.join(args.datos, f"wikipedia_es_{args.mb}mb.txt")
        if not os.path.exists(ruta):
            from datasets import load_dataset  # viene instalado en Colab
            print(f"Bajando {args.mb} MB de Wikipedia en español (de a poco, sin bajarla entera)...")
            ds = load_dataset("wikimedia/wikipedia", "20231101.es", split="train", streaming=True)
            objetivo, juntado = args.mb * 1_000_000, 0
            with open(ruta, "w", encoding="utf-8") as f:
                for art in ds:
                    t = art["text"].strip() + "\n\n"
                    f.write(t)
                    juntado += len(t.encode("utf-8"))
                    if juntado >= objetivo:
                        break
        return open(ruta, encoding="utf-8").read()
    if args.corpus.startswith("archivo:"):
        return open(args.corpus[len("archivo:"):], encoding="utf-8").read().replace("\r\n", "\n")
    raise ValueError(f"corpus desconocido: {args.corpus}")


def codificar_grande(tok, texto):
    """Como tok.codificar, pero devuelve un arreglo compacto (sirve para 100 MB de texto)."""
    if isinstance(tok, tokenizadores.Byte):
        return torch.from_numpy(np.frombuffer(texto.encode("utf-8"), dtype=np.uint8).copy())
    if isinstance(tok, tokenizadores.Bit):
        return torch.from_numpy(np.unpackbits(np.frombuffer(texto.encode("utf-8"), dtype=np.uint8)))
    salida = array("i")
    i, paso = 0, 5_000_000
    while i < len(texto):  # de a bloques, cortando siempre después de un salto de línea
        fin = texto.find("\n", i + paso)
        fin = len(texto) if fin == -1 else fin + 1
        salida.extend(tok.codificar(texto[i:fin]))
        i = fin
    a = torch.from_numpy(np.frombuffer(salida, dtype=np.int32).copy())
    return a.to(torch.int16) if tok.tam_vocab < 32000 else a


# ================================================================ piezas de los modelos

class Lineal(nn.Module):
    """Capa lineal común, o "ternaria" estilo BitNet b1.58: al usarla, cada peso
    se redondea a -1, 0 o +1 (por una escala). Para aprender se usa el truco
    straight-through: el redondeo se hace hacia adelante pero el gradiente pasa
    como si no existiera, y se guarda una copia "fina" de los pesos."""

    def __init__(self, entrada, salida, ternario=False):
        super().__init__()
        self.weight = nn.Parameter(torch.randn(salida, entrada) * 0.02)
        self.ternario = ternario

    def forward(self, x):
        w = self.weight
        if self.ternario:
            escala = w.abs().mean().clamp(min=1e-5)
            wq = (w / escala).round().clamp(-1, 1) * escala
            w = w + (wq - w).detach()
        return F.linear(x, w.to(x.dtype))


class MLP(nn.Module):
    def __init__(self, d, ternario):
        super().__init__()
        self.ln = nn.LayerNorm(d)
        self.a = Lineal(d, 4 * d, ternario)
        self.b = Lineal(4 * d, d, ternario)

    def forward(self, x):
        return x + self.b(F.gelu(self.a(self.ln(x))))


class Bloque(nn.Module):
    """Bloque de transformer: atención (mira todo lo anterior) + MLP."""

    def __init__(self, d, cabezas, ternario):
        super().__init__()
        self.cabezas = cabezas
        self.ln1 = nn.LayerNorm(d)
        self.qkv = Lineal(d, 3 * d, ternario)
        self.proy = Lineal(d, d, ternario)
        self.mlp = MLP(d, ternario)

    def forward(self, x):
        B, T, D = x.shape
        q, k, v = self.qkv(self.ln1(x)).split(D, dim=2)
        q, k, v = (t.view(B, T, self.cabezas, D // self.cabezas).transpose(1, 2) for t in (q, k, v))
        a = F.scaled_dot_product_attention(q, k, v, is_causal=True)
        return self.mlp(x + self.proy(a.transpose(1, 2).reshape(B, T, D)))


def _log_g(x):
    return torch.where(x >= 0, (F.relu(x) + 0.5).log(), -F.softplus(-x))


def _g(x):
    return torch.where(x >= 0, x + 0.5, torch.sigmoid(x))


class BloqueLineal(nn.Module):
    """Bloque de costo lineal (minGRU, de la familia de Mamba): en vez de mirar todo lo
    anterior en cada paso, lleva una "memoria" que se va actualizando. Al entrenar se
    calcula para toda la ventana de una (suma acumulada en escala logarítmica); al
    escribir, cada letra nueva cuesta lo mismo sin importar cuánto texto haya atrás."""

    def __init__(self, d, ternario, expandir=2):
        super().__init__()
        self.ln = nn.LayerNorm(d)
        self.entrada = Lineal(d, 3 * expandir * d, ternario)
        self.salida = Lineal(expandir * d, d, ternario)
        self.mlp = MLP(d, ternario)

    def forward(self, x):
        z, hh, o = self.entrada(self.ln(x)).float().chunk(3, dim=-1)
        log_b = -F.softplus(-z) + _log_g(hh)          # log(z * g(h~))
        a = torch.cumsum(-F.softplus(z), dim=1)        # log del producto de (1 - z)
        h = torch.exp(a + torch.logcumsumexp(log_b - a, dim=1))
        return self.mlp(x + self.salida((h * F.silu(o)).to(x.dtype)))

    def paso(self, x, h):
        z, hh, o = self.entrada(self.ln(x)).float().chunk(3, dim=-1)
        z = torch.sigmoid(z)
        h = z * _g(hh) if h is None else (1 - z) * h + z * _g(hh)
        return self.mlp(x + self.salida((h * F.silu(o)).to(x.dtype))), h


class BloqueMamba(nn.Module):
    def __init__(self, d, ternario):
        super().__init__()
        from mamba_ssm import Mamba  # pip install mamba-ssm causal-conv1d (solo con placa de video)
        self.ln = nn.LayerNorm(d)
        self.mamba = Mamba(d_model=d)
        self.mlp = MLP(d, ternario)

    def forward(self, x):
        return self.mlp(x + self.mamba(self.ln(x)))


# ================================================================ modelos

class Modelo(nn.Module):
    """Modelo de una sola escala: transformer, lineal (minGRU) o mamba."""

    def __init__(self, vocab, ctx, d, capas, cabezas, ternario=False, arquitectura="transformer"):
        super().__init__()
        self.ctx, self.arquitectura = ctx, arquitectura
        self.emb = nn.Embedding(vocab, d)
        self.pos = nn.Embedding(ctx, d) if arquitectura == "transformer" else None
        if arquitectura == "transformer":
            self.bloques = nn.ModuleList([Bloque(d, cabezas, ternario) for _ in range(capas)])
        elif arquitectura == "lineal":
            self.bloques = nn.ModuleList([BloqueLineal(d, ternario) for _ in range(capas)])
        elif arquitectura == "mamba":
            self.bloques = nn.ModuleList([BloqueMamba(d, ternario) for _ in range(capas)])
        else:
            raise ValueError(arquitectura)
        self.ln = nn.LayerNorm(d)
        nn.init.normal_(self.emb.weight, std=0.02)
        if self.pos is not None:
            nn.init.normal_(self.pos.weight, std=0.02)

    def forward(self, ids):
        x = self.emb(ids)
        if self.pos is not None:
            x = x + self.pos(torch.arange(ids.shape[1], device=ids.device))
        for b in self.bloques:
            x = b(x)
        return F.linear(self.ln(x), self.emb.weight.to(x.dtype))  # la salida comparte la tabla de entrada

    def nll(self, trozo):
        """Error (en nats) al predecir trozo[:, 1:] a partir de lo anterior. Forma (B, T)."""
        logits = self(trozo[:, :-1]).float()
        B, T, V = logits.shape
        return F.cross_entropy(logits.reshape(-1, V), trozo[:, 1:].reshape(-1), reduction="none").view(B, T)

    def tabla(self):
        return self.emb.weight.numel()

    def siguiente(self, ids, estado):
        """Logits para el próximo pedacito, dado todo lo escrito hasta ahora."""
        if self.arquitectura != "lineal":
            # transformer y mamba: se vuelve a pasar la ventana entera (sin memoria guardada)
            estado["pasadas_grandes"] = estado.get("pasadas_grandes", 0) + 1
            x = torch.tensor(ids[-self.ctx:], device=self.emb.weight.device)[None]
            return self(x)[0, -1]
        # lineal: solo se procesan los pedacitos nuevos, con la memoria guardada
        hs = estado.setdefault("h", [None] * len(self.bloques))
        hecho = estado.get("n", 0)
        for t in ids[hecho:]:
            x = self.emb(torch.tensor([t], device=self.emb.weight.device))
            for i, b in enumerate(self.bloques):
                x, hs[i] = b.paso(x, hs[i])
        if hecho:  # (leer el comienzo no cuenta, igual que en las otras formas)
            estado["pasadas_grandes"] = estado.get("pasadas_grandes", 0) + len(ids) - hecho
        estado["n"] = len(ids)
        estado["ultimo"] = F.linear(self.ln(x), self.emb.weight)[0] if ids[hecho:] else estado["ultimo"]
        return estado["ultimo"]


class ModeloParches(nn.Module):
    """Lee bits, pero agrupados en parches de P bits (idea de MEGABYTE / BLT, con bits).
    - Un modelo GRANDE mira la secuencia de parches: cada paso suyo cubre P bits.
    - Un modelo CHIQUITO, dentro de cada parche, escribe los P bits uno por uno.
    Así la ventana del modelo grande cubre P veces más texto, y al escribir el modelo
    grande anda una sola vez por parche."""

    def __init__(self, ctx_parches, P, d, capas, cabezas, d_local, ternario=False, capas_local=2):
        super().__init__()
        self.P, self.ctx_parches, self.ctx = P, ctx_parches, ctx_parches * P
        self.alinear = P
        self.emb_bit = nn.Embedding(2, d_local)
        self.pos_local = nn.Embedding(P, d_local)
        self.a_global = Lineal(P * d_local, d, ternario)
        self.inicio = nn.Parameter(torch.randn(d) * 0.02)
        self.pos_global = nn.Embedding(ctx_parches, d)
        self.bloques = nn.ModuleList([Bloque(d, cabezas, ternario) for _ in range(capas)])
        self.ln_g = nn.LayerNorm(d)
        self.a_local = Lineal(d, d_local, ternario)
        self.inicio_local = nn.Parameter(torch.randn(d_local) * 0.02)
        self.bloques_local = nn.ModuleList([Bloque(d_local, 4, ternario) for _ in range(capas_local)])
        self.ln_l = nn.LayerNorm(d_local)
        self.salida = nn.Linear(d_local, 2, bias=False)
        for e in (self.emb_bit, self.pos_local, self.pos_global):
            nn.init.normal_(e.weight, std=0.02)

    def _global(self, bits):
        """bits (B, K*P) -> vector de contexto para cada uno de los K parches (B, K, d_local).
        El vector del parche k solo depende de los parches anteriores a k."""
        B, T = bits.shape
        K, P = T // self.P, self.P
        e = self.emb_bit(bits) + self.pos_local.weight.repeat(K, 1)
        parches = self.a_global(e.reshape(B, K, P * e.shape[-1]))
        x = torch.cat([self.inicio.to(parches.dtype).expand(B, 1, -1), parches[:, :-1]], 1)
        x = x + self.pos_global.weight[:K]
        for b in self.bloques:
            x = b(x)
        return self.a_local(self.ln_g(x))

    def _local(self, ctx_vec, bits_previos):
        """ctx_vec (N, d_local); bits_previos (N, r) -> logits (N, r+1, 2)."""
        N, r = bits_previos.shape
        x = torch.cat([self.inicio_local.to(ctx_vec.dtype).expand(N, 1, -1), self.emb_bit(bits_previos)], 1)
        x = x + self.pos_local.weight[:r + 1] + ctx_vec[:, None, :]
        for b in self.bloques_local:
            x = b(x)
        return self.salida(self.ln_l(x))

    def nll(self, trozo):
        # se predicen los K*P primeros bits del trozo (así los parches caen alineados con las letras)
        bits = trozo[:, :-1]
        B, T = bits.shape
        K = T // self.P
        ctx = self._global(bits).reshape(B * K, -1)
        logits = self._local(ctx, bits.reshape(B * K, self.P)[:, :-1]).float()
        return F.cross_entropy(logits.reshape(-1, 2), bits.reshape(-1), reduction="none").view(B, T)

    def tabla(self):
        return 0

    def siguiente(self, ids, estado):
        n = len(ids)
        r = n % self.P
        inicio_parche = n - r
        if estado.get("parche") != inicio_parche:  # empezó un parche nuevo: anda el modelo grande
            completos = ids[:inicio_parche][-(self.ctx_parches - 1) * self.P:] if inicio_parche else []
            bits = torch.tensor(completos + [0] * self.P, device=self.inicio.device)[None]
            estado["ctx"] = self._global(bits)[:, -1]
            estado["parche"] = inicio_parche
            estado["pasadas_grandes"] = estado.get("pasadas_grandes", 0) + 1
        previos = torch.tensor(ids[inicio_parche:], device=self.inicio.device, dtype=torch.long)[None]
        return self._local(estado["ctx"], previos)[0, -1]


def parametros(modelo):
    total = sum(p.numel() for p in modelo.parameters())
    return total, total - modelo.tabla()


# ================================================================ entrenar y medir

def autocast(disp, amp):
    if disp.type == "cuda" and amp:
        return torch.autocast("cuda", dtype=torch.bfloat16)
    return torch.autocast("cpu", enabled=False)


def entrenar(modelo, datos, args, disp, tokens_por_char, eval_fn, ruta_ckpt):
    opt = torch.optim.AdamW(modelo.parameters(), lr=args.lr, betas=(0.9, 0.95), weight_decay=0.01)
    calentar = min(200, args.pasos // 10)
    ctx = modelo.ctx
    rango = torch.arange(ctx + 1)
    curva, inicio_paso, seg_previos = [], 1, 0.0
    mejor = {"bpc": float("inf"), "estado": None}  # el mejor momento en texto nuevo
    if os.path.exists(ruta_ckpt):
        ck = torch.load(ruta_ckpt, map_location="cpu", weights_only=False)
        modelo.load_state_dict(ck["modelo"])
        opt.load_state_dict(ck["opt"])
        curva, inicio_paso, seg_previos = ck["curva"], ck["paso"] + 1, ck["segundos"]
        torch.set_rng_state(ck["rng"])
        mejor = ck.get("mejor", mejor)
        print(f"    (sigo desde el paso {ck['paso']}, que había quedado guardado)")
    acumulado, n = 0.0, 0
    modelo.train()
    t0 = time.time() - seg_previos
    for paso in range(inicio_paso, args.pasos + 1):
        if paso <= calentar:
            f = paso / calentar
        else:
            f = 0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * (paso - calentar) / max(1, args.pasos - calentar)))
        for g in opt.param_groups:
            g["lr"] = args.lr * f
        inicio = torch.randint(0, len(datos) - ctx - 1, (args.lote,))
        alinear = getattr(modelo, "alinear", 1)
        inicio = inicio // alinear * alinear
        trozo = datos[inicio[:, None] + rango].to(disp, non_blocking=True).long()
        with autocast(disp, args.amp):
            perdida = modelo.nll(trozo).mean()
        opt.zero_grad(set_to_none=True)
        perdida.backward()
        torch.nn.utils.clip_grad_norm_(modelo.parameters(), 1.0)
        opt.step()
        acumulado += perdida.item()
        n += 1
        if paso % args.informar_cada == 0 or paso == args.pasos:
            punto = {"paso": paso,
                     "bits_por_caracter_entreno": round(acumulado / n / math.log(2) * tokens_por_char, 4),
                     "segundos": round(time.time() - t0, 1)}
            texto = f"    paso {paso:6d}/{args.pasos}  bits por carácter: entreno {punto['bits_por_caracter_entreno']:.3f}"
            if args.eval_cada and (paso % args.eval_cada == 0 or paso == args.pasos):
                punto["bits_por_caracter_prueba"] = round(eval_fn(), 4)
                texto += f"  texto nuevo {punto['bits_por_caracter_prueba']:.3f}"
                if punto["bits_por_caracter_prueba"] < mejor["bpc"]:
                    mejor = {"bpc": punto["bits_por_caracter_prueba"], "paso": paso,
                             "estado": {k: v.detach().cpu().clone() for k, v in modelo.state_dict().items()}}
                    texto += " *"
            curva.append(punto)
            print(texto + f"  ({punto['segundos']:.0f} s)", flush=True)
            acumulado, n = 0.0, 0
        if args.guardar_cada and paso % args.guardar_cada == 0 and paso < args.pasos:
            torch.save({"modelo": modelo.state_dict(), "opt": opt.state_dict(), "curva": curva, "paso": paso,
                        "segundos": time.time() - t0, "rng": torch.get_rng_state(), "mejor": mejor},
                       ruta_ckpt + ".tmp")
            os.replace(ruta_ckpt + ".tmp", ruta_ckpt)
    if disp.type == "cuda":
        torch.cuda.synchronize()
    return time.time() - t0, curva, mejor


@torch.no_grad()
def bits_por_caracter(modelo, ids, n_chars, disp, amp, lote=32):
    """Cuántos bits necesita el modelo, en promedio, para "adivinar" cada carácter
    de un texto que no vio. Menos es mejor. Cada pedacito se evalúa con al menos
    media ventana de contexto atrás (salvo los del principio)."""
    era_train = modelo.training
    modelo.eval()
    ctx = modelo.ctx
    L = len(ids)
    mitad = ctx // 2
    ventanas = [(0, 0)]  # (inicio, desde qué posición se cuenta)
    s = mitad
    while s + ctx < L:
        ventanas.append((s, ctx - mitad))
        s += mitad
    ultimo_contado = ventanas[-1][0] + ctx
    if ultimo_contado < L - 1:
        alinear = getattr(modelo, "alinear", 1)
        s = (L - 1 - ctx) // alinear * alinear
        ventanas.append((s, ultimo_contado - s))
    total = 0.0
    rango = torch.arange(ctx + 1)
    for i in range(0, len(ventanas), lote):
        grupo = ventanas[i:i + lote]
        inicios = torch.tensor([g[0] for g in grupo])
        trozo = ids[inicios[:, None] + rango].to(disp).long()
        with autocast(disp, amp):
            nll = modelo.nll(trozo).float()
        for j, (_, desde) in enumerate(grupo):
            total += nll[j, desde:].sum().item()
    modelo.train(era_train)
    return total / math.log(2) / n_chars


@torch.no_grad()
def generar(modelo, tok, n_chars, disp, temperatura=0.8, semilla=0, inicio=INICIO_MUESTRA):
    """Escribe hasta tener n_chars caracteres nuevos. Devuelve el texto, cuántas veces
    se eligió un pedacito, cuántas veces anduvo el modelo grande, y los segundos."""
    modelo.eval()
    if semilla is not None:
        torch.manual_seed(semilla)
    ids = tok.codificar(inicio)
    n_ini = len(ids)
    cada = 8 if tok.tam_vocab == 2 else 1
    estado = {}
    pasadas = 0
    if disp.type == "cuda":
        torch.cuda.synchronize()
    t0 = time.time()
    texto = ""
    while pasadas < 40000:
        logits = modelo.siguiente(ids, estado).float() / temperatura
        ids.append(int(torch.multinomial(F.softmax(logits, dim=-1), 1)))
        pasadas += 1
        if pasadas % cada == 0:
            texto = tok.decodificar(ids[n_ini:])
            if len(texto) >= n_chars:
                break
    if disp.type == "cuda":
        torch.cuda.synchronize()
    segundos = time.time() - t0
    modelo.train()
    return texto[:n_chars], pasadas, estado.get("pasadas_grandes", pasadas), segundos


# ================================================================ todo junto

def armar_modelo(variante, arq, tok, args):
    capas, dim, cabezas = args.capas, args.dim, args.cabezas
    if variante.startswith("bit_parches"):
        if arq != "transformer":
            raise ValueError("bit_parches solo está hecho con transformer")
        return ModeloParches(args.ctx, args.parche, dim, capas, cabezas, args.dim_local,
                             ternario=variante.endswith("_ternario"))
    return Modelo(tok.tam_vocab, args.ctx, dim, capas, cabezas,
                  ternario=(variante == "bit_ternario"), arquitectura=arq)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tamano", choices=list(TAMANOS), default="chico",
                    help="tamaño del modelo (se puede ajustar fino con --capas, --dim, --cabezas)")
    ap.add_argument("--capas", type=int)
    ap.add_argument("--dim", type=int)
    ap.add_argument("--cabezas", type=int)
    ap.add_argument("--dim-local", type=int, help="tamaño del modelo chiquito de bit_parches")
    ap.add_argument("--lr", type=float)
    ap.add_argument("--ctx", type=int, default=256, help="pasos de la ventana (en bit_parches: parches)")
    ap.add_argument("--parche", type=int, default=8, help="bits por parche en bit_parches")
    ap.add_argument("--pasos", type=int, default=5000)
    ap.add_argument("--lote", type=int, default=64)
    ap.add_argument("--variantes", nargs="+", default=VARIANTES)
    ap.add_argument("--corpus", default="quijote", help="quijote | wikipedia | archivo:RUTA")
    ap.add_argument("--mb", type=int, default=100, help="megas de texto si el corpus es wikipedia")
    ap.add_argument("--chars-tokenizador", type=int, default=20_000_000,
                    help="cuánto texto se usa para armar los diccionarios de palabras y tokens")
    ap.add_argument("--chars-prueba", type=int, default=50000)
    ap.add_argument("--chars-eval", type=int, default=10000, help="texto nuevo para medir durante el entrenamiento")
    ap.add_argument("--eval-cada", type=int, default=500, help="0 = no medir durante el entrenamiento")
    ap.add_argument("--informar-cada", type=int, default=250)
    ap.add_argument("--guardar-cada", type=int, default=500, help="cada cuántos pasos se guarda para poder seguir")
    ap.add_argument("--chars-muestra", type=int, default=500)
    ap.add_argument("--medir-cpu", choices=["si", "no", "auto"], default="auto",
                    help="medir también la escritura en procesador (auto: solo si el modelo es chico)")
    ap.add_argument("--amp", action="store_true", help="cuentas en bfloat16 (placas A100, L4, H100)")
    ap.add_argument("--guardar-modelos", type=int, default=1, help="1 = guardar cada modelo entrenado para probarlo")
    ap.add_argument("--datos", default="datos")
    ap.add_argument("--salida", default="resultados")
    args = ap.parse_args()
    c, d, h, dl, lr = TAMANOS[args.tamano]
    args.capas, args.dim, args.cabezas = args.capas or c, args.dim or d, args.cabezas or h
    args.dim_local, args.lr = args.dim_local or dl, args.lr or lr

    disp = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    cpu = torch.device("cpu")
    nombre_disp = torch.cuda.get_device_name(0) if disp.type == "cuda" else "CPU"
    if args.amp and not (disp.type == "cuda" and torch.cuda.is_bf16_supported()):
        print("Esta placa no maneja bien bfloat16: sigo sin --amp.")
        args.amp = False
    print(f"Dispositivo: {nombre_disp}   PyTorch {torch.__version__}")
    print(f"Modelo: {args.capas} capas, dimensión {args.dim}, ventana {args.ctx}, {args.pasos} pasos de {args.lote}")
    os.makedirs(args.salida, exist_ok=True)

    texto = cargar_texto(args)
    corte = int(len(texto) * 0.9)
    entreno, prueba = texto[:corte], texto[corte:corte + args.chars_prueba]
    # para elegir el mejor momento se usa otro pedazo (validación), no el de prueba
    validacion = texto[corte + args.chars_prueba:corte + args.chars_prueba + args.chars_eval]
    prueba_eval = validacion if len(validacion) >= args.chars_eval // 2 else prueba[:args.chars_eval]
    print(f"Texto: {len(texto):,} caracteres. Entreno: {len(entreno):,}. Prueba: {len(prueba):,} (no se usa para entrenar).")
    chars_por_palabra = len(prueba) / len(prueba.split())

    ruta_json = os.path.join(args.salida, "resultados.json")
    resultados = []
    if os.path.exists(ruta_json):
        previo = json.load(open(ruta_json, encoding="utf-8"))
        if previo.get("config") == config_de(args):
            resultados = previo["variantes"]
            print("Ya terminadas (no se repiten):", ", ".join(r["variante"] for r in resultados) or "ninguna")
    hechas = {r["variante"] for r in resultados}

    for nombre in args.variantes:
        if nombre in hechas:
            continue
        variante, _, arq = nombre.partition("@")
        arq = arq or "transformer"
        print(f"\n=== Variante: {nombre} ===")
        t0 = time.time()
        tok = tokenizadores.armar(variante, entreno[:args.chars_tokenizador])
        ids_entreno = codificar_grande(tok, entreno)
        ids_prueba_lista = tok.codificar(prueba)
        assert tok.decodificar(ids_prueba_lista) == prueba, "el corte no es reversible"
        ids_prueba = torch.tensor(ids_prueba_lista, dtype=torch.long)
        ids_eval = torch.tensor(tok.codificar(prueba_eval), dtype=torch.long)
        tokens_por_char = len(ids_prueba) / len(prueba)
        print(f"  Vocabulario: {tok.tam_vocab:,} pedacitos distintos. "
              f"Texto de entreno = {len(ids_entreno):,} pedacitos ({time.time() - t0:.0f} s para cortarlo).")

        torch.manual_seed(0)
        modelo = armar_modelo(variante, arq, tok, args).to(disp)
        total, cuerpo = parametros(modelo)
        print(f"  Parámetros: {total:,} en total ({cuerpo:,} sin contar la tabla de pedacitos)")

        eval_fn = lambda: bits_por_caracter(modelo, ids_eval, len(prueba_eval), disp, args.amp)
        ruta_ckpt = os.path.join(args.salida, f"guardado_{nombre.replace('@', '_')}.pt")
        seg_entreno, curva, mejor_momento = entrenar(modelo, ids_entreno, args, disp, tokens_por_char, eval_fn,
                                                     ruta_ckpt)
        bpc = bits_por_caracter(modelo, ids_prueba, len(prueba), disp, args.amp)
        print(f"  Bits por carácter en el texto de prueba (al final): {bpc:.3f}")
        con_prueba = [p for p in curva if "bits_por_caracter_prueba" in p]
        mejor = min(con_prueba, key=lambda p: p["bits_por_caracter_prueba"]) if con_prueba else None
        bpc_mejor = bpc
        if mejor_momento.get("estado") is not None and mejor_momento["paso"] != args.pasos:
            modelo.load_state_dict(mejor_momento["estado"])  # me quedo con el mejor momento
            bpc_mejor = bits_por_caracter(modelo, ids_prueba, len(prueba), disp, args.amp)
            print(f"  Con el mejor momento (paso {mejor_momento['paso']}): {bpc_mejor:.3f}  <- este es el que se guarda")

        muestra, pasadas, grandes, seg_gen = generar(modelo, tok, args.chars_muestra, disp)
        velocidad = {nombre_disp: {"pasadas": pasadas, "pasadas_modelo_grande": grandes, "segundos": round(seg_gen, 2)}}
        medir_cpu = args.medir_cpu == "si" or (args.medir_cpu == "auto" and total < 5_000_000)
        if disp.type == "cuda" and medir_cpu:
            modelo.to(cpu)
            _, p_c, g_c, seg_c = generar(modelo, tok, args.chars_muestra, cpu)
            velocidad["CPU"] = {"pasadas": p_c, "pasadas_modelo_grande": g_c, "segundos": round(seg_c, 2)}
            modelo.to(disp)
        print(f"  Para escribir {args.chars_muestra} caracteres: {pasadas} pedacitos elegidos, el modelo grande anduvo "
              f"{grandes} veces; " + ", ".join(f"{v['segundos']} s en {k}" for k, v in velocidad.items()))

        ventana_pedacitos = modelo.ctx
        chars_en_ventana = ventana_pedacitos / tokens_por_char
        resultados.append({
            "variante": nombre,
            "arquitectura": arq,
            "vocabulario": tok.tam_vocab,
            "parametros_total": total,
            "parametros_sin_tabla": cuerpo,
            "pasos": args.pasos,
            "lote": args.lote,
            "ventana_pedacitos": ventana_pedacitos,
            "segundos_entreno": round(seg_entreno, 1),
            "dispositivo": nombre_disp,
            "pedacitos_por_caracter": round(tokens_por_char, 4),
            "caracteres_en_ventana": round(chars_en_ventana, 1),
            "palabras_en_ventana": round(chars_en_ventana / chars_por_palabra, 1),
            "caracteres_de_texto_vistos_entrenando": round(args.pasos * args.lote * ventana_pedacitos / tokens_por_char),
            "vueltas_al_texto": round(args.pasos * args.lote * ventana_pedacitos / max(1, len(ids_entreno)), 1),
            "bits_por_caracter_prueba": round(bpc, 4),
            "bits_por_caracter_prueba_mejor_momento": round(bpc_mejor, 4),
            "mejor_bits_por_caracter_prueba": mejor and mejor["bits_por_caracter_prueba"],
            "mejor_paso": mejor and mejor["paso"],
            "generacion": velocidad,
            "muestra": INICIO_MUESTRA + muestra,
            "curva": curva,
        })
        with open(ruta_json, "w", encoding="utf-8") as f:
            json.dump({"dispositivo": nombre_disp, "torch": torch.__version__, "config": config_de(args),
                       "chars_por_palabra": round(chars_por_palabra, 2), "variantes": resultados},
                      f, ensure_ascii=False, indent=2)
        if os.path.exists(ruta_ckpt):
            os.remove(ruta_ckpt)
        if args.guardar_modelos:  # para poder probarlo después escribiendo un comienzo (probar.py)
            torch.save({"variante": variante, "arquitectura": arq, "tok": tok, "config": config_de(args),
                        "modelo": {k: v.cpu() for k, v in modelo.state_dict().items()}},
                       os.path.join(args.salida, f"modelo_{nombre.replace('@', '_')}.pt"))

    escribir_tabla(resultados, args)
    print(f"\nListo. Resultados en la carpeta '{args.salida}'.")


def config_de(args):
    return {k: getattr(args, k) for k in ("tamano", "capas", "dim", "cabezas", "dim_local", "lr", "ctx", "parche",
                                          "pasos", "lote", "corpus", "mb", "chars_prueba")}


def escribir_tabla(resultados, args):
    disps = []
    for r in resultados:
        for k in r["generacion"]:
            if k not in disps:
                disps.append(k)
    cab = ["Lee", "Vocabulario", "Parámetros", "Bits por carácter al final (menos es mejor)", "Con el mejor momento (el que se guarda)",
           "Mejor bits por carácter (en qué paso)", "Caracteres en la ventana", "Palabras en la ventana",
           "Vueltas al texto", f"Pedacitos para {args.chars_muestra} caracteres", "Pasadas del modelo grande"]
    cab += [f"Segundos para escribirlos ({d})" for d in disps]
    filas = ["| " + " | ".join(cab) + " |", "|" + "---|" * len(cab)]
    for r in resultados:
        g0 = next(iter(r["generacion"].values()))
        mejor = f"{r['mejor_bits_por_caracter_prueba']:.3f} ({r['mejor_paso']})" if r.get("mejor_paso") else "-"
        celdas = [r["variante"], f"{r['vocabulario']:,}", f"{r['parametros_total']:,}",
                  f"{r['bits_por_caracter_prueba']:.3f}",
                  f"{r.get('bits_por_caracter_prueba_mejor_momento', r['bits_por_caracter_prueba']):.3f}", mejor, f"{r['caracteres_en_ventana']:.0f}",
                  f"{r['palabras_en_ventana']:.1f}", f"{r['vueltas_al_texto']}",
                  f"{g0['pasadas']:,}", f"{g0['pasadas_modelo_grande']:,}"]
        celdas += [str(r["generacion"].get(d, {}).get("segundos", "-")) for d in disps]
        filas.append("| " + " | ".join(celdas) + " |")
    with open(os.path.join(args.salida, "tabla.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(filas) + "\n")
    with open(os.path.join(args.salida, "muestras.md"), "w", encoding="utf-8") as f:
        for r in resultados:
            f.write(f"## {r['variante']}\n\n```\n{r['muestra']}\n```\n\n")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ejes = plt.subplots(1, 2, figsize=(13, 5), sharey=True)
        for r in resultados:
            ejes[0].plot([c["paso"] for c in r["curva"]], [c["bits_por_caracter_entreno"] for c in r["curva"]],
                         label=r["variante"])
            pr = [c for c in r["curva"] if "bits_por_caracter_prueba" in c]
            ejes[1].plot([c["paso"] for c in pr], [c["bits_por_caracter_prueba"] for c in pr], marker="o",
                         label=r["variante"])
        ejes[0].set_title("En el texto con el que entrena")
        ejes[1].set_title("En texto nuevo (lo que importa)")
        for ax in ejes:
            ax.set_xlabel("Pasos de entrenamiento")
            ax.grid(alpha=0.3)
            ax.legend()
        ejes[0].set_ylabel("Bits por carácter (menos es mejor)")
        fig.tight_layout()
        fig.savefig(os.path.join(args.salida, "curvas.png"), dpi=120)
    except Exception as e:  # el gráfico es opcional
        print("No se pudo dibujar el gráfico:", e)
    print("\n" + "\n".join(filas))


if __name__ == "__main__":
    main()
