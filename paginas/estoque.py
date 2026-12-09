"""
estoque.py — Página ESTOQUE.

1. Mostra o saldo de cada produto e a situação (OK / Baixo / Zerado).
2. Mostra o saldo por COR e TAMANHO (variações do produto).
3. Registra ENTRADAS e SAÍDAS de peças (venda, brinde, perda, ajuste...), escolhendo a cor e o tamanho.
4. Mostra o histórico de movimentações.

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
aba_saldo, aba_var, aba_mov, aba_hist = st.tabs(
    ["Saldo por produto", "Saldo por cor e tamanho", "Registrar entrada ou saída", "Histórico"])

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
# ABA — SALDO POR COR E TAMANHO
# =====================================================================
opcoes = banco.opcoes_produtos(estoque)

with aba_var:
    variacoes = banco.tabela_estoque_variacoes()
    c1, c2 = st.columns([2, 1])
    filtro_var = c1.selectbox("Produto", ["Todos"] + list(opcoes), key="var_filtro")
    so_com_saldo = c2.toggle("Só com saldo ou na fila", key="var_saldo")
    if filtro_var != "Todos":
        variacoes = variacoes[variacoes["codigo"] == opcoes[filtro_var]]
    if so_com_saldo:
        variacoes = variacoes[(variacoes["saldo"] != 0) | (variacoes["em_producao"] != 0)]
    if variacoes.empty:
        st.caption("Nenhuma variação para mostrar.")
    else:
        st.dataframe(
            variacoes[["codigo", "nome", "cor_rotulo", "tamanho_rotulo", "saldo", "em_producao"]],
            hide_index=True, width="stretch",
            column_config={
                "codigo": "Código", "nome": "Produto", "cor_rotulo": "Cor", "tamanho_rotulo": "Tamanho",
                "saldo": st.column_config.NumberColumn("Saldo", format="%d"),
                "em_producao": st.column_config.NumberColumn("Na fila", format="%d",
                                                             help="Peças desta cor e tamanho já no Plano de Produção"),
            })
    st.caption("O saldo por produto (primeira aba) é a soma de todas as cores e tamanhos. "
               "Movimentações antigas, sem cor e tamanho, contam como cor padrão e tamanho padrão.")

# =====================================================================
# ABA — REGISTRAR ENTRADA OU SAÍDA
# =====================================================================
with aba_mov:
    versao = st.session_state.get("mov_versao", 0)   # muda depois de registrar = campos limpos
    with st.container(border=True):
        # Sem formulário fechado: as listas de cor e tamanho mudam conforme o produto escolhido
        c1, c2 = st.columns([2, 1])
        produto = c1.selectbox("Produto", list(opcoes), key=f"mov_prod_{versao}")
        tipo = c2.segmented_control("Tipo", ["Saída", "Entrada"], default="Saída", key=f"mov_tipo_{versao}")
        codigo = opcoes[produto]
        cores_mov, tamanhos_mov = banco.opcoes_variacao(codigo)
        c1, c2 = st.columns(2)
        cor_mov = c1.selectbox("Cor", list(cores_mov), key=f"mov_cor_{versao}_{codigo}")
        tam_mov = c2.selectbox("Tamanho", list(tamanhos_mov), key=f"mov_tam_{versao}_{codigo}")
        cor_valor, tam_valor = cores_mov[cor_mov], tamanhos_mov[tam_mov]
        saldo_var = banco.saldo_variacao(codigo, cor_valor, tam_valor)
        st.caption(f"Saldo atual desta cor e tamanho: {saldo_var} peça(s).")

        c3, c4 = st.columns(2)
        quantidade = c3.number_input("Quantidade", min_value=1, step=1, key=f"mov_qtd_{versao}")
        motivo = c4.selectbox("Motivo", banco.MOTIVOS, index=1, key=f"mov_motivo_{versao}")
        observacao = st.text_input("Observação (opcional)", placeholder="Ex.: Pedido da cliente Maria",
                                   key=f"mov_obs_{versao}")
        registrar = st.button("Registrar movimentação", type="primary", key=f"mov_registrar_{versao}")

    if registrar:
        tipo = tipo or "Saída"
        variacao = banco.texto_variacao(cor_valor, tam_valor)
        # Não deixa sair mais peças do que existem nesta cor e tamanho
        if tipo == "Saída" and quantidade > saldo_var:
            st.error(f"Saldo insuficiente: há apenas {saldo_var} peça(s) de {produto} ({variacao}).")
        else:
            banco.adicionar("movimentacoes", {
                "data": banco.agora(), "codigo": codigo, "tipo": tipo,
                "quantidade": int(quantidade), "origem": motivo, "observacao": observacao.strip(),
                "variacao": variacao, "cor": cor_valor, "tamanho": tam_valor,
            })
            sinal = "+" if tipo == "Entrada" else "−"
            st.session_state["mov_versao"] = versao + 1
            banco.avisar_e_recarregar(f"{tipo} registrada: {sinal}{int(quantidade)} × {produto} ({variacao}).")

# =====================================================================
# ABA — HISTÓRICO
# =====================================================================
with aba_hist:
    movimentacoes = banco.ler("movimentacoes")
    if movimentacoes.empty:
        st.caption("Nenhuma movimentação registrada ainda.")
    else:
        movimentacoes["produto"] = movimentacoes["codigo"].map(banco.nomes_produtos())
        movimentacoes["variacao"] = [banco.texto_variacao(l.cor, l.tamanho) for l in movimentacoes.itertuples()]
        filtro = st.selectbox("Filtrar por produto", ["Todos"] + list(opcoes), key="hist_filtro")
        if filtro != "Todos":
            movimentacoes = movimentacoes[movimentacoes["codigo"] == opcoes[filtro]]

        st.dataframe(
            movimentacoes.iloc[::-1][["data", "codigo", "produto", "variacao", "tipo", "quantidade",
                                      "origem", "observacao"]],   # mais recentes primeiro
            hide_index=True, width="stretch",
            column_config={
                "data": "Data", "codigo": "Código", "produto": "Produto", "variacao": "Cor · tamanho",
                "tipo": "Tipo",
                "quantidade": st.column_config.NumberColumn("Qtd", format="%d"),
                "origem": "Motivo", "observacao": "Observação",
            })
