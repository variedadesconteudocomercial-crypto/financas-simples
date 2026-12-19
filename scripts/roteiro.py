# roteiro.py — gera o roteiro em CENAS (trecho da fala + imagem) com o Gemini (grátis),
# confere as regras de segurança financeira e devolve tudo pronto para narração e vídeo
import json
import os
import re
import time

import requests

MODELO = (os.getenv("GEMINI_MODELO") or "gemini-3.5-flash-lite").strip()

# Formatos que se alternam, para os vídeos não parecerem todos feitos no mesmo molde
FORMATOS = [
    "Erro caro: mostre um erro comum que custa dinheiro às pessoas no dia a dia e como evitá-lo.",
    "Conta na ponta do lápis: use UM exemplo numérico simples, redondo e fictício (diga que é um exemplo) e mostre o que a conta revela.",
    "Mito ou verdade: comece com uma crença popular sobre dinheiro e explique o que realmente acontece.",
    "Direito que pouca gente conhece: explique um direito do consumidor, do trabalhador ou do cliente de banco, citando o órgão ou a lei, sem prometer resultado.",
    "Três passos: abra com uma pergunta ou fato específico e depois entregue 3 passos práticos e seguros.",
    "Situação real: comece com uma cena comum do dia a dia (ex.: o salário acaba antes do fim do mês) e mostre o caminho para melhorar.",
    "Antes e depois: compare duas escolhas parecidas do dia a dia e o que muda no bolso em cada uma.",
    "Como funciona: explique de forma simples algo que todo mundo usa e quase ninguém entende (juros, fatura, score, parcelamento...).",
    "Alerta calmo: explique como funciona uma armadilha ou golpe comum e como se proteger, sem exagerar no medo.",
]

# Jeitos de abrir o vídeo (também giram, para o gancho não ser sempre igual)
GANCHOS = [
    "uma pergunta direta que o espectador já se fez",
    "um número ou fato específico e inesperado",
    "uma afirmação que contraria o senso comum",
    "uma situação do dia a dia descrita em uma frase",
]

# Expressões que derrubam um vídeo de finanças. Se aparecerem, o roteiro é refeito.
PROIBIDOS = [
    r"renda garantid",
    r"retorno garantid",
    r"lucro garantid",
    r"rentabilidade garantid",
    r"\bgarantid[oa]s?\b",
    r"fique rico",
    r"ficar rico",
    r"enriquec\w*\s+r[aá]pid",
    r"dobrar (o seu |seu |o )?dinheiro",
    r"sem (nenhum )?risco",
    r"dinheiro f[aá]cil",
    r"milagr",
    r"\bcompre\s+(a |as |o |os )?(a[cç][aã]o|a[cç][oõ]es|bitcoin|cripto)",
    r"invista\s+(em|na|no|nas|nos)\s+(bitcoin|cripto|a[cç][oõ]es|fundos?|bolsa)",
    r"\bapostas?\b|\bbets?\b|cassino|jogo do tigrinho",
    r"limpe? (seu |o )?nome (em|hoje|agora)",
    r"\bsegredo\b.{0,20}\b(ricos|bancos)\b",
]

# Imagens que não podem aparecer no canal
IMAGEM_PROIBIDA = re.compile(
    r"naked|nude|undress|bikini|gun\b|weapon|violen|blood|corpse|dead|casino|gambl|lottery|"
    r"bitcoin|crypto|cigarette|alcohol|drug\b|drugs|cocaine|handcuff|arrest|prison|jail|"
    r"private jet|yacht|lamborghini|ferrari|mansion",
    re.IGNORECASE,
)

# Animais: não combinam com o canal
ANIMAIS = re.compile(
    r"\b(animals?|pets?|wildlife|zoo|dogs?|puppy|cats?|kitten|horses?|cows?|pigs?|sheep|goats?|"
    r"rabbits?|mouse|mice|rats?|birds?|parrots?|owls?|eagles?|ducks?|hens?|rooster|penguins?|"
    r"sharks?|dolphins?|whales?|lions?|tigers?|bears?|bulls?|elephants?|monkeys?|insects?|bees?|"
    r"butterfl(y|ies)|spiders?|snakes?|frogs?|turtles?|fur)\b",
    re.IGNORECASE,
)

