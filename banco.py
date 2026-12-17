"""
banco.py — Toda a parte de DADOS do Sistema da Loja WT3D.

Este arquivo funciona de dois jeitos:

1) MODO GOOGLE SHEETS (oficial)
   Quando existe a credencial no arquivo de segredos (.streamlit/secrets.toml no computador,
   ou em "Secrets" no Streamlit Cloud), os dados ficam na planilha do Google.

2) MODO TESTE (local)
   Se não houver credencial, os dados ficam em arquivos CSV na pasta "dados".
   Serve para testar o sistema no computador antes de ligar a planilha.

As páginas do sistema só chamam as funções daqui — elas não precisam saber onde o dado está.
"""

import os
from datetime import datetime, timedelta
from urllib.parse import quote
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import streamlit as st

# =====================================================================
# 1. LISTAS FIXAS DO SISTEMA (pode editar à vontade)
# =====================================================================

CATEGORIAS = ["Chaveiros", "Decoração", "Utilidades", "Suportes", "Brinquedos",
              "Personalizados", "Peças técnicas", "Outros"]
MATERIAIS = ["PLA", "PETG", "TPU", "ABS", "ASA", "Outro"]
MOTIVOS = ["Produção", "Venda", "Compra/Recebimento", "Brinde/Amostra",
           "Perda/Defeito", "Ajuste de contagem", "Outro"]
MOTIVOS_FILAMENTO = ["Compra", "Uso em produção", "Teste/Calibração", "Perda",
                     "Ajuste de contagem", "Outro"]
# Insumos: tudo o que vai junto com a peça além do filamento (embalagem, plástico-bolha, iluminação...).
# Categoria nova digitada no cadastro também é aceita. A categoria "Embalagem" tem uma regra no preço:
# produto que usa insumo de Embalagem não soma a "Embalagem por pedido" das Configurações (evita contar 2x).
CATEGORIAS_INSUMO = ["Embalagem", "Proteção (plástico-bolha)", "Iluminação", "Fixação (ímã, parafuso, cola)",
                     "Etiqueta e adesivo", "Outros"]
CATEGORIA_EMBALAGEM = "Embalagem"
UNIDADES_INSUMO = ["un", "par", "m", "cm", "g", "ml", "folha"]
MOTIVOS_INSUMO = ["Compra", "Uso em produção", "Perda/avaria", "Ajuste de contagem", "Outro"]
PRIORIDADES = ["Alta", "Média", "Baixa"]
STATUS_ABERTOS = ["Planejado", "Imprimindo"]        # ordens que ainda estão na fila
STATUS_FECHADOS = ["Concluído", "Cancelado"]         # ordens encerradas

# Categorias que aparecem como FILTROS no site da loja (mesma lista do js/produtos.js do site).
# Categoria nova aqui também vira filtro no site sozinha.
CATEGORIAS_SITE = ["Natal", "Páscoa", "Geek", "Futebol", "Religioso", "Casa e Escritório",
                   "Personalizados"]

# Nome de cada aba da planilha e suas colunas.
# Regra: colunas novas entram sempre no FINAL da lista (assim abas antigas continuam alinhadas).
COLUNAS = {
    "produtos": ["codigo", "nome", "categoria", "material", "cor", "tempo_impressao_h",
                 "filamento_g", "custo", "preco_venda", "estoque_minimo", "ativo", "criado_em",
                 "filamento_codigo", "tempo_trabalho_min", "margem_pct", "tamanho_padrao",
                 # Envio (frete do site): peso já embalado (g) e embalagem "CxLxA" em cm — tamanho padrão
                 "peso_g", "embalagem_cm",
                 # Caminho do arquivo para imprimir (.3mf / .stl) no computador — só o caminho, nada vai p/ nuvem
                 "arquivo_impressao"],
    # variacao = texto para leitura ("Vermelho · Grande"); cor/tamanho vazios = padrão do produto
    "movimentacoes": ["data", "codigo", "tipo", "quantidade", "origem", "observacao", "variacao",
                      "cor", "tamanho"],
    # cor / tamanho vazios = cor padrão / tamanho padrão do produto
    "producao": ["id", "codigo", "quantidade", "prioridade", "data_prevista", "status",
                 "observacao", "criado_em", "concluido_em", "iniciado_em", "cliente", "cor", "tamanho"],
    "imagens": ["codigo", "imagem", "atualizado_em"],
    # Filamentos de cada produto (um produto multicor tem uma linha por filamento).
    # variacao = nome da variação de cor; vazio = cor padrão do produto.
    "produto_filamentos": ["codigo_produto", "filamento_codigo", "gramas", "variacao"],
    # Variações de tamanho (o tamanho padrão fica no próprio produto).
    # gramas_total = consumo total na cor padrão; tempo_h = tempo de impressão desse tamanho.
    # peso_g / embalagem_cm vazios (ou 0) = usa os do tamanho padrão
    "produto_tamanhos": ["codigo_produto", "tamanho", "medidas", "gramas_total", "tempo_h",
                         "preco_venda", "ordem", "peso_g", "embalagem_cm"],
    # Fotos de anúncio de cada produto (o arquivo original fica no Google Drive;
    # aqui ficam o ID do arquivo, o link para o site e uma miniatura para mostrar no sistema)
    "produto_fotos": ["codigo_produto", "arquivo_id", "arquivo_nome", "url", "miniatura", "capa",
                      "ordem", "enviado_em"],
    "filamentos": ["codigo", "material", "cor", "marca", "preco_kg", "peso_rolo_g",
                   "estoque_minimo_g", "ativo", "criado_em"],
    "mov_filamentos": ["data", "codigo", "tipo", "gramas", "origem", "observacao"],
    # Insumos (embalagem, plástico-bolha, iluminação...). custo_unitario = preco_compra ÷ qtd_compra.
    "insumos": ["codigo", "nome", "categoria", "unidade", "preco_compra", "qtd_compra", "custo_unitario",
                "estoque_minimo", "ativo", "criado_em"],
    "mov_insumos": ["data", "codigo", "tipo", "quantidade", "origem", "observacao"],
    # Insumos de cada produto: quantidade POR PEÇA (vale para todas as cores e tamanhos)
    "produto_insumos": ["codigo_produto", "insumo_codigo", "quantidade"],
    "clientes": ["codigo", "nome", "sobrenome", "local", "telefone", "criado_em", "cpf", "email"],
    "configuracoes": ["chave", "valor"],
    "custos_fixos": ["descricao", "valor"],
    "plataformas": ["nome", "taxa_fixa", "comissao_pct", "outras_pct", "faixa_de", "faixa_ate", "ativo"],
    # Configuração de cada produto no site (uso interno do sistema)
    # Categorias do site criadas pelo usuário (ficam disponíveis para todos os produtos)
    "categorias_site": ["categoria", "criada_em"],
    "site": ["codigo", "publicar", "nome_site", "categorias", "preco_modo", "preco_site",
             "descricao", "detalhes", "cores", "imagem", "destaque", "personalizavel", "atualizado_em"],
    # Catálogo PÚBLICO lido pelo site (gerado automaticamente — não editar à mão)
    "catalogo_site": ["codigo", "nome", "categorias", "preco", "descricao", "detalhes", "cores",
                      "imagem", "destaque", "personalizavel", "ativo", "fotos", "tamanhos",
                      # Envio (frete): peso embalado e embalagem do tamanho padrão + de cada tamanho
                      "peso_g", "embalagem_cm", "envio_tamanhos"],
    # Pedidos pagos no site — aba PRIVADA (CPF e endereço: nunca publicar na web).
    # Quem cria as linhas é o site (função do Netlify). O sistema só lê e atualiza as colunas
    # de acompanhamento (COLUNAS_ACOMPANHAMENTO_PEDIDO). Contrato: claude/especificacao-sistema-vendas-site.md
    "pedidos_site": ["pedido_id", "data_hora", "status_pagamento", "mp_pagamento_id", "forma_pagamento",
                     "cliente_nome", "cliente_cpf", "cliente_telefone", "cliente_email",
                     "cep", "logradouro", "numero", "complemento", "bairro", "cidade", "uf",
                     "entrega_tipo", "frete_servico", "frete_valor", "frete_prazo_dias",
                     "itens", "subtotal", "total", "observacao",
                     "status_pedido", "ordens", "codigo_rastreio", "atualizado_em"],
}

# Abas que o SITE também escreve: o sistema nunca reescreve a aba inteira nem reordena o cabeçalho
ABAS_COMPARTILHADAS = {"pedidos_site"}
COLUNAS_LIVRES_SITE = 10     # colunas vazias sempre sobrando nas abas compartilhadas (o site cria colunas no final)
COLUNAS_ACOMPANHAMENTO_PEDIDO = ["status_pedido", "ordens", "codigo_rastreio", "atualizado_em"]
STATUS_PEDIDO = ["novo", "em_producao", "pronto", "enviado", "retirado", "cancelado"]
NOMES_STATUS_PEDIDO = {"novo": "Novo", "em_producao": "Em produção", "pronto": "Pronto",
                       "enviado": "Enviado", "retirado": "Retirado", "cancelado": "Cancelado"}

# Colunas que são números (todas as outras são texto)
NUMERICAS = {
    "produtos": ["tempo_impressao_h", "filamento_g", "custo", "preco_venda", "estoque_minimo",
                 "tempo_trabalho_min", "margem_pct", "peso_g"],
    "movimentacoes": ["quantidade"],
    "producao": ["quantidade"],
    "imagens": [],
    "produto_filamentos": ["gramas"],
    "produto_tamanhos": ["gramas_total", "tempo_h", "preco_venda", "ordem", "peso_g"],
    "produto_fotos": ["ordem"],
    "filamentos": ["preco_kg", "peso_rolo_g", "estoque_minimo_g"],
    "mov_filamentos": ["gramas"],
    "insumos": ["preco_compra", "qtd_compra", "custo_unitario", "estoque_minimo"],
    "mov_insumos": ["quantidade"],
    "produto_insumos": ["quantidade"],
    "clientes": [],
    "configuracoes": ["valor"],
    "custos_fixos": ["valor"],
    "plataformas": ["taxa_fixa", "comissao_pct", "outras_pct", "faixa_de", "faixa_ate"],
    "site": ["preco_site"],
    "categorias_site": [],
    "catalogo_site": [],
    "pedidos_site": ["frete_valor", "frete_prazo_dias", "subtotal", "total"],
}

