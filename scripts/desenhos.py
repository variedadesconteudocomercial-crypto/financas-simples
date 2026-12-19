import os, io, time, base64, subprocess, requests

ESTILO = (
    "hand-drawn cartoon illustration, thick black outlines, flat colors, "
    "simple flat shading, whiteboard explainer style, clean light gray "
    "background, centered subject, no text, no letters, no watermark. Scene: "
)

def gerar_desenho(descricao, saida_png, tentativas=3):
    conta = os.environ["CLOUDFLARE_ACCOUNT_ID"]
    token = os.environ["CLOUDFLARE_API_TOKEN"]
    url = (f"https://api.cloudflare.com/client/v4/accounts/{conta}"
           "/ai/run/@cf/black-forest-labs/flux-1-schnell")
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
            print(f"desenho falhou ({i+1}/{tentativas}): {e}")
            time.sleep(3)
    return False

def para_vertical(png_in, png_out):
    # 1024x1024 -> 1080x1920, com fundo cinza claro igual ao do desenho
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", png_in,
        "-vf", "scale=1080:1080,pad=1080:1920:0:420:color=0xEEEEEE",
        png_out,
    ], check=True)