PROMPT = """Você é roteirista de um canal de educação financeira simples e honesta no YouTube Shorts, em português do Brasil, para quem está começando, tem pouco dinheiro sobrando ou está endividado.

Tema: {tema}
Categoria: {categoria}
Formato: {formato}
Jeito de abrir o vídeo (gancho): {gancho}

REGRAS DE SEGURANÇA (obrigatórias):
- Conteúdo apenas educativo. Não recomende produto financeiro, banco, corretora, ação, fundo, criptomoeda, empresa de renegociação nem aposta.
- Não prometa lucro, renda, enriquecimento, retorno ou resultado garantido. Não diga "fique rico" nem "dinheiro fácil".
- Não dê valores que mudam com o tempo (taxa Selic, juros do cartão, salário mínimo, tetos, prazos de lei) sem dizer para conferir o valor atual no site do órgão oficial.
- Exemplos com números devem ser redondos, fictícios e identificados como exemplo.
- Informe só o que é consenso em fontes oficiais (Banco Central, Senacon e Procon, Tesouro Nacional, CVM, INSS, Receita Federal, Caixa/FGTS, legislação brasileira). Se não tiver certeza, não afirme.
- Não use medo, culpa nem tom alarmista. Tom calmo, respeitoso e sem julgar quem está endividado.
- Quando fizer sentido, sugira procurar o Procon, o banco oficialmente ou um profissional certificado.

ESTILO:
- A primeira frase é o gancho (até 14 palavras), sem "Olá" e sem "Neste vídeo". Ela abre uma curiosidade concreta, não só anuncia o tema.
  Proibido "incrível", "surpreendente", "chocante", "de um jeito", "segredo".
- Linguagem simples, frases curtas, como quem conversa. Termos técnicos só se forem explicados na mesma frase.
- Entre 110 e 140 palavras no total, somando todas as falas (cerca de 50 segundos falados).
- Tenha UM ponto prático que a pessoa possa fazer ainda hoje.
- Sem emojis, sem hashtags, sem markdown, sem símbolos de lista: escreva do jeito que se fala.
- A última fala termina com uma frase curta convidando a seguir o canal (sem pedir like).
- Não coloque aviso legal na narração (ele já aparece na tela e na descrição).

CENAS (o vídeo troca de imagem no momento em que cada fala começa):
- Divida a narração em 6 a 8 cenas, na ordem. Cada cena tem uma "fala" (1 ou 2 frases, de 12 a 25 palavras) e uma "imagem".
- "imagem": de 2 a 3 palavras EM INGLÊS, só substantivos e adjetivos concretos, que mostram exatamente o que aquela fala diz.
  Use palavras que aparecem como etiqueta (tag) de foto em bancos de imagem, sem "person", "with", "of", "holding".
  Ex.: "credit card", "calculator coins", "piggy bank", "shopping cart", "supermarket receipt", "wallet cash", "notebook budget",
  "smartphone banking", "paying bills", "grocery shopping", "house keys", "salary envelope".
- "desenho": UMA frase curta EM INGLÊS (10 a 20 palavras) descrevendo uma ilustração de desenho animado que explica a fala:
  um ou dois personagens simples e objetos concretos fazendo a ação (ex.: "a worried cartoon man looking at a long credit card bill
  while a calculator and coins sit on the table"). Sem texto, sem letras, sem números, sem logotipos, sem marcas, sem personagens
  famosos. Um único assunto central por cena.
- "tema_imagem": de 2 a 3 palavras EM INGLÊS com o assunto visual central do tema (ex.: "credit card").
- Proibido termo abstrato ou genérico ("money", "finance", "success", "wealth", "business", "happy people").
- Cada termo deve mostrar de forma LITERAL o objeto ou a ação da fala e, sempre que possível, conter uma palavra do "tema_imagem".

REGRAS DAS IMAGENS (obrigatórias):
- Nada de luxo ostensivo (iates, carros de luxo, mansões, jatos), cassino, apostas, criptomoedas, armas, violência, nudez.
- Nada de animais. Mostre objetos do dia a dia, ambientes comuns e pessoas comuns.

Responda SOMENTE com um JSON neste formato:
{{
  "titulo": "até 70 caracteres, honesto, sem caixa alta exagerada e sem prometer o que o vídeo não entrega",
  "tema_imagem": "assunto visual central em inglês",
  "cenas": [
    {{"fala": "trecho da narração", "imagem": "termo em inglês que mostra essa fala", "desenho": "descrição curta da ilustração em inglês"}}
  ],
  "descricao": "2 ou 3 frases resumindo o vídeo",
  "tags": ["8 a 12 tags em português"],
  "fonte": "órgão oficial de referência para a informação principal"
}}"""


