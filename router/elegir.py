"""Elegidor de skills con un modelo chico de bytes o de bits.

Cómo elige: le muestra al modelo «pedido => » y mide qué tan probable le
parece cada nombre de skill de la lista cerrada. Gana el más probable.
No inventa texto, no hay azar: el mismo pedido da siempre la misma skill.

Compara, con pedidos dichos de otra manera que el modelo nunca vio:
  - byte      : modelo de bytes entrenado solo con los ejemplos
  - bit       : lo mismo leyendo bits
  - byte+base : modelo de bytes que ya leyó castellano (el de la segunda
                vuelta), afinado con los ejemplos
  - bit+base  : lo mismo con bits
  - similitud : búsqueda por parecido de letras, sin red neuronal

Uso:
  python router/elegir.py                      # entrena y compara
  python router/elegir.py --base resultados_v2 # suma las variantes +base
  python router/elegir.py --probar "pedido"    # con el modelo guardado
"""
import argparse
import json
import os
import random
import sys
import time
import types

import torch
import torch.nn.functional as F

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.dirname(AQUI))

import experimento  # noqa: E402
import tokenizadores  # noqa: E402
from datos_skills import SKILLS, ejemplos, nombres  # noqa: E402
from similitud import Similitud, normalizar  # noqa: E402

SEP = " => "


def linea(pedido, skill):
    return f"{normalizar(pedido)}{SEP}{skill}\n"


def lineas_entreno():
    ls = [linea(p, s) for p, s in ejemplos("entreno")]
    ls += [linea(d["desc"], s) for s, d in SKILLS.items()]
    return ls


def corriente(tok, lineas, largo_min):
    """Junta las líneas mezcladas hasta tener al menos largo_min pasos."""
    ids = []
    while len(ids) < largo_min:
        orden = lineas[:]
        random.shuffle(orden)
        for l in orden:
            ids.extend(tok.codificar(l))
    return torch.tensor(ids, dtype=torch.long)


class Elegidor:
    def __init__(self, modelo, tok, disp):
        self.modelo, self.tok, self.disp = modelo, tok, disp
        self.candidatos = nombres()

    @torch.no_grad()
    def puntajes(self, pedido):
        """Probabilidad (en log) de cada skill después de «pedido => »."""
        self.modelo.eval()
        ctx = self.modelo.ctx
        prefijo = self.tok.codificar("\n" + normalizar(pedido) + SEP)
        seqs, largos = [], []
        for c in self.candidatos:
            cont = self.tok.codificar(c + "\n")
            pre = prefijo[-(ctx + 1 - len(cont)):]  # si no entra, se corta el principio del pedido
            seqs.append(pre + cont)
            largos.append((len(pre), len(cont)))
        T = max(len(s) for s in seqs)
        x = torch.zeros(len(seqs), T, dtype=torch.long)
        for i, s in enumerate(seqs):
            x[i, :len(s)] = torch.tensor(s)
        x = x.to(self.disp)
        logits = self.modelo(x[:, :-1]).float()
        logp = F.log_softmax(logits, -1)
        out = {}
        for i, (c, (lp, lc)) in enumerate(zip(self.candidatos, largos)):
            objetivo = x[i, lp:lp + lc]
            pred = logp[i, lp - 1:lp - 1 + lc]
            out[c] = pred.gather(1, objetivo[:, None]).sum().item()
        return out

    def elegir(self, pedido):
        p = self.puntajes(pedido)
        return max(p, key=p.get)


def acierto(elegidor, parte):
    ej = ejemplos(parte)
    bien = sum(elegidor.elegir(p) == s for p, s in ej)
    return bien / len(ej)