PASTA_LOCAL = "dados"   # pasta usada no modo teste

# ---------- Valores iniciais das Configurações (do modelo de custos da WT3D) ----------
CONFIG_PADRAO = {
    "preco_filamento_kg": 100.00,  # preço padrão do filamento (R$/kg) quando o produto não tem filamento escolhido
    "perda_pct": 10.0,             # perda de material: purga, suportes, testes (%)
    "consumo_kwh_h": 0.10,         # consumo médio da impressora (kWh por hora) — A1 ≈ 0,1
    "tarifa_kwh": 1.00,            # tarifa de energia (R$/kWh) — use o valor da sua conta de luz
    "preco_impressora": 3800.00,   # preço pago na impressora (R$)
    "vida_util_h": 4000.0,         # horas de vida útil planejadas
    "manutencao_h": 0.50,          # manutenção e peças (R$ por hora de impressão)
    "horas_mes": 160.0,            # horas de impressão esperadas no mês (divide os custos fixos)
    "valor_hora": 30.00,           # valor da sua hora de trabalho (R$/h)
    "falhas_pct": 10.0,            # reserva para falhas sobre o subtotal (%)
    "embalagem": 2.00,             # embalagem por pedido (R$)
    "margem_pct": 30.0,            # margem de lucro padrão (%)
}
CUSTOS_FIXOS_PADRAO = [("DAS do MEI", 82.05), ("Internet", 0.0), ("Anúncios pagos", 0.0),
                       ("Contador", 0.0), ("Aluguel de espaço", 0.0), ("Softwares pagos", 0.0)]
# Shopee: comissão por faixa de preço (vigente desde 01/10/2026 — confira sempre na Central do Vendedor)
PLATAFORMAS_PADRAO = [
    ("Venda direta (Pix/dinheiro)", 0.00, 0.0, 0.0, 0.0, 0.0, "Sim"),
    ("Shopee (até R$ 79,99)", 4.50, 20.0, 0.0, 0.0, 79.99, "Sim"),
    ("Shopee (R$ 80 a R$ 99,99)", 16.00, 14.0, 0.0, 80.0, 99.99, "Sim"),
    ("Shopee (R$ 100 a R$ 199,99)", 20.00, 14.0, 0.0, 100.0, 199.99, "Sim"),
    ("Shopee (acima de R$ 200)", 26.00, 14.0, 0.0, 200.0, 0.0, "Sim"),
]
# Mercado Pago (vendas pelo site) — taxas consultadas em 13/12/2026 (conferir no app do Mercado Pago,
# em Seu negócio › Custos). Cartão com recebimento na hora; recebendo em 14 dias = 4,49% e em 30 dias = 3,99%.
PLATAFORMAS_MERCADO_PAGO = [
    ("Mercado Pago (site) — Pix", 0.00, 0.99, 0.0, 0.0, 0.0, "Sim"),
    ("Mercado Pago (site) — Cartão de crédito", 0.00, 4.98, 0.0, 0.0, 0.0, "Sim"),
    ("Mercado Pago (site) — Boleto", 3.99, 0.0, 0.0, 0.0, 0.0, "Sim"),
]
PLATAFORMAS_PADRAO = PLATAFORMAS_PADRAO + PLATAFORMAS_MERCADO_PAGO


# =====================================================================
# 2. CONEXÃO COM O GOOGLE SHEETS
# =====================================================================

def _credencial_google():
    """Lê a credencial da conta de serviço nos segredos. Aceita dois formatos:
    - gcp_json: o conteúdo do arquivo .json baixado do Google Cloud, colado entre três aspas;
    - [gcp_service_account]: os campos do .json escritos no formato TOML."""
    import json
    try:
        if str(st.secrets.get("gcp_json", "")).strip():
            return json.loads(st.secrets["gcp_json"])
        if "gcp_service_account" in st.secrets:
            return dict(st.secrets["gcp_service_account"])
    except Exception:
        return None
    return None


def usando_google_sheets():
    """Retorna True se existir a credencial do Google e o ID da planilha nos segredos."""
    try:
        return _credencial_google() is not None and bool(id_planilha())
    except Exception:
        return False   # sem arquivo de segredos = modo teste


@st.cache_resource
def _planilha():
    """Abre a planilha do Google uma única vez e guarda a conexão."""
    import gspread
    from google.oauth2.service_account import Credentials

    escopos = ["https://www.googleapis.com/auth/spreadsheets",
               "https://www.googleapis.com/auth/drive"]
    credencial = Credentials.from_service_account_info(_credencial_google(), scopes=escopos)
    cliente = gspread.authorize(credencial)
    try:
        return cliente.open_by_key(id_planilha())
    except Exception as erro:
        email = _credencial_google().get("client_email", "a conta de serviço")
        st.error("Não foi possível abrir a planilha do sistema. Confira nos Secrets se o "
                 "`planilha_id` está correto e se a planilha está compartilhada como Editor com "
                 f"`{email}`. Detalhe técnico: {type(erro).__name__}")
        st.stop()


def id_planilha():
    """ID da planilha a partir dos segredos. Aceita só o ID ou o link inteiro da planilha,
    e remove espaços, aspas e quebras de linha que possam ter vindo junto ao colar."""
    import re
    valor = str(st.secrets.get("planilha_id", "")).strip().strip('"').strip("'").strip()
    achado = re.search(r"/d/([a-zA-Z0-9_-]+)", valor)     # link completo da planilha
    if achado:
        return achado.group(1)
    return re.sub(r"[^a-zA-Z0-9_-]", "", valor)            # só o ID, limpo


@st.cache_resource
def _aba(nome):
    """Pega a aba pelo nome. Se ela não existir, cria já com o cabeçalho."""
    import gspread

    planilha = _planilha()
    try:
        aba = planilha.worksheet(nome)
    except gspread.WorksheetNotFound:
        aba = planilha.add_worksheet(title=nome, rows=1000, cols=len(COLUNAS[nome]))
    # Aba de versão antiga com menos colunas: amplia a grade (o Google não grava fora dela)
    if aba.col_count < len(COLUNAS[nome]):
        aba.add_cols(len(COLUNAS[nome]) - aba.col_count)
    cabecalho = aba.row_values(1)
    if nome in ABAS_COMPARTILHADAS:
        # Aba escrita também pelo site: só cria o cabeçalho se ele não existir e acrescenta no FINAL as
        # colunas que faltarem. Nunca reordena nem apaga colunas (o site encontra as colunas pelo nome).
        faltando = [c for c in COLUNAS[nome] if c not in cabecalho]
        novo = cabecalho + faltando
        # Deixa colunas LIVRES no final da grade: o site acrescenta colunas suas (ex.: email_enviado)
        # e o Google recusa gravar fora da grade. Sem essa folga, o e-mail ao cliente não saía (16/12/2026).
        folga = len(novo) + COLUNAS_LIVRES_SITE
        if aba.col_count < folga:
            aba.add_cols(folga - aba.col_count)
        if faltando:
            aba.update(values=[novo], range_name="A1")
        return aba
    # Garante o cabeçalho certo na linha 1 (também atualiza abas de versões antigas)
    if cabecalho != COLUNAS[nome]:
        aba.update(values=[COLUNAS[nome]], range_name="A1")
    return aba


def _para_python(linhas):
    """Converte números do numpy em números comuns (o Google não aceita os do numpy)."""
    return [[v.item() if hasattr(v, "item") else v for v in linha] for linha in linhas]


def _caminho_local(nome):
    os.makedirs(PASTA_LOCAL, exist_ok=True)
    return os.path.join(PASTA_LOCAL, f"{nome}.csv")


# =====================================================================
# 3. LER E GRAVAR DADOS
# =====================================================================

@st.cache_data(ttl=60)
def ler(nome):
    """Lê uma aba inteira e devolve uma tabela (DataFrame) já com os números convertidos.
    O resultado fica guardado por 60 segundos para o sistema ficar rápido."""
    if usando_google_sheets():
        # numericise_ignore=["all"] = lê tudo como texto (evita "P001" virar número)
        df = pd.DataFrame(_aba(nome).get_all_records(numericise_ignore=["all"]))
    else:
        caminho = _caminho_local(nome)
        df = (pd.read_csv(caminho, dtype=str, keep_default_na=False)
              if os.path.exists(caminho) else pd.DataFrame())

    # Garante que todas as colunas existam, na ordem certa
    for coluna in COLUNAS[nome]:
        if coluna not in df.columns:
            df[coluna] = ""
    df = df[COLUNAS[nome]].copy()

    # Converte as colunas numéricas (aceita vírgula ou ponto como decimal)
    for coluna in NUMERICAS[nome]:
        texto = df[coluna].astype(str).str.replace(",", ".", regex=False)
        df[coluna] = pd.to_numeric(texto, errors="coerce").fillna(0.0)
    return df


def adicionar(nome, registro):
    """Adiciona UMA linha nova no final da aba."""
    if usando_google_sheets():
        linha = _para_python([[registro.get(c, "") for c in COLUNAS[nome]]])[0]
        _aba(nome).append_row(linha, value_input_option="RAW")
    else:
        df = pd.concat([ler(nome), pd.DataFrame([registro])], ignore_index=True)
        df[COLUNAS[nome]].to_csv(_caminho_local(nome), index=False)
    ler.clear()   # limpa a memória para a próxima leitura vir atualizada


def salvar_tudo(nome, df):
    """Regrava a aba inteira (usado quando editamos linhas que já existiam).
    Não vale para abas compartilhadas com o site (pedidos_site): use atualizar_pedido_site."""
    if nome in ABAS_COMPARTILHADAS:
        raise ValueError(f"A aba {nome} é compartilhada com o site e não pode ser regravada inteira.")
    df = df.reindex(columns=COLUNAS[nome]).fillna("")
    if usando_google_sheets():
        aba = _aba(nome)
        aba.clear()
        aba.update(values=[COLUNAS[nome]] + _para_python(df.values.tolist()),
                   range_name="A1", value_input_option="RAW")
    else:
        df.to_csv(_caminho_local(nome), index=False)
    ler.clear()