def _chamar_gemini(prompt):
    chave = os.environ["GEMINI_API_KEY"].strip()  # .strip() evita erro 401 por espaço/quebra de linha no secret
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODELO}:generateContent?key={chave}"
    corpo = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.9},
    }
    for tentativa in range(6):
        r = requests.post(url, json=corpo, timeout=120)
        if r.status_code in (429, 500, 503):  # limite ou servidor ocupado: espera e tenta de novo
            time.sleep(20 * (tentativa + 1))
            continue
        r.raise_for_status()
        try:
            texto = r.json()["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError):  # resposta vazia ou bloqueada: tenta de novo
            print(f"⚠️ Gemini devolveu resposta sem texto (tentativa {tentativa + 1}); tentando de novo")
            time.sleep(5)
            continue
        dados = _ler_json(texto)
        if dados is not None:
            return dados
        print(f"⚠️ Gemini devolveu JSON inválido (tentativa {tentativa + 1}): {texto[:200]!r}")
        corpo["generationConfig"]["temperature"] = 0.6
        time.sleep(3)
    raise RuntimeError("Gemini não respondeu com um JSON válido depois de 6 tentativas")


def _ler_json(texto):
    """Lê o JSON da resposta e conserta os defeitos mais comuns (cerca de código, vírgula sobrando)."""
    texto = texto.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    candidatos = [texto]
    ini, fim = texto.find("{"), texto.rfind("}")
    if ini != -1 and fim > ini:
        candidatos.append(texto[ini:fim + 1])
    for c in candidatos:
        for t in (c, re.sub(r",\s*([}\]])", r"\1", c)):
            try:
                d = json.loads(t)
                if isinstance(d, dict):
                    return d
            except json.JSONDecodeError:
                pass
    return None


def _limpar_falas(lista):
    return [" ".join(str(f).split()) for f in lista if str(f).strip()]


def problemas(dados):
    """Lista o que está errado no roteiro (vazio = aprovado)."""
    erros = [f"campo vazio: {c}" for c in ("titulo", "falas", "descricao", "tags", "fonte", "tema_imagem") if not dados.get(c)]
    if erros:
        return erros
    falas = dados["falas"]
    if not 4 <= len(falas) <= 10:
        erros.append(f"{len(falas)} cenas")
    if re.search(r"incr[ií]vel|surpreendente|chocante|de um jeito|segredo", falas[0].lower()):
        erros.append("gancho vago na primeira fala")
    palavras = len(dados["narracao"].split())
    if not 80 <= palavras <= 170:
        erros.append(f"narração com {palavras} palavras")
    texto = (dados["titulo"] + " " + dados["narracao"]).lower()
    for padrao in PROIBIDOS:
        if re.search(padrao, texto):
            erros.append(f"termo proibido: {padrao}")
    for termo in dados["busca_imagens"] + [dados["tema_imagem"]]:
        if not termo or IMAGEM_PROIBIDA.search(termo) or ANIMAIS.search(termo):
            erros.append(f"imagem proibida ou vazia: '{termo}'")
    for d in dados.get("desenhos", []):
        if d and (IMAGEM_PROIBIDA.search(d) or ANIMAIS.search(d)):
            erros.append(f"desenho proibido: '{d[:50]}'")
    return erros


def gerar_roteiro(tema, categoria, indice):
    """Roteiro em português, em cenas. Devolve None se não passar nas regras 3 vezes (o tema é pulado)."""
    formato = FORMATOS[indice % len(FORMATOS)]
    gancho = GANCHOS[(indice // len(FORMATOS) + indice % len(FORMATOS)) % len(GANCHOS)]
    prompt = PROMPT.format(tema=tema, categoria=categoria, formato=formato, gancho=gancho)
    for tentativa in range(1, 4):
        dados = _chamar_gemini(prompt)
        cenas = [c for c in (dados.get("cenas") or []) if isinstance(c, dict) and str(c.get("fala", "")).strip()]
        dados["falas"] = _limpar_falas(c["fala"] for c in cenas)
        dados["busca_imagens"] = [" ".join(str(c.get("imagem", "")).split()) for c in cenas]
        dados["desenhos"] = [" ".join(str(c.get("desenho", "")).split()) for c in cenas]
        dados["narracao"] = " ".join(dados["falas"])
        dados["tema_imagem"] = " ".join(str(dados.get("tema_imagem", "")).split())
        erros = problemas(dados)
        if not erros:
            if dados["busca_imagens"] and dados["tema_imagem"]:
                dados["busca_imagens"][-1] = dados["tema_imagem"]  # última cena: imagem do assunto
            dados["titulo"] = dados["titulo"].strip()[:90]
            dados["formato"] = formato.split(":")[0]
            return dados
        print(f"⚠️ Roteiro reprovado (tentativa {tentativa}): {erros}")
    return None
