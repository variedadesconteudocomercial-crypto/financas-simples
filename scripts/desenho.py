"""
desenho.py — banco procedural de ilustrações cartoon originais para vídeos de finanças.

Cada ilustração é MONTADA por combinação: categoria + objeto principal + objetos secundários
+ personagem (cabelo, pele, roupa, humor, acessório, pose) + decoração de fundo + lado da cena.
Isso gera milhares de imagens realmente diferentes. O número da imagem é só uma "semente":
não precisa guardar arquivos, dá para gerar na hora (é o que o desenhos.py faz).

Requer:  pip install pillow

Uso na linha de comando:
    python desenho.py                         # gera POR_CATEGORIA imagens de cada categoria
    python desenho.py --por-categoria 100     # só 100 de cada categoria
    python desenho.py --numero 1234           # uma imagem específica (1 a TOTAL)
    python desenho.py --folha                 # folha de amostras (folha.png)

No código:
    from desenho import gerar_ilustracao, gerar_por_categoria
    gerar_por_categoria("dividas", semente=42).save("teste.png")   # 1080x1080
"""
import argparse
import math
import random
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

LADO = 1080          # imagens quadradas 1080x1080
SS = 2               # supersampling: desenha em 2x e reduz (bordas suaves)
FUNDO = (250, 250, 246)
TINTA = (35, 35, 35)
CHAO_Y = 785         # linha do chão

C = {
    "verde": (61, 163, 87), "verde2": (34, 116, 66), "amarelo": (255, 205, 57),
    "azul": (70, 157, 218), "azul2": (40, 96, 160), "vermelho": (225, 75, 65),
    "laranja": (244, 139, 55), "roxo": (143, 105, 190), "rosa": (238, 130, 165),
    "cinza": (205, 209, 212), "cinza2": (120, 128, 134), "branco": (255, 255, 255),
    "marrom": (140, 90, 55), "bege": (228, 198, 140), "ceu": (205, 232, 248),
    "teal": (38, 166, 154), "porco": (244, 170, 185),
}
PELES = [(242, 190, 151), (224, 172, 128), (191, 128, 91), (141, 94, 66), (98, 66, 48)]
ROUPAS = [C["azul"], C["verde"], C["laranja"], C["roxo"], C["vermelho"], C["rosa"], C["teal"], (230, 170, 40)]
CABELOS = [(65, 43, 32), (30, 25, 25), (120, 70, 35), (205, 165, 70), (150, 60, 40)]
GRISALHO = (200, 200, 200)

CATEGORIAS = [
    "dinheiro", "investimentos", "dividas", "riqueza", "economia",
    "planejamento", "trabalho", "consumo", "metas", "educacao_financeira",
    "aposentadoria", "impostos", "imoveis", "digital", "emergencia", "familia",
]
POR_CATEGORIA = 500
TOTAL = len(CATEGORIAS) * POR_CATEGORIA


def W(k, s):
    return max(2, int(round(k * s)))