def atualizar_linha(nome, coluna_chave, chave, campos):
    """Altera os campos de UMA linha (encontrada pela chave) e regrava a aba."""
    df = ler(nome)
    filtro = df[coluna_chave] == chave
    for coluna, valor in campos.items():
        # Coluna que veio só com inteiros (ex.: preço 0) não aceita centavos no pandas novo:
        # nesse caso a coluna passa a ser decimal (ou texto) antes de gravar.
        if coluna in df.columns and pd.api.types.is_integer_dtype(df[coluna]) and not isinstance(valor, (int, np.integer)):
            df[coluna] = df[coluna].astype(float if isinstance(valor, (float, np.floating)) else object)
        df.loc[filtro, coluna] = valor
    salvar_tudo(nome, df)


# =====================================================================
# 4. FUNÇÕES DE APOIO
# =====================================================================

def agora():
    """Data e hora atual de Brasília, no formato dd/mm/aaaa hh:mm."""
    return datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%d/%m/%Y %H:%M")


def agora_dt():
    """Data e hora atual de Brasília (formato de data do Python, sem fuso)."""
    return datetime.now(ZoneInfo("America/Sao_Paulo")).replace(tzinfo=None, second=0, microsecond=0)


def hoje():
    """Data de hoje em Brasília."""
    return datetime.now(ZoneInfo("America/Sao_Paulo")).date()


def br(valor, casas=1):
    """Formata número no padrão brasileiro. Ex.: 1234.5 -> '1.234,5'."""
    texto = f"{valor:,.{casas}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def proximo_codigo(serie, prefixo, digitos=3):
    """Gera o próximo código da sequência. Ex.: P001, F001, C001 ou OP-0001."""
    numeros = pd.to_numeric(serie.astype(str).str.replace(prefixo, "", regex=False),
                            errors="coerce").dropna()
    proximo = int(numeros.max()) + 1 if not numeros.empty else 1
    return f"{prefixo}{proximo:0{digitos}d}"


def ler_embalagem(texto):
    """Lê as medidas da embalagem escritas como '15x10x8', '15,5 x 10 x 8' ou '15 X 10 X 8'.
    Devolve (comprimento, largura, altura) em cm; (0, 0, 0) se faltar alguma medida."""
    import re
    numeros = re.findall(r"\d+(?:[.,]\d+)?", str(texto or ""))
    if len(numeros) != 3:
        return 0.0, 0.0, 0.0
    medidas = tuple(float(n.replace(",", ".")) for n in numeros)
    return medidas if all(m > 0 for m in medidas) else (0.0, 0.0, 0.0)


def texto_embalagem(comprimento, largura, altura):
    """Grava as medidas no formato do site: 'CxLxA' em cm, com ponto decimal. Ex.: '15.5x10x8'.
    Devolve '' se alguma medida for zero (= sem dados de envio)."""
    medidas = [float(comprimento or 0), float(largura or 0), float(altura or 0)]
    if not all(m > 0 for m in medidas):
        return ""
    return "x".join(f"{round(m, 1):g}" for m in medidas)


def tem_dados_envio(peso_g, embalagem_cm):
    """True quando o produto tem peso embalado e as 3 medidas da embalagem (o site pode vender)."""
    return float(peso_g or 0) > 0 and bool(texto_embalagem(*ler_embalagem(embalagem_cm)))


def categorias_site():
    """Categorias do site para escolher no Catálogo do site: as padrão + as criadas (aba categorias_site)
    + as que já estão em algum produto. Assim uma categoria criada uma vez aparece para todos os produtos."""
    criadas = [str(c).strip() for c in ler("categorias_site")["categoria"]]
    usadas = [c.strip() for valor in ler("site")["categorias"] for c in str(valor).split(";")]
    extras = [c for c in dict.fromkeys(criadas + sorted(set(usadas))) if c and c not in CATEGORIAS_SITE]
    return CATEGORIAS_SITE + extras


def registrar_categorias_site(categorias):
    """Guarda na aba categorias_site as categorias que não são padrão e ainda não estão registradas.
    Comparação sem diferenciar maiúsculas ("geek" = "Geek"), para não criar repetidas."""
    existentes = {c.lower() for c in CATEGORIAS_SITE} | \
        {str(c).strip().lower() for c in ler("categorias_site")["categoria"]}
    for categoria in dict.fromkeys(c.strip() for c in categorias if c and c.strip()):
        if categoria.lower() not in existentes:
            adicionar("categorias_site", {"categoria": categoria, "criada_em": agora()})
            existentes.add(categoria.lower())


def categorias_produtos():
    """Categorias para o cadastro de produto: as padrão + as criadas nos produtos (sem repetir)."""
    usadas = [c for c in ler("produtos")["categoria"].astype(str).str.strip() if c]
    return list(dict.fromkeys(CATEGORIAS + sorted(set(usadas) - set(CATEGORIAS))))


def nomes_produtos():
    """Tabela de consulta: código -> nome do produto."""
    return ler("produtos").drop_duplicates("codigo").set_index("codigo")["nome"]


def opcoes_produtos(tabela):
    """Monta as opções das listas de seleção: 'P001 — Chaveiro' -> 'P001'."""
    return {f"{l.codigo} — {l.nome}": l.codigo for l in tabela.itertuples()}


# =====================================================================
# 5. CONFIGURAÇÕES (parâmetros de custo, custos fixos e plataformas)
# =====================================================================

def carregar_config():
    """Parâmetros de custo. O que não foi salvo ainda usa o valor padrão."""
    config = dict(CONFIG_PADRAO)
    salvos = ler("configuracoes")
    for linha in salvos.itertuples():
        if linha.chave in config:
            config[linha.chave] = float(linha.valor)
    return config


def salvar_config(config):
    salvar_tudo("configuracoes", pd.DataFrame({"chave": list(config), "valor": list(config.values())}))


def custos_fixos():
    """Custos fixos mensais (usa a lista padrão enquanto nada for salvo)."""
    df = ler("custos_fixos")
    if df.empty:
        df = pd.DataFrame(CUSTOS_FIXOS_PADRAO, columns=COLUNAS["custos_fixos"])
    return df


def plataformas():
    """Plataformas de venda com suas taxas (usa a lista padrão enquanto nada for salvo)."""
    df = ler("plataformas")
    if df.empty:
        df = pd.DataFrame(PLATAFORMAS_PADRAO, columns=COLUNAS["plataformas"])
    elif not df["nome"].astype(str).str.contains("Mercado Pago", case=False).any():
        # Lista salva antes do Mercado Pago: acrescenta as 3 linhas (para não usar, marque Ativo = Não)
        df = pd.concat([df, pd.DataFrame(PLATAFORMAS_MERCADO_PAGO, columns=COLUNAS["plataformas"])],
                       ignore_index=True)
    return df


# =====================================================================
# 6. CLIENTES
# =====================================================================

def opcoes_clientes():
    """Opções para listas de seleção: 'C001 — Maria Souza' -> 'C001' (com 'Sem cliente' no início)."""
    clientes = ler("clientes")
    opcoes = {"Sem cliente (estoque)": ""}
    for l in clientes.itertuples():
        opcoes[f"{l.codigo} — {l.nome} {l.sobrenome}".strip()] = l.codigo
    return opcoes


def so_digitos(texto, tamanho=0):
    """Só os números do texto. Com 'tamanho', recompõe zeros à esquerda perdidos (ex.: CPF que virou
    número na planilha: 1234567890 -> 01234567890)."""
    import re
    digitos = re.sub(r"\D", "", str(texto or ""))
    if digitos.endswith("0") and str(texto).strip().endswith(".0"):   # '1234567890.0' lido como número
        digitos = digitos[:-1]
    return digitos.zfill(tamanho) if (tamanho and digitos) else digitos


def buscar_cliente(cpf="", telefone=""):
    """Procura o cliente pelo CPF; se não achar, pelo telefone (só os números). Devolve o código ou ''."""
    clientes = ler("clientes")
    cpf, tel = so_digitos(cpf, 11), so_digitos(telefone)
    if cpf:
        achado = clientes[clientes["cpf"].map(lambda v: so_digitos(v, 11)) == cpf]
        if not achado.empty:
            return achado["codigo"].iloc[0]
    if len(tel) >= 10:
        # compara pelos últimos 10/11 dígitos (com ou sem 55 na frente)
        fim = tel[-11:] if len(tel) >= 11 else tel
        achado = clientes[clientes["telefone"].map(lambda v: so_digitos(v).endswith(fim) and len(so_digitos(v)) >= 10)]
        if not achado.empty:
            return achado["codigo"].iloc[0]
    return ""


def cliente_do_pedido(pedido):
    """Cliente do pedido do site: acha pelo CPF ou telefone; se não existir, cadastra
    (nome, sobrenome, telefone, cidade/UF, CPF e e-mail). Devolve (codigo, criado_agora)."""
    codigo = buscar_cliente(pedido["cliente_cpf"], pedido["cliente_telefone"])
    if codigo:
        # completa CPF/e-mail que ainda não estavam no cadastro
        clientes = ler("clientes")
        atual = clientes[clientes["codigo"] == codigo].iloc[0]
        campos = {}
        if not so_digitos(atual["cpf"]) and so_digitos(pedido["cliente_cpf"]):
            campos["cpf"] = so_digitos(pedido["cliente_cpf"], 11)
        if not str(atual["email"]).strip() and str(pedido["cliente_email"]).strip():
            campos["email"] = str(pedido["cliente_email"]).strip()
        if campos:
            atualizar_linha("clientes", "codigo", codigo, campos)
        return codigo, False
    partes = str(pedido["cliente_nome"]).strip().split()
    cidade_uf = " / ".join(p for p in (str(pedido["cidade"]).strip(), str(pedido["uf"]).strip()) if p)
    codigo = proximo_codigo(ler("clientes")["codigo"], "C")
    adicionar("clientes", {
        "codigo": codigo, "nome": partes[0] if partes else "Cliente do site",
        "sobrenome": " ".join(partes[1:]), "local": cidade_uf,
        "telefone": str(pedido["cliente_telefone"]).strip(), "criado_em": agora(),
        "cpf": so_digitos(pedido["cliente_cpf"], 11), "email": str(pedido["cliente_email"]).strip(),
    })
    return codigo, True


