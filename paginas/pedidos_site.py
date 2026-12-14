"""
paginas/pedidos_site.py — PEDIDOS DO SITE (Loja virtual › Pedidos do site).

De onde vêm os pedidos:
  O site grava cada pedido na aba PRIVADA "pedidos_site" da planilha quando o Mercado Pago confirma o
  pagamento (função do Netlify). Esta tela só LÊ os pedidos e ATUALIZA as colunas de acompanhamento
  (status_pedido, ordens, codigo_rastreio, atualizado_em). Contrato das colunas:
  documento do Projeto "claude/especificacao-sistema-vendas-site.md".

O que dá para fazer aqui:
  1. Ver a lista de pedidos (mais novos primeiro), filtrar pela situação e ver quais estão pagos e aguardando.
  2. Abrir um pedido: cliente, endereço, entrega/frete, itens, totais e pagamento.
  3. Criar a ordem de produção (uma por item), ligada ao cliente — o cliente é cadastrado sozinho
     (procura por CPF ou telefone). Se já houver peças prontas da cor e tamanho, dá para usar o estoque.
  4. Informar o código de rastreio e marcar como pronto, enviado, retirado ou cancelado.

Privacidade (LGPD): a aba pedidos_site tem CPF e endereço. Nunca publicar essa aba na web.
"""

from datetime import timedelta

import pandas as pd
import streamlit as st

import banco
import interface

interface.cabecalho("Pedidos do site", "Pedidos pagos no site (Mercado Pago): produção, envio e retirada.")
banco.mostrar_aviso()


# ---------------------------------------------------------------------
# Funções de apoio da tela
# ---------------------------------------------------------------------

def dinheiro(valor):
    """R$ no padrão brasileiro."""
    return f"R$ {banco.br(float(valor or 0), 2)}"


def cpf_formatado(cpf):
    """000.000.000-00 (ou o texto como veio, se não tiver 11 números)."""
    d = banco.so_digitos(cpf, 11)
    return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}" if len(d) == 11 else str(cpf)


def data_formatada(texto):
    """Data e hora do site (ISO) em dd/mm/aaaa hh:mm."""
    data = pd.to_datetime(str(texto), errors="coerce")
    return data.strftime("%d/%m/%Y %H:%M") if pd.notna(data) else str(texto)


def link_whatsapp(pedido):
    """Link do WhatsApp do cliente com a mensagem para combinar a retirada ('' sem telefone)."""
    from urllib.parse import quote
    numero = banco.so_digitos(pedido["cliente_telefone"])
    if len(numero) < 10:
        return ""
    if not numero.startswith("55") or len(numero) <= 11:
        numero = "55" + numero
    primeiro_nome = (str(pedido["cliente_nome"]).split() or [""])[0]
    texto = (f"Olá, {primeiro_nome}! Aqui é da WT3D. Recebemos o seu pedido {pedido['pedido_id']} "
             "e vamos combinar o dia e o local da retirada.")
    return f"https://wa.me/{numero}?text={quote(texto)}"


def nome_status(status):
    return banco.NOMES_STATUS_PEDIDO.get(status, status or "Novo")


def nome_pagamento(pedido):
    formas = {"pix": "Pix", "cartao": "Cartão", "boleto": "Boleto", "saldo": "Saldo Mercado Pago"}
    situacoes = {"aprovado": "Aprovado", "pendente": "Pendente", "recusado": "Recusado", "estornado": "Estornado",
                 "aguardando": "Aguardando pagamento"}   # aguardando = cliente foi para o Mercado Pago e ainda não pagou
    forma = formas.get(str(pedido["forma_pagamento"]).strip().lower(), str(pedido["forma_pagamento"]))
    return f"{situacoes.get(pedido['status_pagamento'], pedido['status_pagamento'])} · {forma}".strip(" ·")


# ---------------------------------------------------------------------
# Indicadores e lista
# ---------------------------------------------------------------------
pedidos = banco.pedidos_site()
aguardando = banco.pedidos_aguardando()