@lru_cache(maxsize=None)
def fonte(tamanho):
    for nome in ("DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(nome, tamanho)
        except OSError:
            pass
    return None


class Pincel:
    """Desenha em coordenadas de 1080x1080 (internamente em 2x para suavizar as bordas)."""

    def __init__(self):
        self.img = Image.new("RGB", (LADO * SS, LADO * SS), FUNDO)
        self.d = ImageDraw.Draw(self.img)

    def _b(self, box):
        return [v * SS for v in box]

    def _pts(self, pts):
        return [(a * SS, b * SS) for a, b in pts]

    def elipse(self, box, fill=None, w=6, bc=TINTA):
        self.d.ellipse(self._b(box), fill=fill, outline=bc if w else None, width=max(1, int(w * SS)))

    def ret(self, box, fill=None, w=6, r=0, bc=TINTA):
        x0, y0, x1, y1 = box
        kw = dict(fill=fill, outline=bc if w else None, width=max(1, int(w * SS)))
        if r:
            r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
            self.d.rounded_rectangle(self._b(box), radius=r * SS, **kw)
        else:
            self.d.rectangle(self._b(box), **kw)

    def pol(self, pts, fill=None, w=5, bc=TINTA):
        P = self._pts(pts)
        if fill is not None:
            self.d.polygon(P, fill=fill)
        if w:
            self.d.line(P + [P[0]], fill=bc, width=int(w * SS), joint="curve")

    def lin(self, pts, w=8, cor=TINTA, pontas=True):
        P = self._pts(pts)
        self.d.line(P, fill=cor, width=int(w * SS), joint="curve")
        if pontas and w >= 4:
            r = w * SS / 2
            for a, b in (P[0], P[-1]):
                self.d.ellipse((a - r, b - r, a + r, b + r), fill=cor)

    def arco(self, box, a0, a1, w=5, cor=TINTA):
        self.d.arc(self._b(box), a0, a1, fill=cor, width=max(1, int(w * SS)))

    def fatia(self, box, a0, a1, fill=None, w=5, bc=TINTA):
        self.d.pieslice(self._b(box), a0, a1, fill=fill, outline=bc if w else None, width=max(1, int(w * SS)))

    def txt(self, x, y, texto, tam, cor=TINTA, borda=0):
        f = fonte(max(8, int(tam * SS)))
        if f is None:
            return
        self.d.text((x * SS, y * SS), texto, font=f, fill=cor, anchor="mm",
                    stroke_width=int(borda * SS), stroke_fill=TINTA)

    def final(self):
        return self.img.resize((LADO, LADO), Image.LANCZOS)


# ---------- formas compostas (nuvem, coração...) sem costuras internas ----------
def _desenha(p, f, fill, w, bc):
    if f[0] == "e":
        p.elipse(f[1], fill, w, bc)
    elif f[0] == "r":
        p.ret(f[1], fill, w, f[2], bc)
    else:
        p.pol(f[1], fill, w, bc)


def _encolhe(f, w):
    if f[0] in ("e", "r"):
        x0, y0, x1, y1 = f[1]
        b = (x0 + w, y0 + w, x1 - w, y1 - w)
        return ("e", b) if f[0] == "e" else ("r", b, max(0, f[2] - w))
    pts = f[1]
    cx = sum(a for a, _ in pts) / len(pts)
    cy = sum(b for _, b in pts) / len(pts)
    return ("p", [(cx + (a - cx) * 0.93, cy + (b - cy) * 0.93) for a, b in pts])


def blob(p, formas, fill, w=5, bc=TINTA):
    for f in formas:
        _desenha(p, f, fill, w, bc)
    for f in formas:
        _desenha(p, _encolhe(f, w), fill, 0, bc)


# =====================================================================
#  PERSONAGEM
# =====================================================================
def variante_personagem(r, cfg=None, dir=1):
    cfg = cfg or {}
    idoso = cfg.get("idoso", False)
    estilos = ["curto", "curto", "longo", "coque", "cacheado", "careca", "bone"]
    if idoso:
        estilos = ["curto", "careca", "coque", "longo"]
    return dict(
        pele=r.choice(PELES),
        roupa=r.choice(ROUPAS),
        cabelo=GRISALHO if idoso else r.choice(CABELOS),
        estilo=r.choice(estilos),
        humor=r.choice(cfg.get("humores", ["feliz"])),
        acc=r.choice(cfg.get("acc", [None])),
        pose=r.choice(cfg.get("poses", ["baixo", "apontar"])),
        cor_bone=r.choice([C["vermelho"], C["azul2"], C["verde2"], C["laranja"]]),
        dir=dir,
    )


def _bracos(p, x, y, s, pose, d, pele, roupa):
    oe, od = (x - 43 * s, y + 68 * s), (x + 43 * s, y + 68 * s)
    baixo_e = [oe, (x - 74 * s, y + 126 * s)]
    baixo_d = [od, (x + 74 * s, y + 126 * s)]
    cima_e = [oe, (x - 86 * s, y + 22 * s), (x - 80 * s, y - 32 * s)]
    cima_d = [od, (x + 86 * s, y + 22 * s), (x + 80 * s, y - 32 * s)]
    if pose == "baixo":
        e, dd = baixo_e, baixo_d
    elif pose == "cima":
        e, dd = baixo_e, cima_d
    elif pose == "duplo":
        e, dd = cima_e, cima_d
    elif pose == "cabeca":
        e, dd = baixo_e, [od, (x + 80 * s, y + 30 * s), (x + 34 * s, y - 14 * s)]
    else:  # apontar para o lado do objeto
        longo = [(x + d * 43 * s, y + 68 * s), (x + d * 118 * s, y + 52 * s)]
        if d >= 0:
            e, dd = baixo_e, longo
        else:
            e, dd = longo, baixo_d
    for br in (e, dd):
        p.lin(br, W(12, s), TINTA)
        hx, hy = br[-1]
        p.elipse((hx - 10 * s, hy - 10 * s, hx + 10 * s, hy + 10 * s), pele, W(3, s))


def personagem(p, x, y, s, v):
    """(x, y) = centro da cabeça. Altura total ~ 254*s; os pés ficam em y + 202*s."""
    pele, roupa, cab, estilo = v["pele"], v["roupa"], v["cabelo"], v["estilo"]
    humor, acc = v["humor"], v["acc"]
    p.elipse((x - 75 * s, y + 188 * s, x + 75 * s, y + 214 * s), (228, 228, 218), 0)  # sombra
    if estilo == "longo":
        p.ret((x - 53 * s, y - 34 * s, x + 53 * s, y + 80 * s), cab, W(5, s), int(26 * s))
    # pernas e sapatos
    p.lin([(x - 24 * s, y + 130 * s), (x - 32 * s, y + 192 * s)], W(13, s))
    p.lin([(x + 24 * s, y + 130 * s), (x + 32 * s, y + 192 * s)], W(13, s))
    p.elipse((x - 60 * s, y + 182 * s, x - 18 * s, y + 204 * s), TINTA, 0)
    p.elipse((x + 18 * s, y + 182 * s, x + 60 * s, y + 204 * s), TINTA, 0)
    # tronco
    p.ret((x - 48 * s, y + 48 * s, x + 48 * s, y + 145 * s), roupa, W(6, s), int(18 * s))
    if acc == "gravata":
        p.pol([(x - 11 * s, y + 52 * s), (x + 11 * s, y + 52 * s), (x, y + 100 * s)], C["vermelho"], W(3, s))
    _bracos(p, x, y, s, v["pose"], v["dir"], pele, roupa)
    # cabeça
    p.elipse((x - 47 * s, y - 48 * s, x + 47 * s, y + 48 * s), pele, W(6, s))
    if estilo in ("curto", "longo", "coque", "cacheado"):
        if estilo == "cacheado":
            for k in range(6):
                ang = math.radians(195 + k * 30)
                cx, cy = x + math.cos(ang) * 44 * s, y - 14 * s + math.sin(ang) * 40 * s
                p.elipse((cx - 14 * s, cy - 14 * s, cx + 14 * s, cy + 14 * s), cab, W(3, s))
        if estilo == "coque":
            p.elipse((x - 17 * s, y - 80 * s, x + 17 * s, y - 48 * s), cab, W(4, s))
        p.fatia((x - 50 * s, y - 58 * s, x + 50 * s, y + 22 * s), 180, 360, cab, W(4, s))
    elif estilo == "bone":
        p.fatia((x - 50 * s, y - 58 * s, x + 50 * s, y + 22 * s), 180, 360, v["cor_bone"], W(4, s))
        p.pol([(x + 8 * s, y - 20 * s), (x + 66 * s, y - 14 * s), (x + 66 * s, y - 5 * s), (x + 8 * s, y - 10 * s)],
              v["cor_bone"], W(3, s))
    # olhos
    for ex in (-17, 17):
        p.elipse((x + ex * s - 6 * s, y - 8 * s, x + ex * s + 6 * s, y + 6 * s), TINTA, 0)
    # sobrancelhas e boca
    if humor == "feliz":
        p.arco((x - 19 * s, y + 3 * s, x + 19 * s, y + 31 * s), 10, 170, W(4, s))
    elif humor == "animado":
        p.fatia((x - 21 * s, y + 5 * s, x + 21 * s, y + 38 * s), 0, 180, (150, 50, 45), W(3, s))
        p.lin([(x - 26 * s, y - 24 * s), (x - 10 * s, y - 28 * s)], W(4, s), pontas=False)
        p.lin([(x + 10 * s, y - 28 * s), (x + 26 * s, y - 24 * s)], W(4, s), pontas=False)
    elif humor == "preocupado":
        p.arco((x - 17 * s, y + 16 * s, x + 17 * s, y + 38 * s), 190, 350, W(4, s))
        p.lin([(x - 27 * s, y - 15 * s), (x - 9 * s, y - 24 * s)], W(4, s), pontas=False)
        p.lin([(x + 9 * s, y - 24 * s), (x + 27 * s, y - 15 * s)], W(4, s), pontas=False)
        p.elipse((x + 49 * s, y - 34 * s, x + 61 * s, y - 14 * s), C["azul"], W(2, s))
    elif humor == "surpreso":
        p.elipse((x - 8 * s, y + 14 * s, x + 8 * s, y + 33 * s), (150, 50, 45), W(3, s))
        p.lin([(x - 26 * s, y - 28 * s), (x - 9 * s, y - 31 * s)], W(4, s), pontas=False)
        p.lin([(x + 9 * s, y - 31 * s), (x + 26 * s, y - 28 * s)], W(4, s), pontas=False)
    else:  # pensativo
        p.lin([(x - 11 * s, y + 22 * s), (x + 12 * s, y + 19 * s)], W(4, s))
        p.lin([(x - 27 * s, y - 25 * s), (x - 9 * s, y - 29 * s)], W(4, s), pontas=False)
        p.lin([(x + 9 * s, y - 19 * s), (x + 27 * s, y - 19 * s)], W(4, s), pontas=False)
    if acc == "oculos":
        for ex in (-17, 17):
            p.elipse((x + ex * s - 16 * s, y - 16 * s, x + ex * s + 16 * s, y + 14 * s), None, W(3, s))
        p.lin([(x - 2 * s, y - 3 * s), (x + 2 * s, y - 3 * s)], W(3, s), pontas=False)


# =====================================================================
#  OBJETOS (origem: centro da base nos objetos de chão; centro nos objetos "ar")
# =====================================================================
def moeda(p, x, y, s, r=None):
    rr = 34 * s
    p.elipse((x - rr, y - rr, x + rr, y + rr), C["amarelo"], W(5, s))
    p.elipse((x - rr * .68, y - rr * .68, x + rr * .68, y + rr * .68), None, W(2, s), (200, 150, 20))
    p.txt(x, y + 1 * s, "$", 40 * s, C["verde2"])


def pilha_moedas(p, x, y, s, r):
    for i in range(r.randint(3, 6)):
        yy = y - 13 * s - i * 20 * s
        p.elipse((x - 44 * s, yy - 13 * s, x + 44 * s, yy + 13 * s), C["amarelo"], W(4, s))
        p.arco((x - 44 * s, yy - 13 * s, x + 44 * s, yy + 13 * s), 0, 180, W(3, s))


def notas(p, x, y, s, r):
    n = r.randint(2, 4)
    for i in range(n):
        xx, yy = x - 75 * s + i * 14 * s, y - 68 * s - i * 16 * s
        p.ret((xx, yy, xx + 150 * s, yy + 68 * s), C["verde"], W(4, s), int(7 * s))
        p.elipse((xx + 55 * s, yy + 10 * s, xx + 95 * s, yy + 58 * s), C["amarelo"], W(3, s))
        p.txt(xx + 75 * s, yy + 35 * s, "$", 34 * s, C["verde2"])


def cofre(p, x, y, s, r):
    cor = r.choice([C["verde"], C["azul"], C["roxo"], C["cinza2"]])
    cy = y - 92 * s
    p.ret((x - 80 * s, y - 8 * s, x - 48 * s, y), TINTA, 0)
    p.ret((x + 48 * s, y - 8 * s, x + 80 * s, y), TINTA, 0)
    p.ret((x - 100 * s, cy - 90 * s, x + 100 * s, cy + 88 * s), cor, W(7, s), int(20 * s))
    p.elipse((x - 48 * s, cy - 48 * s, x + 48 * s, cy + 48 * s), C["cinza"], W(6, s))
    p.elipse((x - 14 * s, cy - 14 * s, x + 14 * s, cy + 14 * s), TINTA, 0)
    p.lin([(x, cy), (x + 26 * s, cy - 30 * s)], W(6, s))


def porquinho(p, x, y, s, r):
    cy = y - 45 * s
    p.ret((x - 62 * s, cy + 38 * s, x - 34 * s, y), C["porco"], W(5, s), int(6 * s))
    p.ret((x + 28 * s, cy + 38 * s, x + 56 * s, y), C["porco"], W(5, s), int(6 * s))
    p.arco((x - 122 * s, cy - 30 * s, x - 82 * s, cy + 10 * s), 90, 330, W(5, s))
    p.elipse((x - 92 * s, cy - 52 * s, x + 88 * s, cy + 52 * s), C["porco"], W(6, s))
    p.pol([(x + 8 * s, cy - 46 * s), (x + 28 * s, cy - 88 * s), (x + 50 * s, cy - 40 * s)], C["porco"], W(5, s))
    p.elipse((x + 58 * s, cy - 20 * s, x + 112 * s, cy + 26 * s), (236, 140, 160), W(5, s))
    p.elipse((x + 74 * s, cy - 4 * s, x + 82 * s, cy + 6 * s), TINTA, 0)
    p.elipse((x + 92 * s, cy - 4 * s, x + 100 * s, cy + 6 * s), TINTA, 0)
    p.elipse((x + 44 * s, cy - 26 * s, x + 56 * s, cy - 14 * s), TINTA, 0)
    p.lin([(x - 30 * s, cy - 52 * s), (x + 18 * s, cy - 52 * s)], W(8, s))


def saco_dinheiro(p, x, y, s, r):
    cy = y - 70 * s
    p.elipse((x - 72 * s, cy - 60 * s, x + 72 * s, cy + 70 * s), C["bege"], W(6, s))
    p.pol([(x - 28 * s, cy - 50 * s), (x - 42 * s, cy - 104 * s), (x + 42 * s, cy - 104 * s), (x + 28 * s, cy - 50 * s)],
          C["bege"], W(5, s))
    p.lin([(x - 34 * s, cy - 62 * s), (x + 34 * s, cy - 62 * s)], W(9, s), C["vermelho"])
    p.txt(x, cy + 12 * s, "$", 76 * s, C["verde2"], 1)


def carteira(p, x, y, s, r):
    p.ret((x - 70 * s, y - 150 * s, x + 60 * s, y - 80 * s), C["verde"], W(5, s), int(6 * s))
    p.ret((x - 95 * s, y - 115 * s, x + 95 * s, y), C["marrom"], W(7, s), int(16 * s))
    p.ret((x + 30 * s, y - 80 * s, x + 95 * s, y - 38 * s), (165, 110, 70), W(5, s), int(10 * s))
    p.elipse((x + 52 * s, y - 68 * s, x + 72 * s, y - 48 * s), C["amarelo"], W(4, s))


def jarra_moedas(p, x, y, s, r):
    p.ret((x - 70 * s, y - 180 * s, x + 70 * s, y), (228, 242, 250), W(6, s), int(22 * s))
    for i in range(r.randint(3, 6)):
        yy = y - 16 * s - i * 17 * s
        p.elipse((x - 50 * s, yy - 12 * s, x + 50 * s, yy + 12 * s), C["amarelo"], W(3, s))
    p.ret((x - 52 * s, y - 208 * s, x + 52 * s, y - 178 * s), C["vermelho"], W(5, s), int(6 * s))
    p.ret((x - 32 * s, y - 158 * s, x + 32 * s, y - 124 * s), C["branco"], W(3, s), int(5 * s))
    p.txt(x, y - 141 * s, "$", 28 * s, C["verde2"])


def _grafico(p, x, y, s, r, alta):
    cy = y - 150 * s
    p.lin([(x - 90 * s, cy + 120 * s), (x - 115 * s, y)], W(7, s))
    p.lin([(x + 90 * s, cy + 120 * s), (x + 115 * s, y)], W(7, s))
    p.ret((x - 170 * s, cy - 120 * s, x + 170 * s, cy + 120 * s), C["branco"], W(6, s), int(8 * s))
    hs = [50, 85, 115, 150] if alta else [150, 115, 85, 50]
    for i, h in enumerate(hs):
        xx = x - 135 * s + i * 72 * s
        p.ret((xx, cy + 95 * s - h * .75 * s, xx + 44 * s, cy + 95 * s), C["verde"] if alta else C["vermelho"], W(4, s))
    if alta:
        p.lin([(x - 140 * s, cy - 10 * s), (x - 40 * s, cy - 45 * s), (x + 20 * s, cy - 25 * s), (x + 118 * s, cy - 88 * s)],
              W(7, s), C["verde2"])
        p.pol([(x + 136 * s, cy - 100 * s), (x + 92 * s, cy - 94 * s), (x + 124 * s, cy - 62 * s)], C["verde2"], W(2, s), C["verde2"])
    else:
        p.lin([(x - 140 * s, cy - 92 * s), (x - 40 * s, cy - 55 * s), (x + 20 * s, cy - 72 * s), (x + 118 * s, cy - 12 * s)],
              W(7, s), C["vermelho"])
        p.pol([(x + 138 * s, cy + 2 * s), (x + 94 * s, cy - 6 * s), (x + 124 * s, cy - 38 * s)], C["vermelho"], W(2, s), C["vermelho"])


def grafico_alta(p, x, y, s, r):
    _grafico(p, x, y, s, r, True)


def grafico_baixa(p, x, y, s, r):
    _grafico(p, x, y, s, r, False)


def lupa(p, x, y, s, r):
    cx, cy = x - 25 * s, y - 170 * s
    p.lin([(cx + 55 * s, cy + 55 * s), (x + 88 * s, y - 28 * s)], W(22, s), C["marrom"])
    p.elipse((cx - 78 * s, cy - 78 * s, cx + 78 * s, cy + 78 * s), C["ceu"], W(10, s))
    p.txt(cx, cy + 2 * s, "$", 90 * s, C["verde2"])


def planta_dinheiro(p, x, y, s, r):
    p.lin([(x, y - 80 * s), (x, y - 235 * s)], W(10, s), C["verde2"])
    p.elipse((x - 100 * s, y - 188 * s, x - 6 * s, y - 140 * s), C["verde"], W(4, s))
    p.elipse((x + 6 * s, y - 208 * s, x + 100 * s, y - 160 * s), C["verde"], W(4, s))
    p.elipse((x - 48 * s, y - 285 * s, x + 48 * s, y - 232 * s), C["verde"], W(4, s))
    p.pol([(x - 56 * s, y - 80 * s), (x + 56 * s, y - 80 * s), (x + 42 * s, y), (x - 42 * s, y)], C["laranja"], W(6, s))
    moeda(p, x - 70 * s, y - 118 * s, s * .5)
    moeda(p, x + 78 * s, y - 132 * s, s * .5)
    moeda(p, x, y - 300 * s, s * .5)


def fatura(p, x, y, s, r):
    top = y - 300 * s
    pts = [(x - 85 * s, top), (x + 85 * s, top), (x + 85 * s, y)]
    n = 8
    for i in range(1, n + 1):
        pts.append((x + 85 * s - i * 170 * s / n, y if i % 2 == 0 else y - 16 * s))
    p.pol(pts, C["branco"], W(5, s))
    p.ret((x - 85 * s, top, x + 85 * s, top + 46 * s), C["vermelho"], W(5, s))
    p.txt(x, top + 24 * s, "FATURA", 26 * s, C["branco"])
    for i in range(5):
        yy = top + 78 * s + i * 30 * s
        p.lin([(x - 60 * s, yy), (x + (30 if i % 2 else 58) * s, yy)], W(4, s), C["cinza"])
    p.txt(x + 20 * s, y - 52 * s, "R$", 44 * s, C["vermelho"])


def cartao(p, x, y, s, r):
    cor = r.choice([C["azul2"], C["roxo"], C["vermelho"], C["teal"]])
    p.ret((x - 105 * s, y - 190 * s, x + 145 * s, y - 38 * s), C["cinza2"], W(5, s), int(16 * s))
    p.ret((x - 140 * s, y - 165 * s, x + 110 * s, y - 10 * s), cor, W(6, s), int(16 * s))
    p.ret((x - 140 * s, y - 138 * s, x + 110 * s, y - 112 * s), TINTA, 0)
    p.ret((x - 112 * s, y - 96 * s, x - 70 * s, y - 62 * s), C["amarelo"], W(3, s), int(5 * s))
    p.lin([(x - 112 * s, y - 38 * s), (x + 10 * s, y - 38 * s)], W(5, s), C["branco"])
    p.elipse((x + 40 * s, y - 62 * s, x + 80 * s, y - 22 * s), C["vermelho"], W(3, s), C["branco"])
    p.elipse((x + 62 * s, y - 62 * s, x + 102 * s, y - 22 * s), C["amarelo"], W(3, s), C["branco"])


def nuvem_chuva(p, x, y, s, r):
    formas = [("e", (x - 92 * s, y - 34 * s, x - 14 * s, y + 38 * s)),
              ("e", (x - 52 * s, y - 70 * s, x + 44 * s, y + 20 * s)),
              ("e", (x + 6 * s, y - 38 * s, x + 90 * s, y + 38 * s)),
              ("r", (x - 70 * s, y - 6 * s, x + 70 * s, y + 38 * s), int(20 * s))]
    blob(p, formas, (205, 214, 224), W(5, s))
    for i in range(4):
        xx = x - 52 * s + i * 34 * s
        p.lin([(xx, y + 58 * s), (xx - 10 * s, y + 90 * s)], W(5, s), C["azul"])


def calculadora(p, x, y, s, r):
    p.ret((x - 85 * s, y - 220 * s, x + 85 * s, y), C["azul2"], W(6, s), int(14 * s))
    p.ret((x - 66 * s, y - 202 * s, x + 66 * s, y - 160 * s), (200, 235, 200), W(4, s), int(5 * s))
    for i in range(4):
        for j in range(3):
            bx, by = x - 62 * s + j * 43 * s, y - 142 * s + i * 34 * s
            p.ret((bx, by, bx + 36 * s, by + 27 * s), C["amarelo"] if j == 2 else C["cinza"], W(3, s), int(5 * s))


def lista_checks(p, x, y, s, r):
    p.ret((x - 100 * s, y - 270 * s, x + 100 * s, y), C["marrom"], W(6, s), int(12 * s))
    p.ret((x - 82 * s, y - 245 * s, x + 82 * s, y - 18 * s), C["branco"], W(4, s), int(4 * s))
    p.ret((x - 34 * s, y - 288 * s, x + 34 * s, y - 250 * s), C["cinza2"], W(5, s), int(8 * s))
    for i in range(3):
        yy = y - 200 * s + i * 62 * s
        p.ret((x - 66 * s, yy - 16 * s, x - 34 * s, yy + 16 * s), None, W(4, s))
        p.lin([(x - 18 * s, yy), (x + 62 * s, yy)], W(5, s), C["cinza"])
        if i < 2 or r.random() < .5:
            p.lin([(x - 62 * s, yy), (x - 52 * s, yy + 10 * s), (x - 34 * s, yy - 14 * s)], W(6, s), C["verde"])


def calendario(p, x, y, s, r):
    p.ret((x - 110 * s, y - 230 * s, x + 110 * s, y), C["branco"], W(6, s), int(10 * s))
    p.ret((x - 110 * s, y - 230 * s, x + 110 * s, y - 178 * s), C["vermelho"], W(6, s), int(10 * s))
    for dx in (-60, 60):
        p.lin([(x + dx * s, y - 246 * s), (x + dx * s, y - 212 * s)], W(9, s))
    destaque = r.randint(0, 11)
    for i in range(3):
        for j in range(4):
            cx, cy = x - 75 * s + j * 50 * s, y - 135 * s + i * 50 * s
            if i * 4 + j == destaque:
                p.elipse((cx - 21 * s, cy - 21 * s, cx + 21 * s, cy + 21 * s), C["amarelo"], W(4, s))
            else:
                p.ret((cx - 15 * s, cy - 15 * s, cx + 15 * s, cy + 15 * s), (225, 225, 220), 0, int(4 * s))


def caderno(p, x, y, s, r):
    p.ret((x - 95 * s, y - 240 * s, x + 95 * s, y), C["laranja"], W(6, s), int(10 * s))
    p.ret((x - 80 * s, y - 224 * s, x + 85 * s, y - 14 * s), C["branco"], W(4, s), int(4 * s))
    for i in range(6):
        p.elipse((x - 106 * s, y - 222 * s + i * 36 * s, x - 86 * s, y - 202 * s + i * 36 * s), C["cinza"], W(3, s))
    for i in range(5):
        yy = y - 185 * s + i * 36 * s
        p.lin([(x - 58 * s, yy), (x + (50 if i % 2 else 66) * s, yy)], W(4, s), C["cinza"])
    p.lin([(x + 34 * s, y - 130 * s), (x + 118 * s, y - 214 * s)], W(15, s), C["amarelo"])
    p.pol([(x + 22 * s, y - 118 * s), (x + 36 * s, y - 138 * s), (x + 46 * s, y - 126 * s)], C["bege"], W(3, s))


def relogio(p, x, y, s, r):
    p.elipse((x - 80 * s, y - 80 * s, x + 80 * s, y + 80 * s), C["branco"], W(8, s))
    for k in range(12):
        a = math.radians(k * 30)
        p.lin([(x + math.sin(a) * 62 * s, y - math.cos(a) * 62 * s), (x + math.sin(a) * 72 * s, y - math.cos(a) * 72 * s)],
              W(4, s), pontas=False)
    h, m = math.radians(r.randint(0, 11) * 30), math.radians(r.randint(0, 11) * 30)
    p.lin([(x, y), (x + math.sin(h) * 38 * s, y - math.cos(h) * 38 * s)], W(8, s))
    p.lin([(x, y), (x + math.sin(m) * 58 * s, y - math.cos(m) * 58 * s)], W(5, s))
    p.elipse((x - 6 * s, y - 6 * s, x + 6 * s, y + 6 * s), TINTA, 0)


def mesa_notebook(p, x, y, s, r):
    p.ret((x - 140 * s, y - 96 * s, x - 118 * s, y), C["marrom"], W(5, s))
    p.ret((x + 118 * s, y - 96 * s, x + 140 * s, y), C["marrom"], W(5, s))
    p.ret((x - 160 * s, y - 120 * s, x + 160 * s, y - 96 * s), C["marrom"], W(6, s))
    p.ret((x - 75 * s, y - 218 * s, x + 75 * s, y - 126 * s), C["azul2"], W(6, s), int(8 * s))
    p.ret((x - 62 * s, y - 206 * s, x + 62 * s, y - 138 * s), (200, 230, 245), W(3, s))
    p.lin([(x - 44 * s, y - 154 * s), (x - 14 * s, y - 174 * s), (x + 10 * s, y - 164 * s), (x + 46 * s, y - 194 * s)],
          W(5, s), C["verde"])
    p.pol([(x - 98 * s, y - 120 * s), (x + 98 * s, y - 120 * s), (x + 82 * s, y - 130 * s), (x - 82 * s, y - 130 * s)],
          C["cinza"], W(4, s))
    p.ret((x + 108 * s, y - 154 * s, x + 138 * s, y - 120 * s), C["branco"], W(4, s), int(5 * s))


def predio(p, x, y, s, r):
    cor = r.choice([C["azul"], C["cinza2"], C["roxo"], C["teal"]])
    p.ret((x - 90 * s, y - 300 * s, x + 90 * s, y), cor, W(6, s))
    for i in range(5):
        for j in range(3):
            wx, wy = x - 68 * s + j * 50 * s, y - 280 * s + i * 46 * s
            if i == 4 and j == 1:
                continue
            p.ret((wx, wy, wx + 36 * s, wy + 30 * s), C["amarelo"] if r.random() < .5 else (230, 242, 250), W(3, s))
    p.ret((x - 24 * s, y - 62 * s, x + 24 * s, y), C["marrom"], W(4, s))


def sacola(p, x, y, s, r):
    cor = r.choice([C["rosa"], C["laranja"], C["roxo"], C["teal"]])
    p.arco((x - 45 * s, y - 232 * s, x + 45 * s, y - 130 * s), 180, 360, W(9, s))
    p.pol([(x - 80 * s, y - 170 * s), (x + 80 * s, y - 170 * s), (x + 92 * s, y), (x - 92 * s, y)], cor, W(6, s))
    p.txt(x, y - 85 * s, "$", 76 * s, C["branco"], 1)


def etiqueta(p, x, y, s, r):
    p.pol([(x - 90 * s, y - 40 * s), (x + 30 * s, y - 40 * s), (x + 95 * s, y), (x + 30 * s, y + 40 * s), (x - 90 * s, y + 40 * s)],
          C["amarelo"], W(5, s))
    p.elipse((x + 42 * s, y - 10 * s, x + 62 * s, y + 10 * s), FUNDO, W(4, s))
    p.txt(x - 26 * s, y + 2 * s, "%", 50 * s, C["vermelho"], 1)


def alvo(p, x, y, s, r):
    cy = y - 185 * s
    p.lin([(x - 60 * s, cy + 120 * s), (x - 100 * s, y)], W(8, s))
    p.lin([(x + 60 * s, cy + 120 * s), (x + 100 * s, y)], W(8, s))
    for rad, cor in zip((132, 102, 72, 42, 15), (C["vermelho"], C["branco"], C["vermelho"], C["branco"], C["vermelho"])):
        p.elipse((x - rad * s, cy - rad * s, x + rad * s, cy + rad * s), cor, W(4, s))
    p.lin([(x, cy), (x + 100 * s, cy - 110 * s)], W(7, s), C["cinza2"])
    p.pol([(x + 86 * s, cy - 98 * s), (x + 126 * s, cy - 98 * s), (x + 104 * s, cy - 128 * s)], C["verde"], W(3, s))


def bandeira(p, x, y, s, r):
    p.elipse((x - 170 * s, y - 60 * s, x + 170 * s, y + 60 * s), C["verde"], W(6, s))
    p.lin([(x - 20 * s, y - 45 * s), (x - 20 * s, y - 300 * s)], W(9, s))
    p.pol([(x - 20 * s, y - 300 * s), (x + 98 * s, y - 264 * s), (x - 20 * s, y - 228 * s)], C["vermelho"], W(5, s))


def escola(p, x, y, s, r):
    p.ret((x - 130 * s, y - 140 * s, x + 130 * s, y), C["bege"], W(6, s))
    p.pol([(x - 150 * s, y - 140 * s), (x, y - 220 * s), (x + 150 * s, y - 140 * s)], C["vermelho"], W(6, s))
    p.ret((x - 62 * s, y - 128 * s, x + 62 * s, y - 94 * s), C["azul"], W(4, s))
    p.txt(x, y - 111 * s, "ABC", 28 * s, C["branco"])
    p.ret((x - 24 * s, y - 72 * s, x + 24 * s, y), C["marrom"], W(4, s))
    for dx in (-100, 70):
        p.ret((x + dx * s, y - 80 * s, x + (dx + 36) * s, y - 40 * s), C["ceu"], W(3, s))


def livro(p, x, y, s, r):
    cores = r.sample([C["azul"], C["vermelho"], C["verde"], C["laranja"], C["roxo"]], 3)
    for i, cor in enumerate(cores):
        yy = y - i * 44 * s
        xx = x + r.randint(-14, 14) * s
        p.ret((xx - 100 * s, yy - 42 * s, xx + 100 * s, yy), cor, W(5, s), int(6 * s))
        p.lin([(xx - 80 * s, yy - 21 * s), (xx + 60 * s, yy - 21 * s)], W(4, s), C["branco"])


def lampada(p, x, y, s, r):
    for deg in (200, 235, 270, 305, 340):
        a = math.radians(deg)
        p.lin([(x + math.cos(a) * 64 * s, y - 26 * s + math.sin(a) * 64 * s),
               (x + math.cos(a) * 92 * s, y - 26 * s + math.sin(a) * 92 * s)], W(6, s), C["amarelo"])
    p.elipse((x - 46 * s, y - 72 * s, x + 46 * s, y + 20 * s), C["amarelo"], W(6, s))
    p.ret((x - 22 * s, y + 20 * s, x + 22 * s, y + 52 * s), C["cinza"], W(5, s), int(5 * s))


def cadeira_praia(p, x, y, s, r):
    cy = y - 235 * s
    p.lin([(x + 50 * s, cy), (x + 50 * s, y)], W(9, s), C["marrom"])
    p.fatia((x - 85 * s, cy - 95 * s, x + 185 * s, cy + 95 * s), 180, 360, C["vermelho"], W(6, s))
    for a0, a1 in ((210, 240), (270, 300), (330, 359)):
        p.fatia((x - 85 * s, cy - 95 * s, x + 185 * s, cy + 95 * s), a0, a1, C["branco"], 0)
    p.arco((x - 85 * s, cy - 95 * s, x + 185 * s, cy + 95 * s), 180, 360, W(6, s))
    p.lin([(x - 85 * s, cy), (x + 185 * s, cy)], W(6, s))
    p.pol([(x - 120 * s, y - 70 * s), (x - 80 * s, y - 150 * s), (x - 58 * s, y - 140 * s), (x - 88 * s, y - 70 * s)], C["azul"], W(4, s))
    p.ret((x - 120 * s, y - 70 * s, x - 20 * s, y - 54 * s), C["azul"], W(4, s))
    p.lin([(x - 108 * s, y - 54 * s), (x - 124 * s, y)], W(6, s))
    p.lin([(x - 30 * s, y - 54 * s), (x - 20 * s, y)], W(6, s))


def formulario(p, x, y, s, r):
    p.ret((x - 80 * s, y - 266 * s, x + 100 * s, y - 14 * s), C["cinza"], W(5, s), int(4 * s))
    p.ret((x - 100 * s, y - 250 * s, x + 80 * s, y), C["branco"], W(5, s), int(4 * s))
    p.txt(x - 10 * s, y - 222 * s, "IMPOSTO", 24 * s)
    for i in range(4):
        yy = y - 180 * s + i * 34 * s
        p.ret((x - 80 * s, yy - 10 * s, x - 60 * s, yy + 10 * s), None, W(3, s))
        p.lin([(x - 46 * s, yy), (x + 56 * s, yy)], W(4, s), C["cinza"])
    p.elipse((x + 4 * s, y - 80 * s, x + 74 * s, y - 14 * s), None, W(5, s), C["vermelho"])
    p.txt(x + 39 * s, y - 47 * s, "OK", 26 * s, C["vermelho"])


def casa(p, x, y, s, r):
    cor = r.choice([C["bege"], (240, 205, 170), (200, 225, 240), C["cinza"]])
    p.ret((x + 52 * s, y - 225 * s, x + 86 * s, y - 160 * s), C["cinza2"], W(5, s))
    p.ret((x - 110 * s, y - 130 * s, x + 110 * s, y), cor, W(6, s))
    p.pol([(x - 132 * s, y - 130 * s), (x, y - 228 * s), (x + 132 * s, y - 130 * s)], C["vermelho"], W(6, s))
    p.ret((x - 26 * s, y - 82 * s, x + 26 * s, y), C["marrom"], W(5, s))
    p.elipse((x + 12 * s, y - 44 * s, x + 20 * s, y - 36 * s), C["amarelo"], 0)
    for dx in (-94, 54):
        p.ret((x + dx * s, y - 104 * s, x + (dx + 40) * s, y - 62 * s), C["ceu"], W(4, s))


def celular(p, x, y, s, r):
    p.ret((x - 65 * s, y - 262 * s, x + 65 * s, y), TINTA, W(4, s), int(18 * s))
    p.ret((x - 56 * s, y - 246 * s, x + 56 * s, y - 16 * s), C["branco"], W(2, s), int(8 * s))
    p.elipse((x - 34 * s, y - 218 * s, x + 34 * s, y - 150 * s), C["verde"], W(4, s))
    p.lin([(x - 18 * s, y - 184 * s), (x - 4 * s, y - 168 * s), (x + 20 * s, y - 200 * s)], W(8, s), C["branco"])
    for i in range(3):
        p.lin([(x - 38 * s, y - 120 * s + i * 28 * s), (x + (38 if i != 1 else 18) * s, y - 120 * s + i * 28 * s)],
              W(5, s), C["cinza"])
    p.txt(x, y - 40 * s, "R$", 34 * s, C["verde2"])


def guarda_chuva(p, x, y, s, r):
    cy = y - 230 * s
    cor = r.choice([C["azul"], C["vermelho"], C["roxo"], C["laranja"]])
    p.lin([(x, cy), (x, y - 32 * s)], W(8, s))
    p.arco((x - 32 * s, y - 62 * s, x, y - 2 * s), 0, 180, W(8, s))
    p.fatia((x - 130 * s, cy - 110 * s, x + 130 * s, cy + 110 * s), 180, 360, cor, W(6, s))
    for dx in (-66, 0, 66):
        p.lin([(x, cy - 110 * s), (x + dx * s, cy)], W(3, s))


def kit(p, x, y, s, r):
    p.arco((x - 32 * s, y - 168 * s, x + 32 * s, y - 120 * s), 180, 360, W(9, s))
    p.ret((x - 100 * s, y - 130 * s, x + 100 * s, y), C["branco"], W(6, s), int(14 * s))
    p.ret((x - 13 * s, y - 108 * s, x + 13 * s, y - 22 * s), C["vermelho"], W(3, s))
    p.ret((x - 43 * s, y - 78 * s, x + 43 * s, y - 52 * s), C["vermelho"], W(3, s))
    p.ret((x - 10 * s, y - 75 * s, x + 10 * s, y - 55 * s), C["vermelho"], 0)


def coracao(p, x, y, s, r):
    formas = [("e", (x - 62 * s, y - 52 * s, x + 2 * s, y + 12 * s)),
              ("e", (x - 2 * s, y - 52 * s, x + 62 * s, y + 12 * s)),
              ("p", [(x - 60 * s, y - 8 * s), (x + 60 * s, y - 8 * s), (x, y + 62 * s)])]
    blob(p, formas, C["vermelho"], W(5, s))
    p.pol([(x - 40 * s, y - 36 * s), (x + 40 * s, y - 36 * s), (x + 50 * s, y - 6 * s), (x - 50 * s, y - 6 * s)], C["vermelho"], 0)


def crianca(p, x, y, s, r):
    v = variante_personagem(r, dict(humores=["feliz", "animado"], poses=["baixo", "cima"]))
    personagem(p, x, y - 202 * s, s, v)


def exclamacao(p, x, y, s, r):
    p.pol([(x, y - 58 * s), (x + 64 * s, y + 46 * s), (x - 64 * s, y + 46 * s)], C["amarelo"], W(6, s))
    p.txt(x, y + 12 * s, "!", 72 * s)


# nome: (função, largura, altura, tipo)   tipo: "chao" (origem = centro da base) ou "ar" (origem = centro)
PROPS = {
    "cofre": (cofre, 200, 190, "chao"), "porquinho": (porquinho, 240, 135, "chao"),
    "notas": (notas, 200, 110, "chao"), "pilha_moedas": (pilha_moedas, 90, 120, "chao"),
    "saco_dinheiro": (saco_dinheiro, 150, 200, "chao"), "carteira": (carteira, 190, 150, "chao"),
    "jarra_moedas": (jarra_moedas, 140, 208, "chao"), "grafico_alta": (grafico_alta, 340, 300, "chao"),
    "grafico_baixa": (grafico_baixa, 340, 300, "chao"), "lupa": (lupa, 200, 260, "chao"),
    "planta_dinheiro": (planta_dinheiro, 200, 330, "chao"), "fatura": (fatura, 170, 300, "chao"),
    "cartao": (cartao, 290, 195, "chao"), "calculadora": (calculadora, 170, 220, "chao"),
    "lista_checks": (lista_checks, 200, 290, "chao"), "calendario": (calendario, 220, 246, "chao"),
    "caderno": (caderno, 230, 240, "chao"), "mesa_notebook": (mesa_notebook, 320, 218, "chao"),
    "predio": (predio, 180, 300, "chao"), "sacola": (sacola, 185, 232, "chao"),
    "alvo": (alvo, 300, 330, "chao"), "bandeira": (bandeira, 340, 300, "chao"),
    "escola": (escola, 300, 220, "chao"), "livro": (livro, 220, 130, "chao"),
    "cadeira_praia": (cadeira_praia, 320, 330, "chao"), "formulario": (formulario, 220, 266, "chao"),
    "casa": (casa, 264, 228, "chao"), "celular": (celular, 130, 262, "chao"),
    "guarda_chuva": (guarda_chuva, 260, 340, "chao"), "kit": (kit, 200, 168, "chao"),
    "crianca": (crianca, 110, 254, "chao"),
    "moeda": (moeda, 70, 70, "ar"), "nuvem_chuva": (nuvem_chuva, 190, 150, "ar"),
    "relogio": (relogio, 160, 160, "ar"), "etiqueta": (etiqueta, 190, 80, "ar"),
    "lampada": (lampada, 190, 130, "ar"), "coracao": (coracao, 124, 124, "ar"),
    "exclamacao": (exclamacao, 130, 104, "ar"),
}

# Cada categoria: objetos principais, secundários, e como o personagem se comporta
CAT = {
    "dinheiro": dict(main=["cofre", "porquinho", "notas", "pilha_moedas", "saco_dinheiro", "carteira", "jarra_moedas"],
                     sec=["moeda", "pilha_moedas", "notas", "etiqueta"], humores=["feliz", "animado", "surpreso"],
                     acc=[None, "gravata", "oculos"], poses=["apontar", "baixo", "cima"]),
    "investimentos": dict(main=["grafico_alta", "grafico_alta", "lupa", "planta_dinheiro", "pilha_moedas"],
                          sec=["moeda", "lampada", "pilha_moedas", "relogio"], humores=["feliz", "animado", "pensativo"],
                          acc=["gravata", "oculos", None], poses=["apontar", "cima", "duplo"]),
    "dividas": dict(main=["fatura", "cartao", "grafico_baixa", "calculadora", "fatura"],
                    sec=["exclamacao", "nuvem_chuva", "notas", "relogio"], humores=["preocupado", "surpreso", "pensativo"],
                    acc=[None, "oculos"], poses=["apontar", "cabeca", "baixo"]),
    "riqueza": dict(main=["cofre", "saco_dinheiro", "pilha_moedas", "notas", "planta_dinheiro"],
                    sec=["moeda", "pilha_moedas", "coracao"], humores=["feliz", "animado"],
                    acc=["oculos", "gravata", None], poses=["duplo", "cima", "apontar"]),
    "economia": dict(main=["porquinho", "jarra_moedas", "cofre", "carteira"],
                     sec=["moeda", "etiqueta", "pilha_moedas", "lampada"], humores=["feliz", "pensativo", "animado"],
                     acc=[None, "oculos"], poses=["apontar", "baixo", "cima"]),
    "planejamento": dict(main=["lista_checks", "calendario", "caderno", "calculadora"],
                         sec=["relogio", "lampada", "moeda"], humores=["pensativo", "feliz"],
                         acc=[None, "oculos"], poses=["apontar", "cabeca", "baixo"]),
    "trabalho": dict(main=["mesa_notebook", "predio", "calculadora", "lista_checks"],
                     sec=["relogio", "moeda", "lampada"], humores=["feliz", "pensativo", "preocupado"],
                     acc=["gravata", "oculos", None], poses=["apontar", "baixo", "cima"]),
    "consumo": dict(main=["sacola", "cartao", "carteira"], sec=["etiqueta", "moeda", "exclamacao", "sacola"],
                    humores=["animado", "surpreso", "feliz"], acc=[None, "oculos"], poses=["cima", "apontar", "duplo"]),
    "metas": dict(main=["alvo", "bandeira", "grafico_alta", "lista_checks"], sec=["lampada", "moeda", "relogio"],
                  humores=["animado", "feliz"], acc=[None, "oculos"], poses=["duplo", "cima", "apontar"]),
    "educacao_financeira": dict(main=["escola", "livro", "lupa", "caderno", "lista_checks"],
                                sec=["lampada", "moeda", "relogio"], humores=["feliz", "pensativo", "animado"],
                                acc=["oculos", None], poses=["apontar", "cima", "baixo"]),
    "aposentadoria": dict(main=["cadeira_praia", "casa", "calendario", "saco_dinheiro"],
                          sec=["relogio", "moeda", "coracao"], humores=["feliz", "animado"], idoso=True,
                          acc=["oculos", None], poses=["baixo", "apontar", "cima"]),
    "impostos": dict(main=["formulario", "calculadora", "lupa", "lista_checks"],
                     sec=["exclamacao", "moeda", "relogio"], humores=["pensativo", "preocupado", "surpreso"],
                     acc=["gravata", "oculos", None], poses=["apontar", "cabeca", "baixo"]),
    "imoveis": dict(main=["casa", "predio", "formulario"], sec=["moeda", "pilha_moedas", "coracao"],
                    humores=["feliz", "animado", "pensativo"], acc=[None, "gravata"], poses=["apontar", "cima", "duplo"]),
    "digital": dict(main=["celular", "cartao", "mesa_notebook"], sec=["moeda", "lampada", "exclamacao"],
                    humores=["feliz", "animado", "surpreso"], acc=[None, "oculos"], poses=["apontar", "cima", "baixo"]),
    "emergencia": dict(main=["guarda_chuva", "kit", "porquinho", "cofre"], sec=["nuvem_chuva", "exclamacao", "relogio"],
                       humores=["preocupado", "pensativo", "feliz"], acc=[None, "oculos"], poses=["apontar", "baixo", "cabeca"]),
    "familia": dict(main=["casa", "lista_checks", "porquinho", "sacola"], sec=["coracao", "crianca", "moeda"],
                    humores=["feliz", "animado", "pensativo"], acc=[None, "oculos"], poses=["apontar", "baixo", "cima"]),
}


# =====================================================================
#  FUNDO / DECORAÇÃO
# =====================================================================
def decoracao(p, r, cx):
    tipo = r.choice(["nuvens", "janela", "quadro", "relogio", "nenhuma", "nuvens"])
    x, y = max(120, min(960, cx + r.randint(-140, 140))), r.randint(115, 215)
    if tipo == "nuvens":
        for dx, dy, k in ((0, 0, 1.0), (170, 50, .7)):
            xx, yy = x + dx, y + dy
            formas = [("e", (xx - 60 * k, yy - 20 * k, xx - 5 * k, yy + 30 * k)),
                      ("e", (xx - 30 * k, yy - 45 * k, xx + 35 * k, yy + 25 * k)),
                      ("e", (xx + 5 * k, yy - 22 * k, xx + 62 * k, yy + 30 * k)),
                      ("r", (xx - 45 * k, yy - 2 * k, xx + 45 * k, yy + 30 * k), int(14 * k))]
            blob(p, formas, (236, 243, 249), 3, (205, 215, 225))
    elif tipo == "janela":
        p.ret((x - 70, y - 62, x + 70, y + 62), C["ceu"], 6, 6, C["marrom"])
        p.lin([(x, y - 62), (x, y + 62)], 5, C["marrom"], False)
        p.lin([(x - 70, y), (x + 70, y)], 5, C["marrom"], False)
    elif tipo == "quadro":
        p.ret((x - 70, y - 52, x + 70, y + 52), C["branco"], 6, 4, C["marrom"])
        p.lin([(x - 45, y + 28), (x - 15, y - 4), (x + 8, y + 12), (x + 45, y - 30)], 5, C["verde"])
    elif tipo == "relogio":
        relogio(p, x, y, .6, r)


# =====================================================================
#  CENA
# =====================================================================
def gerar_por_categoria(categoria, semente=1, rotulo=False):
    """Monta UMA ilustração 1080x1080 da categoria; a mesma semente dá sempre o mesmo desenho."""
    cfg = CAT[categoria]
    r = random.Random(f"{categoria}:{semente}")
    p = Pincel()
    lado = r.choice([1, -1])                       # 1: personagem à esquerda, objeto à direita
    cx_per, cx_obj = (290, 790) if lado == 1 else (790, 290)

    for _ in range(r.randint(8, 14)):              # confete discreto
        x, y, rr = r.randint(35, LADO - 35), r.randint(35, LADO - 35), r.randint(3, 8)
        p.elipse((x - rr, y - rr, x + rr, y + rr), (232, 232, 220), 0)
    decoracao(p, r, cx_per)
    p.lin([(100, CHAO_Y + 4), (980, CHAO_Y + 4)], 5, (222, 222, 210))

    # objeto principal
    nome = r.choice(cfg["main"])
    f, w0, h0, _t = PROPS[nome]
    s = max(1.1, min(400 / w0, 470 / h0, 2.3)) * r.uniform(0.9, 1.0)
    p.elipse((cx_obj - w0 * s * .5, CHAO_Y - 12, cx_obj + w0 * s * .5, CHAO_Y + 16), (228, 228, 218), 0)
    f(p, cx_obj, CHAO_Y, s, r)

    # objetos secundários (no ar, perto do principal; e no máximo um no chão entre os dois)
    ar_x = [cx_obj - 150, cx_obj + 150]
    r.shuffle(ar_x)
    teve_chao = False
    for n in r.sample(cfg["sec"], k=min(len(cfg["sec"]), r.choice([1, 2]))):
        f2, w2, h2, t2 = PROPS[n]
        if t2 == "ar":
            if not ar_x:
                continue
            x2 = max(90, min(990, ar_x.pop() + r.randint(-40, 40)))
            f2(p, x2, r.randint(330, 420) if nome in ("fatura", "predio") else r.randint(150, 260), r.uniform(.85, 1.2), r)
        elif not teve_chao:
            teve_chao = True
            s2 = min(r.uniform(.5, .75), 190 / h2, 140 / w2)
            f2(p, 540, CHAO_Y, s2, r)

    # personagem
    v = variante_personagem(r, cfg, lado)
    sp = r.uniform(1.65, 1.8)
    personagem(p, cx_per, CHAO_Y - 202 * sp, sp, v)

    if rotulo:
        p.ret((40, 1000, 1040, 1062), (255, 255, 255), 2, 14, (220, 220, 210))
        p.txt(540, 1031, categoria.replace("_", " ").upper() + "  •  " + str(semente), 30, (65, 75, 68))
    return p.final()


def _categoria_do_numero(numero):
    if not 1 <= int(numero) <= TOTAL:
        raise ValueError(f"Escolha um número entre 1 e {TOTAL}.")
    return CATEGORIAS[(int(numero) - 1) // POR_CATEGORIA]


def desenhar_cena(numero, rotulo=False):
    return gerar_por_categoria(_categoria_do_numero(numero), int(numero), rotulo)


def gerar_ilustracao(numero, destino=None, rotulo=False):
    img = desenhar_cena(numero, rotulo)
    if destino is not None:
        destino = Path(destino)
        destino.parent.mkdir(parents=True, exist_ok=True)
        img.save(destino)
    return img


def gerar_banco(pasta="banco_imagens", por_categoria=POR_CATEGORIA, rotulo=False):
    pasta = Path(pasta)
    total = 0
    for i, cat in enumerate(CATEGORIAS):
        for k in range(1, por_categoria + 1):
            numero = i * POR_CATEGORIA + k
            destino = pasta / cat / f"financas_{numero:05d}.png"
            gerar_ilustracao(numero, destino, rotulo)
            total += 1
    print(f"Banco criado: {total} PNG em {pasta.resolve()}")


def folha(destino="folha.png", por_categoria=4, mini=240):
    cols = por_categoria
    img = Image.new("RGB", (cols * mini, len(CATEGORIAS) * mini), "white")
    for i, cat in enumerate(CATEGORIAS):
        for k in range(cols):
            im = gerar_por_categoria(cat, k + 1).resize((mini, mini), Image.LANCZOS)
            img.paste(im, (k * mini, i * mini))
    img.save(destino)
    print(f"Folha de amostras salva em {destino}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Banco procedural de ilustrações de finanças.")
    ap.add_argument("--saida", default="banco_imagens", help="Pasta de saída")
    ap.add_argument("--numero", type=int, help=f"Gera só uma ilustração (1 a {TOTAL})")
    ap.add_argument("--por-categoria", type=int, default=POR_CATEGORIA, help="Quantas imagens gerar de cada categoria")
    ap.add_argument("--rotulo", action="store_true", help="Escreve a categoria e o número na imagem")
    ap.add_argument("--folha", action="store_true", help="Gera folha.png com amostras de todas as categorias")
    a = ap.parse_args()
    if a.folha:
        folha()
    elif a.numero:
        cat = _categoria_do_numero(a.numero)
        gerar_ilustracao(a.numero, Path(a.saida) / cat / f"financas_{a.numero:05d}.png", a.rotulo)
        print(f"Ilustração {a.numero} criada.")
    else:
        gerar_banco(a.saida, a.por_categoria, a.rotulo)
