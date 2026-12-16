"""
insumos.py — Página ESTOQUE DE INSUMOS (fica logo abaixo de Filamentos, no menu Estoque).

Insumo = tudo o que vai junto com a peça além do filamento: embalagem, plástico-bolha, iluminação (LED),
ímãs, parafusos, etiquetas...

Aba 1: Saldo            — quanto há de cada insumo, quanto a fila vai usar e situação.
Aba 2: Entrada ou saída — compras, perdas, ajustes de contagem.
Aba 3: Cadastrar        — novo insumo (código automático I001...), com o custo unitário calculado
                          a partir do preço pago na compra e da quantidade que veio.
Aba 4: Editar cadastro  — nome, categoria, preço, mínimo, ativo (o custo unitário é recalculado).
Aba 5: Histórico        — todas as movimentações.

Como os insumos entram nos produtos:
  - Em Produtos (cadastro/edição), a seção "Insumos" escolhe os insumos e a quantidade POR PEÇA.
  - O custo de cada insumo (quantidade × custo unitário) entra no custo da peça e no preço sugerido.
  - Ao concluir uma ordem de produção, a quantidade usada sai sozinha deste estoque.
"""

import streamlit as st

import banco
import interface

interface.cabecalho("Estoque de Insumos", "Embalagens, plástico-bolha, iluminação e outros materiais das peças.")
banco.mostrar_aviso()

insumos = banco.tabela_insumos()
alertas = insumos[insumos["situacao"] != "OK"]

c1, c2, c3 = st.columns(3)
c1.metric("Insumos cadastrados", len(insumos))
c2.metric("Valor em estoque", f"R$ {banco.br(insumos['valor_estoque'].sum(), 2)}")
c3.metric("Precisam de atenção", len(alertas))

st.write("")
aba_saldo, aba_mov, aba_novo, aba_editar, aba_hist = st.tabs(
    ["Saldo", "Entrada ou saída", "Cadastrar insumo", "Editar cadastro", "Histórico"])
opcoes = banco.opcoes_insumos()

# =====================================================================
# ABA — SALDO
# =====================================================================
with aba_saldo:
    if insumos.empty:
        st.info("Nenhum insumo cadastrado. Use a aba Cadastrar insumo.")
    else:
        tabela = insumos[["codigo", "nome", "categoria", "unidade", "saldo", "estoque_minimo", "na_fila",
                          "situacao", "custo_unitario", "valor_estoque"]]
        st.dataframe(
            interface.estilo_status(tabela, ["situacao"]), hide_index=True, width="stretch",
            column_config={
                "codigo": "Código", "nome": "Insumo", "categoria": "Categoria", "unidade": "Unidade",
                "saldo": st.column_config.NumberColumn("Saldo", format="%.2f"),
                "estoque_minimo": st.column_config.NumberColumn("Mínimo", format="%.2f"),
                "na_fila": st.column_config.NumberColumn("Uso da fila", format="%.2f",
                                                         help="Quanto as ordens planejadas e em impressão vão usar"),
                "situacao": "Situação",
                "custo_unitario": st.column_config.NumberColumn("Custo unitário", format="R$ %.2f"),
                "valor_estoque": st.column_config.NumberColumn("Valor", format="R$ %.2f"),
            })
        st.caption("Quantidades na unidade de cada insumo (un, m, folha...). Ao concluir uma ordem de "
                   "produção, o que o produto usa sai sozinho do saldo.")

# =====================================================================
# ABA — ENTRADA OU SAÍDA
# =====================================================================
with aba_mov:
    if not opcoes:
        st.info("Cadastre um insumo primeiro.")
    else:
        with st.form("form_mov_insumo", clear_on_submit=True, border=True):
            c1, c2 = st.columns([2, 1])
            rotulo = c1.selectbox("Insumo", list(opcoes))
            tipo = c2.segmented_control("Tipo", ["Entrada", "Saída"], default="Entrada")
            c3, c4 = st.columns(2)
            quantidade = c3.number_input("Quantidade (na unidade do insumo)", min_value=0.0, step=1.0,
                                         format="%.2f")
            motivo = c4.selectbox("Motivo", banco.MOTIVOS_INSUMO)
            observacao = st.text_input("Observação (opcional)", placeholder="Ex.: Nota fiscal 123 / loja X")
            registrar = st.form_submit_button("Registrar movimentação", type="primary")

        if registrar:
            codigo = opcoes[rotulo]
            linha = insumos[insumos["codigo"] == codigo].iloc[0]
            tipo = tipo or "Entrada"
            if quantidade <= 0:
                st.error("Informe uma quantidade maior que zero.")
            elif tipo == "Saída" and quantidade > linha["saldo"]:
                st.error(f"Saldo insuficiente: há apenas {banco.br(linha['saldo'], 2)} {linha['unidade']} "
                         f"de {linha['nome']}.")
            else:
                banco.adicionar("mov_insumos", {
                    "data": banco.agora(), "codigo": codigo, "tipo": tipo, "quantidade": round(quantidade, 3),
                    "origem": motivo, "observacao": observacao.strip(),
                })
                banco.avisar_e_recarregar(f"{tipo} registrada: {banco.br(quantidade, 2)} {linha['unidade']} "
                                          f"de {linha['nome']}.")