c1, c2, c3, c4, c5 = st.columns([1, 1, 1, 1, 0.8])
c1.metric("Aguardando (pagos e novos)", len(aguardando))
c2.metric("Em produção", int((pedidos["status_pedido"] == "em_producao").sum()))
c3.metric("Prontos para envio/retirada", int((pedidos["status_pedido"] == "pronto").sum()))
c4.metric("Pagamento pendente", int((pedidos["status_pagamento"] == "pendente").sum()))
if c5.button("Atualizar lista", help="Busca agora os pedidos novos gravados pelo site."):
    banco.ler.clear()
    st.rerun()

if pedidos.empty:
    st.info("Nenhum pedido do site ainda. Os pedidos aparecem aqui quando o Mercado Pago confirma o pagamento "
            "e o site grava o pedido na planilha.")
    st.stop()

with st.container(border=True):
    c1, c2 = st.columns([3, 1])
    filtro = c1.multiselect("Situação do pedido", banco.STATUS_PEDIDO, default=[],
                            format_func=nome_status, placeholder="Todas")
    so_aguardando = c2.toggle("Só pagos e novos", value=False)
    lista = pedidos.copy()
    if filtro:
        lista = lista[lista["status_pedido"].isin(filtro)]
    if so_aguardando:
        lista = lista[lista["pedido_id"].isin(aguardando["pedido_id"])]

    tabela = pd.DataFrame({
        "Pedido": lista["pedido_id"],
        "Data": lista["data_hora"].map(data_formatada),
        "Cliente": lista["cliente_nome"],
        "Entrega": lista["entrega_tipo"].str.capitalize(),
        "Total": lista["total"],
        "Pagamento": lista.apply(nome_pagamento, axis=1),
        "Situação": lista["status_pedido"].map(nome_status),
        "Atenção": lista["pedido_id"].isin(aguardando["pedido_id"]).map({True: "Aguardando produção", False: ""}),
    })

    def destacar(linha):
        """Pedidos pagos e ainda novos ficam com fundo azul-claro."""
        cor = "background-color: #EAF2FF; font-weight: 600" if linha["Atenção"] else ""
        return [cor] * len(linha)

    st.dataframe(tabela.style.apply(destacar, axis=1).format({"Total": dinheiro}),
                 hide_index=True, width="stretch")

# ---------------------------------------------------------------------
# Detalhe do pedido
# ---------------------------------------------------------------------
st.subheader("Detalhe do pedido")
ids = list(pedidos["pedido_id"])
padrao = ids.index(aguardando["pedido_id"].iloc[0]) if not aguardando.empty else 0
rotulos = {f"{p.pedido_id} — {p.cliente_nome} — {nome_status(p.status_pedido)}": p.pedido_id
           for p in pedidos.itertuples()}
escolhido = st.selectbox("Pedido", list(rotulos), index=padrao, key="pedido_escolhido")
pedido = pedidos[pedidos["pedido_id"] == rotulos[escolhido]].iloc[0]
itens = banco.itens_do_pedido(pedido)
pid = pedido["pedido_id"]

esquerda, direita = st.columns([1, 1.4], gap="large")

with esquerda:
    with st.container(border=True):
        st.markdown("**Cliente**")
        st.write(pedido["cliente_nome"])
        st.caption(f"CPF {cpf_formatado(pedido['cliente_cpf'])} · Telefone {pedido['cliente_telefone']}"
                   + (f" · {pedido['cliente_email']}" if str(pedido['cliente_email']).strip() else ""))
        codigo_cliente = banco.buscar_cliente(pedido["cliente_cpf"], pedido["cliente_telefone"])
        if codigo_cliente:
            st.caption(f"Cadastrado em Clientes: {codigo_cliente} — {banco.nomes_clientes().get(codigo_cliente, '')}")
        else:
            st.caption("Ainda não está em Clientes: será cadastrado ao criar a ordem de produção.")

    with st.container(border=True):
        st.markdown("**Entrega**")
        if str(pedido["entrega_tipo"]).strip().lower() == "retirada":
            st.write("Retirada com o vendedor (combinar dia e local pelo WhatsApp)")
            st.caption(f"{pedido['cidade']}/{pedido['uf']}")
            if link_whatsapp(pedido):
                st.link_button("Abrir WhatsApp do cliente", link_whatsapp(pedido))
        else:
            endereco = f"{pedido['logradouro']}, {pedido['numero']}"
            if str(pedido["complemento"]).strip():
                endereco += f" — {pedido['complemento']}"
            st.write(endereco)
            cep = banco.so_digitos(pedido["cep"], 8)
            st.caption(f"{pedido['bairro']} · {pedido['cidade']}/{pedido['uf']} · CEP {cep[:5]}-{cep[5:]}")
            prazo = int(pedido["frete_prazo_dias"] or 0)
            st.caption(f"Frete: {pedido['frete_servico']} · {dinheiro(pedido['frete_valor'])}"
                       + (f" · prazo {prazo} dia(s) útil(eis)" if prazo else ""))
        if str(pedido["codigo_rastreio"]).strip():
            st.caption(f"Rastreio: {pedido['codigo_rastreio']}")

    with st.container(border=True):
        st.markdown("**Pagamento**")
        st.write(nome_pagamento(pedido))
        st.caption(f"Pedido em {data_formatada(pedido['data_hora'])} · Mercado Pago nº {pedido['mp_pagamento_id']}")
        st.caption(f"Situação no sistema: {nome_status(pedido['status_pedido'])}"
                   + (f" · atualizado em {pedido['atualizado_em']}" if str(pedido['atualizado_em']).strip() else ""))