def nomes_clientes():
    """Tabela de consulta: código -> 'Nome Sobrenome'."""
    clientes = ler("clientes").drop_duplicates("codigo")
    return (clientes["nome"] + " " + clientes["sobrenome"]).str.strip().set_axis(clientes["codigo"])


# =====================================================================
# 7. FILAMENTOS
# =====================================================================

def tabela_filamentos():
    """Filamentos ativos com saldo (g), quanto a fila vai consumir e situação."""
    filamentos = ler("filamentos")
    filamentos = filamentos[filamentos["ativo"] != "Não"].copy()

    mov = ler("mov_filamentos")
    gramas_sinal = mov["gramas"].where(mov["tipo"] == "Entrada", -mov["gramas"])
    saldo = gramas_sinal.groupby(mov["codigo"]).sum()
    # pd.to_numeric garante número mesmo com a tabela vazia (versões novas do pandas)
    filamentos["saldo_g"] = pd.to_numeric(filamentos["codigo"].map(saldo), errors="coerce").fillna(0.0)

    # Consumo previsto pelas ordens abertas (gramas × quantidade × (1 + perda))
    perda = carregar_config()["perda_pct"] / 100
    producao = ler("producao")
    abertas = producao[producao["status"].isin(STATUS_ABERTOS)]
    consumo = {}   # filamento -> gramas previstas, conforme a cor e o tamanho de cada ordem
    for o in abertas.itertuples():
        for f in consumo_variacao(o.codigo, o.cor, o.tamanho)["filamentos"]:
            consumo[f["filamento_codigo"]] = consumo.get(f["filamento_codigo"], 0.0) + \
                o.quantidade * f["gramas"] * (1 + perda)
    na_fila = pd.Series(consumo, dtype=float)
    filamentos["na_fila_g"] = pd.to_numeric(filamentos["codigo"].map(na_fila), errors="coerce").fillna(0.0)

    filamentos["situacao"] = np.select(
        [filamentos["saldo_g"] <= 0,
         filamentos["saldo_g"] < filamentos["estoque_minimo_g"],
         filamentos["saldo_g"] < filamentos["na_fila_g"]],
        ["Zerado", "Baixo", "Insuficiente p/ fila"], default="OK")
    filamentos["valor_estoque"] = filamentos["saldo_g"] / 1000 * filamentos["preco_kg"]
    return filamentos


def opcoes_filamentos():
    """Opções para listas de seleção: 'F001 — PLA Azul (Bambu)' -> 'F001'."""
    filamentos = ler("filamentos")
    filamentos = filamentos[filamentos["ativo"] != "Não"]
    opcoes = {}
    for l in filamentos.itertuples():
        marca = f" ({l.marca})" if str(l.marca).strip() else ""
        opcoes[f"{l.codigo} — {l.material} {l.cor}{marca}"] = l.codigo
    return opcoes


def composicao_filamentos():
    """Filamentos usados por produto: codigo_produto, filamento_codigo, gramas (por peça), variacao.
    variacao vazia = cor padrão; preenchida = nome da variação de cor (ex.: "Azul").
    Produtos cadastrados antes dos filamentos múltiplos (um filamento só) são lidos dos campos antigos
    filamento_codigo / filamento_g do produto, então nada precisa ser recadastrado."""
    comp = ler("produto_filamentos")
    comp = comp[comp["gramas"] > 0][COLUNAS["produto_filamentos"]]
    padrao = comp[comp["variacao"].astype(str).str.strip() == ""]
    produtos = ler("produtos").drop_duplicates("codigo")
    antigos = produtos[~produtos["codigo"].isin(padrao["codigo_produto"]) & (produtos["filamento_g"] > 0)]
    antigos = pd.DataFrame({"codigo_produto": antigos["codigo"],
                            "filamento_codigo": antigos["filamento_codigo"],
                            "gramas": antigos["filamento_g"], "variacao": ""})
    juntos = pd.concat([comp, antigos], ignore_index=True)
    juntos["gramas"] = pd.to_numeric(juntos["gramas"], errors="coerce").fillna(0.0)
    juntos["filamento_codigo"] = juntos["filamento_codigo"].fillna("").astype(str)
    juntos["variacao"] = juntos["variacao"].fillna("").astype(str).str.strip()
    return juntos


def filamentos_do_produto(codigo, cor=""):
    """Lista de filamentos de um produto numa cor: [{'filamento_codigo': 'F001', 'gramas': 35.0}, ...].
    cor vazia (ou que não existe mais) = cor padrão."""
    comp = composicao_filamentos()
    comp = comp[comp["codigo_produto"] == codigo]
    cor = str(cor or "").strip()
    escolhida = comp[comp["variacao"] == cor] if cor else comp.iloc[0:0]
    if escolhida.empty:
        escolhida = comp[comp["variacao"] == ""]
    return [{"filamento_codigo": l.filamento_codigo, "gramas": float(l.gramas)} for l in escolhida.itertuples()]


def variacoes_cor(codigo):
    """Variações de cor do produto (sem a cor padrão), na ordem em que foram cadastradas:
    [{'nome': 'Azul', 'filamentos': [{'filamento_codigo': 'F003', 'gramas': 20.0}, ...]}, ...]"""
    comp = composicao_filamentos()
    comp = comp[(comp["codigo_produto"] == codigo) & (comp["variacao"] != "")]
    variacoes = []
    for nome in dict.fromkeys(comp["variacao"]):   # mantém a ordem e tira repetidos
        linhas = comp[comp["variacao"] == nome]
        variacoes.append({"nome": nome, "filamentos": [
            {"filamento_codigo": l.filamento_codigo, "gramas": float(l.gramas)} for l in linhas.itertuples()]})
    return variacoes


def salvar_composicao(codigo, lista, variacoes=None):
    """Grava os filamentos de um produto (substitui os que existiam).
    lista = filamentos da cor padrão; variacoes = [{'nome', 'filamentos'}] das outras cores."""
    comp = ler("produto_filamentos")
    comp = comp[comp["codigo_produto"] != codigo]
    linhas = [{"codigo_produto": codigo, "filamento_codigo": f["filamento_codigo"],
               "gramas": round(float(f["gramas"]), 1), "variacao": ""} for f in lista if f["gramas"] > 0]
    for v in variacoes or []:
        nome = str(v["nome"]).strip()
        if not nome:
            continue
        linhas += [{"codigo_produto": codigo, "filamento_codigo": f["filamento_codigo"],
                    "gramas": round(float(f["gramas"]), 1), "variacao": nome}
                   for f in v["filamentos"] if f["gramas"] > 0]
    novas = pd.DataFrame(linhas, columns=COLUNAS["produto_filamentos"])
    salvar_tudo("produto_filamentos", pd.concat([comp, novas], ignore_index=True))


def descricao_filamentos(codigo, rotulos=None):
    """Texto curto com os filamentos da cor padrão. Ex.: 'F001 35 g + F002 12 g'."""
    partes = [f"{f['filamento_codigo'] or 'Padrão'} {br(f['gramas'], 0)} g" for f in filamentos_do_produto(codigo)]
    return " + ".join(partes)


# ---------- Variações de tamanho ----------

def tamanhos_do_produto(codigo):
    """Variações de tamanho do produto (sem o tamanho padrão), na ordem cadastrada."""
    tam = ler("produto_tamanhos")
    tam = tam[(tam["codigo_produto"] == codigo) & (tam["tamanho"].astype(str).str.strip() != "")]
    return [{"tamanho": l.tamanho, "medidas": l.medidas, "gramas_total": float(l.gramas_total),
             "tempo_h": float(l.tempo_h), "preco_venda": float(l.preco_venda),
             "peso_g": int(l.peso_g), "embalagem_cm": texto_embalagem(*ler_embalagem(l.embalagem_cm))}
            for l in tam.sort_values("ordem").itertuples()]


def salvar_tamanhos(codigo, lista):
    """Grava as variações de tamanho do produto (substitui as que existiam)."""
    tam = ler("produto_tamanhos")
    tam = tam[tam["codigo_produto"] != codigo]
    novas = pd.DataFrame([{"codigo_produto": codigo, "tamanho": str(t["tamanho"]).strip(),
                           "medidas": str(t.get("medidas", "")).strip(),
                           "gramas_total": round(float(t["gramas_total"]), 1),
                           "tempo_h": round(float(t["tempo_h"]), 4),
                           "preco_venda": round(float(t.get("preco_venda", 0)), 2), "ordem": i + 1,
                           "peso_g": int(t.get("peso_g", 0) or 0),
                           "embalagem_cm": texto_embalagem(*ler_embalagem(t.get("embalagem_cm", "")))}
                          for i, t in enumerate(lista) if str(t["tamanho"]).strip()],
                         columns=COLUNAS["produto_tamanhos"])
    salvar_tudo("produto_tamanhos", pd.concat([tam, novas], ignore_index=True))


def consumo_variacao(codigo, cor="", tamanho="", produto=None):
    """Quanto UMA peça consome numa cor e num tamanho.
    Devolve {'filamentos': [{filamento_codigo, gramas}], 'tempo_h': horas, 'gramas': total, 'fator': escala}.

    Regra: os filamentos vêm da cor escolhida (cor padrão se vazia). O tamanho escala as gramas pela
    proporção 'consumo total do tamanho ÷ consumo total do tamanho padrão' (ambos na cor padrão) e usa o
    tempo de impressão do tamanho. Tamanho vazio ou inexistente = tamanho padrão do produto."""
    if produto is None:
        prods = ler("produtos")
        prods = prods[prods["codigo"] == codigo]
        produto = prods.iloc[0].to_dict() if not prods.empty else {}
    tempo = float(produto.get("tempo_impressao_h", 0) or 0)
    filamentos = filamentos_do_produto(codigo, cor)
    fator = 1.0
    tamanho = str(tamanho or "").strip()
    if tamanho:
        achado = [t for t in tamanhos_do_produto(codigo) if t["tamanho"] == tamanho]
        if achado:
            t = achado[0]
            base = sum(f["gramas"] for f in filamentos_do_produto(codigo))   # cor padrão, tamanho padrão
            if base > 0 and t["gramas_total"] > 0:
                fator = t["gramas_total"] / base
            tempo = t["tempo_h"] if t["tempo_h"] > 0 else tempo * fator
    escalados = [{"filamento_codigo": f["filamento_codigo"], "gramas": f["gramas"] * fator} for f in filamentos]
    return {"filamentos": escalados, "tempo_h": tempo, "fator": fator,
            "gramas": sum(f["gramas"] for f in escalados)}


