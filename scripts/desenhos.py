# desenhos.py — gera uma ilustração (cartoon) por cena, em 1080x1920
# Ordem: Cloudflare Workers AI -> Pollinations (grátis) -> banco local (desenho.py, sempre funciona)
# Se tudo falhar, devolve "" para a cena e o main.py usa foto do banco de imagens.
import os
import time
import random
import shutil
import base64
import zlib
import subprocess
from urllib.parse import quote

import requests

LARGURA_V, ALTURA_V = 1080, 1920
MODELOS_CF = [
    "@cf/black-forest-labs/flux-1-schnell",
    "@cf/stabilityai/stable-diffusion-xl-base-1.0",
    "@cf/lykon/dreamshaper-8-lcm",
]
ESTILO = (
    "hand-drawn cartoon illustration, thick black outlines, flat colors, "
    "simple shading, whiteboard explainer style, clean light gray background, "
    "single centered subject, no text, no letters, no numbers, no watermark. Scene: "
)
# Categoria do banco local conforme as palavras do prompt da cena (a primeira que bater vence)
PALAVRAS = [
    ("dividas", ("debt", "bill", "receipt", "credit card", "card", "loan", "invoice", "worried")),
    ("investimentos", ("invest", "stock", "chart", "graph", "growth", "profit")),
    ("economia", ("piggy", "saving", "save")),
    ("riqueza", ("rich", "wealth", "vault")),
    ("aposentadoria", ("retire", "pension", "beach", "elderly", "grandparent")),
    ("impostos", ("tax", "irpf", "income tax", "tax form")),
    ("imoveis", ("house", "home", "rent", "mortgage", "property", "real estate", "apartment")),
    ("emergencia", ("emergency", "umbrella", "rainy", "insurance", "safety net", "reserve")),
    ("familia", ("family", "child", "kid", "parents", "couple")),
    ("digital", ("smartphone", "phone", "online", "digital", "transfer", "mobile")),
    ("planejamento", ("notebook", "notepad", "pencil", "plan", "checklist", "list", "budget", "calendar")),
    ("consumo", ("shop", "buy", "store", "market", "purchase")),
    ("metas", ("goal", "target", "dream")),
    ("trabalho", ("salary", "job", "work", "laptop", "desk", "office")),
    ("dinheiro", ("coin", "cash", "money", "wallet", "calculator")),
    ("educacao_financeira", ("building", "official", "school", "book", "learn", "study", "bank")),
]
_cf_ok = None       # modelo da Cloudflare que funcionou
_cf_morta = False   # Cloudflare falhou em todos os modelos: não insiste nas outras cenas
_pol_morta = False  # Pollinations falhou: não insiste nas outras cenas
_ultimo_pol = 0.0   # hora do último pedido ao Pollinations
LIMITE_POL = 46     # segundos entre imagens no plano grátis


def _conta():
    return (os.getenv("CLOUDFLARE_ACCOUNT_ID") or "").strip()


def _token():
    return (os.getenv("CLOUDFLARE_API_TOKEN") or "").strip()


def disponivel():
    # o banco local não precisa de chave, então sempre há como desenhar
    return True


def _cloudflare(descricao):
    """Bytes da imagem ou None."""
    global _cf_ok, _cf_morta
    if _cf_morta or not (_conta() and _token()):
        return None
    for modelo in ([_cf_ok] if _cf_ok else MODELOS_CF):
        try:
            url = f"https://api.cloudflare.com/client/v4/accounts/{_conta()}/ai/run/{modelo}"
            corpo = {"prompt": ESTILO + descricao}
            if "flux" in modelo:
                corpo["steps"] = 6
            r = requests.post(url, headers={"Authorization": f"Bearer {_token()}"}, json=corpo, timeout=90)
            if r.status_code != 200:
                raise RuntimeError(f"{r.status_code}: {r.text[:200]}")
            if r.headers.get("content-type", "").startswith("image/"):
                img = r.content
            else:
                img = base64.b64decode(r.json()["result"]["image"])
            _cf_ok = modelo
            return img
        except Exception as e:
            print(f"   ⚠️ Cloudflare ({modelo.split('/')[-1]}): {e}")
    _cf_morta = True
    print("   ↪️ Cloudflare indisponível nesta execução")
    return None