def entrenar(nombre, modelo, tok, args, disp, lr):
    lineas = lineas_entreno()
    ctx = modelo.ctx
    opt = torch.optim.AdamW(modelo.parameters(), lr=lr, betas=(0.9, 0.95), weight_decay=0.01)
    el = Elegidor(modelo, tok, disp)
    curva = []
    datos = corriente(tok, lineas, (ctx + 1) * args.lote * 4)
    t0 = time.time()
    for paso in range(1, args.pasos + 1):
        if paso % 50 == 0:
            datos = corriente(tok, lineas, (ctx + 1) * args.lote * 4)
        modelo.train()
        inicios = torch.randint(0, len(datos) - ctx - 1, (args.lote,))
        trozo = torch.stack([datos[i:i + ctx + 1] for i in inicios]).to(disp)
        perdida = modelo.nll(trozo).mean()
        opt.zero_grad(set_to_none=True)
        perdida.backward()
        torch.nn.utils.clip_grad_norm_(modelo.parameters(), 1.0)
        for g in opt.param_groups:
            g["lr"] = lr * min(1.0, paso / 100)
        opt.step()
        if paso % args.eval_cada == 0 or paso == args.pasos:
            a_ent, a_pru = acierto(el, "entreno"), acierto(el, "prueba")
            curva.append({"paso": paso, "entreno": a_ent, "prueba": a_pru, "perdida": perdida.item()})
            print(f"  [{nombre}] paso {paso:5d}  error {perdida.item():.3f}  "
                  f"acierta entreno {a_ent:.0%}  pedidos nuevos {a_pru:.0%}  ({time.time() - t0:.0f} s)")
    return el, curva, time.time() - t0


def cronometrar(el, n=20):
    ej = ejemplos("prueba")[:n]
    t0 = time.time()
    for p, _ in ej:
        el.elegir(p)
    return (time.time() - t0) / len(ej) * 1000


def nuevo_modelo(variante, args):
    tok = tokenizadores.Byte() if variante == "byte" else tokenizadores.Bit()
    ctx = args.ctx_byte if variante == "byte" else args.ctx_byte * 8
    a = types.SimpleNamespace(capas=args.capas, dim=args.dim, cabezas=args.cabezas,
                              ctx=ctx, parche=8, dim_local=64)
    return experimento.armar_modelo(variante, "transformer", tok, a), tok


