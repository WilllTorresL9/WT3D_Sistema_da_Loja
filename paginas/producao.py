"""
producao.py — Página PLANO DE PRODUÇÃO.

Abas:
  Cronograma        — gráfico de Gantt das ordens planejadas e em impressão.
  Fila de produção  — o que imprimir, em que ordem; editar ordens (produto, cliente, quantidade,
                      prioridade, prazo, status e observação).
  Nova ordem        — adicionar uma impressão na fila, escolhendo a cor e o tamanho do produto.
  Sugestões         — produtos abaixo do estoque mínimo (cria as ordens com 1 clique).
  Encerradas        — histórico de ordens concluídas e canceladas.

Ao marcar uma ordem como "Concluído", as peças entram no estoque automaticamente.
"""

import pandas as pd
import streamlit as st

import banco
import interface

interface.cabecalho("Plano de Produção",
                    "O que imprimir, em que ordem e quando cada pedido fica pronto.")
banco.mostrar_aviso()

estoque = banco.tabela_estoque()
if estoque.empty:
    st.info("Cadastre produtos primeiro para planejar a produção.")
    st.page_link("paginas/produtos.py", label="Ir para Produtos", icon=":material/arrow_forward:")
    st.stop()

producao = banco.tabela_producao()
abertas = banco.ordenar_fila(producao[producao["status"].isin(banco.STATUS_ABERTOS)])
opcoes = banco.opcoes_produtos(estoque)

def opcoes_variacao(codigo):
    """Listas de opções de cor e de tamanho do produto: rótulo -> valor gravado ('' = padrão)."""
    item = estoque[estoque["codigo"] == codigo]
    cor_padrao = str(item["cor"].iloc[0]).strip() if not item.empty else ""
    tam_padrao = str(item["tamanho_padrao"].iloc[0]).strip() if not item.empty else ""
    cores = {f"Cor padrão{f' ({cor_padrao})' if cor_padrao else ''}": ""}
    cores.update({v["nome"]: v["nome"] for v in banco.variacoes_cor(codigo)})
    tamanhos = {f"Tamanho padrão{f' ({tam_padrao})' if tam_padrao else ''}": ""}
    tamanhos.update({(f"{t['tamanho']} ({t['medidas']})" if t["medidas"] else t["tamanho"]): t["tamanho"]
                     for t in banco.tamanhos_do_produto(codigo)})
    return cores, tamanhos


def _posicao(opcoes, valor):
    """Posição do valor gravado na lista de opções (0 = padrão, se o valor não existir mais)."""
    valores = list(opcoes.values())
    return valores.index(valor) if valor in valores else 0


# Horas por dia que a impressora trabalha (guardado enquanto o sistema estiver aberto)
if "horas_dia" not in st.session_state:
    st.session_state["horas_dia"] = 24
crono = banco.cronograma(st.session_state["horas_dia"])

# ---------- Indicadores principais da fila ----------
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Ordens na fila", len(abertas))
c2.metric("Peças a produzir", int(abertas["quantidade"].sum()))
c3.metric("Horas na fila", f"{banco.br(abertas['horas_total'].sum())} h")
c4.metric("Filamento p/ fila", f"{banco.br(abertas['filamento_total_g'].sum() / 1000, 2)} kg")
c5.metric("Fila concluída em", crono["fim"].max().strftime("%d/%m %H:%M") if not crono.empty else "—")

st.write("")
aba_crono, aba_fila, aba_nova, aba_sugestoes, aba_encerradas = st.tabs(
    ["Cronograma", "Fila de produção", "Nova ordem", "Sugestões", "Encerradas"])

