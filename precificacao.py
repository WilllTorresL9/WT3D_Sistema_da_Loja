"""
precificacao.py — Cálculo de CUSTO e PREÇO das peças, conforme o modelo de custos da WT3D.

CUSTO DA PEÇA (produto multicor: a parcela do filamento é a soma de cada filamento usado):
    C = [ Σ(g × p_g) × (1 + perda)
          + h × (kWh × tarifa + depreciação + manutenção + fixo_h)
          + t_MO × valor_h ] × (1 + falhas)

    g       = gramas do fatiador          p_g    = preço por grama do filamento
    h       = horas de impressão          kWh    = consumo médio da impressora por hora
    depreciação = preço da impressora ÷ horas de vida útil
    fixo_h  = custos fixos do mês ÷ horas de impressão esperadas no mês
    t_MO    = horas de trabalho seu (preparo + acabamento)

PREÇO ("de dentro para fora"):
    Preço = (Custo + embalagem + taxa fixa da plataforma) ÷ (1 − taxas% − margem%)
    Assim, depois de pagar as taxas da plataforma, sobra exatamente a margem desejada.
"""

import pandas as pd

import banco


def parametros():
    """Junta as Configurações e já calcula os valores por hora de máquina."""
    p = banco.carregar_config()
    total_fixos = float(banco.custos_fixos()["valor"].sum())
    p["total_fixos_mes"] = total_fixos
    p["fixo_h"] = total_fixos / p["horas_mes"] if p["horas_mes"] > 0 else 0.0
    p["deprec_h"] = p["preco_impressora"] / p["vida_util_h"] if p["vida_util_h"] > 0 else 0.0
    p["energia_h"] = p["consumo_kwh_h"] * p["tarifa_kwh"]
    p["maquina_h"] = p["energia_h"] + p["deprec_h"] + p["manutencao_h"] + p["fixo_h"]
    return p


def calcular_custo(filamentos, horas, minutos_trabalho, p):
    """Calcula o custo da peça item a item. Devolve a tabela de composição e o custo total.

    filamentos: lista com um item por filamento usado na peça (produto multicor = vários itens):
        [{"rotulo": "F001 — PLA Azul", "gramas": 35.0, "preco_kg": 100.0}, ...]
    """
    br = banco.br
    itens = []

    # Uma linha por filamento: gramas × preço por grama
    filamento = 0.0
    for f in filamentos:
        preco_g = f["preco_kg"] / 1000
        valor = f["gramas"] * preco_g
        filamento += valor
        itens.append((f"Filamento · {f['rotulo']}", f"{br(f['gramas'], 0)} g × R$ {br(preco_g, 3)}/g", valor))
    if not filamentos:
        itens.append(("Filamento", "nenhum filamento informado", 0.0))

    perda = filamento * p["perda_pct"] / 100
    energia = horas * p["energia_h"]
    depreciacao = horas * p["deprec_h"]
    manutencao = horas * p["manutencao_h"]
    fixos = horas * p["fixo_h"]
    horas_mo = minutos_trabalho / 60
    mao_de_obra = horas_mo * p["valor_hora"]
    subtotal = filamento + perda + energia + depreciacao + manutencao + fixos + mao_de_obra
    falhas = subtotal * p["falhas_pct"] / 100
    total = subtotal + falhas

    h = br(horas, 2)
    itens += [
        (f"Perda de material ({br(p['perda_pct'], 0)}%)", f"R$ {br(filamento, 2)} × {br(p['perda_pct'], 0)}%", perda),
        ("Energia", f"{h} h × {br(p['consumo_kwh_h'], 2)} kWh × R$ {br(p['tarifa_kwh'], 2)}", energia),
        ("Depreciação da impressora", f"{h} h × R$ {br(p['deprec_h'], 2)}/h", depreciacao),
        ("Manutenção e peças", f"{h} h × R$ {br(p['manutencao_h'], 2)}/h", manutencao),
        ("Custos fixos do mês", f"{h} h × R$ {br(p['fixo_h'], 2)}/h", fixos),
        ("Mão de obra", f"{br(horas_mo, 2)} h × R$ {br(p['valor_hora'], 2)}/h", mao_de_obra),
        ("Subtotal", "", subtotal),
        (f"Reserva para falhas ({br(p['falhas_pct'], 0)}%)", f"R$ {br(subtotal, 2)} × {br(p['falhas_pct'], 0)}%", falhas),
        ("Custo total da peça", "", total),
    ]
    composicao = pd.DataFrame(itens, columns=["Item", "Cálculo", "Valor"])
    return composicao, total


