# desenhos.py — gera uma ilustração (cartoon) por cena com a IA da Cloudflare
import os
import time
import base64
import subprocess

import requests

MODELOS = [
    "@cf/black-forest-labs/flux-1-schnell",
    "@cf/stabilityai/stable-diffusion-xl-base-1.0",
    "@cf/lykon/dreamshaper-8-lcm",
]
ESTILO = (
    "hand-drawn cartoon illustration, thick black outlines, flat colors, "
    "simple shading, whiteboard explainer style, clean light gray background, "
    "single centered subject, no text, no letters, no numbers, no watermark. Scene: "
)
_modelo_ok = None  # lembra o modelo que funcionou


def _conta():
    return (os.getenv("CLOUDFLARE_ACCOUNT_ID") or "").strip()


def _token():
    return (os.getenv("CLOUDFLARE_API_TOKEN") or "").strip()


def disponivel():
    return bool(_conta() and _token())


def _chamar(modelo, prompt):
    url = f"https://api.cloudflare.com/client/v4/accounts/{_conta()}/ai/run/{modelo}"
    corpo = {"prompt": prompt}
    if "flux" in modelo:
        corpo["steps"] = 6
    r = requests.post(url, headers={"Authorization": f"Bearer {_token()}"}, json=corpo, timeout=120)
    if r.status_code != 200:
        raise RuntimeError(f"{r.status_code} em {modelo}: {r.text[:300]}")
    if r.headers.get("content-type", "").startswith("image/"):
        return r.content
    return base64.b64decode(r.json()["result"]["image"])


def gerar_desenho(descricao, saida_png, tentativas=2):
    """Gera um desenho e salva em saida_png. Retorna True/False."""
    global _modelo_ok
    ordem = [_modelo_ok] if _modelo_ok else MODELOS
    for modelo in ordem:
        for i in range(tentativas):
            try:
                img = _chamar(modelo, ESTILO + descricao)
                with open(saida_png, "wb") as f:
                    f.write(img)
                _modelo_ok = modelo
                return True
            except Exception as e:
                print(f"   ⚠️ desenho falhou ({modelo.split('/')[-1]} {i + 1}/{tentativas}): {e}")
                time.sleep(2)
    return False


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
                continue
        except Exception as e:
            print(f"   ⚠️ erro no desenho {n + 1}: {e}")
        caminhos.append("")
    return caminhos