# =====================================================================
# ABA — CRONOGRAMA (GANTT)
# =====================================================================
with aba_crono:
    if crono.empty:
        st.info("Não há ordens planejadas ou em impressão para exibir no cronograma.")
    else:
        # Controle e resumo em uma linha, acima do gráfico
        c1, c2, c3 = st.columns([1, 1, 2])
        c1.number_input("Horas de operação da impressora por dia", min_value=1, max_value=24,
                        step=1, key="horas_dia",
                        help="24 = trabalha sem parar. Ex.: 16 se a impressora fica desligada à noite.")
        atrasos = int((crono["situacao_prazo"] == "Atraso previsto").sum())
        c2.metric("Ordens com atraso previsto", atrasos)
        if crono["sem_tempo"].any():
            c3.warning("Há produtos sem tempo de impressão cadastrado. Eles aparecem com 15 min "
                       "no cronograma — ajuste em Produtos.")

        fig = interface.grafico_cronograma(crono, banco.agora_dt())
        st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        st.caption("Barra azul forte: em impressão · azul claro: planejado · contorno vermelho: "
                   "término previsto após o prazo · traço escuro: prazo da ordem · tracejado: agora. "
                   "Considera uma impressora, imprimindo as ordens na sequência da fila.")

        # Mesma informação em tabela
        tabela = crono[["id", "nome", "variacao", "cliente_nome", "status", "quantidade", "inicio", "fim",
                        "data_br", "situacao_prazo"]]
        st.dataframe(
            interface.estilo_status(tabela, ["situacao_prazo"]),
            hide_index=True, width="stretch",
            column_config={
                "id": "Ordem", "nome": "Produto", "variacao": "Cor · tamanho", "cliente_nome": "Cliente",
                "status": "Status", "quantidade": st.column_config.NumberColumn("Qtd", format="%d"),
                "inicio": st.column_config.DatetimeColumn("Início previsto", format="DD/MM HH:mm"),
                "fim": st.column_config.DatetimeColumn("Término previsto", format="DD/MM HH:mm"),
                "data_br": "Prazo", "situacao_prazo": "Situação",
            })

# =====================================================================
# ABA — FILA DE PRODUÇÃO
# =====================================================================
with aba_fila:
    if abertas.empty:
        st.info("A fila está vazia. Crie uma ordem na aba Nova ordem ou veja as Sugestões.")
    else:
        tabela = abertas[["id", "status", "prioridade", "data_br", "prazo", "codigo", "nome", "variacao",
                          "cliente_nome", "quantidade", "horas_total", "filamento_total_g", "observacao"]]
        st.dataframe(
            interface.estilo_status(tabela, ["prazo"]),
            hide_index=True, width="stretch",
            column_config={
                "id": "Ordem", "status": "Status", "prioridade": "Prioridade",
                "data_br": "Previsto", "prazo": "Prazo", "codigo": "Código", "nome": "Produto",
                "variacao": "Cor · tamanho", "cliente_nome": "Cliente",
                "quantidade": st.column_config.NumberColumn("Qtd", format="%d"),
                "horas_total": st.column_config.NumberColumn("Tempo total", format="%.1f h"),
                "filamento_total_g": st.column_config.NumberColumn("Filamento", format="%.0f g"),
                "observacao": "Observação",
            })

        # ---------- Editar ordem ----------
        with st.container(border=True):
            st.markdown("**Editar ordem**")
            rotulos = {f"{l.id} — {l.nome} · {l.variacao} ({int(l.quantidade)} pç) · {l.status}": l.id
                       for l in abertas.itertuples()}
            escolha = st.selectbox("Ordem", list(rotulos), key="ordem_editar")
            ordem = abertas[abertas["id"] == rotulos[escolha]].iloc[0]
            oid = ordem["id"]

            # Listas de opções (inclui o produto da ordem mesmo se ele estiver inativo)
            opcoes_prod = dict(opcoes)
            if ordem["codigo"] not in opcoes_prod.values():
                opcoes_prod[f"{ordem['codigo']} — {ordem['nome']}"] = ordem["codigo"]
            opcoes_cli = banco.opcoes_clientes()
            status_lista = ["Planejado", "Imprimindo", "Concluído", "Cancelado"]
            data_atual = pd.to_datetime(ordem["data_prevista"], errors="coerce")

            # Sem formulário fechado: as listas de cor e tamanho mudam conforme o produto escolhido
            c1, c2 = st.columns(2)
            produto = c1.selectbox("Produto", list(opcoes_prod), key=f"ed_prod_{oid}",
                                   index=list(opcoes_prod.values()).index(ordem["codigo"]))
            cliente_cod = ordem["cliente"] if ordem["cliente"] in opcoes_cli.values() else ""
            cliente = c2.selectbox("Cliente", list(opcoes_cli), key=f"ed_cli_{oid}",
                                   index=list(opcoes_cli.values()).index(cliente_cod))
            cores_ed, tamanhos_ed = opcoes_variacao(opcoes_prod[produto])
            c1, c2 = st.columns(2)
            cor_ed = c1.selectbox("Cor", list(cores_ed), key=f"ed_cor_{oid}_{opcoes_prod[produto]}",
                                  index=_posicao(cores_ed, ordem["cor"]))
            tam_ed = c2.selectbox("Tamanho", list(tamanhos_ed), key=f"ed_tam_{oid}_{opcoes_prod[produto]}",
                                  index=_posicao(tamanhos_ed, ordem["tamanho"]))
            c3, c4, c5, c6 = st.columns(4)
            quantidade = c3.number_input("Quantidade", min_value=1, step=1, key=f"ed_qtd_{oid}",
                                         value=max(int(ordem["quantidade"]), 1))
            prioridade = c4.selectbox("Prioridade", banco.PRIORIDADES, key=f"ed_pri_{oid}",
                                      index=banco.PRIORIDADES.index(ordem["prioridade"])
                                      if ordem["prioridade"] in banco.PRIORIDADES else 1)
            data_prevista = c5.date_input("Data prevista (prazo)", format="DD/MM/YYYY", key=f"ed_data_{oid}",
                                          value=data_atual.date() if pd.notna(data_atual) else banco.hoje())
            novo_status = c6.selectbox("Status", status_lista, key=f"ed_status_{oid}",
                                       index=status_lista.index(ordem["status"]))
            observacao = st.text_input("Observação", value=ordem["observacao"], key=f"ed_obs_{oid}")
            salvar = st.button("Salvar alterações", type="primary", key=f"ed_salvar_{oid}")

            st.caption("Concluído: as peças entram no estoque e o filamento usado é baixado automaticamente. "
                       "Ordens concluídas ou canceladas saem da fila e não podem mais ser editadas.")

        if salvar:
            banco.editar_ordem(oid, opcoes_prod[produto], quantidade, prioridade, data_prevista.isoformat(),
                               observacao.strip(), opcoes_cli[cliente], novo_status,
                               cor=cores_ed[cor_ed], tamanho=tamanhos_ed[tam_ed])
            extra = (" As peças foram lançadas no estoque e o filamento foi baixado."
                     if novo_status == "Concluído" and ordem["status"] != "Concluído" else "")
            banco.avisar_e_recarregar(f"Ordem {oid} atualizada.{extra}")

