"""
desenho.py — Banco procedural de 500 ilustrações originais para vídeos de finanças.
Estilo: cartoon 2D educativo, contorno escuro, cores vivas e fundo claro.

Instalação:
    pip install pillow

Gerar as 500 imagens:
    python desenho.py

Gerar uma imagem específica:
    from desenho import gerar_ilustracao
    gerar_ilustracao(42, "minha_imagem.png")

As imagens são criadas em PNG (1280x720), prontas para edição de vídeo.
"""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import math
import random
import argparse

LARGURA, ALTURA = 1280, 720
FUNDO = (250, 250, 246, 255)
TINTA = (35, 35, 35, 255)
PALETA = {
    "verde": (61, 163, 87, 255), "verde2": (34, 116, 66, 255),
    "amarelo": (255, 205, 57, 255), "azul": (70, 157, 218, 255),
    "vermelho": (225, 75, 65, 255), "laranja": (244, 139, 55, 255),
    "roxo": (143, 105, 190, 255), "pele": (242, 190, 151, 255),
    "pele2": (191, 128, 91, 255), "cinza": (190, 195, 198, 255),
    "branco": (255, 255, 255, 255), "preto": (35, 35, 35, 255)
}
CATEGORIAS = [
    "dinheiro", "investimentos", "dividas", "riqueza", "economia",
    "planejamento", "trabalho", "consumo", "metas", "educacao_financeira"
]