def opcoes_variacao(codigo):
    """Listas de opções de cor e de tamanho do produto para as telas: rótulo -> valor gravado ('' = padrão).
    Ex.: {'Cor padrão (Branco)': '', 'Vermelho': 'Vermelho'}, {'Tamanho padrão (8 cm)': '', 'Grande (12 cm)': 'Grande'}"""
    prods = ler("produtos")
    item = prods[prods["codigo"] == codigo]
    cor_padrao = str(item["cor"].iloc[0]).strip() if not item.empty else ""
    tam_padrao = str(item["tamanho_padrao"].iloc[0]).strip() if not item.empty else ""
    cores = {f"Cor padrão{f' ({cor_padrao})' if cor_padrao else ''}": ""}
    cores.update({v["nome"]: v["nome"] for v in variacoes_cor(codigo)})
    tamanhos = {f"Tamanho padrão{f' ({tam_padrao})' if tam_padrao else ''}": ""}
    tamanhos.update({(f"{t['tamanho']} ({t['medidas']})" if t["medidas"] else t["tamanho"]): t["tamanho"]
                     for t in tamanhos_do_produto(codigo)})
    return cores, tamanhos


def texto_variacao(cor="", tamanho=""):
    """Texto curto da variação para tabelas. Ex.: 'Azul · G' / 'Padrão'."""
    partes = [p for p in (str(cor or "").strip(), str(tamanho or "").strip()) if p]
    return " · ".join(partes) if partes else "Padrão"


def preco_filamento_kg(codigo):
    """Preço por kg do filamento escolhido; sem filamento, usa o preço padrão das Configurações."""
    filamentos = ler("filamentos")
    linha = filamentos[filamentos["codigo"] == codigo]
    if codigo and not linha.empty and linha["preco_kg"].iloc[0] > 0:
        return float(linha["preco_kg"].iloc[0])
    return carregar_config()["preco_filamento_kg"]


# =====================================================================
# 7b. INSUMOS (embalagem, plástico-bolha, iluminação...)
# =====================================================================

def tabela_insumos():
    """Insumos ativos com saldo, quanto a fila vai usar, situação e valor em estoque."""
    insumos = ler("insumos")
    insumos = insumos[insumos["ativo"] != "Não"].copy()

    mov = ler("mov_insumos")
    qtd_sinal = mov["quantidade"].where(mov["tipo"] == "Entrada", -mov["quantidade"])
    saldo = qtd_sinal.groupby(mov["codigo"]).sum()
    insumos["saldo"] = pd.to_numeric(insumos["codigo"].map(saldo), errors="coerce").fillna(0.0)

    # Uso previsto pelas ordens abertas (quantidade por peça × peças da ordem)
    producao = ler("producao")
    abertas = producao[producao["status"].isin(STATUS_ABERTOS)]
    comp = ler("produto_insumos")
    uso = {}
    for o in abertas.itertuples():
        for l in comp[comp["codigo_produto"] == o.codigo].itertuples():
            uso[l.insumo_codigo] = uso.get(l.insumo_codigo, 0.0) + o.quantidade * l.quantidade
    insumos["na_fila"] = pd.to_numeric(insumos["codigo"].map(pd.Series(uso, dtype=float)),
                                       errors="coerce").fillna(0.0)

    insumos["situacao"] = np.select(
        [insumos["saldo"] <= 0,
         insumos["saldo"] < insumos["estoque_minimo"],
         insumos["saldo"] < insumos["na_fila"]],
        ["Zerado", "Baixo", "Insuficiente p/ fila"], default="OK")
    insumos["valor_estoque"] = insumos["saldo"] * insumos["custo_unitario"]
    return insumos


def opcoes_insumos():
    """Opções para listas de seleção: 'I001 — Caixa kraft 10x10 (un · R$ 1,20)' -> 'I001'."""
    insumos = ler("insumos")
    insumos = insumos[insumos["ativo"] != "Não"]
    return {f"{l.codigo} — {l.nome} ({l.unidade} · R$ {br(l.custo_unitario, 2)})": l.codigo
            for l in insumos.itertuples()}


def categorias_insumos():
    """Categorias de insumo: lista padrão + as que já foram usadas no cadastro (sem repetir)."""
    usadas = [c for c in ler("insumos")["categoria"].astype(str).str.strip() if c]
    return list(dict.fromkeys(CATEGORIAS_INSUMO + usadas))


def dados_insumo(codigo):
    """Linha do insumo (nome, categoria, unidade, custo...) ou None se não existir."""
    insumos = ler("insumos")
    linha = insumos[insumos["codigo"] == codigo]
    return linha.iloc[0].to_dict() if not linha.empty else None


def insumos_do_produto(codigo):
    """Insumos de um produto: [{'insumo_codigo': 'I001', 'quantidade': 1.0}, ...] (quantidade por peça)."""
    comp = ler("produto_insumos")
    comp = comp[(comp["codigo_produto"] == codigo) & (comp["quantidade"] > 0)]
    return [{"insumo_codigo": l.insumo_codigo, "quantidade": float(l.quantidade)} for l in comp.itertuples()]


def salvar_insumos_produto(codigo, lista):
    """Grava os insumos do produto (substitui os que existiam). lista = [{insumo_codigo, quantidade}]."""
    comp = ler("produto_insumos")
    comp = comp[comp["codigo_produto"] != codigo]
    novas = pd.DataFrame([{"codigo_produto": codigo, "insumo_codigo": i["insumo_codigo"],
                           "quantidade": round(float(i["quantidade"]), 3)}
                          for i in lista if i["insumo_codigo"] and float(i["quantidade"]) > 0],
                         columns=COLUNAS["produto_insumos"])
    salvar_tudo("produto_insumos", pd.concat([comp, novas], ignore_index=True))


def descricao_insumos(codigo):
    """Texto curto com os insumos do produto. Ex.: 'I001 1 un + I002 0,5 m'."""
    partes = []
    for i in insumos_do_produto(codigo):
        d = dados_insumo(i["insumo_codigo"])
        unidade = d["unidade"] if d else ""
        partes.append(f"{i['insumo_codigo']} {br(i['quantidade'], 2).rstrip('0').rstrip(',')} {unidade}".strip())
    return " + ".join(partes)


def usa_embalagem(lista):
    """True se algum insumo da lista ({insumo_codigo, ...}) for da categoria Embalagem."""
    for i in lista:
        d = dados_insumo(i["insumo_codigo"])
        if d and str(d["categoria"]).strip().lower().startswith(CATEGORIA_EMBALAGEM.lower()):
            return True
    return False


# ---------- Arquivo de impressão (caminho no computador) ----------

PROTOCOLO_ABRIR = "wt3d-abrir"   # registrado no Windows pelo ferramentas_windows/instalar_abrir_pasta_wt3d.ps1


def limpar_caminho(texto):
    """Limpa o caminho colado: tira aspas do "Copiar como caminho" do Windows e espaços nas pontas."""
    return str(texto or "").strip().strip('"').strip("'").strip()


def link_abrir_pasta(caminho):
    """Link que o Windows (com o instalador da WT3D) entende e abre a pasta do arquivo no Explorador.
    Ex.: C:\\WT3D\\peca.3mf -> wt3d-abrir:C%3A%5CWT3D%5Cpeca.3mf ('' se não houver caminho)."""
    caminho = limpar_caminho(caminho)
    return f"{PROTOCOLO_ABRIR}:{quote(caminho, safe='')}" if caminho else ""


# =====================================================================
# 8. ESTOQUE DE PRODUTOS E PRODUÇÃO
# =====================================================================

def tabela_estoque():
    """Junta produtos ativos + saldo de estoque + quantidade já na fila de produção."""
    produtos = ler("produtos")
    produtos = produtos[produtos["ativo"] != "Não"].copy()

    # Saldo = soma das entradas - soma das saídas
    mov = ler("movimentacoes")
    qtd_com_sinal = mov["quantidade"].where(mov["tipo"] == "Entrada", -mov["quantidade"])
    saldo = qtd_com_sinal.groupby(mov["codigo"]).sum()
    produtos["saldo"] = pd.to_numeric(produtos["codigo"].map(saldo), errors="coerce").fillna(0).astype(int)

    # Quanto de cada produto já está planejado/imprimindo
    producao = ler("producao")
    abertas = producao[producao["status"].isin(STATUS_ABERTOS)]
    em_producao = abertas.groupby("codigo")["quantidade"].sum()
    produtos["em_producao"] = pd.to_numeric(produtos["codigo"].map(em_producao), errors="coerce").fillna(0).astype(int)

    produtos["situacao"] = np.select(
        [produtos["saldo"] <= 0, produtos["saldo"] < produtos["estoque_minimo"]],
        ["Zerado", "Baixo"], default="OK")
    produtos["valor_estoque"] = produtos["saldo"] * produtos["custo"]
    produtos["foto"] = produtos["codigo"].map(imagens_por_codigo())
    return produtos


def saldo_variacao(codigo, cor="", tamanho=""):
    """Saldo de peças prontas de UMA variação (cor e tamanho; vazios = padrão)."""
    mov = ler("movimentacoes")
    mov = mov[(mov["codigo"] == codigo) & (mov["cor"].astype(str).str.strip() == str(cor or "").strip())
              & (mov["tamanho"].astype(str).str.strip() == str(tamanho or "").strip())]
    return int(mov["quantidade"].where(mov["tipo"] == "Entrada", -mov["quantidade"]).sum())


