"""Desenha o README que quebra: dois SVGs animados so com CSS, um por tema.

Os cacos sao poligonos de Voronoi com rotacao 3D calculada quadro a quadro.
O besouro e o arqueiro sao mapas de altura empilhados em camadas.
"""
import math
import pathlib
import random

W, H, T = 900, 560, 16.0
CX, CY = 470, 305
BATIDA1, BATIDA2, QUEBRA, TIRO, ACERTO, VOLTA, INTEIRO = 2.6, 3.3, 4.0, 7.7, 7.95, 9.5, 11.1
TEMAS = {
    "escuro": dict(fundo="#0d1117", bloco="#151b23", linha="#3d444d", texto="#f0f6fc", fraco="#9198a1", verde="#3fb950", borda="#4b5563", racha="#e6edf3", luz="#fff"),
    "claro": dict(fundo="#ffffff", bloco="#f6f8fa", linha="#d1d9e0", texto="#1f2328", fraco="#59636e", verde="#1a7f37", borda="#aab4be", racha="#1f2328", luz="#3b4a5a"),
}
SANS = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
MONO = "ui-monospace,SFMono-Regular,'SF Mono',Menlo,Consolas,'Liberation Mono',monospace"

MEIO = """
....k.........
...k.k........
......k.......
.......k..kkkk
........kkrrrr
.......krrrrrr
......krrRRrrr
..k...krRRRrrr
.klk..krreeerr
.kllk.krreyerr
..kllkkrreeerr
...kllkrrrrrrr
....kkkrrrrrrr
..kkkllkrkkkkk
.kllllkkrkwkwk
.klkkk.krkkkkk
.kk..kkkrrkwkw
...kkllkrrrkkk
..klllk.krrrrr
..klkk...kkrrr
..kk.......kkk""".split()
BESOURO = [l + l[::-1] for l in MEIO]
ARQUEIRO = """
....gggg........
...gggggg.......
..ggggGGGg......
..gggGssss...b..
..gggGskss...tb.
..gggGssss...t.b
...ggGGss....t.b
..cggggg.....t.b
.ccgggGssssssssb
.ccgggGGGG...t.b
.ccgggg......t.b
.ccgggg......tb.
.cclllll.....b..
.ccggggg........
..cpp.pp........
...pp.pp........
...pp.pp........
...kk.kkk.......""".split()


