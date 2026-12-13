"""
inicio.py — Página INÍCIO (painel).

Mostra um resumo rápido da loja: produtos, peças em estoque, alertas de estoque baixo
e as próximas ordens da fila de produção.
"""

import streamlit as st

import banco
import interface

interface.cabecalho("Painel da Loja", "Resumo de produtos, estoque e produção.")

estoque = banco.tabela_estoque()

# Se ainda não tem produto cadastrado, orienta o primeiro passo
if estoque.empty:
    st.info("Nenhum produto cadastrado. Comece pelo cadastro de produtos.")
    st.page_link("paginas/produtos.py", label="Ir para Produtos", icon=":material/arrow_forward:")
    st.stop()

producao = banco.tabela_producao()
abertas = banco.ordenar_fila(producao[producao["status"].isin(banco.STATUS_ABERTOS)])
alertas = estoque[estoque["situacao"] != "OK"]
filamentos = banco.tabela_filamentos()
alertas_fil = filamentos[filamentos["situacao"] != "OK"]

# ---------- Indicadores principais ----------
c1, c2, c3, c4, c5, c6, c7 = st.columns(7)
c1.metric("Produtos ativos", len(estoque))
c2.metric("Peças em estoque", int(estoque["saldo"].sum()))
c3.metric("Estoque em alerta", len(alertas))
c4.metric("Ordens na fila", len(abertas))
c5.metric("Horas na fila", f"{banco.br(abertas['horas_total'].sum())} h")
c6.metric("Filamentos em alerta", len(alertas_fil))
c7.metric("Pedidos do site aguardando", len(banco.pedidos_aguardando()),
          help="Pedidos pagos no site e ainda 'novo' (sem ordem de produção).")

# ---------- Pedidos do site pagos e ainda sem produção ----------
aguardando_site = banco.pedidos_aguardando()
if not aguardando_site.empty:
    with st.container(border=True):
        c1, c2 = st.columns([1, 3])
        c1.metric("Pedidos do site aguardando", len(aguardando_site),
                  help="Pedidos pagos no site que ainda não viraram ordem de produção.")
        c2.write("")
        c2.page_link("paginas/pedidos_site.py", label="Abrir Pedidos do site e criar as ordens de produção",
                     icon=":material/arrow_forward:")

st.write("")

# ---------- Alertas e próximas ordens, lado a lado ----------
esquerda, direita = st.columns(2, gap="large")

with esquerda:
    st.subheader("Estoque que precisa de atenção")
    if alertas.empty:
        st.success("Todos os produtos estão acima do estoque mínimo.")
    else:
        tabela = alertas[["codigo", "nome", "saldo", "estoque_minimo", "em_producao", "situacao"]]
        st.dataframe(
            interface.estilo_status(tabela, ["situacao"]),
            hide_index=True, width="stretch",
            column_config={
                "codigo": "Código", "nome": "Produto",
                "saldo": st.column_config.NumberColumn("Saldo", format="%d"),
                "estoque_minimo": st.column_config.NumberColumn("Mínimo", format="%d"),
                "em_producao": st.column_config.NumberColumn("Na fila", format="%d"),
                "situacao": "Situação",
            })
        st.page_link("paginas/producao.py", label="Ver sugestões de produção",
                     icon=":material/arrow_forward:")
    if not alertas_fil.empty:
        st.subheader("Filamentos em alerta")
        st.dataframe(
            interface.estilo_status(alertas_fil.assign(saldo_kg=alertas_fil["saldo_g"] / 1000)[
                ["codigo", "material", "cor", "saldo_kg", "na_fila_g", "situacao"]], ["situacao"]),
            hide_index=True, width="stretch",
            column_config={"codigo": "Código", "material": "Material", "cor": "Cor",
                           "saldo_kg": st.column_config.NumberColumn("Saldo", format="%.2f kg"),
                           "na_fila_g": st.column_config.NumberColumn("Consumo da fila", format="%.0f g"),
                           "situacao": "Situação"})
        st.page_link("paginas/filamentos.py", label="Abrir estoque de filamentos",
                     icon=":material/arrow_forward:")

with direita:
    st.subheader("Próximas impressões")
    if abertas.empty:
        st.info("Nenhuma ordem na fila de produção.")
    else:
        tabela = abertas.head(5)[["id", "nome", "quantidade", "prioridade", "status", "data_br", "prazo"]]
        st.dataframe(
            interface.estilo_status(tabela, ["prazo"]),
            hide_index=True, width="stretch",
            column_config={
                "id": "Ordem", "nome": "Produto",
                "quantidade": st.column_config.NumberColumn("Qtd", format="%d"),
                "prioridade": "Prioridade", "status": "Status",
                "data_br": "Previsto", "prazo": "Prazo",
            })
        st.page_link("paginas/producao.py", label="Abrir o plano de produção",
                     icon=":material/arrow_forward:")
