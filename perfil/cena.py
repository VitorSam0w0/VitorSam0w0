"""Filme 3D do README: a pagina racha, um besouro sai de dentro e tudo volta ao lugar.

python cena.py PASTA LARGURA AMOSTRAS QUADRO [QUADRO ...]
"""
import math
import random
import sys

import bpy
from mathutils import Quaternion, Vector, noise

from tempos import ACERTO, CAI, FIM, FORTE, FPS, INI, QUEBRA, SAI, TIRO, VOLTA

CENTRO = Vector((.2, -.25, 0))
RX, RY, GROSSO = 2.85, 2.0, .2
V = Vector


def suave(a, b, t):
    k = min(1, max(0, (t - a) / (b - a)))
    return k * k * (3 - 2 * k)


# ---- materiais
def material(nome, **p):
    m = bpy.data.materials.new(nome)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    for k, v in p.items():
        b.inputs[k.replace("_", " ")].default_value = v
    return m, m.node_tree, b


def no(arv, tipo, **p):
    x = arv.nodes.new(tipo)
    for k, v in p.items():
        if hasattr(x, k):
            setattr(x, k, v)
        else:
            x.inputs[k.replace("_", " ")].default_value = v
    return x


def relevo(arv, bsdf, camadas):
    """Soma texturas de relevo. camadas: (tipo, escala, forca, distancia)."""
    coord = no(arv, "ShaderNodeTexCoord")
    ant = None
    for tipo, escala, forca, dist in camadas:
        if tipo == "poro":
            t = no(arv, "ShaderNodeTexVoronoi", Scale=escala)
            r = no(arv, "ShaderNodeValToRGB")
            r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .05, .38
            arv.links.new(t.outputs["Distance"], r.inputs[0])
            alt = r.outputs[0]
        else:
            t = no(arv, "ShaderNodeTexNoise", Scale=escala, Detail=8.0, Roughness=.62)
            alt = t.outputs[0]
        arv.links.new(coord.outputs["Object"], t.inputs["Vector"])
        b = no(arv, "ShaderNodeBump", Strength=forca, Distance=dist)
        arv.links.new(alt, b.inputs["Height"])
        if ant:
            arv.links.new(ant.outputs[0], b.inputs["Normal"])
        ant = b
    arv.links.new(ant.outputs[0], bsdf.inputs["Normal"])


def quitina(nome, cor, brilho=.24, filme=380, poros=26, metal=.55):
    m, a, b = material(nome, Base_Color=(*cor, 1), Metallic=metal, Roughness=brilho, Coat_Weight=.8, Coat_Roughness=.09, Thin_Film_Thickness=filme, Thin_Film_IOR=1.5)
    relevo(a, b, (("ruido", 5, .18, .1), ("poro", poros, .32, .03), ("ruido", 70, .12, .012)))
    n = no(a, "ShaderNodeTexNoise", Scale=9.0, Detail=6.0)
    r = no(a, "ShaderNodeMapRange")
    r.inputs["To Min"].default_value, r.inputs["To Max"].default_value = brilho * .6, brilho * 1.9
    a.links.new(n.outputs[0], r.inputs["Value"])
    a.links.new(r.outputs[0], b.inputs["Roughness"])
    return m


# ---- malhas
def malha(nome, verts, faces, mats, lisa=True, indices=None):
    me = bpy.data.meshes.new(nome)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    for m in mats:
        me.materials.append(m)
    if indices:
        me.polygons.foreach_set("material_index", indices)
    me.polygons.foreach_set("use_smooth", [lisa] * len(faces))
    me.update()
    o = bpy.data.objects.new(nome, me)
    bpy.context.collection.objects.link(o)
    return o


def esfera(nome, centro, raios, mat, forma=None, nu=96, nv=64):
    """Esfera deformavel: forma(direcao) devolve um multiplicador do raio."""
    vs, fs = [], []
    for j in range(nv + 1):
        f = math.pi * j / nv
        for i in range(nu):
            a = 2 * math.pi * i / nu
            d = V((math.sin(f) * math.cos(a), math.cos(f), math.sin(f) * math.sin(a)))
            k = forma(d) if forma else 1
            vs.append(V(centro) + V((d.x * raios[0], d.y * raios[1], d.z * raios[2])) * k)
    for j in range(nv):
        for i in range(nu):
            fs.append((j * nu + i, j * nu + (i + 1) % nu, (j + 1) * nu + (i + 1) % nu, (j + 1) * nu + i))
    return malha(nome, vs, fs, [mat])