def fonte(tamanho=34):
    for nome in ("DejaVuSans-Bold.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try: return ImageFont.truetype(nome, tamanho)
        except OSError: pass
    return ImageFont.load_default()

def linha(d, pontos, largura=8, fill=TINTA):
    d.line(pontos, fill=fill, width=largura, joint="curve")

def personagem(d, x, y, escala=1.0, humor="feliz", roupa=None, acessorio=None):
    """Personagem cartoon original em corpo inteiro."""
    s=escala
    roupa = roupa or random.choice([PALETA["azul"], PALETA["verde"], PALETA["laranja"], PALETA["roxo"]])
    pele=random.choice([PALETA["pele"], PALETA["pele2"]])
    # pernas
    linha(d, [(x-24*s,y+125*s),(x-35*s,y+190*s)], int(13*s))
    linha(d, [(x+24*s,y+125*s),(x+38*s,y+190*s)], int(13*s))
    # sapatos
    d.ellipse((x-58*s,y+180*s,x-20*s,y+198*s), fill=TINTA)
    d.ellipse((x+20*s,y+180*s,x+60*s,y+198*s), fill=TINTA)
    # tronco e braços
    d.rounded_rectangle((x-48*s,y+48*s,x+48*s,y+145*s), radius=int(18*s), fill=roupa, outline=TINTA, width=max(3,int(7*s)))
    linha(d,[(x-43*s,y+65*s),(x-75*s,y+112*s)],int(12*s))
    linha(d,[(x+43*s,y+65*s),(x+75*s,y+105*s)],int(12*s))
    # cabeça, cabelo e rosto
    d.ellipse((x-47*s,y-48*s,x+47*s,y+48*s), fill=pele, outline=TINTA, width=max(3,int(7*s)))
    d.pieslice((x-50*s,y-56*s,x+50*s,y+25*s),180,355,fill=(65,43,32,255),outline=TINTA,width=max(2,int(4*s)))
    d.ellipse((x-22*s,y-7*s,x-12*s,y+5*s),fill=TINTA)
    d.ellipse((x+12*s,y-7*s,x+22*s,y+5*s),fill=TINTA)
    if humor=="feliz":
        d.arc((x-19*s,y+1*s,x+20*s,y+29*s),0,180,fill=TINTA,width=max(2,int(4*s)))
    elif humor=="preocupado":
        d.arc((x-18*s,y+12*s,x+18*s,y+35*s),190,350,fill=TINTA,width=max(2,int(4*s)))
        linha(d,[(x-25*s,y-19*s),(x-9*s,y-24*s)],max(2,int(4*s)))
        linha(d,[(x+9*s,y-24*s),(x+25*s,y-19*s)],max(2,int(4*s)))
    else:
        d.ellipse((x-7*s,y+15*s,x+7*s,y+28*s),fill=(130,45,40,255))
    if acessorio=="gravata":
        d.polygon([(x-10*s,y+51*s),(x+10*s,y+51*s),(x,y+92*s)],fill=PALETA["vermelho"],outline=TINTA)
    elif acessorio=="oculos":
        d.ellipse((x-30*s,y-12*s,x-3*s,y+12*s),outline=TINTA,width=max(2,int(4*s)))
        d.ellipse((x+3*s,y-12*s,x+30*s,y+12*s),outline=TINTA,width=max(2,int(4*s)))

def moeda(d,x,y,r=28,cor=None):
    cor=cor or PALETA["amarelo"]
    d.ellipse((x-r,y-r,x+r,y+r),fill=cor,outline=TINTA,width=6)
    f=fonte(int(r*1.2))
    d.text((x-r*.36,y-r*.72),"$",font=f,fill=PALETA["verde2"],stroke_width=1)

def pilha_moedas(d,x,y,n=5,escala=1):
    for i in range(n):
        yy=y-i*22*escala
        d.ellipse((x-44*escala,yy-13*escala,x+44*escala,yy+13*escala),
                  fill=PALETA["amarelo"],outline=TINTA,width=5)
        d.arc((x-44*escala,yy-13*escala,x+44*escala,yy+13*escala),0,180,fill=TINTA,width=3)

def notas(d,x,y,quant=3,escala=1):
    for i in range(quant):
        xx=x+i*18*escala; yy=y-i*9*escala
        d.rounded_rectangle((xx,yy,xx+150*escala,yy+68*escala),radius=8,
            fill=PALETA["verde"],outline=TINTA,width=5)
        d.ellipse((xx+55*escala,yy+10*escala,xx+95*escala,yy+58*escala),
            fill=PALETA["amarelo"],outline=TINTA,width=3)
        d.text((xx+68*escala,yy+13*escala),"$",font=fonte(int(32*escala)),fill=PALETA["verde2"])

def cofre(d,x,y,escala=1):
    d.rounded_rectangle((x-100*escala,y-90*escala,x+100*escala,y+90*escala),
        radius=22,fill=PALETA["verde"],outline=TINTA,width=8)
    d.ellipse((x-48*escala,y-48*escala,x+48*escala,y+48*escala),
        fill=PALETA["cinza"],outline=TINTA,width=7)
    d.ellipse((x-15*escala,y-15*escala,x+15*escala,y+15*escala),fill=TINTA)
    linha(d,[(x,y-15*escala),(x+25*escala,y-35*escala)],6)

def porquinho(d,x,y,escala=1):
    d.ellipse((x-105*escala,y-55*escala,x+100*escala,y+65*escala),
        fill=PALETA["pele"],outline=TINTA,width=7)
    d.ellipse((x+55*escala,y-30*escala,x+125*escala,y+30*escala),
        fill=PALETA["pele"],outline=TINTA,width=6)
    d.ellipse((x+82*escala,y-7*escala,x+94*escala,y+5*escala),fill=TINTA)
    d.ellipse((x+105*escala,y-7*escala,x+117*escala,y+5*escala),fill=TINTA)
    d.polygon([(x-55*escala,y-48*escala),(x-35*escala,y-100*escala),(x-5*escala,y-43*escala)],
        fill=PALETA["pele"],outline=TINTA)
    linha(d,[(x-30*escala,y-56*escala),(x+30*escala,y-56*escala)],7)
    d.rectangle((x-65*escala,y+45*escala,x-35*escala,y+85*escala),fill=PALETA["pele"],outline=TINTA,width=5)
    d.rectangle((x+40*escala,y+45*escala,x+70*escala,y+85*escala),fill=PALETA["pele"],outline=TINTA,width=5)

def grafico(d,x,y,subindo=True,escala=1):
    d.rectangle((x-170*escala,y-120*escala,x+170*escala,y+120*escala),
        fill=PALETA["branco"],outline=TINTA,width=6)
    for i,h in enumerate([55,85,115,155] if subindo else [155,120,85,55]):
        xx=x-125*escala+i*70*escala
        d.rectangle((xx,y+85*escala-h*escala,xx+42*escala,y+85*escala),
            fill=PALETA["verde"] if subindo else PALETA["vermelho"],outline=TINTA,width=4)
    if subindo:
        linha(d,[(x-135*escala,y-65*escala),(x-35*escala,y-15*escala),(x+35*escala,y-70*escala),(x+135*escala,y-135*escala)],8,PALETA["verde2"])
        d.polygon([(x+135*escala,y-135*escala),(x+95*escala,y-128*escala),(x+125*escala,y-98*escala)],fill=PALETA["verde2"])

def fundo_cenario(d,seed):
    # detalhes discretos para dar vida sem competir com o assunto
    random.seed(seed)
    for _ in range(9):
        x=random.randint(35,LARGURA-35); y=random.randint(35,ALTURA-35)
        r=random.randint(3,8)
        d.ellipse((x-r,y-r,x+r,y+r),fill=(232,232,220,255))

def desenhar_cena(indice, rotulo=True):
    random.seed(indice)
    categoria=CATEGORIAS[(indice-1)//50]
    img=Image.new("RGBA",(LARGURA,ALTURA),FUNDO)
    d=ImageDraw.Draw(img)
    fundo_cenario(d,indice)
    variante=(indice-1)%50
    # personagem e objetos mudam de posição, escala, humor e cor em cada variação
    px=random.choice([280,340,400,450])  # personagem sempre à esquerda, sem cobrir os objetos
    py=random.choice([270,300,330])
    escala=random.choice([0.82,0.9,1.0,1.08])
    if categoria=="dinheiro":
        personagem(d,px,py,escala,"feliz")
        if variante%3==0: cofre(d,900,420,.9)
        elif variante%3==1: porquinho(d,900,430,.95)
        else: notas(d,760,390,4,.95); pilha_moedas(d,1020,520,5,.9)
    elif categoria=="investimentos":
        personagem(d,px,py,escala,"feliz",acessorio="gravata")
        grafico(d,900,390,True,.9)
        pilha_moedas(d,710,535,4,.8)
    elif categoria=="dividas":
        personagem(d,px,py,escala,"preocupado")
        notas(d,760,390,3,.9)
        d.polygon([(970,250),(1030,250),(1000,330)],fill=PALETA["vermelho"],outline=TINTA)
        d.text((950,190),"!",font=fonte(90),fill=PALETA["vermelho"],stroke_width=3,stroke_fill=TINTA)
    elif categoria=="riqueza":
        personagem(d,px,py,escala,"feliz",acessorio="oculos")
        cofre(d,900,410,1.0); pilha_moedas(d,680,530,6,.85)
    elif categoria=="economia":
        personagem(d,px,py,escala,"feliz")
        porquinho(d,890,430,1.0)
        moeda(d,730,270,40)
    elif categoria=="planejamento":
        personagem(d,px,py,escala,"feliz")
        d.rounded_rectangle((740,260,1090,520),radius=18,fill=PALETA["branco"],outline=TINTA,width=7)
        for yy in [320,385,450]:
            d.rectangle((780,yy,820,yy+35),outline=PALETA["verde2"],width=5)
            linha(d,[(840,yy+18),(1030,yy+18)],5,PALETA["cinza"])
        d.text((785,275),"PLANO",font=fonte(30),fill=TINTA)
    elif categoria=="trabalho":
        personagem(d,px,py,escala,"feliz",acessorio="gravata")
        d.rectangle((760,390,1080,420),fill=(130,82,48,255),outline=TINTA,width=6)
        d.rectangle((800,420,825,535),fill=(130,82,48,255),outline=TINTA,width=5)
        d.rectangle((1015,420,1040,535),fill=(130,82,48,255),outline=TINTA,width=5)
        d.rectangle((860,315,990,390),fill=PALETA["azul"],outline=TINTA,width=6)
    elif categoria=="consumo":
        personagem(d,px,py,escala,"feliz")
        d.rounded_rectangle((770,330,1040,500),radius=20,fill=PALETA["amarelo"],outline=TINTA,width=7)
        d.arc((830,275,980,400),180,360,fill=TINTA,width=10)
        moeda(d,900,410,42)
    elif categoria=="metas":
        personagem(d,px,py,escala,"feliz")
        d.ellipse((800,250,1060,510),fill=PALETA["branco"],outline=TINTA,width=8)
        d.ellipse((865,315,995,445),fill=PALETA["verde"],outline=TINTA,width=6)
        linha(d,[(925,380),(960,340),(1015,285)],10,PALETA["verde2"])
    else:
        personagem(d,px,py,escala,"feliz")
        d.rectangle((760,300,1080,500),fill=PALETA["azul"],outline=TINTA,width=7)
        d.polygon([(900,245),(820,300),(980,300)],fill=PALETA["amarelo"],outline=TINTA)
        d.text((835,365),"ABC",font=fonte(70),fill=PALETA["branco"],stroke_width=3,stroke_fill=TINTA)
    # pequenos elementos financeiros aleatórios
    if variante%4==0: moeda(d,random.randint(600,1100),random.randint(170,260),random.randint(22,34))
    if variante%5==0: pilha_moedas(d,random.randint(650,1080),570,random.randint(2,5),.55)
    # faixa inferior com identificação útil para organizar o acervo
    if rotulo:
        titulo=categoria.replace("_"," ").upper()
        d.rounded_rectangle((35,625,1245,690),radius=16,fill=(255,255,255,235),outline=(220,220,210,255),width=2)
        d.text((60,640),f"{titulo}  •  ILUSTRAÇÃO {indice:03d}",font=fonte(27),fill=(65,75,68,255))
    return img

def gerar_ilustracao(numero, destino=None, rotulo=True):
    if not 1 <= int(numero) <= 500:
        raise ValueError("Escolha um número entre 1 e 500.")
    img=desenhar_cena(int(numero), rotulo)
    if destino is not None:
        destino=Path(destino)
        destino.parent.mkdir(parents=True,exist_ok=True)
        img.save(destino)
    return img

def gerar_banco(pasta="banco_imagens", tamanho=(LARGURA,ALTURA)):
    pasta=Path(pasta)
    for numero in range(1,501):
        categoria=CATEGORIAS[(numero-1)//50]
        destino=pasta/categoria/f"financas_{numero:03d}.png"
        img=desenhar_cena(numero)
        if tamanho != (LARGURA,ALTURA):
            img=img.resize(tamanho,Image.Resampling.LANCZOS)
        destino.parent.mkdir(parents=True,exist_ok=True)
        img.save(destino)
    print(f"Banco criado: 500 PNG em {pasta.resolve()}")

if __name__=="__main__":
    parser=argparse.ArgumentParser(description="Gerador de 500 ilustrações de finanças.")
    parser.add_argument("--saida",default="banco_imagens",help="Pasta de saída")
    parser.add_argument("--numero",type=int,help="Gera somente uma ilustração (1 a 500)")
    args=parser.parse_args()
    if args.numero:
        categoria=CATEGORIAS[(args.numero-1)//50]
        gerar_ilustracao(args.numero,Path(args.saida)/categoria/f"financas_{args.numero:03d}.png")
        print(f"Ilustração {args.numero} criada.")
    else:
        gerar_banco(args.saida)
