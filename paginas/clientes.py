"""
clientes.py — Página CLIENTES.

Aba 1: Cadastrar cliente (código automático C001, C002...): nome, sobrenome, local e telefone.
        Clientes das compras do site são cadastrados sozinhos (com CPF e e-mail) em Pedidos do site.
Aba 2: Lista de clientes — busca e edição direto na tabela.

Os clientes podem ser ligados às ordens de produção (Plano de Produção).
"""

import re

import streamlit as st

import banco
import interface

interface.cabecalho("Clientes", "Cadastro e consulta de clientes.")
banco.mostrar_aviso()

clientes = banco.ler("clientes")
aba_novo, aba_lista = st.tabs(["Cadastrar cliente", "Lista de clientes"])

# =====================================================================
# ABA — CADASTRAR CLIENTE
# =====================================================================
with aba_novo:
    codigo_novo = banco.proximo_codigo(clientes["codigo"], "C")
    with st.form("form_cliente", clear_on_submit=True, border=True):
        st.markdown(f"Novo cliente · código **{codigo_novo}**")
        c1, c2 = st.columns(2)
        nome = c1.text_input("Nome *")
        sobrenome = c2.text_input("Sobrenome")
        c3, c4 = st.columns(2)
        local = c3.text_input("Local", placeholder="Ex.: São Paulo - SP / bairro")
        telefone = c4.text_input("Número de telefone", placeholder="(11) 91234-5678")
        salvar = st.form_submit_button("Salvar cliente", type="primary")

    if salvar:
        digitos = re.sub(r"\D", "", telefone)
        if not nome.strip():
            st.error("Informe o nome do cliente.")
        elif telefone.strip() and len(digitos) < 10:
            st.error("Telefone incompleto: informe o DDD e o número (ex.: (11) 91234-5678).")
        else:
            banco.adicionar("clientes", {
                "codigo": codigo_novo, "nome": nome.strip(), "sobrenome": sobrenome.strip(),
                "local": local.strip(), "telefone": telefone.strip(), "criado_em": banco.agora(),
            })
            banco.avisar_e_recarregar(f"Cliente {codigo_novo} — {nome.strip()} {sobrenome.strip()} cadastrado.")

# =====================================================================
# ABA — LISTA DE CLIENTES
# =====================================================================
with aba_lista:
    if clientes.empty:
        st.info("Nenhum cliente cadastrado ainda.")
    else:
        busca = st.text_input("Buscar por nome, sobrenome, local, telefone ou CPF")
        tabela = clientes
        if busca:
            texto = busca.lower()
            filtro = tabela[["nome", "sobrenome", "local", "telefone", "cpf", "email"]].apply(
                lambda col: col.str.lower().str.contains(texto, regex=False)).any(axis=1)
            tabela = tabela[filtro]
            st.caption("Com a busca ativa, a tabela é só para consulta. Limpe a busca para editar.")
            st.dataframe(tabela, hide_index=True, width="stretch",
                         column_config={"codigo": "Código", "nome": "Nome", "sobrenome": "Sobrenome",
                                        "local": "Local", "telefone": "Telefone", "criado_em": "Cadastrado em",
                                        "cpf": "CPF", "email": "E-mail"})
        else:
            st.caption("Clique em uma célula para editar e depois em Salvar alterações.")
            editado = st.data_editor(
                tabela, key="editor_clientes", hide_index=True, width="stretch", num_rows="fixed",
                disabled=["codigo", "criado_em"],
                column_config={
                    "codigo": "Código", "nome": st.column_config.TextColumn("Nome", required=True),
                    "sobrenome": "Sobrenome", "local": "Local", "telefone": "Telefone",
                    "criado_em": "Cadastrado em", "cpf": "CPF", "email": "E-mail",
                })
            if st.button("Salvar alterações", type="primary"):
                banco.salvar_tudo("clientes", editado)
                banco.avisar_e_recarregar("Clientes atualizados.")