def tubo(nome, pontos, raios, mat, lados=24, passos=14, achata=1, rugas=0):
    """Tubo por uma curva suave (Catmull-Rom), com raio variavel."""
    p = [V(q) for q in pontos]
    p = [p[0] * 2 - p[1]] + p + [p[-1] * 2 - p[-2]]
    eixo, rs = [], []
    for i in range(1, len(p) - 2):
        for s in range(passos):
            t = s / passos
            eixo.append(.5 * (2 * p[i] + (p[i + 1] - p[i - 1]) * t + (2 * p[i - 1] - 5 * p[i] + 4 * p[i + 1] - p[i + 2]) * t * t + (3 * p[i] - p[i - 1] - 3 * p[i + 1] + p[i + 2]) * t ** 3))
            rs.append(raios[i - 1] + (raios[i] - raios[i - 1]) * t)
    eixo.append(p[-2])
    rs.append(raios[-1])
    vs, fs, lado = [], [], None
    for i, c in enumerate(eixo):
        d = (eixo[min(i + 1, len(eixo) - 1)] - eixo[max(i - 1, 0)]).normalized()
        lado = (lado - d * lado.dot(d)).normalized() if lado else d.orthogonal().normalized()
        outro = d.cross(lado)
        for j in range(lados):
            a = 2 * math.pi * j / lados
            r = rs[i] * (1 + rugas * noise.noise(c * 6 + V((j, 0, 0))))
            vs.append(c + (lado * math.cos(a) + outro * math.sin(a) * achata) * r)
    k = len(eixo)
    for i in range(k - 1):
        for j in range(lados):
            fs.append((i * lados + j, i * lados + (j + 1) % lados, (i + 1) * lados + (j + 1) % lados, (i + 1) * lados + j))
    fs += [tuple(reversed(range(lados))), tuple(range((k - 1) * lados, k * lados))]
    return malha(nome, vs, fs, [mat])


def junta(nome, objs):
    """Une varias malhas em um objeto so."""
    vs, fs, mats, idx = [], [], [], []
    for o in objs:
        m, base = o.data.materials[0], len(vs)
        if m not in mats:
            mats.append(m)
        vs += [v.co.copy() for v in o.data.vertices]
        fs += [tuple(base + i for i in q.vertices) for q in o.data.polygons]
        idx += [mats.index(m)] * len(o.data.polygons)
        bpy.data.objects.remove(o)
    return malha(nome, vs, fs, mats, True, idx)


def pelos(nome, bases, mat, sorte, comp, raio=.006):
    vs, fs = [], []
    for c, d in bases:
        d = (d + V([sorte.gauss(0, .3) for _ in range(3)])).normalized()
        l = d.orthogonal().normalized()
        m, q, k = d.cross(l), comp * sorte.uniform(.5, 1.2), len(vs)
        cai = V((0, -.25 * q, 0))
        for z, r in ((0, 1), (.55, .7), (1, .05)):
            vs += [c + d * q * z + cai * z * z + (l * math.cos(a) + m * math.sin(a)) * raio * r for a in (0, 2.09, 4.19)]
        for z in (0, 3):
            fs += [(k + z + i, k + z + (i + 1) % 3, k + z + 3 + (i + 1) % 3, k + z + 3 + i) for i in range(3)]
    return malha(nome, vs, fs, [mat])


# ---- cacos da pagina
def recorta(pol, a, b):
    m, d = (a + b) / 2, b - a
    lado = [(p - m).dot(d) for p in pol]
    novo = []
    for i, p in enumerate(pol):
        q, f, g = pol[i - 1], lado[i], lado[i - 1]
        if (f <= 0) != (g <= 0):
            novo.append(q + (p - q) * (g / (g - f)))
        if f <= 0:
            novo.append(p)
    return novo