# =====================================================================
# ABA — CADASTRAR INSUMO
# =====================================================================
with aba_novo:
    codigo_novo = banco.proximo_codigo(banco.ler("insumos")["codigo"], "I")
    with st.form("form_insumo", clear_on_submit=True, border=True):
        st.markdown(f"Novo insumo · código **{codigo_novo}**")
        c1, c2, c3 = st.columns([2, 2, 1])
        nome = c1.text_input("Nome *", placeholder="Ex.: Caixa kraft 10 x 10 x 5 cm")
        categoria = c2.selectbox("Categoria", banco.categorias_insumos(), accept_new_options=True,
                                 help="Para criar uma categoria nova, digite o nome e tecle Enter. "
                                      "Use \"Embalagem\" para caixas e sacos: produto com insumo de "
                                      "Embalagem não soma a embalagem por pedido das Configurações.")
        unidade = c3.selectbox("Unidade", banco.UNIDADES_INSUMO, accept_new_options=True)
        c4, c5, c6, c7 = st.columns(4)
        preco_compra = c4.number_input("Preço pago na compra (R$)", min_value=0.0, step=1.0, format="%.2f",
                                       help="Valor total pago no pacote ou rolo.")
        qtd_compra = c5.number_input("Quantidade que veio", min_value=0.001, step=1.0, value=1.0, format="%.2f",
                                     help="Ex.: pacote com 50 caixas = 50; rolo de 10 m de plástico-bolha = 10.")
        minimo = c6.number_input("Estoque mínimo", min_value=0.0, step=1.0, format="%.2f")
        inicial = c7.number_input("Estoque inicial", min_value=0.0, step=1.0, format="%.2f",
                                  help="Opcional: já lança a entrada do que você tem hoje.")
        salvar = st.form_submit_button("Salvar insumo", type="primary")

    if salvar:
        if not nome.strip():
            st.error("Informe o nome do insumo.")
        else:
            custo_unit = preco_compra / qtd_compra if qtd_compra > 0 else 0.0
            banco.adicionar("insumos", {
                "codigo": codigo_novo, "nome": nome.strip(), "categoria": str(categoria or "Outros").strip(),
                "unidade": str(unidade or "un").strip(), "preco_compra": round(preco_compra, 2),
                "qtd_compra": qtd_compra, "custo_unitario": round(custo_unit, 4), "estoque_minimo": minimo,
                "ativo": "Sim", "criado_em": banco.agora(),
            })
            if inicial > 0:
                banco.adicionar("mov_insumos", {
                    "data": banco.agora(), "codigo": codigo_novo, "tipo": "Entrada",
                    "quantidade": round(inicial, 3), "origem": "Ajuste de contagem",
                    "observacao": "Estoque inicial",
                })
            banco.avisar_e_recarregar(f"Insumo {codigo_novo} — {nome.strip()} cadastrado "
                                      f"(R$ {banco.br(custo_unit, 2)} por {unidade}).")

# =====================================================================
# ABA — EDITAR CADASTRO
# =====================================================================
with aba_editar:
    todos = banco.ler("insumos")
    if todos.empty:
        st.info("Nenhum insumo cadastrado.")
    else:
        st.caption("Clique em uma célula para editar e depois em Salvar alterações. O custo unitário é "
                   "recalculado (preço pago ÷ quantidade que veio). Para tirar um insumo de uso, mude Ativo "
                   "para \"Não\". Os produtos passam a usar o custo novo na hora.")
        editado = st.data_editor(
            todos, key="editor_insumos", hide_index=True, width="stretch", num_rows="fixed",
            disabled=["codigo", "custo_unitario", "criado_em"],
            column_config={
                "codigo": "Código",
                "nome": st.column_config.TextColumn("Insumo", required=True),
                "categoria": st.column_config.SelectboxColumn("Categoria", options=banco.categorias_insumos()),
                "unidade": st.column_config.SelectboxColumn(
                    "Unidade", options=list(dict.fromkeys(banco.UNIDADES_INSUMO + list(todos["unidade"])))),
                "preco_compra": st.column_config.NumberColumn("Preço pago", min_value=0, format="R$ %.2f"),
                "qtd_compra": st.column_config.NumberColumn("Qtd. que veio", min_value=0.001, format="%.2f"),
                "custo_unitario": st.column_config.NumberColumn("Custo unitário", format="R$ %.2f"),
                "estoque_minimo": st.column_config.NumberColumn("Mínimo", min_value=0, format="%.2f"),
                "ativo": st.column_config.SelectboxColumn("Ativo", options=["Sim", "Não"]),
                "criado_em": "Criado em",
            })
        if st.button("Salvar alterações", type="primary", key="salvar_insumos"):
            qtd = editado["qtd_compra"].where(editado["qtd_compra"] > 0)
            editado["custo_unitario"] = (editado["preco_compra"] / qtd).fillna(0.0).round(4)
            banco.salvar_tudo("insumos", editado)
            banco.avisar_e_recarregar("Cadastro de insumos atualizado.")

# =====================================================================
# ABA — HISTÓRICO
# =====================================================================
with aba_hist:
    mov = banco.ler("mov_insumos")
    if mov.empty:
        st.caption("Nenhuma movimentação registrada ainda.")
    else:
        cadastro = banco.ler("insumos").set_index("codigo")
        mov["insumo"] = mov["codigo"].map(lambda c: f"{c} — {cadastro.loc[c, 'nome']}" if c in cadastro.index else c)
        mov["unidade"] = mov["codigo"].map(lambda c: cadastro.loc[c, "unidade"] if c in cadastro.index else "")
        st.dataframe(
            mov.iloc[::-1][["data", "insumo", "tipo", "quantidade", "unidade", "origem", "observacao"]],
            hide_index=True, width="stretch",
            column_config={
                "data": "Data", "insumo": "Insumo", "tipo": "Tipo",
                "quantidade": st.column_config.NumberColumn("Quantidade", format="%.2f"),
                "unidade": "Unidade", "origem": "Motivo", "observacao": "Observação",
            })
