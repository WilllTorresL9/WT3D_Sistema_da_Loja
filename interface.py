"""
interface.py — Tudo o que é VISUAL e se repete nas páginas do Sistema WT3D.

- aplicar_estilo(): ajustes de layout (espaçamentos, títulos, tabelas).
- cabecalho():      título + descrição padronizados no topo de cada página.
- estilo_status():  pinta de forma discreta as colunas de situação nas tabelas.
- grafico_cronograma(): o gráfico de Gantt do Plano de Produção.

Identidade visual oficial: as cores ficam concentradas aqui (dicionário CORES) e no
arquivo .streamlit/config.toml (tema do Streamlit com a paleta e a fonte Outfit).
"""

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

# =====================================================================
# CORES DO SISTEMA (paleta WT3D)
# =====================================================================
CORES = {
    "azul": "#1E6BFF",          # Azul WT3D — "Em impressão"
    "azul_claro": "#5AA9FF",    # Azul claro — "Planejado"
    "marinho": "#0B1B3A",       # Textos e marcador de prazo
    "texto_suave": "#5B6678",   # Textos secundários
    "grade": "#E6EAF0",         # Linhas de grade
    "vermelho": "#C62828",      # Alerta: zerado / atraso
    "amarelo": "#B26A00",       # Atenção: estoque baixo
    "verde": "#2E7D32",         # OK / no prazo
}

# Ajustes finos de layout (CSS) — identidade visual WT3D
_CSS = """
<style>
    /* Área de trabalho */
    .block-container {padding-top: 2rem; padding-bottom: 2.5rem; max-width: 1440px;}
    h1 {font-weight: 800 !important; letter-spacing: -0.02em; margin-bottom: 0 !important;
        color: #0B1B3A;}
    h2, h3 {font-weight: 600 !important; letter-spacing: -0.01em; color: #0B1B3A;}

    /* Faixa azul abaixo do título de cada página */
    .wt3d-faixa {width: 56px; height: 4px; border-radius: 4px; margin: 0.35rem 0 0.6rem 0;
        background: linear-gradient(90deg, #1E6BFF 0%, #5AA9FF 70%, #8EC5FF 100%);}
    .wt3d-descricao {color: #5B6678; font-size: 0.95rem; margin-bottom: 1.1rem;}

    /* Indicadores em cartões: fundo branco, borda suave e filete azul à esquerda */
    [data-testid="stMetric"] {background: #FFFFFF; border: 1px solid #DCE5F2;
        border-left: 4px solid #1E6BFF; border-radius: 0.6rem; padding: 0.8rem 1rem;
        box-shadow: 0 1px 2px rgba(11, 27, 58, 0.04);}
    [data-testid="stMetricValue"] {font-weight: 700; color: #0B1B3A; font-size: 1.65rem;}
    [data-testid="stMetricLabel"] p {color: #5B6678; font-size: 0.85rem; font-weight: 500;}

    /* Abas */
    .stTabs [data-baseweb="tab"] {font-weight: 600;}

    /* Logo do menu lateral em tamanho legível */
    [data-testid="stSidebarHeader"] {height: auto; padding-top: 1.3rem; padding-bottom: 0.4rem;
        align-items: flex-start;}
    img[data-testid="stSidebarLogo"] {height: 4.2rem !important; max-width: 13.5rem !important;
        width: auto !important;}

    /* Menu lateral: títulos de seção discretos em azul céu */
    [data-testid="stSidebarNavSeparator"] {border-color: #22365F;}
    [data-testid="stNavSectionHeader"] {color: #8EC5FF !important; letter-spacing: 0.06em;
        text-transform: uppercase; font-size: 0.72rem !important; font-weight: 600;}
    [data-testid="stSidebar"] [data-testid="stCaptionContainer"] {color: #8EC5FF;}

    #MainMenu, footer {visibility: hidden;}
</style>
"""


def aplicar_estilo():
    """Aplica o CSS em todas as páginas (chamado uma vez no app.py)."""
    st.markdown(_CSS, unsafe_allow_html=True)


def cabecalho(titulo, descricao=""):
    """Título padrão de página: título, faixa azul da marca e uma linha de descrição."""
    st.title(titulo)
    st.markdown('<div class="wt3d-faixa"></div>', unsafe_allow_html=True)
    if descricao:
        st.markdown(f'<div class="wt3d-descricao">{descricao}</div>', unsafe_allow_html=True)


# =====================================================================
# CORES DE SITUAÇÃO NAS TABELAS
# =====================================================================
_COR_TEXTO = {
    "Zerado": CORES["vermelho"], "Baixo": CORES["amarelo"], "OK": CORES["verde"],
    "Atrasada": CORES["vermelho"], "Atraso previsto": CORES["vermelho"],
    "No prazo": CORES["verde"], "Insuficiente p/ fila": CORES["amarelo"],
}


def estilo_status(df, colunas):
    """Devolve a tabela com as colunas de situação coloridas (texto em negrito e cor discreta)."""
    def pintar(valor):
        cor = _COR_TEXTO.get(valor)
        return f"color: {cor}; font-weight: 600;" if cor else ""
    return df.style.map(pintar, subset=colunas)


def estilo_composicao(df):
    """Tabela de composição do custo com as linhas de Subtotal e Custo total em destaque."""
    def destacar(linha):
        if linha["Item"] == "Custo total da peça":
            return [f"font-weight: 700; background-color: #F4F8FF; color: {CORES['marinho']};"] * len(linha)
        if linha["Item"] == "Subtotal":
            return ["font-weight: 600;"] * len(linha)
        return [""] * len(linha)
    return df.style.apply(destacar, axis=1)