def denteia(a, b, prof=0):
    """Quebra uma aresta em zigue-zague; vizinhos geram exatamente o mesmo desenho."""
    if tuple(a) > tuple(b):
        return [p for p in reversed(denteia(b, a, prof))]
    l = (b - a).length
    if l < .09 or prof > 4:
        return [a, b]
    s = random.Random(hash((round(a.x, 3), round(a.y, 3), round(b.x, 3), round(b.y, 3))))
    m = (a + b) / 2 + V((-(b - a).y, (b - a).x)) * s.uniform(-.09, .09)
    return denteia(a, m, prof + 1)[:-1] + denteia(m, b, prof + 1)


def celulas(sorte):
    pts = []
    for raio, qtd in ((.05, 4), (.16, 9), (.3, 14), (.46, 19), (.64, 24), (.84, 28), (1.08, 30), (1.4, 26), (1.9, 22)):
        giro = sorte.random() * 6
        for i in range(qtd):
            a, r = giro + (i + sorte.uniform(-.4, .4)) * 2 * math.pi / qtd, raio * sorte.uniform(.86, 1.14)
            pts.append(V((CENTRO.x + math.cos(a) * r * RX, CENTRO.y + math.sin(a) * r * RY)))
    pts = [p for p in pts if abs(p.x) < 5.2 and abs(p.y) < 3.5]
    saida = []
    for a in pts:
        pol = [V((-6, -4)), V((6, -4)), V((6, 4)), V((-6, 4))]
        for b in pts:
            if b is not a and pol:
                pol = recorta(pol, a, b)
        d = math.hypot((a.x - CENTRO.x) / RX, (a.y - CENTRO.y) / RY)
        pol = [V((round(p.x, 4), round(p.y, 4))) for p in pol]
        cheio = []
        for i, p in enumerate(pol):
            if (pol[i - 1] - p).length > 1e-3:
                cheio += denteia(pol[i - 1], p)[:-1]
        saida.append((d, a, cheio))
    return saida


def placa(nome, pol, c, mats):
    """Caco com frente (pagina), fundo e laterais de material quebrado."""
    k, vs, fs, idx = len(pol), [], [], []
    for z, enc in ((0, 0), (-.012, -.006), (-GROSSO * .55, 0), (-GROSSO, 0)):
        for p in pol:
            q = p - c
            r = q * (1 + enc / max(.05, q.length))
            if z < -.05:
                r = r + V((noise.noise(V((p.x * 7, p.y * 7, z * 9))), noise.noise(V((p.y * 7, p.x * 7, 5 + z * 9))))) * .035
            vs.append((r.x, r.y, z))
    fs.append(tuple(range(k)))
    idx.append(0)
    for j in range(3):
        for i in range(k):
            fs.append(((j + 1) * k + i, (j + 1) * k + (i + 1) % k, j * k + (i + 1) % k, j * k + i))
            idx.append(1)
    fs.append(tuple(3 * k + i for i in reversed(range(k))))
    idx.append(1)
    o = malha(nome, vs, fs, mats, False, idx)
    uv = o.data.uv_layers.new(name="UV").data
    for l in o.data.loops:
        v = o.data.vertices[l.vertex_index].co
        uv[l.index].uv = ((v.x + c.x + 4.5) / 9, (v.y + c.y + 2.8) / 5.6)
    o.location = (c.x, c.y, 0)
    return o


def voo(c, d, sorte, leve=1.0):
    """Trajetoria de um caco: devolve funcao tempo -> (posicao, rotacao)."""
    fora = V((c.x - CENTRO.x, c.y - CENTRO.y, 0))
    f = sorte.uniform(.75, 1.3) / (d + .42) * leve
    v = V((fora.x * 1.5 * f + sorte.uniform(-.5, .5), fora.y * 1.35 * f + sorte.uniform(.3, 2.0), sorte.uniform(2.6, 6.2) * f))
    eixo = V([sorte.gauss(0, 1) for _ in range(3)]).normalized()
    giro, abana = sorte.uniform(2.2, 7.5), V([sorte.gauss(0, 1) for _ in range(3)]).normalized()
    casa = V((c.x, c.y, 0))

    def em(t):
        if t < QUEBRA:
            k = 0 if t < INI + d * .05 else .4 * (d < .42) if t < FORTE + d * .06 else 1.0 * (d < 1.02)
            pulso = 1 + .8 * math.exp(-max(0, t - (INI if t < FORTE else FORTE)) * 9)
            k *= pulso
            return casa + V((0, 0, .1 * k * max(0, 1.1 - d))) + fora * .022 * k, Quaternion(abana, .06 * k * (.5 + abs(giro - 4) / 4))
        if t < VOLTA:
            q = max(0, t - QUEBRA - d * .06)
        else:
            q = 1.75 * (1 - suave(VOLTA + (1.1 - d) * .15, FIM - .25 * d, t))
        p = casa + v * q + V((0, -4.6 * q * q, 0))
        return p, Quaternion(eixo, giro * q)
    return em


