# 💰 Finanças Simples

Canal dark de educação financeira para iniciantes no YouTube Shorts, automático e gratuito, rodando só no GitHub Actions (sem PC, sem Docker).

## ⚠️ Aviso
Conteúdo educativo. Não é recomendação de investimento nem aconselhamento profissional.

## 🔁 Como funciona
1. Pega o próximo tema de `temas.txt` (formato `categoria | tema`)
2. **Gemini** escreve o roteiro em cenas, girando 9 formatos e 4 estilos de gancho para os vídeos não saírem todos iguais
3. Um **filtro de segurança** reprova promessa de ganho, recomendação de produto, aposta, "fique rico" etc. Refaz até 3 vezes e, se não passar, pula o tema
4. **Edge-TTS** gera a voz e a legenda sincronizada
5. **Pexels/Pixabay/Openverse** fornecem uma foto vertical por cena
6. **FFmpeg** monta o Short 1080x1920
7. Publica no YouTube e salva o progresso em `estado.json` e `historico.csv`

## 🔑 Configuração (Settings → Secrets and variables → Actions)
| Nome | Tipo | Obrigatório |
|---|---|---|
| `GEMINI_API_KEY` | Secret | sim |
| `PIXABAY_KEY` | Secret | sim (ou PEXELS_KEY) |
| `PEXELS_KEY` | Secret | opcional |
| `YT_CLIENT_ID` | Secret | sim |
| `YT_CLIENT_SECRET` | Secret | sim |
| `YT_REFRESH_TOKEN` | Secret | sim (gerado escolhendo o canal de finanças) |
| `GEMINI_MODELO` | Variable | opcional (padrão gemini-3.5-flash-lite) |
| `CLOUDFLARE_ACCOUNT_ID` | Secret | só no modo desenho |
| `CLOUDFLARE_API_TOKEN` | Secret | só no modo desenho (Workers AI) |
| `ESTILO` | Variable | `desenho` (ilustrações) ou `foto` (padrão) |
| `VOZ_TTS` | Variable | opcional (padrão pt-BR-FranciscaNeural) |
| `PRIVACIDADE` | Variable | opcional (padrão public) |

## ▶️ Testar
Actions → **Finanças Simples** → Run workflow → `publicar = false`. Baixe o vídeo em **Artifacts** e confira. Quando estiver bom, rode com `publicar = true`; depois a agenda (11h30 e 19h30 de Brasília) publica sozinha.