# =====================================================================
# ABA — NOVA ORDEM
# =====================================================================
with aba_nova:
    opcoes_cli_nova = banco.opcoes_clientes()
    versao = st.session_state.get("nova_versao", 0)   # muda depois de criar = campos limpos
    with st.container(border=True):
        c1, c2 = st.columns(2)
        produto = c1.selectbox("Produto", list(opcoes), key=f"nova_prod_{versao}")
        cliente = c2.selectbox("Cliente", list(opcoes_cli_nova), key=f"nova_cli_{versao}",
                               help="Deixe \"Sem cliente\" para produção de estoque.")
        codigo = opcoes[produto]
        cores_nova, tamanhos_nova = opcoes_variacao(codigo)
        c1, c2 = st.columns(2)
        cor_nova = c1.selectbox("Cor", list(cores_nova), key=f"nova_cor_{versao}_{codigo}",
                                help="Os filamentos baixados e o custo seguem a cor escolhida.")
        tam_nova = c2.selectbox("Tamanho", list(tamanhos_nova), key=f"nova_tam_{versao}_{codigo}",
                                help="O tempo de impressão e o consumo seguem o tamanho escolhido.")
        c3, c4, c5 = st.columns(3)
        quantidade = c3.number_input("Quantidade", min_value=1, step=1, key=f"nova_qtd_{versao}")
        prioridade = c4.selectbox("Prioridade", banco.PRIORIDADES, index=1, key=f"nova_pri_{versao}")
        data_prevista = c5.date_input("Data prevista (prazo)", value=banco.hoje(), format="DD/MM/YYYY",
                                      key=f"nova_data_{versao}")
        observacao = st.text_input("Observação (opcional)", key=f"nova_obs_{versao}",
                                   placeholder="Ex.: Personalização com nome / reposição de estoque")
        cor_valor, tam_valor = cores_nova[cor_nova], tamanhos_nova[tam_nova]
        consumo = banco.consumo_variacao(codigo, cor_valor, tam_valor)
        st.caption(f"Por peça nesta variação: {banco.br(consumo['tempo_h'], 2)} h de impressão e "
                   f"{banco.br(consumo['gramas'], 1)} g de filamento.")
        criar = st.button("Adicionar à fila", type="primary", key=f"nova_criar_{versao}")

    if criar:
        item = estoque[estoque["codigo"] == codigo].iloc[0]
        id_ordem = banco.criar_ordem(codigo, quantidade, prioridade, data_prevista.isoformat(),
                                     observacao.strip(), opcoes_cli_nova[cliente], cor=cor_valor, tamanho=tam_valor)
        horas = quantidade * consumo["tempo_h"]
        gramas = quantidade * consumo["gramas"]
        mensagem = (f"Ordem {id_ordem} criada: {int(quantidade)} × {item['nome']} "
                    f"({banco.texto_variacao(cor_valor, tam_valor)}) — "
                    f"cerca de {banco.br(horas)} h de impressão e {banco.br(gramas, 0)} g de filamento.")
        # Confere se há saldo suficiente de CADA filamento da variação para toda a fila
        tabela_fil = banco.tabela_filamentos().set_index("codigo")
        faltando = []
        for f in consumo["filamentos"]:
            cod = f["filamento_codigo"]
            if cod in tabela_fil.index and tabela_fil.loc[cod, "na_fila_g"] > tabela_fil.loc[cod, "saldo_g"]:
                faltando.append(f"{cod} (saldo {banco.br(tabela_fil.loc[cod, 'saldo_g'], 0)} g; "
                                f"fila {banco.br(tabela_fil.loc[cod, 'na_fila_g'], 0)} g)")
        if faltando:
            mensagem += " Atenção: filamento insuficiente para a fila: " + "; ".join(faltando) + "."
        st.session_state["nova_versao"] = versao + 1
        banco.avisar_e_recarregar(mensagem)