def chaves(o, em, quadros):
    o.rotation_mode = "QUATERNION"
    ant = None
    for q in quadros:
        p, r = em(q / FPS)[:2]
        if ant and ant.dot(r) < 0:
            r = -r
        ant = r.copy()
        o.location, o.rotation_quaternion = p, r
        o.keyframe_insert("location", frame=q)
        o.keyframe_insert("rotation_quaternion", frame=q)


# ---- besouro
def corpo_em(t):
    """Posicao e rotacao do corpo do besouro."""
    s = suave(SAI, 5.5, t)
    z = -7.5 + 7.6 * s + .55 * suave(5.6, 6.2, t) + .55 * suave(6.9, 7.4, t)
    x = .2 + .28 * math.sin((t - 5) * 2.1) * suave(4.8, 5.6, t)
    y = -.35 + .35 * s + .05 * math.sin(t * 9)
    guina, sobe, rola = .3 * math.sin((t - 5) * 2.1 + .5) * suave(4.8, 5.6, t), .5 - .22 * suave(5.8, 6.2, t) + .3 * suave(6.8, 7.3, t), .1 * math.sin(t * 2.7)
    if t > ACERTO:
        k = 1 - math.exp(-(t - ACERTO) * 14)
        x, y, sobe, rola = x - .35 * k, y + .3 * k, sobe - .6 * k, rola + .4 * k
        q = max(0, t - CAI)
        z, y, sobe = z - .5 * k - 9 * q * q, y - 1.6 * q * q, sobe - 1.1 * q
    return V((x, y, z)), Quaternion((0, 1, 0), guina) @ Quaternion((1, 0, 0), sobe) @ Quaternion((0, 0, 1), rola)


def ossos(quadril, pe, a, b, dobra):
    """Joelho de uma perna de dois ossos (cinematica inversa)."""
    d = pe - quadril
    l = min(d.length, (a + b) * .999)
    d.normalize()
    h = (a * a - b * b + l * l) / (2 * l)
    alto = math.sqrt(max(0, a * a - h * h))
    cima = (dobra - d * dobra.dot(d)).normalized()
    return quadril + d * h + cima * alto, quadril + d * l


def aponta(a, b):
    return (b - a).to_track_quat("Z", "Y")