with direita:
    with st.container(border=True):
        st.markdown("**Itens**")
        linhas = []
        for item in itens:
            cor = banco.cor_do_site(item["codigo"], item["cor"])
            tam = banco.tamanho_do_site(item["codigo"], item["tamanho"])
            linhas.append({
                "Código": item["codigo"], "Produto": item["nome"],
                "Cor": item["cor"] or "Padrão", "Tamanho": item["tamanho"] or "Padrão",
                "Qtd": item["qtd"], "Preço": item["preco_unit"], "Subtotal": item["qtd"] * item["preco_unit"],
                "Em estoque": banco.saldo_variacao(item["codigo"], cor, tam),
            })
        if linhas:
            st.dataframe(pd.DataFrame(linhas), hide_index=True, width="stretch", column_config={
                "Qtd": st.column_config.NumberColumn(format="%d"),
                "Preço": st.column_config.NumberColumn(format="R$ %.2f"),
                "Subtotal": st.column_config.NumberColumn(format="R$ %.2f"),
                "Em estoque": st.column_config.NumberColumn(format="%d",
                                                            help="Peças prontas desta cor e tamanho no estoque"),
            })
        else:
            st.warning("Não foi possível ler os itens deste pedido (coluna itens da planilha).")
        c1, c2, c3 = st.columns(3)
        c1.metric("Subtotal", dinheiro(pedido["subtotal"]))
        c2.metric("Frete", dinheiro(pedido["frete_valor"]))
        c3.metric("Total", dinheiro(pedido["total"]))
        if str(pedido["observacao"]).strip():
            st.caption(f"Observação do cliente: {pedido['observacao']}")

    # Ordens já criadas para este pedido
    ordens = [o.strip() for o in str(pedido["ordens"]).split(";") if o.strip()]
    if ordens:
        producao = banco.ler("producao").set_index("id")
        situacao = [f"{o} ({producao.loc[o, 'status']})" if o in producao.index else o for o in ordens]
        st.caption("Ordens de produção: " + ", ".join(situacao))

# ---------------------------------------------------------------------
# Ações
# ---------------------------------------------------------------------
st.subheader("Ações")
status = pedido["status_pedido"]
pago = pedido["status_pagamento"] == "aprovado"