# =====================================================================
# ABA — SUGESTÕES (produtos abaixo do mínimo)
# =====================================================================
with aba_sugestoes:
    st.caption("Produtos cujo saldo, somado ao que já está na fila, ainda fica abaixo do estoque mínimo.")
    sugestoes = estoque[estoque["saldo"] + estoque["em_producao"] < estoque["estoque_minimo"]].copy()

    if sugestoes.empty:
        st.success("Nada a repor no momento: estoque e fila cobrem os mínimos.")
    else:
        sugestoes["sugerido"] = (sugestoes["estoque_minimo"] - sugestoes["saldo"]
                                 - sugestoes["em_producao"]).astype(int)
        sugestoes["horas"] = sugestoes["sugerido"] * sugestoes["tempo_impressao_h"]

        st.dataframe(
            sugestoes[["codigo", "nome", "saldo", "em_producao", "estoque_minimo", "sugerido", "horas"]],
            hide_index=True, width="stretch",
            column_config={
                "codigo": "Código", "nome": "Produto",
                "saldo": st.column_config.NumberColumn("Saldo", format="%d"),
                "em_producao": st.column_config.NumberColumn("Na fila", format="%d"),
                "estoque_minimo": st.column_config.NumberColumn("Mínimo", format="%d"),
                "sugerido": st.column_config.NumberColumn("Produzir", format="%d"),
                "horas": st.column_config.NumberColumn("Tempo", format="%.1f h"),
            })

        if st.button("Criar ordens para todas as sugestões", type="primary"):
            for item in sugestoes.itertuples():
                # Zerado = prioridade Alta; apenas baixo = Média
                prioridade = "Alta" if item.saldo <= 0 else "Média"
                banco.criar_ordem(item.codigo, item.sugerido, prioridade,
                                  banco.hoje().isoformat(), "Reposição de estoque (sugestão)")
            banco.avisar_e_recarregar(f"{len(sugestoes)} ordem(ns) criada(s) a partir das sugestões.")

# =====================================================================
# ABA — ENCERRADAS
# =====================================================================
with aba_encerradas:
    encerradas = producao[producao["status"].isin(banco.STATUS_FECHADOS)].iloc[::-1]
    if encerradas.empty:
        st.caption("Nenhuma ordem concluída ou cancelada ainda.")
    else:
        st.dataframe(
            encerradas[["id", "status", "codigo", "nome", "variacao", "cliente_nome", "quantidade", "horas_total",
                        "criado_em", "concluido_em", "observacao"]],
            hide_index=True, width="stretch",
            column_config={
                "id": "Ordem", "status": "Status", "codigo": "Código", "nome": "Produto",
                "variacao": "Cor · tamanho", "cliente_nome": "Cliente",
                "quantidade": st.column_config.NumberColumn("Qtd", format="%d"),
                "horas_total": st.column_config.NumberColumn("Tempo", format="%.1f h"),
                "criado_em": "Criada em", "concluido_em": "Concluída em",
                "observacao": "Observação",
            })