def besouro(quadros, sorte):
    casca = quitina("casca", (.02, .085, .045), .2, 430)
    cabeca = quitina("cabeca", (.022, .06, .034), .26, 450, 34)
    perna = quitina("perna", (.022, .02, .014), .3, 250, 30, .25)
    garra = quitina("garra", (.03, .012, .007), .16, 260, 12, .25)
    olho, a, b = material("olho", Base_Color=(.035, .006, .003, 1), Roughness=.07, Coat_Weight=1.0, Coat_Roughness=.03, Thin_Film_Thickness=520, Emission_Color=(1, .16, .02, 1), Emission_Strength=.035)
    relevo(a, b, (("poro", 46, .5, .02),))
    pelo, _, _ = material("pelo", Base_Color=(.36, .15, .045, 1), Roughness=.42)

    def dorso(d):
        r = 1 - .1 * math.exp(-(d.x / .07) ** 2) * (d.y > -.2)
        r += .09 * math.exp(-((d.z - .62) / .1) ** 2) + .05 * math.exp(-((abs(d.x) - .52) / .13) ** 2) * max(0, d.y)
        return r + .022 * noise.noise(d * 5)

    def testa(d):
        r = 1 + .17 * math.exp(-((abs(d.x) - .55) / .15) ** 2 - ((d.y - .6) / .3) ** 2) - .1 * math.exp(-(d.x / .22) ** 2) * max(0, d.y)
        return r + .035 * noise.noise(d * 4) + .015 * noise.noise(d * 13)
    asas = lambda d: 1 - .06 * math.exp(-(d.x / .03) ** 2) * (d.y > 0) + .006 * math.cos(d.x * 95) * max(0, d.y)
    partes = [esfera("p", (0, .3, -1.2), (1.72, 1.22, 1.15), casca, dorso, 160, 110), esfera("a", (0, .3, -3.5), (1.85, 1.5, 2.2), casca, asas, 160, 90),
              esfera("h", (0, 0, 0), (.98, .56, .78), cabeca, testa, 140, 100), esfera("l", (0, -.3, .62), (.42, .15, .3), cabeca, testa),
              esfera("v", (0, -.45, -.9), (1.3, .7, 1.2), perna)]
    pelinhos = []
    for s in (-1, 1):
        partes.append(esfera("o", (s * .86, .07, .34), (.34, .37, .36), olho, None, 64, 48))
        partes.append(tubo("s", [(s * .5, .3, .5), (s * .86, .44, .42), (s * 1.12, .26, .16)], [.1, .13, .05], cabeca, rugas=.1))
        partes.append(tubo("q", [(s * .2, -.4, .62), (s * .3, -.52, .84), (s * .19, -.56, 1.02)], [.07, .055, .03], garra))
        ant = [(s * .7, -.06, .66), (s * 1.3, .3, 1.05), (s * 1.72, .5, 1.2), (s * 2.02, .22, 1.42), (s * 2.12, -.04, 1.52)]
        partes.append(tubo("t", ant, [.07, .055, .045, .045, .04], perna, 14))
        for i in range(4):
            partes.append(esfera("c", (s * (2.1 + .05 * i), -.1 - .1 * i, 1.54 + .02 * i), (.15 - .012 * i, .036, .09), garra, None, 24, 16))
        for _ in range(420):
            u, w = sorte.uniform(0, 6.28), sorte.uniform(-.2, .95)
            d = V((math.cos(u) * math.sqrt(1 - w * w), math.sin(u) * math.sqrt(1 - w * w), w))
            if d.y < .35:
                pelinhos.append((V((d.x * .97, d.y * .55, d.z * .77)), d))
        for _ in range(260):
            u = sorte.uniform(-1, 1)
            pelinhos.append((V((s * 1.62 * math.cos(u * .8), .3 + 1.12 * math.sin(u * .9), -.55 + sorte.uniform(-.1, .15))), V((s * .5, .1, .8))))
    partes.append(pelos("pelo", pelinhos, pelo, sorte, .19))
    corpo = junta("corpo", partes)
    chaves(corpo, corpo_em, quadros)
    # mandibulas, com abertura propria
    for s in (-1, 1):
        curva = [(0, 0, 0), (s * .5, .02, .42), (s * .78, .04, 1.0), (s * .62, .02, 1.62), (s * .16, -.02, 2.02)]
        m = [tubo("m", curva, [.27, .25, .2, .13, .02], garra, 28, 16, .72, .05)]
        for c, d, r in (((s * .62, .03, .82), (s * .2, 0, 1.02), .12), ((s * .7, .03, 1.3), (s * .36, 0, 1.42), .085), ((s * .42, .02, .45), (s * .12, 0, .62), .09)):
            c, d = V(c), V(d)
            m.append(tubo("d", [c, (c + d) / 2 + V((0, .03, 0)), d], [r, r * .7, .012], garra, 16, 8, .8))
        mand = junta("mandibula", m)

        def em(t, s=s):
            p, r = corpo_em(t)
            abre = .1 + .42 * suave(5.7, 6.05, t) - .5 * suave(6.45, 6.55, t) + .55 * suave(6.75, 7.2, t) - .2 * suave(ACERTO, ACERTO + .2, t) + .035 * math.sin(t * 13)
            return p + r @ V((s * .42, -.13, .55)), r @ Quaternion((0, 1, 0), s * abre)
        chaves(mand, em, quadros)
    # pernas: quadril preso ao corpo, pe agarrado na borda do buraco
    for s, hq, pe0, chega, a, b, dob in ((-1, (-1.15, -.2, -.7), (-2.62, .55, .06), 4.45, 1.75, 2.0, (-.6, 1, .9)), (1, (1.15, -.2, -.7), (2.95, .75, .06), 4.62, 1.75, 2.0, (.6, 1, .9)),
                                         (-1, (-1.2, -.5, -1.3), (-2.75, -1.6, .06), 4.85, 1.65, 1.75, (-.7, .8, .8)), (1, (1.2, -.5, -1.3), (2.95, -1.65, .06), 5.0, 1.65, 1.75, (.7, .8, .8))):
        femur = junta("femur", [tubo("f", [(0, 0, 0), (0, .05, a * .3), (0, .05, a * .72), (0, 0, a)], [.19, .33, .25, .13], perna, 28, 12, .62, .1), esfera("j", (0, 0, a), (.15, .13, .17), perna, None, 32, 24)])
        esp = [tubo("i", [(0, 0, 0), (0, .05, b * .3), (0, -.03, b * .7), (0, 0, b)], [.12, .13, .18, .22], perna, 26, 12, .55, .12)]
        for i in range(9):
            z = b * (.22 + .085 * i)
            u = -1 if i % 2 else 1
            esp.append(tubo("e", [(u * .1, 0, z), (u * .24, .01, z + .1), (u * .3, .02, z + .24)], [.045, .03, .004], garra, 10, 5))
        pb = [(V((sorte.uniform(-.1, .1), sorte.uniform(-.08, .08), sorte.uniform(.2, b))), V((sorte.gauss(0, 1), sorte.gauss(0, 1), .6))) for _ in range(260)]
        esp.append(pelos("pp", pb, pelo, sorte, .15))
        tibia = junta("tibia", esp)
        tar = [esfera("t", (0, 0, .1 + .15 * i), (.075, .065, .1), perna, None, 20, 14) for i in range(4)]
        for u in (-1, 1):
            tar.append(tubo("g", [(u * .02, 0, .62), (u * .12, .05, .78), (u * .13, -.08, .92)], [.045, .035, .004], garra, 12, 8))
        tarso = junta("tarso", tar)
        cache = {}

        def pose(t, s=s, hq=hq, pe0=pe0, chega=chega, a=a, b=b, dob=dob, cache=cache):
            if t in cache:
                return cache[t]
            p, r = corpo_em(t)
            q = p + r @ V(hq)
            pe = V(pe0) + V((CENTRO.x - .2, 0, 0))
            k, solta = suave(chega - .45, chega, t), suave(ACERTO + .12, CAI + .2, t)
            alvo = (V((pe.x * .45, pe.y * .5, -3.0)) + V((0, 1.0, 1.2)) * math.sin(k * math.pi)).lerp(pe, k)
            alvo = alvo.lerp(p + r @ V((s * 2.2, .9, 1.4)), solta)
            joe, fim = ossos(q, alvo, a, b, V(dob))
            cache[t] = (q, joe, fim, V((s * .75, -.5, -.05)).lerp(r @ V((s * .4, -.6, .8)), solta))
            return cache[t]
        chaves(femur, lambda t, f=pose: (f(t)[0], aponta(f(t)[0], f(t)[1])), quadros)
        chaves(tibia, lambda t, f=pose: (f(t)[1], aponta(f(t)[1], f(t)[2])), quadros)
        chaves(tarso, lambda t, f=pose: (f(t)[2], f(t)[3].to_track_quat("Z", "Y")), quadros)


