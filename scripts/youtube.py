# youtube.py — envia o vídeo para o canal usando o refresh token (sem bibliotecas do Google)
#   secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (token gerado escolhendo o canal de finanças)
import json
import os
import re

import requests

RODAPE = (
    "⚠️ Conteúdo educativo. Não é recomendação de investimento, de produto financeiro nem "
    "aconselhamento profissional. Os valores citados são exemplos; confira taxas, prazos e regras "
    "atuais nos sites oficiais.\n\n"
    "Siga o canal para aprender a lidar melhor com o seu dinheiro, um passo por vez."
)
HASHTAGS = ["#educacaofinanceira", "#dinheiro", "#shorts"]


def montar_descricao(descricao, fonte=""):
    """Descrição do Gemini + fonte + rodapé fixo. Não repete hashtags e respeita o limite do YouTube."""
    corpo = (descricao or "").strip()
    if fonte:
        corpo += f"\n\nFonte de referência: {fonte}"
    ja = {h.lower() for h in re.findall(r"#\w+", corpo)}
    novas = [h for h in HASHTAGS if h.lower() not in ja]
    rodape = RODAPE + ("\n\n" + " ".join(novas) if novas else "")
    sobra = 4900 - len(rodape) - 2
    return (corpo[:max(sobra, 0)].rstrip() + "\n\n" + rodape).strip()


def _env(nome):
    return (os.getenv(nome) or "").strip()


def _credenciais():
    token = _env("YT_REFRESH_TOKEN")
    achado = re.search(r"1//[0-9A-Za-z_\-]+", token)  # aproveita só o token, se o secret tiver texto a mais
    if achado:
        token = achado.group(0)
    return _env("YT_CLIENT_ID"), _env("YT_CLIENT_SECRET"), token


def credenciais_ok():
    return all(_credenciais())


def _token_de_acesso():
    cid, segredo, refresh = _credenciais()
    r = requests.post(
        "https://oauth2.googleapis.com/token",
        data={"client_id": cid, "client_secret": segredo, "refresh_token": refresh, "grant_type": "refresh_token"},
        timeout=30,
    )
    if r.status_code != 200:
        raise RuntimeError(f"Login no YouTube falhou ({r.status_code}): {r.text}")
    return r.json()["access_token"]


def publicar(video, titulo, descricao, tags, fonte=""):
    token = _token_de_acesso()
    tamanho = os.path.getsize(video)
    metadados = {
        "snippet": {
            "title": titulo[:100],
            "description": montar_descricao(descricao, fonte),
            "tags": tags[:15],
            "categoryId": "27",  # Educação
            "defaultLanguage": "pt-BR",
            "defaultAudioLanguage": "pt-BR",
        },
        "status": {
            "privacyStatus": _env("PRIVACIDADE") or "public",
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": False,  # fotos reais + voz narrada, sem pessoas geradas por IA
        },
    }
    inicio = requests.post(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Type": "video/mp4",
            "X-Upload-Content-Length": str(tamanho),
        },
        data=json.dumps(metadados),
        timeout=60,
    )
    if inicio.status_code != 200:
        raise RuntimeError(f"YouTube recusou o envio ({inicio.status_code}): {inicio.text}")

    with open(video, "rb") as f:
        envio = requests.put(
            inicio.headers["Location"],
            headers={"Authorization": f"Bearer {token}", "Content-Type": "video/mp4"},
            data=f,
            timeout=600,
        )
    if envio.status_code not in (200, 201):
        raise RuntimeError(f"Falha no upload ({envio.status_code}): {envio.text}")
    vid = envio.json()["id"]
    print(f"✅ Publicado: https://youtube.com/shorts/{vid}")
    return vid