def lista_para_custo(lista):
    """Converte a lista de filamentos de um produto ({filamento_codigo, gramas}) no formato do cálculo,
    buscando o preço por kg de cada filamento (sem cadastro = preço padrão das Configurações)."""
    return [{"rotulo": f["filamento_codigo"] or "preço padrão", "gramas": float(f["gramas"]),
             "preco_kg": banco.preco_filamento_kg(f["filamento_codigo"])} for f in lista]


def precos_por_plataforma(custo, margem_pct, p, tabela_plataformas=None):
    """Preço sugerido em cada plataforma ativa.
    Plataformas com faixa de preço (ex.: Shopee) só aparecem se o preço calculado cair na faixa."""
    if tabela_plataformas is None:
        tabela_plataformas = banco.plataformas()
    ativas = tabela_plataformas[tabela_plataformas["ativo"] != "Não"]

    linhas = []
    for pl in ativas.itertuples():
        taxa_pct = (pl.comissao_pct + pl.outras_pct) / 100
        divisor = 1 - taxa_pct - margem_pct / 100
        if divisor <= 0:
            linhas.append({"Plataforma": pl.nome, "Preço sugerido": None, "Taxas": None,
                           "Lucro": None, "Observação": "Taxas + margem passam de 100%"})
            continue
        preco = (custo + p["embalagem"] + pl.taxa_fixa) / divisor
        # Confere se o preço caiu dentro da faixa da plataforma (faixa_ate = 0 significa "sem limite")
        dentro = preco >= pl.faixa_de and (pl.faixa_ate <= 0 or preco <= pl.faixa_ate)
        if not dentro:
            continue
        taxas = preco * taxa_pct + pl.taxa_fixa
        linhas.append({"Plataforma": pl.nome, "Preço sugerido": preco, "Taxas": taxas,
                       "Lucro": preco * margem_pct / 100, "Observação": ""})
    return pd.DataFrame(linhas, columns=["Plataforma", "Preço sugerido", "Taxas", "Lucro", "Observação"])


def preco_venda_direta(custo, margem_pct, p):
    """Preço sugerido para venda direta (sem taxa de plataforma)."""
    divisor = 1 - margem_pct / 100
    return (custo + p["embalagem"]) / divisor if divisor > 0 else 0.0


def custo_do_produto(linha, p):
    """Custo ATUAL de um produto já cadastrado (recalculado com as Configurações e preços de hoje)."""
    filamentos = lista_para_custo(banco.filamentos_do_produto(linha["codigo"]))
    _, total = calcular_custo(filamentos, float(linha["tempo_impressao_h"]),
                              float(linha["tempo_trabalho_min"]), p)
    return total


def custo_variacao(linha, cor, tamanho, p):
    """Custo ATUAL de uma variação do produto (cor e tamanho). Vazios = cor e tamanho padrão.
    Usa os filamentos da cor e o consumo/tempo do tamanho (veja banco.consumo_variacao)."""
    c = banco.consumo_variacao(linha["codigo"], cor, tamanho, produto=dict(linha))
    _, total = calcular_custo(lista_para_custo(c["filamentos"]), c["tempo_h"],
                              float(linha["tempo_trabalho_min"]), p)
    return total
