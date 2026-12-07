"""
filamentos.py — Página ESTOQUE DE FILAMENTOS.

Aba 1: Saldo            — quanto há de cada filamento, quanto a fila vai consumir e situação.
Aba 2: Entrada ou saída — compra de rolos, testes, perdas, ajustes (em rolos ou gramas).
Aba 3: Cadastrar        — novo filamento (código automático F001...), com estoque inicial opcional.
Aba 4: Editar cadastro  — preço, marca, mínimo, ativo.
Aba 5: Histórico        — todas as movimentações.

Ao concluir uma ordem de produção, o consumo (gramas × quantidade × (1 + perda)) sai sozinho.
"""

import streamlit as st

import banco
import interface

interface.cabecalho("Estoque de Filamentos", "Saldos, compras, consumo e cadastro de filamentos.")
banco.mostrar_aviso()

filamentos = banco.tabela_filamentos()
alertas = filamentos[filamentos["situacao"] != "OK"]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Filamento em estoque", f"{banco.br(filamentos['saldo_g'].sum() / 1000, 2)} kg")
c2.metric("Valor em estoque", f"R$ {banco.br(filamentos['valor_estoque'].sum(), 2)}")
c3.metric("Necessário para a fila", f"{banco.br(filamentos['na_fila_g'].sum() / 1000, 2)} kg")
c4.metric("Precisam de atenção", len(alertas))

st.write("")
aba_saldo, aba_mov, aba_novo, aba_editar, aba_hist = st.tabs(
    ["Saldo", "Entrada ou saída", "Cadastrar filamento", "Editar cadastro", "Histórico"])
opcoes = banco.opcoes_filamentos()

# =====================================================================
# ABA — SALDO
# =====================================================================
with aba_saldo:
    if filamentos.empty:
        st.info("Nenhum filamento cadastrado. Use a aba Cadastrar filamento.")
    else:
        tabela = filamentos.assign(
            saldo_kg=filamentos["saldo_g"] / 1000,
            rolos=filamentos["saldo_g"] / filamentos["peso_rolo_g"].where(filamentos["peso_rolo_g"] > 0),
        )[["codigo", "material", "cor", "marca", "saldo_kg", "rolos", "estoque_minimo_g",
           "na_fila_g", "situacao", "preco_kg", "valor_estoque"]]
        st.dataframe(
            interface.estilo_status(tabela, ["situacao"]), hide_index=True, width="stretch",
            column_config={
                "codigo": "Código", "material": "Material", "cor": "Cor", "marca": "Marca",
                "saldo_kg": st.column_config.NumberColumn("Saldo", format="%.2f kg"),
                "rolos": st.column_config.NumberColumn("Em rolos", format="%.1f"),
                "estoque_minimo_g": st.column_config.NumberColumn("Mínimo", format="%.0f g"),
                "na_fila_g": st.column_config.NumberColumn("Consumo da fila", format="%.0f g",
                                                           help="Ordens planejadas e em impressão"),
                "situacao": "Situação",
                "preco_kg": st.column_config.NumberColumn("Preço/kg", format="R$ %.2f"),
                "valor_estoque": st.column_config.NumberColumn("Valor", format="R$ %.2f"),
            })

# =====================================================================
# ABA — ENTRADA OU SAÍDA
# =====================================================================
with aba_mov:
    if not opcoes:
        st.info("Cadastre um filamento primeiro.")
    else:
        with st.form("form_mov_filamento", clear_on_submit=True, border=True):
            c1, c2 = st.columns([2, 1])
            rotulo = c1.selectbox("Filamento", list(opcoes))
            tipo = c2.segmented_control("Tipo", ["Entrada", "Saída"], default="Entrada")
            c3, c4, c5 = st.columns(3)
            unidade = c3.selectbox("Unidade", ["Rolos", "Gramas"])
            quantidade = c4.number_input("Quantidade", min_value=0.0, step=1.0, format="%.1f")
            motivo = c5.selectbox("Motivo", banco.MOTIVOS_FILAMENTO)
            observacao = st.text_input("Observação (opcional)", placeholder="Ex.: Nota fiscal 123 / loja X")
            registrar = st.form_submit_button("Registrar movimentação", type="primary")

        if registrar:
            codigo = opcoes[rotulo]
            linha = filamentos[filamentos["codigo"] == codigo].iloc[0]
            tipo = tipo or "Entrada"
            gramas = quantidade * linha["peso_rolo_g"] if unidade == "Rolos" else quantidade
            if gramas <= 0:
                st.error("Informe uma quantidade maior que zero.")
            elif tipo == "Saída" and gramas > linha["saldo_g"]:
                st.error(f"Saldo insuficiente: há apenas {banco.br(linha['saldo_g'], 0)} g de {rotulo}.")
            else:
                banco.adicionar("mov_filamentos", {
                    "data": banco.agora(), "codigo": codigo, "tipo": tipo, "gramas": round(gramas, 1),
                    "origem": motivo, "observacao": observacao.strip(),
                })
                banco.avisar_e_recarregar(f"{tipo} registrada: {banco.br(gramas, 0)} g de {rotulo}.")