def tabela_estoque_variacoes():
    """Saldo de peças prontas por produto, cor e tamanho.
    Mostra todas as combinações cadastradas (cor padrão + variações × tamanho padrão + variações)
    e também combinações antigas que ainda tenham saldo ou ordem na fila."""
    produtos = ler("produtos")
    produtos = produtos[produtos["ativo"] != "Não"].drop_duplicates("codigo", keep="last")

    mov = ler("movimentacoes")
    for col in ("cor", "tamanho"):
        mov[col] = mov[col].astype(str).str.strip()
    mov["qtd"] = mov["quantidade"].where(mov["tipo"] == "Entrada", -mov["quantidade"])
    saldo = mov.groupby(["codigo", "cor", "tamanho"])["qtd"].sum()

    producao = ler("producao")
    abertas = producao[producao["status"].isin(STATUS_ABERTOS)].copy()
    for col in ("cor", "tamanho"):
        abertas[col] = abertas[col].astype(str).str.strip()
    fila = abertas.groupby(["codigo", "cor", "tamanho"])["quantidade"].sum()

    linhas = []
    for p in produtos.itertuples():
        cores, tamanhos = opcoes_variacao(p.codigo)
        combinacoes = [(cr, cv, tr, tv) for cr, cv in cores.items() for tr, tv in tamanhos.items()]
        conhecidas = {(cv, tv) for _, cv, _, tv in combinacoes}
        # combinações que não existem mais no cadastro, mas ainda têm saldo ou ordem aberta
        extras = {(c, t) for (cod, c, t) in list(saldo.index) + list(fila.index) if cod == p.codigo} - conhecidas
        combinacoes += [(c or "Cor padrão", c, (t or "Tamanho padrão") + " (fora do cadastro)", t) for c, t in sorted(extras)]
        for cor_rot, cor_val, tam_rot, tam_val in combinacoes:
            linhas.append({
                "codigo": p.codigo, "nome": p.nome, "cor": cor_val, "tamanho": tam_val,
                "cor_rotulo": cor_rot, "tamanho_rotulo": tam_rot,
                "saldo": int(saldo.get((p.codigo, cor_val, tam_val), 0)),
                "em_producao": int(fila.get((p.codigo, cor_val, tam_val), 0)),
            })
    return pd.DataFrame(linhas, columns=["codigo", "nome", "cor", "tamanho", "cor_rotulo", "tamanho_rotulo",
                                         "saldo", "em_producao"])


def tabela_producao():
    """Ordens de produção com nome do produto e do cliente, horas e filamento totais."""
    producao = ler("producao")
    produtos = ler("produtos").drop_duplicates("codigo")[
        ["codigo", "nome", "tempo_impressao_h", "filamento_g"]]
    tabela = producao.merge(produtos, on="codigo", how="left")
    tabela["nome"] = tabela["nome"].fillna("(produto removido)")
    tabela["cliente_nome"] = tabela["cliente"].map(nomes_clientes()).fillna("")
    # Tempo e filamento conforme a cor e o tamanho de cada ordem
    por_peca = [consumo_variacao(l.codigo, l.cor, l.tamanho) for l in tabela.itertuples()]
    tabela["tempo_peca_h"] = [c["tempo_h"] for c in por_peca]
    tabela["gramas_peca"] = [c["gramas"] for c in por_peca]
    tabela["horas_total"] = tabela["quantidade"] * pd.to_numeric(tabela["tempo_peca_h"], errors="coerce").fillna(0)
    tabela["filamento_total_g"] = tabela["quantidade"] * pd.to_numeric(tabela["gramas_peca"], errors="coerce").fillna(0)
    tabela["variacao"] = [texto_variacao(l.cor, l.tamanho) for l in tabela.itertuples()]

    # Data em formato brasileiro e aviso de atraso
    datas = pd.to_datetime(tabela["data_prevista"], errors="coerce")
    tabela["data_br"] = datas.dt.strftime("%d/%m/%Y").fillna("")
    atrasada = (datas.dt.date < hoje()) & tabela["status"].isin(STATUS_ABERTOS)
    tabela["prazo"] = np.where(atrasada, "Atrasada", "No prazo")
    return tabela


def ordenar_fila(tabela):
    """Ordem da fila: 'Imprimindo' primeiro, depois prioridade (Alta > Média > Baixa) e data."""
    ordem_prioridade = {"Alta": 0, "Média": 1, "Baixa": 2}
    return (tabela
            .assign(_s=(tabela["status"] != "Imprimindo").astype(int),
                    _p=tabela["prioridade"].map(ordem_prioridade).fillna(3))
            .sort_values(["_s", "_p", "data_prevista", "id"])
            .drop(columns=["_s", "_p"]))


def criar_ordem(codigo, quantidade, prioridade, data_prevista, observacao="", cliente="", cor="", tamanho=""):
    """Cria uma ordem de produção nova com status 'Planejado' (cor/tamanho vazios = padrão)."""
    novo_id = proximo_codigo(ler("producao")["id"], "OP-", 4)
    adicionar("producao", {
        "id": novo_id, "codigo": codigo, "quantidade": int(quantidade),
        "prioridade": prioridade, "data_prevista": data_prevista, "status": "Planejado",
        "observacao": observacao, "criado_em": agora(), "concluido_em": "", "iniciado_em": "",
        "cliente": cliente, "cor": cor, "tamanho": tamanho,
    })
    return novo_id


def atualizar_status_ordem(id_ordem, novo_status):
    """Muda o status de uma ordem.
    Se for 'Concluído': as peças ENTRAM no estoque e o filamento e os insumos usados SAEM do estoque."""
    producao = ler("producao")
    linhas = producao.index[producao["id"] == id_ordem]
    if len(linhas) == 0:
        return
    i = linhas[0]
    producao.loc[i, "status"] = novo_status
    if novo_status == "Imprimindo" and not str(producao.loc[i, "iniciado_em"]).strip():
        producao.loc[i, "iniciado_em"] = agora()      # marca a hora em que começou a imprimir
    if novo_status == "Planejado":
        producao.loc[i, "iniciado_em"] = ""           # voltou para a fila: zera o início
    if novo_status == "Concluído":
        producao.loc[i, "concluido_em"] = agora()
    salvar_tudo("producao", producao)

    if novo_status == "Concluído":
        codigo = producao.loc[i, "codigo"]
        quantidade = int(producao.loc[i, "quantidade"])
        cor, tamanho = producao.loc[i, "cor"], producao.loc[i, "tamanho"]
        # 1) Entrada das peças no estoque de produtos
        adicionar("movimentacoes", {
            "data": agora(), "codigo": codigo, "tipo": "Entrada", "quantidade": quantidade,
            "origem": "Produção", "observacao": f"Ordem {id_ordem}", "variacao": texto_variacao(cor, tamanho),
            "cor": cor, "tamanho": tamanho,
        })
        # 2) Baixa de CADA filamento da cor/tamanho da ordem (gramas × quantidade × (1 + perda)).
        #    Filamento "padrão" (sem cadastro) não tem estoque, então não gera baixa.
        perda = carregar_config()["perda_pct"] / 100
        for fil in consumo_variacao(codigo, cor, tamanho)["filamentos"]:
            gramas = quantidade * fil["gramas"] * (1 + perda)
            if fil["filamento_codigo"].strip() and gramas > 0:
                adicionar("mov_filamentos", {
                    "data": agora(), "codigo": fil["filamento_codigo"], "tipo": "Saída",
                    "gramas": round(gramas, 1), "origem": "Uso em produção",
                    "observacao": f"Ordem {id_ordem}",
                })
        # 3) Baixa dos INSUMOS do produto (quantidade por peça × peças da ordem)
        for ins in insumos_do_produto(codigo):
            usado = quantidade * ins["quantidade"]
            if usado > 0:
                adicionar("mov_insumos", {
                    "data": agora(), "codigo": ins["insumo_codigo"], "tipo": "Saída",
                    "quantidade": round(usado, 3), "origem": "Uso em produção",
                    "observacao": f"Ordem {id_ordem}",
                })


def editar_ordem(id_ordem, codigo, quantidade, prioridade, data_prevista, observacao, cliente, novo_status,
                 cor="", tamanho=""):
    """Altera os dados de uma ordem aberta. Se o status mudar, aplica as regras de status."""
    producao = ler("producao")
    linhas = producao.index[producao["id"] == id_ordem]
    if len(linhas) == 0:
        return
    status_antigo = producao.loc[linhas[0], "status"]
    atualizar_linha("producao", "id", id_ordem, {
        "codigo": codigo, "quantidade": int(quantidade), "prioridade": prioridade,
        "data_prevista": data_prevista, "observacao": observacao, "cliente": cliente,
        "cor": cor, "tamanho": tamanho,
    })
    if novo_status != status_antigo:
        atualizar_status_ordem(id_ordem, novo_status)


def cronograma(horas_por_dia=24.0):
    """Monta o cronograma (tipo Gantt) das ordens abertas, considerando UMA impressora.

    - Ordens "Imprimindo" começam na hora em que foram iniciadas.
    - Ordens "Planejado" entram em sequência, uma após a outra, na ordem da fila.
    - horas_por_dia: quantas horas por dia a impressora trabalha (24 = sem parar).
    - Atraso previsto: quando o término passa do fim do dia da data prevista.
    """
    producao = tabela_producao()
    abertas = ordenar_fila(producao[producao["status"].isin(STATUS_ABERTOS)]).copy()
    if abertas.empty:
        return abertas

    fator = 24.0 / max(float(horas_por_dia), 1.0)
    agora_ = agora_dt()
    cursor = agora_                       # próximo horário livre da impressora
    inicios, fins = [], []
    for linha in abertas.itertuples():
        horas = max(float(linha.horas_total), 0.25)   # mínimo de 15 min para a barra aparecer
        duracao = timedelta(hours=horas * fator)
        inicio = pd.to_datetime(linha.iniciado_em, format="%d/%m/%Y %H:%M", errors="coerce")
        if linha.status == "Imprimindo" and pd.notna(inicio):
            fim = max(inicio + duracao, agora_)      # se passou do tempo, vai até agora
            cursor = max(cursor, fim)
        else:
            inicio, fim = cursor, cursor + duracao
            cursor = fim
        inicios.append(inicio)
        fins.append(fim)

    abertas["inicio"] = inicios
    abertas["fim"] = fins
    prazo = pd.to_datetime(abertas["data_prevista"], errors="coerce")
    abertas["prazo_limite"] = prazo + pd.Timedelta(hours=23, minutes=59)
    abertas["situacao_prazo"] = np.where(abertas["fim"] > abertas["prazo_limite"],
                                         "Atraso previsto", "No prazo")
    abertas["sem_tempo"] = abertas["horas_total"] <= 0
    return abertas


# =====================================================================
# 9. IMAGENS DOS PRODUTOS
# =====================================================================
# A imagem é reduzida para uma miniatura leve (JPEG) e guardada como texto na aba "imagens".
# Motivo: o Streamlit Cloud apaga arquivos enviados quando reinicia, e a planilha aceita
# até 50 mil caracteres por célula — uma miniatura de ~400 px cabe com folga.