# =====================================================================
# GRÁFICO DE GANTT (CRONOGRAMA DE PRODUÇÃO)
# =====================================================================
def grafico_cronograma(crono, agora):
    """Desenha o cronograma: uma barra por ordem, do início ao término previsto.

    - Azul forte = em impressão; azul claro = planejado.
    - Contorno vermelho = término previsto passa do prazo.
    - Traço vertical escuro = data prevista (prazo) da ordem.
    - Linha tracejada = agora.
    """
    df = crono.copy()
    df["rotulo"] = df["id"] + "  ·  " + df["nome"].str.slice(0, 28)
    df["duracao_ms"] = (df["fim"] - df["inicio"]).dt.total_seconds() * 1000
    fmt = "%d/%m %H:%M"
    df["inicio_txt"] = df["inicio"].dt.strftime(fmt)
    df["fim_txt"] = df["fim"].dt.strftime(fmt)
    df["prazo_txt"] = df["prazo_limite"].dt.strftime("%d/%m/%Y").fillna("—")
    df["horas_txt"] = df["horas_total"].map(lambda h: f"{h:.1f}".replace(".", ","))
    df["cliente_txt"] = df["cliente_nome"].where(df["cliente_nome"] != "", "Estoque") \
        if "cliente_nome" in df else "Estoque"

    fig = go.Figure()
    grupos = [("Imprimindo", "Em impressão", CORES["azul"]),
              ("Planejado", "Planejado", CORES["azul_claro"])]

    for status, legenda, cor in grupos:
        parte = df[df["status"] == status]
        if parte.empty:
            continue
        fig.add_trace(go.Bar(
            name=legenda, orientation="h", y=parte["rotulo"], base=parte["inicio"],
            x=parte["duracao_ms"],
            marker=dict(color=cor, cornerradius=4, line=dict(color="#FFFFFF", width=2)),
            text=parte["id"], textposition="inside", insidetextanchor="start", textangle=0,
            textfont=dict(color="#FFFFFF", size=11),
            customdata=parte[["nome", "quantidade", "inicio_txt", "fim_txt", "prazo_txt",
                              "situacao_prazo", "horas_txt", "cliente_txt"]].values,
            hovertemplate=("<b>%{customdata[0]}</b><br>Cliente: %{customdata[7]}<br>"
                           "Quantidade: %{customdata[1]:.0f} pç · %{customdata[6]} h de impressão<br>"
                           "Início: %{customdata[2]}<br>Término previsto: %{customdata[3]}<br>"
                           "Prazo: %{customdata[4]} · <b>%{customdata[5]}</b><extra>" + legenda + "</extra>"),
        ))

    # Contorno vermelho por cima das ordens com atraso previsto (com item próprio na legenda)
    atrasadas = df[df["situacao_prazo"] == "Atraso previsto"]
    if not atrasadas.empty:
        fig.add_trace(go.Bar(
            name="Atraso previsto", orientation="h", y=atrasadas["rotulo"],
            base=atrasadas["inicio"], x=atrasadas["duracao_ms"],
            marker=dict(color="rgba(0,0,0,0)", cornerradius=4,
                        line=dict(color=CORES["vermelho"], width=2.5)),
            hoverinfo="skip",
        ))

    # Marcador do prazo de cada ordem
    com_prazo = df[df["prazo_limite"].notna()]
    fig.add_trace(go.Scatter(
        name="Prazo", x=com_prazo["prazo_limite"], y=com_prazo["rotulo"], mode="markers",
        marker=dict(symbol="line-ns", size=18, line=dict(width=3, color=CORES["marinho"])),
        customdata=com_prazo[["prazo_txt"]].values,
        hovertemplate="Prazo: %{customdata[0]}<extra></extra>",
    ))

    # Linha do "agora"
    fig.add_shape(type="line", x0=agora, x1=agora, y0=0, y1=1, yref="paper",
                  line=dict(color=CORES["texto_suave"], width=1.5, dash="dash"))
    fig.add_annotation(x=agora, y=1, yref="paper", yanchor="bottom", text="Agora",
                       showarrow=False, font=dict(size=11, color=CORES["texto_suave"]))

    # Faixa de tempo exibida (com uma pequena folga nas pontas)
    inicio_eixo = min(df["inicio"].min(), agora)
    fim_eixo = max(df["fim"].max(), com_prazo["prazo_limite"].max() if not com_prazo.empty else agora)
    folga = max((fim_eixo - inicio_eixo) * 0.04, pd.Timedelta(hours=1))

    fig.update_layout(
        uniformtext=dict(mode="hide", minsize=10),   # esconde o texto que não cabe na barra
        barmode="overlay", height=170 + 46 * len(df), bargap=0.35,
        margin=dict(l=10, r=20, t=40, b=50),
        plot_bgcolor="#FFFFFF", paper_bgcolor="#FFFFFF",
        font=dict(color=CORES["marinho"], size=12, family="Outfit, sans-serif"),
        legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="right", x=1, title=None),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=CORES["grade"], font_color=CORES["marinho"]),
    )
    fig.update_xaxes(type="date", range=[inicio_eixo - folga, fim_eixo + folga],
                     tickformat="%H:%M\n%d/%m", showgrid=True, gridcolor=CORES["grade"],
                     zeroline=False, linecolor=CORES["grade"], automargin=True)
    fig.update_yaxes(autorange="reversed", showgrid=False, ticks="", linecolor=CORES["grade"],
                     automargin=True, ticksuffix="   ",
                     categoryorder="array", categoryarray=df["rotulo"].tolist())
    return fig
