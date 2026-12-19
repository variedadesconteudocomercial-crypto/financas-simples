# main.py — pega o próximo tema, gera o vídeo em português e publica no canal de finanças
# (roda sozinho no GitHub Actions)
import csv
import glob
import json
import os
import random
import sys
from datetime import datetime, timezone

from roteiro import gerar_roteiro
from narracao import gerar_narracao
from imagens import baixar_imagens
from desenhos import gerar_desenhos, disponivel as desenho_disponivel
from video import montar_video
from youtube import publicar, credenciais_ok

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(RAIZ)

SAIDA = "saida"
ESTILO = (os.getenv("ESTILO") or "foto").strip().lower()  # "foto" ou "desenho"
AVISO = "Conteúdo educativo. Não é recomendação de investimento."
# Trava: execuções AGENDADAS que chegarem menos de TRAVA_HORAS depois do último vídeo são ignoradas
TRAVA_HORAS = float(os.getenv("TRAVA_HORAS") or 8)


def ler_temas():
    temas = []
    with open("temas.txt", encoding="utf-8") as f:
        for linha in f:
            linha = linha.strip()
            if linha and not linha.startswith("#") and "|" in linha:
                categoria, tema = [p.strip() for p in linha.split("|", 1)]
                temas.append((categoria, tema))
    return temas


def ler_estado():
    if os.path.exists("estado.json"):
        with open("estado.json", encoding="utf-8") as f:
            return json.load(f)
    return {"proximo": 0}


def muito_cedo():
    """True se o último registro do historico.csv tem menos de TRAVA_HORAS horas."""
    if not os.path.exists("historico.csv"):
        return False
    with open("historico.csv", encoding="utf-8") as f:
        linhas = list(csv.DictReader(f))
    if not linhas:
        return False
    try:
        ultimo = datetime.strptime(linhas[-1]["data_utc"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
    except (KeyError, ValueError):
        return False
    horas = (datetime.now(timezone.utc) - ultimo).total_seconds() / 3600
    if horas < TRAVA_HORAS:
        print(f"⏸️ Trava: o último vídeo foi há {horas:.1f}h (mínimo {TRAVA_HORAS:g}h). Execução ignorada.")
        return True
    return False


def salvar_progresso(estado, indice, tema, status, video_id=""):
    estado["proximo"] = indice + 1
    with open("estado.json", "w", encoding="utf-8") as f:
        json.dump(estado, f, ensure_ascii=False, indent=2)
    novo = not os.path.exists("historico.csv")
    with open("historico.csv", "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if novo:
            w.writerow(["data_utc", "indice", "tema", "status", "video_id"])
        w.writerow([datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), indice, tema, status, video_id])


def montar_imagens(roteiro):
    """Estilo 'desenho': uma ilustração por cena, e foto de banco de imagem nas cenas em que o desenho falhar."""
    termos, tema = roteiro["busca_imagens"], roteiro["tema_imagem"]
    if ESTILO != "desenho" or not desenho_disponivel():
        if ESTILO == "desenho":
            print("⚠️ ESTILO=desenho, mas faltam CLOUDFLARE_ACCOUNT_ID/CLOUDFLARE_API_TOKEN: usando fotos")
        return baixar_imagens(termos, f"{SAIDA}/imagens", tema)
    desenhos = gerar_desenhos(roteiro.get("desenhos") or [""] * len(termos), f"{SAIDA}/desenhos")
    faltam = [i for i, d in enumerate(desenhos) if not d]
    if faltam:
        fotos = baixar_imagens([termos[i] for i in faltam], f"{SAIDA}/imagens", tema)
        for i, foto in zip(faltam, fotos):
            desenhos[i] = foto
    return desenhos


def main():
    publicar_agora = (os.getenv("PUBLICAR") or "false").strip().lower() == "true"
    temas = ler_temas()
    estado = ler_estado()
    indice = estado["proximo"]
    tema_manual = (os.getenv("TEMA_MANUAL") or "").strip()
    if os.getenv("GITHUB_EVENT_NAME") == "schedule" and publicar_agora and not tema_manual and muito_cedo():
        return
    if tema_manual:
        categoria, tema = "Educação financeira", tema_manual  # não mexe na fila da lista
    else:
        categoria, tema = temas[indice % len(temas)]
    print(f"💰 Tema: {tema} ({categoria}) | manual={bool(tema_manual)} | publicar={publicar_agora}")

    os.makedirs(SAIDA, exist_ok=True)

    roteiro = gerar_roteiro(tema, categoria, indice)
    if roteiro is None:
        print("⏭️ Tema pulado: o roteiro não passou nas regras de segurança 3 vezes.")
        if publicar_agora and not tema_manual:
            salvar_progresso(estado, indice, tema, "pulado")
        return
    print(f"📜 {roteiro['titulo']} [{roteiro['formato']}]")
    print(f"🔎 Imagens: tema '{roteiro['tema_imagem']}' | {roteiro['busca_imagens']}")

    imagens = montar_imagens(roteiro)
    musicas = glob.glob("assets/musica/*.mp3")
    musica = random.choice(musicas) if musicas else None

    pasta = f"{SAIDA}/pt"
    os.makedirs(pasta, exist_ok=True)
    with open(f"{pasta}/roteiro.json", "w", encoding="utf-8") as f:
        json.dump(roteiro, f, ensure_ascii=False, indent=2)
    inicios = gerar_narracao(roteiro["narracao"], f"{pasta}/audio.mp3", f"{pasta}/legenda.srt", "pt",
                             falas=roteiro["falas"])
    for n, (t, fala) in enumerate(zip(inicios, roteiro["falas"])):
        print(f"   🎬 cena {n + 1} em {t:5.1f}s: {fala[:60]}")
    with open(f"{pasta}/aviso.txt", "w", encoding="utf-8") as f:
        f.write(AVISO)
    video = f"{pasta}/video.mp4"
    marca = next(iter(glob.glob("assets/marca/pt.*")), None)  # logo do canal, se existir
    montar_video(imagens, f"{pasta}/audio.mp3", f"{pasta}/legenda.srt", f"{pasta}/aviso.txt",
                 video, musica, inicios=inicios, marca=marca)

    if not publicar_agora:
        print("🧪 Modo teste: vídeo gerado, mas não publicado. Baixe em Actions > Artifacts.")
        return

    if not credenciais_ok():
        raise RuntimeError("Faltam os secrets do YouTube (YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN)")
    vid = publicar(video, f"{roteiro['titulo']} #shorts", roteiro["descricao"], roteiro["tags"], roteiro["fonte"])
    if tema_manual:
        salvar_progresso(estado, indice - 1, tema, "publicado (manual)", vid)  # fila continua igual
    else:
        salvar_progresso(estado, indice, tema, "publicado", vid)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"❌ Erro: {e}")
        sys.exit(1)