def n(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def pc(t):
    return n(min(100, max(0, t / T * 100))) + "%"


# ---- cacos
def recorta(pol, a, b):
    """Parte do poligono mais perto do ponto a do que do ponto b."""
    mx, my, dx, dy = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2, b[0] - a[0], b[1] - a[1]
    lado = [(p[0] - mx) * dx + (p[1] - my) * dy for p in pol]
    novo = []
    for i, p in enumerate(pol):
        q, f, g = pol[i - 1], lado[i], lado[i - 1]
        if (f <= 0) != (g <= 0):
            k = g / (g - f)
            novo.append((q[0] + (p[0] - q[0]) * k, q[1] + (p[1] - q[1]) * k))
        if f <= 0:
            novo.append(p)
    return novo


def estilhacos(sorte):
    pontos = []
    for raio, qtd in ((0.06, 3), (0.24, 8), (0.46, 13), (0.7, 18), (0.96, 22), (1.3, 24), (1.75, 24), (2.4, 20)):
        giro = sorte.random() * 6
        for i in range(qtd):
            a = giro + (i + sorte.uniform(-.32, .32)) * 2 * math.pi / qtd
            r = raio * sorte.uniform(.88, 1.12)
            pontos.append((CX + math.cos(a) * r * 285, CY + math.sin(a) * r * 200))
    pontos = [p for p in pontos if -60 < p[0] < W + 60 and -60 < p[1] < H + 60]
    celulas = []
    for a in pontos:
        pol = [(0, 0), (W, 0), (W, H), (0, H)]
        for b in pontos:
            if b is not a and pol:
                pol = recorta(pol, a, b)
        if len(pol) > 2:
            celulas.append((math.hypot((a[0] - CX) / 285, (a[1] - CY) / 200), a, pol))
    return celulas


def caminho(pol):
    return "M" + "L".join(f"{n(x)} {n(y)}" for x, y in pol) + "z"


def contorno(pols):
    """Borda da uniao: arestas que aparecem em um poligono so."""
    ch = lambda p: (round(p[0], 1), round(p[1], 1))
    arestas = {}
    for pol in pols:
        for i, p in enumerate(pol):
            a, b = ch(pol[i - 1]), ch(p)
            if a == b:
                continue
            if (b, a) in arestas:
                del arestas[(b, a)]
            else:
                arestas[(a, b)] = 1
    prox = {a: b for a, b in arestas}
    voltas = []
    while prox:
        ini, atual = next(iter(prox.items()))
        volta = [ini]
        del prox[ini]
        while atual != ini and atual in prox:
            volta.append(atual)
            atual = prox.pop(atual)
        voltas.append(volta)
    return max(voltas, key=len)


def rot(eixo, ang):
    x, y, z = eixo
    c, s = math.cos(ang), math.sin(ang)
    k = 1 - c
    return [[c + x * x * k, x * y * k - z * s, x * z * k + y * s], [y * x * k + z * s, c + y * y * k, y * z * k - x * s], [z * x * k - y * s, z * y * k + x * s, c + z * z * k]]


def voo(centro, sorte):
    """Quadros (tempo, matriz, brilho) de um caco que explode, cai e depois volta."""
    dx, dy = centro[0] - CX, centro[1] - CY
    d = math.hypot(dx / 285, dy / 200) + .08
    forca = sorte.uniform(.8, 1.25) / (d + .45)
    vx, vy, vz = dx * 1.5 * forca + sorte.uniform(-50, 50), dy * 1.5 * forca - sorte.uniform(60, 240), sorte.uniform(260, 620) * forca
    e = [sorte.gauss(0, 1) for _ in range(3)]
    m = math.sqrt(sum(v * v for v in e))
    e = [v / m for v in e]
    giro = sorte.uniform(2.2, 6.5)
    atraso = d * .1

    def quadro(q):
        z = min(vz * q, 520)
        s = 900 / (900 - z)
        x = CX + (dx + vx * q) * s
        y = CY + (dy + vy * q + 620 * q * q) * s
        r = rot(e, giro * q)
        a, b, c, f = r[0][0] * s, r[1][0] * s, r[0][1] * s, r[1][1] * s
        brilho = max(0, r[2][0] * .45 - r[2][1] * .6 + abs(r[2][2]) * .66 - .62) * 1.5
        return (a, b, c, f, x - a * centro[0] - c * centro[1], y - b * centro[0] - f * centro[1]), brilho if q else 0, y

    fim = .3
    while quadro(fim)[2] < H + 130 and fim < 2.2:
        fim += .05
    ida = [(QUEBRA + atraso * k + (fim * k), quadro(fim * k)) for k in [i / 22 for i in range(23)]]
    volta, dur = [], INTEIRO - VOLTA - .15
    for i in range(20):
        k = i / 19
        suave = k * k * (3 - 2 * k)
        volta.append((VOLTA + (1 - d / 1.2) * .12 + dur * k, quadro(fim * (1 - suave))))
    return ida, volta


def quadros(nome, ida, volta, i):
    par = lambda q: "matrix(" + ",".join(n(v) if j > 3 else f"{v:.3f}" for j, v in enumerate(q[0])) + ")"
    ida0, voltaf = ida[0], volta[-1]
    k = [f"0%,{pc(ida0[0])}{{transform:{par(ida0[1])}}}"] + [f"{pc(t)}{{transform:{par(q)}}}" for t, q in ida[1:]]
    k += [f"{pc(t)}{{transform:{par(q)}}}" for t, q in volta[:-1]] + [f"{pc(voltaf[0])},to{{transform:{par(voltaf[1])}}}"]
    b = ["0%{opacity:0}"] + [f"{pc(t)}{{opacity:{n(min(.6, q[1]))}}}" for t, q in ida[::2] + volta[::2]] + ["to{opacity:0}"]
    return f"@keyframes {nome}{i}{{{''.join(k)}}}@keyframes b{i}{{{''.join(b)}}}"


# ---- pagina
def pagina(c):
    """Itens da pagina: (caixa ocupada, desenho). A caixa diz quais cacos precisam do item."""
    t = lambda x, y, s, tam, cor, fam=SANS, peso=400: ((x - 4, y - tam, x + len(s) * tam * .66, y + tam * .4), f'<text x="{x}" y="{y}" font-family="{fam}" font-size="{tam}" font-weight="{peso}" fill="{cor}">{s}</text>')
    r = lambda x, y, w, h, cor, rx=0: ((x, y, x + w, y + h), f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" fill="{cor}"/>')
    return [t(24, 72, "Vitor Sam Dias", 58, c["texto"], peso=600), r(24, 98, 852, 2, c["linha"]),
            t(24, 154, "Faço jogos e encontro bugs.", 30, c["texto"]),
            t(24, 200, "Este é um README comum. Nada de estranho por aqui.", 26, c["fraco"]),
            r(24, 236, 852, 212, c["bloco"], 8),
            t(52, 290, "$ testar perfil", 27, c["texto"], MONO), t(52, 342, "procurando bugs...", 27, c["fraco"], MONO)]


def camadas(mapa, cores, extra, px, passo, maximo):
    """Transforma o desenho em relevo: a camada z so tem os pixels com altura >= z."""
    al, la = len(mapa), len(mapa[0])
    cheio = lambda i, j: 0 <= j < al and 0 <= i < la and mapa[j][i] != "."
    alt = {}
    for j in range(al):
        for i in range(la):
            if cheio(i, j):
                d = 1
                while d < maximo and all(cheio(i + a, j + b) for a in range(-d, d + 1) for b in range(-d, d + 1)):
                    d += 1
                alt[i, j] = d + extra.get(mapa[j][i], 0)
    topo = max(alt.values())
    saida = []
    for z in range(1, topo + 1):
        grupos = {}
        for j in range(al):
            i = 0
            while i < la:
                if alt.get((i, j), 0) < z:
                    i += 1
                    continue
                cor = cores[mapa[j][i]][0 if alt[i, j] == z else 1]
                k = i
                while k < la and alt.get((k, j), 0) >= z and cores[mapa[j][k]][0 if alt[k, j] == z else 1] == cor:
                    k += 1
                grupos.setdefault(cor, []).append(f"M{i} {j}h{k - i}v1h-{k - i}z")
                i = k
        saida.append(f'<g class="{passo}" style="--z:{z}">' + "".join(f'<path fill="{c}" d="{"".join(d)}"/>' for c, d in grupos.items()) + "</g>")
    return f'<g transform="scale({px}) translate({-la / 2} {-al / 2})" shape-rendering="crispEdges">' + "".join(saida) + "</g>"


def mundo(sorte):
    """Floresta ao entardecer vista pelo buraco, em planos com paralaxe."""
    disco = lambda cx, cy, r, cor, p=8: f'<path fill="{cor}" d="' + "".join(f"M{cx - int(math.sqrt(r * r - y * y) / p) * p} {cy + y}h{2 * int(math.sqrt(r * r - y * y) / p) * p}v{p}h-{2 * int(math.sqrt(r * r - y * y) / p) * p}z" for y in range(-r + p, r, p)) + '"/>'
    plano = lambda z, s: f'<g class="p" style="--z:{z}">{s}</g>'
    ceu = "".join(f'<path fill="{c}" d="M-60 {y}h1020v{h}H-60z"/>' for y, h, c in ((0, 150, "#5a1846"), (150, 60, "#8c2348"), (210, 50, "#c23a41"), (260, 45, "#e8603a"), (305, 260, "#f98d3c")))

    def mata(base, alt, passo, cor):
        d = ""
        for x in range(-80, 980, passo):
            a = int(alt * sorte.uniform(.6, 1.15) / 8) * 8
            m = x + sorte.randrange(-8, 8)
            d += f"M{m} {base}v-{a}h8v{a}z" + "".join(f"M{m + 4 - w} {base - a + k * 24}h{w * 2}v24h-{w * 2}z" for k, w in enumerate((8, 16, 24, 32)))
        return f'<path fill="{cor}" d="{d}M-80 {base}h1060v300H-80z"/>'
    return (plano(-14, ceu) + plano(-11, disco(CX, 300, 150, "#ffb648") + disco(CX, 300, 112, "#ffd873")) + plano(-8, mata(400, 130, 46, "#a5324a"))
            + plano(-5, mata(430, 170, 66, "#5e1c45")) + plano(-2, mata(470, 210, 96, "#2c1030")))


def svg(tema):
    c, sorte = TEMAS[tema], random.Random(23)
    cel = estilhacos(sorte)
    soltos = [x for x in cel if x[0] < 1.06]
    buraco = contorno([p for _, _, p in soltos])
    furo = caminho(buraco)
    itens = pagina(c)
    css, cacos, clips = [], [], []
    for i, (d, _, pol) in enumerate(sorted(soltos, key=lambda x: -x[0])):
        centro = (sum(p[0] for p in pol) / len(pol), sum(p[1] for p in pol) / len(pol))
        css.append(quadros("c", *voo(centro, sorte), i))
        x0, x1, y0, y1 = min(p[0] for p in pol), max(p[0] for p in pol), min(p[1] for p in pol), max(p[1] for p in pol)
        dentro = "".join(s for (a, b, e, f), s in itens if a < x1 and e > x0 and b < y1 and f > y0)
        k = caminho(pol)
        if dentro:
            clips.append(f'<clipPath id="k{i}"><path d="{k}"/></clipPath>')
            dentro = f'<g clip-path="url(#k{i})">{dentro}</g>'
        cacos.append(f'<g style="animation-name:c{i}"><path fill="{c["fundo"]}" stroke="{c["borda"]}" stroke-width="1.2" d="{k}"/>{dentro}<path style="animation-name:b{i}" fill="{c["luz"]}" opacity="0" d="{k}"/></g>')
    # rachaduras: arestas dos cacos, liberadas do centro para fora
    vistas, r1, r2, r3 = set(), [], [], []
    for _, _, pol in cel:
        for i, p in enumerate(pol):
            a, b = pol[i - 1], p
            m = (round((a[0] + b[0]) / 2), round((a[1] + b[1]) / 2))
            if m in vistas or min(m) < 2 or m[0] > W - 2 or m[1] > H - 2:
                continue
            vistas.add(m)
            q = math.hypot((m[0] - CX) / 285, (m[1] - CY) / 200)
            seg = f"M{n(a[0])} {n(a[1])}L{n(b[0])} {n(b[1])}"
            # vidro racha em raios: quase todo trinco radial aparece, os que dao a volta so as vezes
            ex, ey, ox, oy = b[0] - a[0], b[1] - a[1], m[0] - CX, m[1] - CY
            radial = abs(ex * ox + ey * oy) / (math.hypot(ex, ey) * math.hypot(ox, oy) + .01) > .62
            sorteado = sorte.random()
            if q < .4 and (radial or q < .12 or sorteado < .3):
                r1.append(seg)
            elif q < .9 and (radial or sorteado < .35):
                r2.append(seg)
            elif q < 1.1 or q < 2.1 and radial and sorteado < .75:
                r3.append(seg)
    preto = "#160d18"
    cb = {"k": (preto, preto), "r": ("#1f9b8e", "#12645f"), "R": ("#7fe3d0", "#1f9b8e"), "l": ("#17564f", "#0e3835"), "e": ("#ffe27a", "#d98a1f"), "y": ("#ff3b2f", "#8c1a14"), "w": ("#fff4e0", "#b9a78a")}
    ca = {"g": ("#6aa84f", "#38602a"), "G": ("#3f6a38", "#274523"), "s": ("#f0c49a", "#a8794f"), "k": ("#1a1410", "#0c0906"), "b": ("#c98a45", "#7a4f22"), "t": ("#e8e3d0", "#98927c"), "c": ("#b5432f", "#6e2419"), "l": ("#7a4b2a", "#472a16"), "p": ("#5a4433", "#33261c")}
    besouro = camadas(BESOURO, cb, {"e": 2, "y": 3, "w": 2, "R": 1}, 14, "z", 6)
    arqueiro = camadas(ARQUEIRO, ca, {"s": 1, "b": 1}, 6.5, "a", 3)
    lasca = "".join(f'<path class="v" style="--x:{sorte.randrange(-430, 430)}px;--y:{sorte.randrange(-300, 40)}px;--r:{sorte.randrange(-400, 400)}deg;--s:{n(sorte.uniform(.6, 1.7))}" fill="{sorte.choice(["#1f9b8e", "#12645f", "#7fe3d0", "#ffe27a", preto])}" d="M-9-9h18v18h-18z"/>' for _ in range(54))
    ax, ay, bx, by = 168, 462, 440, 230
    ang = math.degrees(math.atan2(by - ay, bx - ax))
    passo = lambda a, b: f"0%,{pc(a - .01)}{{visibility:hidden}}{pc(a)},{pc(b)}{{visibility:visible}}{pc(b + .01)},to{{visibility:hidden}}"
    treme = lambda t, f: "".join(f"{pc(t + k * .045)}{{transform:translate({n(f * a)}px,{n(f * b)}px)}}" for k, (a, b) in enumerate(((0, 0), (1, -.7), (-.9, .8), (.7, .5), (-.5, -.6), (.3, .2), (0, 0))))
    css += [
        f"g,path,text{{transform-origin:0 0}}.an,.an *,.z,.a,.p,.v{{animation-duration:{n(T)}s;animation-iteration-count:infinite;animation-timing-function:linear}}",
        f".tudo{{animation-name:treme}}@keyframes treme{{0%{{transform:none}}{treme(BATIDA1, 7)}{treme(BATIDA2, 11)}{treme(QUEBRA, 18)}{treme(6.05, 5)}{treme(ACERTO, 14)}to{{transform:none}}}}",
        f".int{{animation-name:int;animation-timing-function:step-end!important}}@keyframes int{{0%{{visibility:visible}}{pc(QUEBRA)}{{visibility:hidden}}{pc(INTEIRO + .05)}{{visibility:visible}}}}",
        f".cena{{visibility:hidden;animation-name:cena;animation-timing-function:step-end!important}}@keyframes cena{{0%{{visibility:hidden}}{pc(QUEBRA)}{{visibility:visible}}{pc(INTEIRO + .05)}{{visibility:hidden}}}}",
        f".r1,.r2,.r3{{opacity:0}}.r1{{animation-name:r1}}.r2{{animation-name:r2}}.r3{{animation-name:r3}}" + "".join(f"@keyframes r{i}{{0%,{pc(t - .01)}{{opacity:0}}{pc(t)},{pc(INTEIRO + .1)}{{opacity:1;stroke:{c['racha']}}}{pc(INTEIRO + .35)}{{opacity:1;stroke:{c['verde']}}}{pc(INTEIRO + 1.1)},to{{opacity:0;stroke:{c['verde']}}}}}" for i, t in ((1, BATIDA1), (2, BATIDA2), (3, QUEBRA))),
        # giro da cabeca: --z multiplica o mesmo movimento, e isso cria a profundidade
        f".z,.a{{animation-name:gira;animation-timing-function:ease-in-out!important}}@keyframes gira{{0%,{pc(QUEBRA)}{{transform:translate(0,calc(var(--z)*-.1px))}}{pc(5.2)}{{transform:translate(calc(var(--z)*.05px),calc(var(--z)*.3px))}}{pc(5.9)}{{transform:translate(calc(var(--z)*-.42px),calc(var(--z)*.1px))}}{pc(6.7)}{{transform:translate(calc(var(--z)*.42px),calc(var(--z)*-.12px))}}{pc(7.6)}{{transform:translate(calc(var(--z)*-.36px),calc(var(--z)*.22px))}}{pc(8.05)}{{transform:translate(calc(var(--z)*.5px),calc(var(--z)*-.4px))}}{pc(9)},to{{transform:none}}}}",
        f".a{{animation-name:gira2}}@keyframes gira2{{0%,{pc(5.6)}{{transform:translate(calc(var(--z)*.3px),calc(var(--z)*-.1px))}}{pc(7.6)}{{transform:translate(calc(var(--z)*-.22px),calc(var(--z)*-.16px))}}{pc(9.5)}{{transform:translate(calc(var(--z)*.3px),calc(var(--z)*-.1px))}}to{{transform:translate(calc(var(--z)*-.2px),calc(var(--z)*-.1px))}}}}",
        f".p{{animation-name:par;animation-timing-function:ease-in-out!important}}@keyframes par{{0%,{pc(5.2)}{{transform:none}}{pc(5.9)}{{transform:translate(calc(var(--z)*-2.2px),0)}}{pc(6.7)}{{transform:translate(calc(var(--z)*2.2px),0)}}{pc(7.6)}{{transform:translate(calc(var(--z)*-2px),0)}}{pc(9)},to{{transform:none}}}}",
        f".bes{{animation-name:bes}}@keyframes bes{{0%,{pc(QUEBRA)}{{transform:translate({CX}px,330px) scale(.1);visibility:hidden}}{pc(QUEBRA + .02)}{{visibility:visible;transform:translate({CX}px,330px) scale(.12);animation-timing-function:cubic-bezier(.3,0,.3,1.25)}}{pc(5.15)}{{transform:translate({CX}px,292px) scale(1)}}{pc(5.9)}{{transform:translate({CX - 26}px,286px) scale(1.06) rotate(-3deg)}}{pc(6.7)}{{transform:translate({CX + 26}px,290px) scale(1.1) rotate(3deg)}}{pc(7.55)}{{transform:translate({CX}px,280px) scale(1.24)}}{pc(ACERTO)}{{transform:translate({CX}px,280px) scale(1.24)}}{pc(8.1)}{{transform:translate({CX + 34}px,262px) scale(1.1) rotate(9deg)}}{pc(8.42)}{{visibility:visible;transform:translate({CX + 20}px,280px) scale(1.16) rotate(-4deg)}}{pc(8.43)},to{{visibility:hidden;transform:translate({CX}px,280px) scale(1)}}}}",
        f".v{{visibility:hidden;animation-name:v}}@keyframes v{{0%,{pc(8.42)}{{visibility:hidden;transform:scale(var(--s))}}{pc(8.43)}{{visibility:visible;transform:scale(var(--s));animation-timing-function:cubic-bezier(.1,.7,.4,1)}}{pc(9.0)}{{transform:translate(calc(var(--x)*.8),calc(var(--y)*.9)) rotate(calc(var(--r)*.6)) scale(var(--s));animation-timing-function:cubic-bezier(.6,0,.9,.6)}}{pc(9.8)}{{visibility:visible;transform:translate(var(--x),420px) rotate(var(--r)) scale(var(--s))}}{pc(9.81)},to{{visibility:hidden}}}}",
        f".arq{{animation-name:arq}}@keyframes arq{{0%,{pc(5.6)}{{transform:translate(104px,-90px);animation-timing-function:cubic-bezier(.6,0,1,.8)}}{pc(6.05)}{{transform:translate(104px,474px) scale(1.1,.86)}}{pc(6.25)}{{transform:translate(104px,466px)}}{pc(TIRO)}{{transform:translate(98px,466px)}}{pc(TIRO + .06)}{{transform:translate(88px,466px)}}{pc(8)},{pc(12.9)}{{transform:translate(104px,466px)}}{pc(13.1)}{{transform:translate(104px,474px) scale(1.12,.84);animation-timing-function:cubic-bezier(.1,.4,.5,1)}}{pc(13.6)},to{{transform:translate(104px,-90px)}}}}",
        f".fle{{visibility:hidden;animation-name:fle}}@keyframes fle{{0%,{pc(TIRO)}{{visibility:hidden;transform:translate({ax}px,{ay}px) rotate({n(ang)}deg) scale(1.5)}}{pc(TIRO + .01)}{{visibility:visible}}{pc(ACERTO)},{pc(ACERTO + .05)}{{visibility:visible;transform:translate({bx}px,{by}px) rotate({n(ang)}deg) scale(.8)}}{pc(ACERTO + .06)},to{{visibility:hidden}}}}",
        f".cla{{opacity:0;animation-name:cla}}@keyframes cla{{0%,{pc(ACERTO - .01)}{{opacity:0;transform:translate({bx}px,{by}px) scale(.2)}}{pc(ACERTO)}{{opacity:1;transform:translate({bx}px,{by}px) scale(.5)}}{pc(ACERTO + .28)}{{opacity:0;transform:translate({bx}px,{by}px) scale(3)}}{pc(8.41)}{{opacity:0;transform:translate({CX}px,280px) scale(.5)}}{pc(8.43)}{{opacity:1;transform:translate({CX}px,280px) scale(1.6)}}{pc(8.8)},to{{opacity:0;transform:translate({CX}px,280px) scale(7)}}}}",
        f".antes{{animation-name:antes;animation-timing-function:step-end!important}}@keyframes antes{{0%{{opacity:0}}{pc(.9)}{{opacity:1}}{pc(QUEBRA)}{{opacity:0}}}}",
        f".depois{{opacity:0;animation-name:depois;animation-timing-function:step-end!important}}@keyframes depois{{0%{{opacity:0}}{pc(12)}{{opacity:1}}{pc(15.7)}{{opacity:0}}}}",
        "@media (prefers-reduced-motion:reduce){*{animation:none!important}}",
    ]
    tudo = "".join(s for _, s in itens)
    fala = lambda cls, s, cor: f'<text class="{cls}" x="52" y="394" font-family="{MONO}" font-size="27" fill="{cor}">{s}</text>'
    espessura = "".join(f'<path fill="none" stroke="{cor}" stroke-width="{w}" stroke-linejoin="round" d="{furo}"/>' for w, cor in ((17, "#0a0508"), (10, c["borda"]), (4, c["racha"])))
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img">
<title>Vitor Sam Dias. Faço jogos e encontro bugs. O README racha, um besouro gigante sai de dentro dele, um arqueiro o derrota e a página se conserta.</title>
<style>{"".join(css)}</style>
<defs>{"".join(clips)}<clipPath id="furo"><path d="{furo}"/></clipPath><clipPath id="fora"><path clip-rule="evenodd" d="M0 0H{W}V{H}H0z{furo}"/></clipPath></defs>
<g class="an"><g class="tudo">
<g class="cena"><g clip-path="url(#furo)">{mundo(sorte)}{espessura}</g><g clip-path="url(#fora)">{tudo}</g></g>
<g class="int">{tudo}{fala("antes", "Nenhum bug encontrado.", c["verde"])}{fala("depois", "1 bug encontrado. Corrigido.", c["verde"])}</g>
<g fill="none" stroke="{c["racha"]}" stroke-width="1.6" stroke-linejoin="round"><path class="r3" clip-path="url(#fora)" stroke-width="1.1" d="{"".join(r3)}"/><g class="int"><path class="r3" stroke-width="1.1" d="{"".join(r3)}"/><path class="r2" d="{"".join(r2)}"/><path class="r1" stroke-width="2.4" d="{"".join(r1)}"/></g></g>
<g class="bes">{besouro}</g>
<g transform="translate({CX} 280)">{lasca}</g>
<g class="cena">{"".join(cacos)}</g>
<g class="arq">{arqueiro}</g>
<g class="fle"><path fill="#c9a26b" d="M-60-3h70v6h-70z"/><path fill="#f1e9d2" d="M10-8h8v16h-8zM18-4h8v8h-8z"/><path fill="#e4572e" d="M-68-9h14v18h-14z"/></g>
<path class="cla" fill="#fff6d8" d="M0-60L14-14L60 0L14 14L0 60L-14 14L-60 0L-14-14z"/>
</g></g></svg>
'''


if __name__ == "__main__":
    pasta = pathlib.Path(__file__).resolve().parent
    for tema in TEMAS:
        (pasta / f"readme-{tema}.svg").write_text(svg(tema), "utf-8")
        print(tema, (pasta / f"readme-{tema}.svg").stat().st_size, "bytes")