def modelo_base(carpeta, variante):
    ruta = os.path.join(carpeta, f"modelo_{variante}.pt")
    if not os.path.exists(ruta):
        return None, None
    d = torch.load(ruta, map_location="cpu", weights_only=False)
    if d.get("arquitectura", "transformer") != "transformer":
        return None, None
    cfg = types.SimpleNamespace(**d["config"])
    modelo = experimento.armar_modelo(variante, "transformer", d["tok"], cfg)
    modelo.load_state_dict(d["modelo"])
    return modelo, d["tok"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pasos", type=int, default=1500)
    ap.add_argument("--lote", type=int, default=32)
    ap.add_argument("--eval-cada", type=int, default=250)
    ap.add_argument("--capas", type=int, default=4)
    ap.add_argument("--dim", type=int, default=128)
    ap.add_argument("--cabezas", type=int, default=4)
    ap.add_argument("--ctx-byte", type=int, default=128, help="ventana en bytes; la de bits es 8 veces más")
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--base", help="carpeta con modelo_byte.pt / modelo_bit.pt ya entrenados en castellano")
    ap.add_argument("--salida", default=os.path.join(AQUI, "resultados"))
    ap.add_argument("--probar", help="elegir la skill de este pedido con el modelo guardado")
    ap.add_argument("--semilla", type=int, default=0)
    args = ap.parse_args()
    disp = "cuda" if torch.cuda.is_available() else "cpu"
    os.makedirs(args.salida, exist_ok=True)

    if args.probar:
        d = torch.load(os.path.join(args.salida, "elegidor_byte.pt"), map_location="cpu", weights_only=False)
        cfg = types.SimpleNamespace(**d["config"])
        modelo = experimento.armar_modelo("byte", "transformer", d["tok"], cfg)
        modelo.load_state_dict(d["modelo"])
        el = Elegidor(modelo.to(disp), d["tok"], disp)
        p = el.puntajes(args.probar)
        for s, v in sorted(p.items(), key=lambda kv: -kv[1])[:3]:
            print(f"{v:8.2f}  {s}")
        return

    print(f"Skills: {len(SKILLS)}  ejemplos para entrenar: {len(ejemplos('entreno'))}  "
          f"pedidos nuevos para probar: {len(ejemplos('prueba'))}  ({disp})")
    res = {}
    sim = Similitud()
    res["similitud"] = {"entreno": acierto(sim, "entreno"), "prueba": acierto(sim, "prueba"),
                        "ms_por_pedido": cronometrar(sim), "parametros": 0, "curva": []}
    print(f"  [similitud] acierta entreno {res['similitud']['entreno']:.0%}  "
          f"pedidos nuevos {res['similitud']['prueba']:.0%}")

    corridas = [("byte", None), ("bit", None)]
    if args.base:
        corridas += [("byte+base", "byte"), ("bit+base", "bit")]
    for nombre, base in corridas:
        random.seed(args.semilla)
        torch.manual_seed(args.semilla)
        if base:
            modelo, tok = modelo_base(args.base, base)
            if modelo is None:
                print(f"  [{nombre}] no encontré modelo_{base}.pt en {args.base}; lo salteo")
                continue
            lr = args.lr / 3
        else:
            modelo, tok = nuevo_modelo(nombre, args)
            lr = args.lr
        modelo.to(disp)
        el, curva, seg = entrenar(nombre, modelo, tok, args, disp, lr)
        ultimo = curva[-1]
        res[nombre] = {"entreno": ultimo["entreno"], "prueba": ultimo["prueba"], "curva": curva,
                       "segundos_entreno": seg, "ventana_pasos": modelo.ctx,
                       "parametros": experimento.parametros(modelo)[0]
                       if isinstance(experimento.parametros(modelo), tuple) else experimento.parametros(modelo),
                       "ms_por_pedido": cronometrar(el)}
        if nombre == "byte":
            torch.save({"modelo": {k: v.cpu() for k, v in modelo.state_dict().items()}, "tok": tok,
                        "config": {"capas": args.capas, "dim": args.dim, "cabezas": args.cabezas,
                                   "ctx": modelo.ctx, "parche": 8, "dim_local": 64}},
                       os.path.join(args.salida, "elegidor_byte.pt"))
        errores = [(p, s, el.elegir(p)) for p, s in ejemplos("prueba")]
        res[nombre]["errores"] = [{"pedido": p, "era": s, "eligio": e} for p, s, e in errores if s != e]

    res["errores_similitud"] = [{"pedido": p, "era": s, "eligio": sim.elegir(p)}
                                for p, s in ejemplos("prueba") if sim.elegir(p) != s]
    with open(os.path.join(args.salida, "router.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    filas = ["| Cómo elige | Acierta lo que ya vio | Acierta pedidos nuevos | ms por pedido | Parámetros |",
             "|---|---|---|---|---|"]
    for k, v in res.items():
        if k.startswith("errores"):
            continue
        filas.append(f"| {k} | {v['entreno']:.0%} | {v['prueba']:.0%} | {v['ms_por_pedido']:.1f} | {v['parametros']:,} |")
    tabla = "\n".join(filas)
    with open(os.path.join(args.salida, "router.md"), "w", encoding="utf-8") as f:
        f.write(f"{len(SKILLS)} skills; {len(ejemplos('entreno'))} ejemplos para aprender; "
                f"{len(ejemplos('prueba'))} pedidos nuevos dichos de otra manera. Azar puro: "
                f"{1 / len(SKILLS):.0%}.\n\n{tabla}\n")
    print("\n" + tabla)


if __name__ == "__main__":
    main()