# =====================================================================
# ABA — CADASTRAR FILAMENTO
# =====================================================================
with aba_novo:
    codigo_novo = banco.proximo_codigo(banco.ler("filamentos")["codigo"], "F")
    with st.form("form_filamento", clear_on_submit=True, border=True):
        st.markdown(f"Novo filamento · código **{codigo_novo}**")
        c1, c2, c3 = st.columns(3)
        material = c1.selectbox("Material", banco.MATERIAIS)
        cor = c2.text_input("Cor *", placeholder="Ex.: Azul")
        marca = c3.text_input("Marca", placeholder="Ex.: Bambu Lab")
        c4, c5, c6, c7 = st.columns(4)
        preco_rolo = c4.number_input("Preço pago no rolo (R$)", min_value=0.0, step=5.0, format="%.2f")
        peso_rolo = c5.number_input("Peso do rolo (g)", min_value=1.0, step=250.0, value=1000.0, format="%.0f")
        minimo = c6.number_input("Estoque mínimo (g)", min_value=0.0, step=100.0, value=500.0, format="%.0f")
        inicial = c7.number_input("Estoque inicial (rolos)", min_value=0.0, step=1.0, format="%.1f",
                                  help="Opcional: já lança a entrada dos rolos que você tem.")
        salvar = st.form_submit_button("Salvar filamento", type="primary")

    if salvar:
        if not cor.strip():
            st.error("Informe a cor do filamento.")
        else:
            preco_kg = preco_rolo / peso_rolo * 1000
            banco.adicionar("filamentos", {
                "codigo": codigo_novo, "material": material, "cor": cor.strip(), "marca": marca.strip(),
                "preco_kg": round(preco_kg, 2), "peso_rolo_g": peso_rolo, "estoque_minimo_g": minimo,
                "ativo": "Sim", "criado_em": banco.agora(),
            })
            if inicial > 0:
                banco.adicionar("mov_filamentos", {
                    "data": banco.agora(), "codigo": codigo_novo, "tipo": "Entrada",
                    "gramas": round(inicial * peso_rolo, 1), "origem": "Ajuste de contagem",
                    "observacao": "Estoque inicial",
                })
            banco.avisar_e_recarregar(f"Filamento {codigo_novo} — {material} {cor.strip()} cadastrado "
                                      f"(R$ {banco.br(preco_kg, 2)}/kg).")

# =====================================================================
# ABA — EDITAR CADASTRO
# =====================================================================
with aba_editar:
    todos = banco.ler("filamentos")
    if todos.empty:
        st.info("Nenhum filamento cadastrado.")
    else:
        st.caption("Clique em uma célula para editar e depois em Salvar alterações. "
                   "Para tirar um filamento de uso, mude Ativo para \"Não\".")
        editado = st.data_editor(
            todos, key="editor_filamentos", hide_index=True, width="stretch", num_rows="fixed",
            disabled=["codigo", "criado_em"],
            column_config={
                "codigo": "Código",
                "material": st.column_config.SelectboxColumn("Material", options=banco.MATERIAIS),
                "cor": st.column_config.TextColumn("Cor", required=True), "marca": "Marca",
                "preco_kg": st.column_config.NumberColumn("Preço/kg", min_value=0, format="R$ %.2f"),
                "peso_rolo_g": st.column_config.NumberColumn("Peso do rolo", min_value=1, format="%.0f g"),
                "estoque_minimo_g": st.column_config.NumberColumn("Mínimo", min_value=0, format="%.0f g"),
                "ativo": st.column_config.SelectboxColumn("Ativo", options=["Sim", "Não"]),
                "criado_em": "Criado em",
            })
        if st.button("Salvar alterações", type="primary", key="salvar_filamentos"):
            banco.salvar_tudo("filamentos", editado)
            banco.avisar_e_recarregar("Cadastro de filamentos atualizado.")

# =====================================================================
# ABA — HISTÓRICO
# =====================================================================
with aba_hist:
    mov = banco.ler("mov_filamentos")
    if mov.empty:
        st.caption("Nenhuma movimentação registrada ainda.")
    else:
        descricao = {v: k for k, v in opcoes.items()}
        mov["filamento"] = mov["codigo"].map(descricao).fillna(mov["codigo"])
        st.dataframe(
            mov.iloc[::-1][["data", "filamento", "tipo", "gramas", "origem", "observacao"]],
            hide_index=True, width="stretch",
            column_config={
                "data": "Data", "filamento": "Filamento", "tipo": "Tipo",
                "gramas": st.column_config.NumberColumn("Quantidade", format="%.0f g"),
                "origem": "Motivo", "observacao": "Observação",
            })