# 1) Criar ordem de produção
if status == "novo":
    with st.container(border=True):
        st.markdown("**Criar ordem de produção**")
        if not pago:
            st.info(f"O pagamento está \"{pedido['status_pagamento'] or 'sem situação'}\". "
                    "A ordem só pode ser criada com o pagamento aprovado.")
        else:
            st.caption("Cria uma ordem por item (produto, cor e tamanho), ligada ao cliente. "
                       "Se já houver peças prontas, escolha quantas sair do estoque.")
            usar = {}
            for i, linha in enumerate(linhas):
                if linha["Em estoque"] > 0:
                    maximo = min(int(linha["Em estoque"]), int(linha["Qtd"]))
                    st.warning(f"{linha['Produto']} ({linha['Cor']} · {linha['Tamanho']}): há {linha['Em estoque']} "
                               f"peça(s) pronta(s) no estoque.")
                    usar[i] = st.number_input(f"Usar do estoque — {linha['Código']} (o resto será produzido)",
                                              min_value=0, max_value=maximo, value=0, step=1, key=f"usar_{pid}_{i}")
            c1, c2 = st.columns(2)
            prazo = c1.date_input("Data prevista (prazo)", value=banco.hoje() + timedelta(days=3),
                                  format="DD/MM/YYYY", key=f"prazo_{pid}")
            prioridade = c2.selectbox("Prioridade", banco.PRIORIDADES, index=0, key=f"prio_{pid}")
            if st.button("Criar ordem de produção", type="primary", key=f"criar_{pid}", disabled=not linhas):
                resultado = banco.criar_ordens_do_pedido(pedido, usar, prazo, prioridade)
                partes = []
                if resultado["ordens"]:
                    partes.append("Ordens criadas: " + ", ".join(resultado["ordens"]) + ".")
                if resultado["do_estoque"]:
                    partes.append(f"{resultado['do_estoque']} peça(s) saíram do estoque.")
                partes.append(("Cliente cadastrado: " if resultado["cliente_novo"] else "Cliente: ")
                              + resultado["cliente"] + ".")
                banco.avisar_e_recarregar(f"Pedido {pid}: " + " ".join(partes))

# 2) Rastreio e mudança de situação
if status not in ("cancelado", "retirado"):
    with st.container(border=True):
        st.markdown("**Acompanhamento**")
        retirada = str(pedido["entrega_tipo"]).strip().lower() == "retirada"
        if not retirada:
            c1, c2 = st.columns([3, 1])
            rastreio = c1.text_input("Código de rastreio", value=str(pedido["codigo_rastreio"]), key=f"rastreio_{pid}")
            c2.write("")
            if c2.button("Salvar rastreio", key=f"salvar_rastreio_{pid}"):
                banco.atualizar_pedido_site(pid, {"codigo_rastreio": rastreio.strip()})
                banco.avisar_e_recarregar(f"Rastreio do pedido {pid} salvo.")

        c1, c2, c3 = st.columns(3)
        if status == "em_producao" and c1.button("Marcar como pronto", key=f"pronto_{pid}"):
            banco.atualizar_pedido_site(pid, {"status_pedido": "pronto"})
            banco.avisar_e_recarregar(f"Pedido {pid} pronto.")
        if not retirada and status in ("pronto", "em_producao"):
            if c2.button("Marcar como enviado", type="primary", key=f"enviado_{pid}"):
                rastreio_atual = st.session_state.get(f"rastreio_{pid}", "").strip()
                banco.atualizar_pedido_site(pid, {"status_pedido": "enviado", "codigo_rastreio": rastreio_atual})
                aviso = f"Pedido {pid} marcado como enviado."
                if not rastreio_atual:
                    aviso += " Atenção: sem código de rastreio."
                banco.avisar_e_recarregar(aviso)
        if retirada and status in ("pronto", "em_producao"):
            if c2.button("Marcar como retirado", type="primary", key=f"retirado_{pid}"):
                banco.atualizar_pedido_site(pid, {"status_pedido": "retirado"})
                banco.avisar_e_recarregar(f"Pedido {pid} marcado como retirado.")

    # 3) Cancelar
    with st.expander("Cancelar pedido"):
        st.caption("Cancela o pedido no sistema e as ordens dele que ainda estão na fila. "
                   "O estorno do pagamento é feito no Mercado Pago.")
        confirma = st.checkbox(f"Confirmo o cancelamento do pedido {pid}", key=f"confirma_{pid}")
        if st.button("Cancelar pedido", disabled=not confirma, key=f"cancelar_{pid}"):
            canceladas = banco.cancelar_pedido_site(pedido)
            aviso = f"Pedido {pid} cancelado."
            if canceladas:
                aviso += " Ordens canceladas: " + ", ".join(canceladas) + "."
            banco.avisar_e_recarregar(aviso + " Lembre de fazer o estorno no Mercado Pago, se houve pagamento.")
else:
    st.caption(f"Pedido {nome_status(status).lower()}: sem ações pendentes.")