LIMITE_CELULA = 45000   # margem de segurança abaixo do limite do Google Sheets


def preparar_imagem(arquivo, lado_max=400, limite=LIMITE_CELULA):
    """Recebe o arquivo enviado e devolve a imagem pronta para salvar (texto 'data:image/jpeg;base64,...').
    'limite' = tamanho máximo do texto (as miniaturas das fotos de anúncio usam um limite menor)."""
    import base64
    import io

    from PIL import Image, ImageOps

    imagem = ImageOps.exif_transpose(Image.open(arquivo))   # corrige foto de celular "deitada"
    if imagem.mode in ("RGBA", "LA", "P"):
        imagem = imagem.convert("RGBA")
        fundo = Image.new("RGB", imagem.size, (255, 255, 255))   # fundo branco no lugar da transparência
        fundo.paste(imagem, mask=imagem.split()[-1])
        imagem = fundo
    else:
        imagem = imagem.convert("RGB")

    # Reduz tamanho e qualidade até caber numa célula da planilha
    lado = lado_max
    while lado >= 120:
        copia = imagem.copy()
        copia.thumbnail((lado, lado))
        for qualidade in (85, 75, 65, 55, 45):
            buffer = io.BytesIO()
            copia.save(buffer, format="JPEG", quality=qualidade, optimize=True)
            texto = "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode()
            if len(texto) <= limite:
                return texto
        lado -= 80
    raise ValueError("Não foi possível reduzir a imagem o suficiente.")


def imagem_em_bytes(texto):
    """Converte a imagem salva (texto) de volta para bytes, para exibir na tela."""
    import base64
    return base64.b64decode(texto.split(",", 1)[1])


def imagens_por_codigo():
    """Tabela de consulta: código do produto -> imagem (texto). Produtos sem imagem ficam de fora."""
    imagens = ler("imagens")
    imagens = imagens[imagens["imagem"].astype(str).str.startswith("data:image")]
    return imagens.drop_duplicates("codigo", keep="last").set_index("codigo")["imagem"]


def salvar_imagem(codigo, arquivo):
    """Salva (ou substitui) a imagem de um produto."""
    texto = preparar_imagem(arquivo)
    imagens = ler("imagens")
    if (imagens["codigo"] == codigo).any():
        atualizar_linha("imagens", "codigo", codigo, {"imagem": texto, "atualizado_em": agora()})
    else:
        adicionar("imagens", {"codigo": codigo, "imagem": texto, "atualizado_em": agora()})


def remover_imagem(codigo):
    """Apaga a imagem de um produto."""
    imagens = ler("imagens")
    salvar_tudo("imagens", imagens[imagens["codigo"] != codigo])


def gravar_imagem_texto(codigo, texto):
    """Grava uma imagem que já está pronta (texto data:image...) como imagem do produto.
    Usado pela foto de capa: a miniatura da capa vira a imagem do produto nas listas do sistema."""
    imagens = ler("imagens")
    if (imagens["codigo"] == codigo).any():
        atualizar_linha("imagens", "codigo", codigo, {"imagem": texto, "atualizado_em": agora()})
    else:
        adicionar("imagens", {"codigo": codigo, "imagem": texto, "atualizado_em": agora()})


def fotos_do_produto(codigo):
    """Fotos de anúncio de um produto, com a CAPA primeiro e depois na ordem de envio."""
    fotos = ler("produto_fotos")
    fotos = fotos[fotos["codigo_produto"] == codigo].copy()
    fotos["_capa"] = (fotos["capa"] == "Sim").astype(int)
    return fotos.sort_values(["_capa", "ordem"], ascending=[False, True]).drop(columns="_capa")


def link_foto_site(linha):
    """Endereço da foto para o site: o link do Drive (foto original, entregue em até 1200 px)
    ou, sem Drive (modo teste), a própria miniatura."""
    return str(linha["url"]).strip() or str(linha["miniatura"]).strip()


# =====================================================================
# 10. CATÁLOGO DO SITE
# =====================================================================
# Cada produto tem uma linha na aba "site" com o que aparece na loja virtual.
# A partir dela e do cadastro de produtos, o sistema monta a aba "catalogo_site",
# que é a ÚNICA aba publicada na web e lida pelo site.

PRECO_MODOS = ["Preço de venda direta", "Outro preço", "Sob consulta"]


def config_site(codigo):
    """Configuração do produto no site. Se ainda não existir, devolve valores iniciais
    tirados do cadastro do produto (nome e cor)."""
    site = ler("site")
    linha = site[site["codigo"] == codigo]
    if not linha.empty:
        return linha.iloc[0].to_dict()
    produto = ler("produtos")
    produto = produto[produto["codigo"] == codigo]
    nome = produto["nome"].iloc[0] if not produto.empty else ""
    cor = produto["cor"].iloc[0] if not produto.empty else ""
    cores = [c for c in [cor] + [v["nome"] for v in variacoes_cor(codigo)] if str(c).strip()]
    cor = "\n".join(cores)   # uma cor por linha (cor padrão + variações de cor)
    return {"codigo": codigo, "publicar": "Não", "nome_site": nome, "categorias": "",
            "preco_modo": PRECO_MODOS[0], "preco_site": 0.0, "descricao": "", "detalhes": "",
            "cores": cor, "imagem": "", "destaque": "Não", "personalizavel": "Não", "atualizado_em": ""}


def salvar_config_site(codigo, dados):
    """Grava (ou substitui) a configuração do produto no site e já atualiza o catálogo público."""
    dados = {**dados, "codigo": codigo, "atualizado_em": agora()}
    site = ler("site")
    if (site["codigo"] == codigo).any():
        atualizar_linha("site", "codigo", codigo, dados)
    else:
        adicionar("site", dados)
    return gerar_catalogo_site()


def _juntar(texto):
    """Transforma uma lista com um item por linha em 'item1; item2' (formato do site)."""
    itens = [i.strip().replace(";", ",") for i in str(texto).splitlines() if i.strip()]
    return "; ".join(itens)


def _limpo_site(texto):
    """Tira do texto os sinais que separam os campos no catálogo (; = |)."""
    return str(texto).replace(";", ",").replace("=", "-").replace("|", "/").strip()


def rotulos_tamanhos_site(codigo, tamanho_padrao=None):
    """Rótulos dos tamanhos como aparecem no site: [('Padrão (8 cm)', None), ('Grande (12 cm)', {tamanho}), ...].
    O primeiro é o tamanho padrão (None). Lista vazia quando o produto não tem variação de tamanho.
    São os MESMOS rótulos das colunas tamanhos e envio_tamanhos e dos pedidos do site."""
    tamanhos = tamanhos_do_produto(codigo)
    if not tamanhos:
        return []
    if tamanho_padrao is None:
        prods = ler("produtos")
        achado = prods[prods["codigo"] == codigo]
        tamanho_padrao = achado["tamanho_padrao"].iloc[0] if not achado.empty else ""
    padrao = _limpo_site(tamanho_padrao)
    rotulos = [(f"Padrão{f' ({padrao})' if padrao else ''}", None)]
    for t in tamanhos:
        rotulo = _limpo_site(t["tamanho"]) + (f" ({_limpo_site(t['medidas'])})" if str(t["medidas"]).strip() else "")
        rotulos.append((rotulo, t))
    return rotulos


def _tamanhos_site(linha, preco_padrao):
    """Tamanhos do produto para o site, no formato 'Nome (medidas)=preço; ...'.
    O primeiro é o tamanho padrão (com o preço do catálogo). Vazio quando o produto não tem variação de
    tamanho. Produto 'Sob consulta' vai sem preços (o site mostra 'Sob consulta')."""
    itens = []
    for rotulo, t in rotulos_tamanhos_site(linha.codigo, linha.tamanho_padrao):
        if t is None:
            itens.append(f"{rotulo}={preco_padrao}")
        else:
            preco = "" if linha.preco_modo == "Sob consulta" or t["preco_venda"] <= 0 else f"{t['preco_venda']:.2f}"
            itens.append(f"{rotulo}={preco}")
    return "; ".join(itens)


def _envio_tamanhos_site(linha):
    """Envio de cada tamanho para o site: 'Padrão (8 cm)=180|15x10x8; Grande (12 cm)=320|20x15x12'.
    Tamanho sem peso ou sem embalagem usa os do tamanho padrão; sem dados nem no padrão = 'Rótulo=' (vazio).
    Vazio quando o produto não tem variação de tamanho."""
    peso_padrao = int(linha.peso_g or 0)
    emb_padrao = texto_embalagem(*ler_embalagem(linha.embalagem_cm))
    itens = []
    for rotulo, t in rotulos_tamanhos_site(linha.codigo, linha.tamanho_padrao):
        peso = (t["peso_g"] if t and t["peso_g"] > 0 else peso_padrao)
        emb = (t["embalagem_cm"] if t and t["embalagem_cm"] else emb_padrao)
        itens.append(f"{rotulo}={peso}|{emb}" if peso > 0 and emb else f"{rotulo}=")
    return "; ".join(itens)