def _pollinations(descricao, tentativas=4):
    """Bytes da imagem ou None. O plano grátis aceita 1 imagem a cada ~45 s, então o código espera."""
    global _pol_morta, _ultimo_pol
    if _pol_morta:
        return None
    prompt = quote(ESTILO + descricao)
    for i in range(tentativas):
        espera = LIMITE_POL - (time.time() - _ultimo_pol)
        if espera > 0:
            print(f"   ⏳ Pollinations: aguardando {int(espera)}s (limite do plano grátis)")
            time.sleep(espera)
        try:
            url = (f"https://image.pollinations.ai/prompt/{prompt}"
                   f"?width=1024&height=1024&model=flux&nologo=true&seed={random.randint(1, 999999)}")
            _ultimo_pol = time.time()
            r = requests.get(url, timeout=90)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/") and len(r.content) > 5000:
                return r.content
            if r.status_code in (402, 429):  # limite do plano grátis: espera a janela inteira e tenta de novo
                print(f"   ⚠️ Pollinations ({i + 1}/{tentativas}): limite atingido, vai esperar")
                continue
            raise RuntimeError(f"{r.status_code}: {r.text[:150]}")
        except Exception as e:
            print(f"   ⚠️ Pollinations ({i + 1}/{tentativas}): {e}")
            time.sleep(4 * (i + 1))
    _pol_morta = True
    print("   ↪️ Pollinations indisponível nesta execução")
    return None


def _categoria(descricao):
    t = descricao.lower()
    for categoria, palavras in PALAVRAS:
        if any(p in t for p in palavras):
            return categoria
    return "dinheiro"


def _local(descricao, saida_png):
    """Banco procedural (scripts/desenho.py). Já salva em 1080x1920. Retorna True/False."""
    try:
        from PIL import Image
        import desenho
    except Exception as e:
        print(f"   ⚠️ banco local indisponível (precisa de pillow e scripts/desenho.py): {e}")
        return False
    categoria = _categoria(descricao)
    semente = zlib.crc32(descricao.encode("utf-8"))  # mesma cena -> mesmo desenho; cenas diferentes -> desenhos diferentes
    tela = Image.new("RGB", (LARGURA_V, ALTURA_V), (250, 250, 246))
    if hasattr(desenho, "gerar_por_categoria"):  # desenho.py novo (1080x1080, milhares de combinações)
        if categoria not in desenho.CATEGORIAS:
            categoria = "dinheiro"
        img = desenho.gerar_por_categoria(categoria, semente).convert("RGB")
        tela.paste(img, (0, 420))
    else:  # desenho.py antigo (1280x720)
        if categoria not in desenho.CATEGORIAS:
            categoria = "dinheiro"
        numero = desenho.CATEGORIAS.index(categoria) * 50 + 1 + semente % 50
        try:
            img = desenho.gerar_ilustracao(numero, rotulo=False)
        except TypeError:
            img = desenho.gerar_ilustracao(numero)
        corte = img.convert("RGB").crop((180, 90, 1180, 610)).resize((LARGURA_V, 562), Image.LANCZOS)
        tela.paste(corte, (0, 480))
    tela.save(saida_png)
    return True


def gerar_desenho(descricao, saida_png):
    """Gera um desenho e salva em saida_png. Retorna True/False."""
    img = _cloudflare(descricao) or _pollinations(descricao)
    if img:
        with open(saida_png, "wb") as f:
            f.write(img)
        return True
    return _local(descricao, saida_png)


def para_vertical(png_in, png_out):
    """Quadrado -> 1080x1920 com fundo cinza claro (se já estiver em 1080x1920, só copia)."""
    try:
        from PIL import Image
        if Image.open(png_in).size == (LARGURA_V, ALTURA_V):
            if png_in != png_out:
                shutil.copyfile(png_in, png_out)
            return
    except ImportError:
        pass
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", png_in,
         "-vf", "scale=1080:1080,pad=1080:1920:0:420:color=0xEEEEEE", png_out],
        check=True,
    )


def gerar_desenhos(prompts, pasta):
    """Lista de caminhos de imagem; '' nas cenas em que o desenho falhou."""
    os.makedirs(pasta, exist_ok=True)
    caminhos = []
    for n, desc in enumerate(prompts):
        bruto, final = f"{pasta}/cena_{n}_raw.png", f"{pasta}/cena_{n}.png"
        try:
            if desc and gerar_desenho(desc, bruto):
                para_vertical(bruto, final)
                print(f"   🎨 desenho {n + 1}/{len(prompts)} ok")
                caminhos.append(final)
                continue
        except Exception as e:
            print(f"   ⚠️ erro no desenho {n + 1}: {e}")
        caminhos.append("")
    return caminhos
