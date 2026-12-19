# desenhos.py — gera uma ILUSTRAÇÃO por cena (estilo desenho animado) com o FLUX do Cloudflare Workers AI (grátis).
# Se uma cena falhar (ou a cota do dia acabar), devolve None para ela: o main.py usa foto de banco de imagem nessa cena.
import base64
import os
import subprocess
import time

import requests

CF_ACCOUNT = (os.getenv("CLOUDFLARE_ACCOUNT_ID") or "").strip()
CF_TOKEN = (os.getenv("CLOUDFLARE_API_TOKEN") or "").strip()
CF_MODELO = (os.getenv("CLOUDFLARE_MODELO") or "").strip() or "@cf/black-forest-labs/flux-1-schnell"
PAUSA = float(os.getenv("PAUSA_DESENHO") or 2)

# O FLUX não tem "prompt negativo": o estilo é descrito só de forma positiva.
# Fundo liso e claro, assunto no centro: a imagem é quadrada e vira vertical com o fundo estendido.
ESTILO = (
    "Flat 2D cartoon illustration for an educational explainer video: {desc}. "
    "Clean bold outlines, bright simple colors, friendly characters with simple round faces and expressive eyes, "
    "minimal details, one clear subject in the center of the frame, smooth plain pastel cream background "
    "with plenty of empty space around the subject, vector style, textbook infographic look."
)


class CotaEsgotada(Exception):
    pass


def disponivel():
    return bool(CF_ACCOUNT and CF_TOKEN)


def _gerar(desc):
    url = f"https://api.cloudflare.com/client/v4/accounts/{CF_ACCOUNT}/ai/run/{CF_MODELO}"
    cab = {"Authorization": f"Bearer {CF_TOKEN}", "Content-Type": "application/json"}
    corpo = {"prompt": ESTILO.format(desc=desc), "steps": 4}
    for _ in range(3):
        try:
            r = requests.post(url, headers=cab, json=corpo, timeout=120)
        except requests.RequestException as e:
            print(f"   falha de rede: {e}")
            time.sleep(8)
            continue
        if r.status_code == 429 or "neuron" in r.text.lower() or "4006" in r.text:
            raise CotaEsgotada(r.text[:200])
        if r.status_code >= 500:
            time.sleep(8)
            continue
        if r.status_code != 200:
            print(f"   erro HTTP {r.status_code}: {r.text[:200]}")
            return None
        try:
            dados = r.json()
            b64 = (dados.get("result") or {}).get("image") or dados.get("image")
            return base64.b64decode(b64) if b64 else None
        except (ValueError, TypeError):
            return None
    return None


def _para_vertical(bruto, destino):
    """Quadrado -> 1080x1920 com o desenho inteiro no meio e o fundo desfocado continuando em cima e embaixo."""
    tmp = destino + ".bruto"
    with open(tmp, "wb") as f:
        f.write(bruto)
    filtro = (
        "[0:v]split[a][b];"
        "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=40:5[bg];"
        "[b]scale=1080:1080[fg];"
        "[bg][fg]overlay=(W-w)/2:(H-h)/2"
    )
    try:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-filter_complex", filtro,
                        "-frames:v", "1", "-q:v", "2", destino], check=True, timeout=60)
    except (subprocess.SubprocessError, OSError):
        return False
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return os.path.exists(destino) and os.path.getsize(destino) > 5_000


def gerar_desenhos(descricoes, pasta):
    """Uma ilustração por cena. Devolve lista do mesmo tamanho, com o caminho do arquivo ou None."""
    os.makedirs(pasta, exist_ok=True)
    saida = []
    esgotou = False
    for n, desc in enumerate(descricoes):
        caminho = os.path.join(pasta, f"desenho_{n:02d}.jpg")
        ok = False
        if not esgotou and disponivel() and desc:
            try:
                bruto = _gerar(desc)
                ok = bool(bruto) and _para_vertical(bruto, caminho)
            except CotaEsgotada as e:
                esgotou = True
                print(f"   ⚠️ Cota do Cloudflare esgotada ({e}); as cenas que faltam usam foto")
            time.sleep(PAUSA)
        saida.append(caminho if ok else None)
        print(f"   🎨 cena {n + 1}: {'desenho gerado' if ok else 'sem desenho (vai usar foto)'}")
    return saida
