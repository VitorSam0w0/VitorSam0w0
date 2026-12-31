"""Junta os quadros 3D na pagina plana e grava o WebP animado.

python montar.py pagina guia PASTA            desenha a guia usada nos cacos
python montar.py quadro TEMA PASTA N SAIDA    monta um quadro
python montar.py filme TEMA PASTA SAIDA       monta tudo
"""
import math
import pathlib
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import gaussian_filter, median_filter, zoom

from tempos import FIM, FORTE, FPS, INI, QUEBRA

TEMAS = {
    "guia": dict(fundo="#000000", bloco="#0000ff", linha="#500000", texto="#ff0000", fraco="#8c0000", verde="#00ff00"),
    "escuro": dict(fundo="#0d1117", bloco="#151b23", linha="#3d444d", texto="#f0f6fc", fraco="#9198a1", verde="#3fb950"),
    "claro": dict(fundo="#ffffff", bloco="#f6f8fa", linha="#d1d9e0", texto="#1f2328", fraco="#59636e", verde="#1a7f37"),
}
ANTES, DEPOIS = "Nenhum bug encontrado.", "1 bug encontrado. Corrigido."
REF = 40  # quadro com a pagina inteira e parada


def fonte(nomes, tam):
    for nome in nomes:
        for f in pathlib.Path("/usr/share/fonts").rglob(nome):
            return ImageFont.truetype(str(f), tam)
    raise SystemExit("fonte nao encontrada: " + nomes[0])


def pagina(tema, larg, fala=None):
    """A pagina plana, com a mesma cara de um README comum."""
    c, k = TEMAS[tema], 4  # desenha sempre no mesmo tamanho, para a guia e a pagina plana baterem
    im = Image.new("RGB", (900 * k, 560 * k), c["fundo"])
    d = ImageDraw.Draw(im)
    sans, forte, mono = ["Inter-Regular.otf", "Inter-Regular.ttf"], ["Inter-SemiBold.otf", "Inter-SemiBold.ttf"], ["DejaVuSansMono.ttf"]

    def t(x, y, s, tam, cor, f):
        d.text((x * k, y * k), s, font=fonte(f, round(tam * k)), fill=cor, anchor="ls")
    t(24, 72, "Vitor Per Dias", 56, c["texto"], forte)
    d.rectangle((24 * k, 98 * k, 876 * k, 100 * k), fill=c["linha"])
    t(24, 154, "Faço jogos e encontro bugs.", 29, c["texto"], sans)
    t(24, 200, "Este é um README comum. Nada de estranho por aqui.", 25, c["fraco"], sans)
    d.rounded_rectangle((24 * k, 236 * k, 876 * k, 448 * k), 8 * k, fill=c["bloco"])
    t(52, 290, "$ testar perfil", 25, c["texto"], mono)
    t(52, 342, "procurando bugs...", 25, c["fraco"], mono)
    if fala:
        t(52, 394, fala, 25, c["verde"], mono)
    return im.resize((larg, round(larg * 560 / 900)), Image.LANCZOS)


def linear(im):
    a = np.asarray(im, np.float32) / 255
    return np.where(a <= .04045, a / 12.92, ((a + .055) / 1.055) ** 2.4)


def srgb(a):
    a = np.clip(a, 0, 1)
    return np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055)


def le(arq):
    import OpenEXR
    with OpenEXR.File(str(arq), separate_channels=True) as f:
        c = {n.split(".", 1)[1]: v.pixels.astype(np.float32) for n, v in f.channels().items()}
    junta = lambda n: np.stack([c[f"{n}.{x}"] for x in "RGB"], -1)
    um = lambda n: np.clip(next(v for k, v in c.items() if k.split(".")[0] == n), 0, 1)[..., None]
    return junta("Combined"), um("face"), um("solto"), junta("tinta")


def curva(a):
    """Comprime so os brilhos fortes, como filme."""
    return np.where(a < .5, a, .5 + .5 * (1 - np.exp(-(np.maximum(a, .5) - .5) / .75)))


def poeira(t, h, w):
    """Nuvem de po que nasce na quebra e se espalha."""
    q = t - QUEBRA
    if not 0 < q < 3.2:
        return np.zeros((h, w, 1), np.float32)
    s = np.random.default_rng(5)
    n = sum(zoom(s.random((5 * 2 ** i, 8 * 2 ** i)), (h / (5 * 2 ** i), w / (8 * 2 ** i)), order=1)[:h, :w] / 1.7 ** i for i in range(5))
    n = np.roll(n, (int(-14 * q * w / 900), int(9 * q * w / 900)), (0, 1))
    n = np.clip((n - n.mean()) / n.std() * .3 + .5, 0, 1)
    y, x = np.mgrid[0:h, 0:w]
    r = np.hypot((x / w * 9 - 4.7) / 3.1, (y / h * 5.6 - 3.05 + .1 * q) / 2.2) / (.45 + .55 * (1 - math.exp(-q * 3.5)))
    return (np.clip(1.15 - r, 0, 1) ** 1.2 * n * .5 * min(1, q * 9) * math.exp(-q * 1.5))[..., None].astype(np.float32)


