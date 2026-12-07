"""
estoque.py — Página ESTOQUE.

1. Mostra o saldo de cada produto e a situação (OK / Baixo / Zerado).
2. Registra ENTRADAS e SAÍDAS de peças (venda, brinde, perda, ajuste...).
3. Mostra o histórico de movimentações.

Obs.: quando uma ordem de produção é concluída, a entrada é feita sozinha.
"""

import streamlit as st

import banco
import interface

interface.cabecalho("Estoque de Produtos", "Saldos, entradas, saídas e histórico de movimentações.")
banco.mostrar_aviso()

estoque = banco.tabela_estoque()
if estoque.empty:
    st.info("Cadastre produtos primeiro para controlar o estoque.")
    st.page_link("paginas/produtos.py", label="Ir para Produtos", icon=":material/arrow_forward:")
    st.stop()

# ---------- Indicadores principais ----------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Peças em estoque", int(estoque["saldo"].sum()))
c2.metric("Valor em estoque (custo)", f"R$ {banco.br(estoque['valor_estoque'].sum(), 2)}")
c3.metric("Estoque baixo", int((estoque["situacao"] == "Baixo").sum()))
c4.metric("Zerados", int((estoque["situacao"] == "Zerado").sum()))

st.write("")
aba_saldo, aba_mov, aba_hist = st.tabs(["Saldo por produto", "Registrar entrada ou saída", "Histórico"])

# =====================================================================
# ABA — SALDO POR PRODUTO
# =====================================================================
with aba_saldo:
    so_alertas = st.toggle("Mostrar apenas os que precisam de atenção")
    tabela = estoque[estoque["situacao"] != "OK"] if so_alertas else estoque
    tabela = tabela[["foto", "codigo", "nome", "categoria", "cor", "saldo", "estoque_minimo",
                     "em_producao", "situacao", "valor_estoque"]]

    st.dataframe(
        interface.estilo_status(tabela, ["situacao"]),
        hide_index=True, width="stretch", row_height=56,
        column_config={
            "foto": st.column_config.ImageColumn("Imagem", width="small"),
            "codigo": "Código", "nome": "Produto", "categoria": "Categoria", "cor": "Cor",
            "saldo": st.column_config.NumberColumn("Saldo", format="%d"),
            "estoque_minimo": st.column_config.NumberColumn("Mínimo", format="%d"),
            "em_producao": st.column_config.NumberColumn("Na fila", format="%d",
                                                         help="Peças já planejadas no Plano de Produção"),
            "situacao": "Situação",
            "valor_estoque": st.column_config.NumberColumn("Valor (custo)", format="R$ %.2f"),
        })

# =====================================================================
# ABA — REGISTRAR ENTRADA OU SAÍDA
# =====================================================================
opcoes = banco.opcoes_produtos(estoque)

with aba_mov:
    with st.form("form_movimentacao", clear_on_submit=True, border=True):
        c1, c2 = st.columns([2, 1])
        produto = c1.selectbox("Produto", list(opcoes))
        tipo = c2.segmented_control("Tipo", ["Saída", "Entrada"], default="Saída")

        c3, c4 = st.columns(2)
        quantidade = c3.number_input("Quantidade", min_value=1, step=1)
        motivo = c4.selectbox("Motivo", banco.MOTIVOS, index=1)
        observacao = st.text_input("Observação (opcional)", placeholder="Ex.: Pedido da cliente Maria")

        registrar = st.form_submit_button("Registrar movimentação", type="primary")

    if registrar:
        codigo = opcoes[produto]
        tipo = tipo or "Saída"
        saldo_atual = int(estoque.loc[estoque["codigo"] == codigo, "saldo"].iloc[0])
        # Não deixa sair mais peças do que existem
        if tipo == "Saída" and quantidade > saldo_atual:
            st.error(f"Saldo insuficiente: há apenas {saldo_atual} peça(s) de {produto}.")
        else:
            banco.adicionar("movimentacoes", {
                "data": banco.agora(), "codigo": codigo, "tipo": tipo,
                "quantidade": int(quantidade), "origem": motivo, "observacao": observacao.strip(),
            })
            sinal = "+" if tipo == "Entrada" else "−"
            banco.avisar_e_recarregar(f"{tipo} registrada: {sinal}{int(quantidade)} × {produto}.")

# =====================================================================
# ABA — HISTÓRICO
# =====================================================================
with aba_hist:
    movimentacoes = banco.ler("movimentacoes")
    if movimentacoes.empty:
        st.caption("Nenhuma movimentação registrada ainda.")
    else:
        movimentacoes["produto"] = movimentacoes["codigo"].map(banco.nomes_produtos())
        filtro = st.selectbox("Filtrar por produto", ["Todos"] + list(opcoes))
        if filtro != "Todos":
            movimentacoes = movimentacoes[movimentacoes["codigo"] == opcoes[filtro]]

        st.dataframe(
            movimentacoes.iloc[::-1][["data", "codigo", "produto", "tipo", "quantidade",
                                      "origem", "observacao"]],   # mais recentes primeiro
            hide_index=True, width="stretch",
            column_config={
                "data": "Data", "codigo": "Código", "produto": "Produto", "tipo": "Tipo",
                "quantidade": st.column_config.NumberColumn("Qtd", format="%d"),
                "origem": "Motivo", "observacao": "Observação",
            })
