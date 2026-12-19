# desenhos.py — gera uma ilustração (cartoon) por cena com a IA da Cloudflare (FLUX)
import os
import time
import base64
import subprocess

import requests

MODELO = "@cf/black-forest-labs/flux-1-schnell"
ESTILO = (
    "hand-drawn cartoon illustration, thick black outlines, flat colors, "
    "simple shading, whiteboard explainer style, clean light gray background, "
    "single centered subject, no text, no letters, no numbers, no watermark. Scene: "
)


def disponivel():
    return bool(os.getenv("CLOUDFLARE_ACCOUNT_ID") and os.getenv("CLOUDFLARE_API_TOKEN"))


def _gerar_um(descricao, saida_png, tentativas=3):
    conta = os.environ["CLOUDFLARE_ACCOUNT_ID"]
    token = os.environ["CLOUDFLARE_API_TOKEN"]
    url = f"https://api.cloudflare.com/client/v4/accounts/{conta}/ai/run/{MODELO}"
    for i in range(tentativas):
        try:
            r = requests.post(
                url,
                headers={"Authorization": f"Bearer {token}"},
                json={"prompt": ESTILO + descricao, "steps": 6},
                timeout=90,
            )
            r.raise_for_status()
            img = base64.b64decode(r.json()["result"]["image"])
            with open(saida_png, "wb") as f:
                f.write(img)
            return True
        except Exception as e:
            print(f"   ⚠️ desenho falhou ({i + 1}/{tentativas}): {e}")
            time.sleep(3)
    return False


def _para_vertical(png_in, png_out):
    # 1024x1024 -> 1080x1920 com fundo cinza claro (igual ao do desenho)
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", png_in,
         "-vf", "scale=1080:1080,pad=1080:1920:0:420:color=0xEEEEEE", png_out],
        check=True,
    )


def gerar_desenhos(prompts, pasta):
    """Retorna uma lista de caminhos de imagem; '' nas cenas em que o desenho falhou."""
    os.makedirs(pasta, exist_ok=True)
    caminhos = []
    for n, desc in enumerate(prompts):
        bruto = f"{pasta}/cena_{n}_raw.png"
        final = f"{pasta}/cena_{n}.png"
        ok = bool(desc) and _gerar_um(desc, bruto)
        if ok:
            try:
                _para_vertical(bruto, final)
                print(f"   🎨 desenho {n + 1}/{len(prompts)} ok")
                caminhos.append(final)
                continue
            except Exception as e:
                print(f"   ⚠️ erro ao ajustar o desenho {n + 1}: {e}")
        caminhos.append("")
    return caminhos