class Montador:
    def __init__(self, tema, pasta):
        self.tema, self.pasta = tema, pathlib.Path(pasta)
        ref = le(self.pasta / f"q-{REF:04d}.exr")[0]
        self.h, self.w = ref.shape[:2]
        self.plana = {f: linear(pagina(tema, self.w, f)) for f in (None, ANTES, DEPOIS)}
        self.luz = np.stack([gaussian_filter(ref[..., i], 8 * self.w / 900) for i in range(3)], -1)
        self.guia = linear(pagina("guia", self.w, ANTES))
        # os cacos carregam uma guia em tons de cinza e vermelho/verde: dela sai a tinta de cada tema
        c = TEMAS[tema]
        self.cores = [linear(Image.new("RGB", (1, 1), c[k]))[0, 0] for k in ("fundo", "bloco", "texto", "verde", "fraco")]

    def tinta(self, guia, face):
        """Troca a guia (vermelho = texto, verde = verde, azul = bloco) pelas cores do tema."""
        g = np.clip(guia / np.maximum(face, 1e-3), 0, 1)
        fundo, bloco, texto, verde, fraco = self.cores
        a = fundo + (bloco - fundo) * g[..., 2:3]
        g0, meio = g[..., 0:1], .26  # .26 e o valor do texto fraco na guia
        a = np.where(g0 < meio, a + (fraco - a) * g0 / meio, fraco + (texto - fraco) * (g0 - meio) / (1 - meio))
        return a + (verde - a) * g[..., 1:2]

    def quadro(self, n):
        t = n / FPS
        cor, face, solto, guia = le(self.pasta / f"q-{n:04d}.exr")
        # as mascaras saem com granulado onde ha movimento; alisa so ali
        limpa = lambda a: gaussian_filter(median_filter(a, (3, 3, 1)), (.6, .6, 0))
        mexe = np.clip(gaussian_filter(np.abs(face - np.round(face)), (2, 2, 0)) * 12, 0, 1)
        face, solto, guia = [a * (1 - mexe) + limpa(a) * mexe for a in (face, solto, guia)]
        rel = cor / self.luz / np.maximum(face, 1e-3)  # luz que bate na face, comparada com a pagina parada
        # onde o caco ainda esta em casa, usa o texto nitido da pagina plana
        fora = gaussian_filter(np.abs(guia - self.guia * face).sum(-1), 2.5 * self.w / 900)[..., None]
        voa = solto / np.maximum(face, 1e-3) * (1 if FORTE + .06 < t < FIM - .1 else np.clip((fora - .05) / .1, 0, 1))
        base = self.plana[ANTES] * (1 - voa) + self.tinta(guia, face) * voa
        lisa = np.clip(rel, 0, 6)
        pag = base * lisa + np.maximum(0, lisa - 1.25) * .035
        a = cor * (1 - face) + face * pag
        brilho = np.maximum(0, cor - 1.0) * (1 - face)
        a = a + sum(p * np.stack([gaussian_filter(np.minimum(brilho[..., i], 6), s * self.w / 900) for i in range(3)], -1) for s, p in ((3, .22), (14, .16), (42, .12)))
        pw = poeira(t, self.h, self.w)
        a = a * (1 - pw) + pw * np.array((.3, .22, .18) if self.tema == "escuro" else (.62, .56, .52), np.float32)
        r = curva(a) * (1 - face) + np.minimum(a, 1.0) * face
        # funde com a pagina plana no comeco e no fim, para nao haver salto
        k = min(1, max(0, (t - INI) / .05)) * min(1, max(0, (FIM + .12 - t) / .3))
        final = self.plana[None] if t > QUEBRA else self.plana[ANTES]
        return r * k + final * (1 - k)

    def imagem(self, a, semente=0):
        ruido = np.random.default_rng(semente).normal(0, .0035, a.shape[:2])[..., None] if semente else 0
        return Image.fromarray((np.clip(srgb(a) + ruido, 0, 1) * 255 + .5).astype(np.uint8))


if __name__ == "__main__":
    acao, tema, pasta = sys.argv[1:4]
    if acao == "pagina":
        pagina("guia", 1800, ANTES).save(f"{pasta}/pagina-guia.png")
    elif acao == "quadro":
        m = Montador(tema, pasta)
        m.imagem(m.quadro(int(sys.argv[4]))).save(sys.argv[5])
    else:
        m = Montador(tema, pasta)
        ims, dur = [], []

        def poe(im, s):
            ims.append(im)
            dur.append(round(s * 1000))
        q0, q1 = math.ceil(INI * FPS), math.floor((FIM + .12) * FPS)
        poe(m.imagem(m.plana[None]), .9)
        poe(m.imagem(m.plana[ANTES]), q0 / FPS - .9)
        for n in range(q0, q1 + 1):
            poe(m.imagem(m.quadro(n)), 1 / FPS)
        poe(m.imagem(m.plana[None]), .7)
        poe(m.imagem(m.plana[DEPOIS]), 3.6)
        ims[0].save(sys.argv[4], save_all=True, append_images=ims[1:], duration=dur, loop=0, quality=72, method=4, minimize_size=False)
        print(len(ims), "quadros", sum(dur) / 1000, "s", pathlib.Path(sys.argv[4]).stat().st_size, "bytes")
