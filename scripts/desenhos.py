# desenhos.py — gera uma ilustração (cartoon) por cena
# Ordem: Cloudflare Workers AI -> Pollinations (grátis, sem chave) -> (o main.py usa foto)
import os
import time
import random
import base64
import subprocess
from urllib.parse import quote

import requests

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
_cf_ok = None      # modelo da Cloudflare que funcionou
_cf_morta = False  # True depois que a Cloudflare falhou em todos os modelos


def _conta():
    return (os.getenv("CLOUDFLARE_ACCOUNT_ID") or "").strip()


def _token():
    return (os.getenv("CLOUDFLARE_API_TOKEN") or "").strip()


def disponivel():
    # o Pollinations não precisa de chave, então sempre há como tentar desenhar
    return True


def _cloudflare(descricao):
    """Retorna bytes da imagem ou None."""
    global _cf_ok, _cf_morta
    if _cf_morta or not (_conta() and _token()):
        return None
    for modelo in ([_cf_ok] if _cf_ok else MODELOS_CF):
        try:
            url = f"https://api.cloudflare.com/client/v4/accounts/{_conta()}/ai/run/{modelo}"
            corpo = {"prompt": ESTILO + descricao}
            if "flux" in modelo:
                corpo["steps"] = 6
            r = requests.post(url, headers={"Authorization": f"Bearer {_token()}"}, json=corpo, timeout=120)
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
    print("   ↪️ Cloudflare indisponível, usando Pollinations nas próximas cenas")
    return None


def _pollinations(descricao, tentativas=4):
    """Retorna bytes da imagem ou None."""
    prompt = quote(ESTILO + descricao)
    for i in range(tentativas):
        try:
            url = (f"https://image.pollinations.ai/prompt/{prompt}"
                   f"?width=1024&height=1024&model=flux&nologo=true&seed={random.randint(1, 999999)}")
            r = requests.get(url, timeout=120)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/") and len(r.content) > 5000:
                return r.content
            raise RuntimeError(f"{r.status_code}: {r.text[:150]}")
        except Exception as e:
            print(f"   ⚠️ Pollinations ({i + 1}/{tentativas}): {e}")
            time.sleep(5 * (i + 1))
    return None


def gerar_desenho(descricao, saida_png):
    """Gera um desenho e salva em saida_png. Retorna True/False."""
    img = _cloudflare(descricao) or _pollinations(descricao)
    if not img:
        return False
    with open(saida_png, "wb") as f:
        f.write(img)
    return True


def para_vertical(png_in, png_out):
    """Quadrado -> 1080x1920 com fundo cinza claro."""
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
                time.sleep(2)  # respeita o limite do serviço gratuito
                continue
        except Exception as e:
            print(f"   ⚠️ erro no desenho {n + 1}: {e}")
        caminhos.append("")
    return caminhos
