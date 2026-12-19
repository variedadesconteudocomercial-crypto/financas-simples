from desenhos import gerar_desenho, para_vertical

for n, cena in enumerate(roteiro["cenas"]):
    bruto = f"tmp/cena_{n}_raw.png"
    final = f"tmp/cena_{n}.png"
    if gerar_desenho(cena["desenho"], bruto):
        para_vertical(bruto, final)
    else:
        ...  # fallback: o código antigo do Pexels