def flecha(quadros):
    mad, a, b = material("madeira", Base_Color=(.3, .15, .06, 1), Roughness=.45)
    relevo(a, b, (("ruido", 40, .3, .01),))
    aco, _, _ = material("aco", Base_Color=(.6, .62, .65, 1), Metallic=1.0, Roughness=.2)
    pena, _, _ = material("pena", Base_Color=(.5, .04, .025, 1), Roughness=.8)
    p = [tubo("h", [(0, 0, -.25), (0, 0, -1.6), (0, 0, -3)], [.036, .036, .036], mad, 16, 6), tubo("k", [(0, 0, .12), (0, 0, -.1), (0, 0, -.3)], [.003, .1, .042], aco, 4, 4)]
    for i in range(3):
        g = i * 2.094 + .3
        d = V((math.cos(g), math.sin(g), 0))
        p.append(malha("w", [d * .03 + V((0, 0, -2.3)), d * .2 + V((0, 0, -2.55)), d * .2 + V((0, 0, -2.95)), d * .03 + V((0, 0, -2.9))], [(0, 1, 2, 3)], [pena], False))
    o = junta("flecha", p)
    bate = corpo_em(ACERTO)
    ponto = V((.88, .1, .5))
    alvo = bate[0] + bate[1] @ ponto
    sai = V((3.4, -2.2, 12.5))
    r0 = aponta(sai, alvo)
    presa = bate[1].inverted() @ r0

    def em(t):
        if t < ACERTO:
            k = max(-.3, (t - TIRO) / (ACERTO - TIRO))
            return sai.lerp(alvo, k), r0
        c, r = corpo_em(t)
        return c + r @ ponto, r @ presa @ Quaternion((1, 0, 0), .05 * math.sin((t - ACERTO) * 70) * math.exp(-(t - ACERTO) * 9))
    chaves(o, em, quadros)