def montar_catalogo_site():
    """Monta a tabela do catálogo público (sem gravar): só produtos ATIVOS e marcados para PUBLICAR.
    O preço sai do cadastro do produto (venda direta), de um preço próprio do site ou fica 'Sob consulta'."""
    produtos = ler("produtos")
    produtos = produtos[produtos["ativo"] != "Não"].drop_duplicates("codigo", keep="last")
    site = ler("site").drop_duplicates("codigo", keep="last")
    site = site[site["publicar"] == "Sim"]
    tabela = site.merge(produtos[["codigo", "nome", "preco_venda", "tamanho_padrao", "peso_g", "embalagem_cm"]],
                        on="codigo", how="inner")
    fotos = imagens_por_codigo()

    linhas = []
    for l in tabela.itertuples():
        if l.preco_modo == "Sob consulta":
            preco = ""
        elif l.preco_modo == "Outro preço":
            preco = f"{l.preco_site:.2f}" if l.preco_site > 0 else ""
        else:
            preco = f"{l.preco_venda:.2f}" if l.preco_venda > 0 else ""
        # Fotos: as fotos de anúncio do produto (capa primeiro) têm prioridade.
        # Sem fotos de anúncio: a foto informada no Catálogo do site (arquivo/link) ou a miniatura do sistema.
        anuncio = [link_foto_site(f) for _, f in fotos_do_produto(l.codigo).iterrows()]
        anuncio = [f for f in anuncio if f]
        imagem = anuncio[0] if anuncio else (str(l.imagem).strip() or fotos.get(l.codigo, ""))
        linhas.append({
            "codigo": l.codigo, "nome": str(l.nome_site).strip() or l.nome,
            "categorias": "; ".join(c for c in str(l.categorias).split(";") if c.strip()),
            "preco": preco, "descricao": l.descricao, "detalhes": _juntar(l.detalhes),
            "cores": _juntar(l.cores), "imagem": imagem,
            "destaque": "SIM" if l.destaque == "Sim" else "NAO",
            "personalizavel": "SIM" if l.personalizavel == "Sim" else "NAO", "ativo": "SIM",
            "fotos": " | ".join(anuncio),   # todas as fotos (o site mostra a galeria na janela do produto)
            "tamanhos": _tamanhos_site(l, preco),
            # Envio (frete): vazio = produto sem dados de envio (o site mostra "Consultar pelo WhatsApp")
            "peso_g": int(l.peso_g) if l.peso_g > 0 else "",
            "embalagem_cm": texto_embalagem(*ler_embalagem(l.embalagem_cm)),
            "envio_tamanhos": _envio_tamanhos_site(l),
        })
    return pd.DataFrame(linhas, columns=COLUNAS["catalogo_site"])


def gerar_catalogo_site():
    """Regrava a aba 'catalogo_site' com o catálogo atual. Devolve a tabela gravada."""
    catalogo = montar_catalogo_site()
    salvar_tudo("catalogo_site", catalogo)
    return catalogo


# =====================================================================
# 11. MENSAGENS NA TELA
# =====================================================================

def avisar_e_recarregar(mensagem):
    """Guarda uma mensagem de sucesso e recarrega a página (para os dados aparecerem atualizados)."""
    st.session_state["aviso"] = mensagem
    st.rerun()


def mostrar_aviso():
    """Mostra a mensagem guardada (se houver) no topo da página."""
    if "aviso" in st.session_state:
        st.success(st.session_state.pop("aviso"))
    if "aviso_erro" in st.session_state:
        st.error(st.session_state.pop("aviso_erro"))


# =====================================================================
# PEDIDOS DO SITE (aba privada pedidos_site — escrita pelo site, acompanhada pelo sistema)
# =====================================================================

def pedidos_site():
    """Pedidos do site, mais novos primeiro. CPF e CEP voltam com os zeros à esquerda.
    status_pedido vazio conta como 'novo' (pedido recém-gravado pelo site)."""
    pedidos = ler("pedidos_site")
    pedidos = pedidos[pedidos["pedido_id"].astype(str).str.strip() != ""].copy()
    pedidos["cliente_cpf"] = pedidos["cliente_cpf"].map(lambda v: so_digitos(v, 11))
    pedidos["cep"] = pedidos["cep"].map(lambda v: so_digitos(v, 8))
    pedidos["status_pagamento"] = pedidos["status_pagamento"].astype(str).str.strip().str.lower()
    pedidos["status_pedido"] = pedidos["status_pedido"].astype(str).str.strip().str.lower().replace("", "novo")
    return pedidos.sort_values(["data_hora", "pedido_id"], ascending=False)


def pedidos_aguardando():
    """Pedidos pagos (aprovado) que ainda estão 'novo' — precisam de produção ou separação."""
    pedidos = pedidos_site()
    return pedidos[(pedidos["status_pagamento"] == "aprovado") & (pedidos["status_pedido"] == "novo")]


def itens_do_pedido(pedido):
    """Itens do pedido (coluna itens, em JSON). Devolve lista de dicionários; lista vazia se o texto estiver
    com erro. Cada item: codigo, nome, cor, tamanho, qtd, preco_unit."""
    import json
    try:
        itens = json.loads(str(pedido["itens"]) or "[]")
    except ValueError:
        return []
    saida = []
    for item in itens if isinstance(itens, list) else []:
        saida.append({
            "codigo": str(item.get("codigo", "")).strip(), "nome": str(item.get("nome", "")).strip(),
            "cor": str(item.get("cor", "") or "").strip(), "tamanho": str(item.get("tamanho", "") or "").strip(),
            "qtd": int(float(item.get("qtd", 1) or 1)), "preco_unit": float(item.get("preco_unit", 0) or 0),
        })
    return saida


def cor_do_site(codigo, cor):
    """Converte a cor escolhida no site para a variação do sistema ('' = cor padrão).
    Vale o nome igual a uma variação de cor (sem diferenciar maiúsculas); o resto é a cor padrão."""
    cor = str(cor or "").strip().lower()
    for v in variacoes_cor(codigo):
        if v["nome"].strip().lower() == cor:
            return v["nome"]
    return ""


def tamanho_do_site(codigo, rotulo):
    """Converte o rótulo de tamanho do site ('Grande (12 cm)') para a variação do sistema ('' = padrão)."""
    rotulo = str(rotulo or "").strip().lower()
    if not rotulo:
        return ""
    for texto, t in rotulos_tamanhos_site(codigo):
        if t is not None and (texto.lower() == rotulo or t["tamanho"].strip().lower() == rotulo):
            return t["tamanho"]
    for texto, t in rotulos_tamanhos_site(codigo):   # último recurso: o rótulo começa pelo nome do tamanho
        if t is not None and rotulo.startswith(t["tamanho"].strip().lower()):
            return t["tamanho"]
    return ""


def atualizar_pedido_site(pedido_id, campos):
    """Atualiza SÓ as colunas de acompanhamento de UM pedido (status_pedido, ordens, codigo_rastreio),
    célula por célula, sem regravar a aba (o site pode estar gravando outro pedido ao mesmo tempo).
    atualizado_em é preenchido sozinho."""
    campos = {c: v for c, v in campos.items() if c in COLUNAS_ACOMPANHAMENTO_PEDIDO}
    campos["atualizado_em"] = agora()
    if usando_google_sheets():
        from gspread.utils import rowcol_to_a1
        aba = _aba("pedidos_site")
        cabecalho = aba.row_values(1)
        ids = aba.col_values(cabecalho.index("pedido_id") + 1)
        if str(pedido_id) not in ids:
            raise ValueError(f"Pedido {pedido_id} não encontrado na aba pedidos_site.")
        linha = ids.index(str(pedido_id)) + 1
        aba.batch_update([{"range": rowcol_to_a1(linha, cabecalho.index(c) + 1), "values": [[str(v)]]}
                          for c, v in campos.items()], value_input_option="RAW")
    else:
        df = ler("pedidos_site")
        for coluna, valor in campos.items():
            df.loc[df["pedido_id"] == pedido_id, coluna] = valor
        df[COLUNAS["pedidos_site"]].to_csv(_caminho_local("pedidos_site"), index=False)
    ler.clear()



def criar_ordens_do_pedido(pedido, usar_estoque=None, data_prevista=None, prioridade="Alta"):
    """Transforma um pedido PAGO do site em produção.
    - Acha ou cadastra o cliente (CPF/telefone).
    - Para cada item: a quantidade em usar_estoque[i] sai do estoque de peças prontas (Venda) e o resto
      vira uma ordem de produção (produto, cor, tamanho, quantidade, cliente).
    - Grava os códigos das ordens na coluna 'ordens' e muda status_pedido para 'em_producao'
      (ou 'pronto', se tudo saiu do estoque).
    Devolve {'ordens': [...], 'cliente': 'C001', 'cliente_novo': bool, 'do_estoque': peças}."""
    if str(pedido["status_pagamento"]).strip().lower() != "aprovado":
        raise ValueError("Só dá para criar ordem de pedido com pagamento aprovado.")
    usar_estoque = usar_estoque or {}
    data_prevista = data_prevista or hoje()
    data_prevista = data_prevista.isoformat() if hasattr(data_prevista, "isoformat") else str(data_prevista)
    cliente, novo = cliente_do_pedido(pedido)
    ordens, do_estoque = [], 0
    for i, item in enumerate(itens_do_pedido(pedido)):
        cor, tamanho = cor_do_site(item["codigo"], item["cor"]), tamanho_do_site(item["codigo"], item["tamanho"])
        texto_site = " · ".join(p for p in (item["cor"], item["tamanho"]) if p) or "padrão"
        estoque = min(int(usar_estoque.get(i, 0)), item["qtd"], max(saldo_variacao(item["codigo"], cor, tamanho), 0))
        if estoque > 0:
            adicionar("movimentacoes", {
                "data": agora(), "codigo": item["codigo"], "tipo": "Saída", "quantidade": estoque,
                "origem": "Venda", "observacao": f"Pedido do site {pedido['pedido_id']}",
                "variacao": texto_variacao(cor, tamanho), "cor": cor, "tamanho": tamanho,
            })
            do_estoque += estoque
        produzir = item["qtd"] - estoque
        if produzir > 0:
            ordens.append(criar_ordem(item["codigo"], produzir, prioridade, data_prevista,
                                      f"Pedido do site {pedido['pedido_id']} · pedido como: {texto_site}",
                                      cliente=cliente, cor=cor, tamanho=tamanho))
    atualizar_pedido_site(pedido["pedido_id"], {
        "ordens": ";".join(ordens), "status_pedido": "em_producao" if ordens else "pronto"})
    return {"ordens": ordens, "cliente": cliente, "cliente_novo": novo, "do_estoque": do_estoque}


def cancelar_pedido_site(pedido):
    """Cancela o pedido no sistema e as ordens dele que ainda estão na fila (Planejado/Imprimindo).
    O estorno do pagamento é feito no Mercado Pago. Devolve as ordens canceladas."""
    canceladas = []
    producao = ler("producao")
    for oid in [o.strip() for o in str(pedido["ordens"]).split(";") if o.strip()]:
        linha = producao[producao["id"] == oid]
        if not linha.empty and linha["status"].iloc[0] in STATUS_ABERTOS:
            atualizar_status_ordem(oid, "Cancelado")
            canceladas.append(oid)
    atualizar_pedido_site(pedido["pedido_id"], {"status_pedido": "cancelado"})
    return canceladas