def tunel():
    m, a, b = material("rocha", Base_Color=(.075, .05, .042, 1), Roughness=.8)
    relevo(a, b, (("ruido", 1.6, .9, .4), ("ruido", 9, .7, .08)))
    vs, fs, nu, nz = [], [], 150, 90
    for j in range(nz + 1):
        z = -.12 - 11 * (j / nz) ** 1.25
        for i in range(nu):
            g = 2 * math.pi * i / nu
            d = V((math.cos(g), math.sin(g), 0))
            r = 1.62 - .62 * (j / nz) ** .55 + .42 * noise.fractal(V((d.x * 1.3, d.y * 1.3, z * .42)), 1.0, 2.1, 5) + .1 * abs(noise.noise(V((d.x * 6, d.y * 6, z * 2))))
            vs.append((CENTRO.x + d.x * r * RX, CENTRO.y + d.y * r * RY, z))
    for j in range(nz):
        for i in range(nu):
            fs.append((j * nu + (i + 1) % nu, j * nu + i, (j + 1) * nu + i, (j + 1) * nu + (i + 1) % nu))
    malha("tunel", vs, fs, [m])
    f, a, b = material("fogo", Base_Color=(0, 0, 0, 1))
    n = no(a, "ShaderNodeTexNoise", Scale=.8, Detail=9.0, Roughness=.65)
    r = no(a, "ShaderNodeValToRGB")
    e = r.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = .4, (.05, .003, .0005, 1), .78, (1, .42, .07, 1)
    e.new(.56).color = (.75, .09, .006, 1)
    c = no(a, "ShaderNodeTexCoord")
    a.links.new(c.outputs["Object"], n.inputs["Vector"])
    a.links.new(n.outputs[0], r.inputs[0])
    a.links.new(r.outputs[0], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 3.2
    malha("fundo", [(-7, -6, -10.6), (7, -6, -10.6), (7, 6, -10.6), (-7, 6, -10.6)], [(0, 1, 2, 3)], [f])


def luz(nome, pos, alvo, tam, forca, cor):
    d = bpy.data.lights.new(nome, "AREA")
    d.size, d.energy, d.color = tam, forca, cor
    o = bpy.data.objects.new(nome, d)
    o.location, o.rotation_mode = pos, "QUATERNION"
    o.rotation_quaternion = (V(alvo) - V(pos)).to_track_quat("-Z", "Y")
    bpy.context.collection.objects.link(o)


def montar(pagina, quadros):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    c = bpy.context.scene
    sorte = random.Random(11)
    c.render.engine = "CYCLES"
    for nome, tipo in (("face", "VALUE"), ("solto", "VALUE"), ("tinta", "COLOR")):
        canal = c.view_layers[0].aovs.add()
        canal.name, canal.type = nome, tipo
    c.view_layers[0].update_render_passes()
    # a face da pagina e cinza neutra: a luz sai no quadro e a tinta (o texto) sai em um canal separado
    frentes = []
    for solto in (0, 1):
        frente, a, b = material("pagina", Base_Color=(.18, .18, .18, 1), Roughness=.42, Specular_IOR_Level=.3)
        img = no(a, "ShaderNodeTexImage", image=bpy.data.images.load(pagina), extension="EXTEND")
        a.links.new(img.outputs[0], no(a, "ShaderNodeOutputAOV", aov_name="tinta").inputs["Color"])
        no(a, "ShaderNodeOutputAOV", aov_name="face").inputs["Value"].default_value = 1
        no(a, "ShaderNodeOutputAOV", aov_name="solto").inputs["Value"].default_value = solto
        frentes.append(frente)
    massa, a2, b2 = material("massa", Base_Color=(.24, .235, .23, 1), Roughness=.9)
    relevo(a2, b2, (("ruido", 14, .8, .05), ("ruido", 60, .6, .012)))
    for i, (d, p, pol) in enumerate(celulas(sorte)):
        o = placa(f"caco{i}", pol, p, [frentes[d < 1.02], massa])
        if d < 1.02:
            chaves(o, voo(p, d, sorte), quadros)
    for i in range(330):
        g, d = sorte.uniform(0, 6.28), sorte.uniform(0, 1) ** .6
        p = V((CENTRO.x + math.cos(g) * d * RX, CENTRO.y + math.sin(g) * d * RY))
        r = .012 + .055 * sorte.random() ** 3
        vs = [V((x, y, z)) * r * sorte.uniform(.6, 1.3) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
        o = malha("pedra", vs, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], [massa], False)
        f = voo(p, d, sorte, sorte.uniform(1.0, 1.9))
        chaves(o, lambda t, f=f: ((lambda q: (q[0] + V((0, 0, -.12 if t < QUEBRA or t > FIM - .3 else 0)), q[1]))(f(t))), quadros)
    tunel()
    besouro(quadros, sorte)
    flecha(quadros)
    luz("principal", (-6, 7, 9), (0, 0, 0), 3, 1000, (1, .96, .9))
    luz("recorte", (7, 3, 5), (0, 0, 0), 2, 420, (.62, .78, 1))
    luz("teto", (0, 9, 3), (0, 0, -1), 6, 260, (.85, .92, 1))
    luz("brasa", (CENTRO.x, -1.2, -7), (CENTRO.x, .3, 0), 3, 1000, (1, .33, .08))
    luz("brasa2", (CENTRO.x + 1.6, 2.2, -3.4), (CENTRO.x, 0, -.5), 1.2, 260, (1, .42, .12))
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.2, .24, .3, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = .35
    c.world = w
    cam = bpy.data.cameras.new("cam")
    cam.angle = 2 * math.atan(4.5 / 13)
    cam.dof.use_dof, cam.dof.focus_distance, cam.dof.aperture_fstop = True, 12.6, .35
    o = bpy.data.objects.new("cam", cam)
    o.location = (0, 0, 13)
    bpy.context.collection.objects.link(o)
    c.camera = o
    return c


def preparar(c, largura, amostras):
    c.render.engine = "CYCLES"
    c.cycles.samples, c.cycles.use_adaptive_sampling, c.cycles.adaptive_threshold = amostras, True, .03
    c.cycles.use_denoising, c.cycles.denoiser = True, "OPENIMAGEDENOISE"
    c.cycles.max_bounces, c.cycles.diffuse_bounces, c.cycles.glossy_bounces = 5, 2, 3
    c.cycles.sample_clamp_indirect = 4
    c.render.resolution_x, c.render.resolution_y, c.render.fps = largura, round(largura * 5.6 / 9), FPS
    c.render.use_motion_blur, c.render.motion_blur_shutter = True, .55
    c.render.use_persistent_data = True
    im = c.render.image_settings
    if hasattr(im, "media_type"):
        im.media_type = "MULTI_LAYER_IMAGE"
    im.file_format, im.color_depth = "OPEN_EXR_MULTILAYER", "16"
    if hasattr(im, "use_exr_interleave"):
        im.use_exr_interleave = True


if __name__ == "__main__":
    pasta, largura, amostras = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    lista = [int(q) for q in sys.argv[4:]]
    cena = montar(f"{pasta}/pagina-guia.png", range(min(lista) - 1, max(lista) + 2))
    preparar(cena, largura, amostras)
    for q in lista:
        cena.frame_set(q)
        cena.render.filepath = f"{pasta}/q-{q:04d}.exr"
        bpy.ops.render.render(write_still=True)
