"""
produtos.py — Página PRODUTOS.

Aba 1: Cadastrar produto — dados, fotos de anúncio (com capa) e precificação (custo calculado na hora).
Aba 2: Editar produto   — mesmo formulário, já preenchido com o produto escolhido.
Aba 3: Lista de produtos — visão geral com foto, custo atual, preço e margem.

A precificação segue o modelo de custos da WT3D (veja precificacao.py).
Os parâmetros (energia, impressora, sua hora, taxas das plataformas...) ficam em Configurações.
"""

import streamlit as st

import banco
import fotos_anuncio
import interface
import precificacao

interface.cabecalho("Produtos", "Cadastro, imagem e precificação dos produtos.")
banco.mostrar_aviso()

p = precificacao.parametros()          # parâmetros de custo (Configurações)
produtos = banco.ler("produtos")
imagens = banco.imagens_por_codigo()


def _indice(lista, valor, padrao=0):
    """Posição de um valor numa lista (para deixar a opção certa selecionada)."""
    return lista.index(valor) if valor in lista else padrao


def formulario(prefixo, atual=None):
    """Desenha o formulário do produto (cadastro ou edição) com a calculadora de preço ao lado.
    Devolve: dados do produto e o pedido de fotos (novas, removidas e capa)."""
    a = atual or {}
    versao = st.session_state.get(f"{prefixo}_versao", 0)
    sufixo = f"{versao}_{a.get('codigo', 'novo')}"   # muda a chave = formulário recarrega os valores

    def chave(campo):
        return f"{prefixo}_{campo}_{sufixo}"

    esquerda, direita = st.columns([3, 2], gap="large")

    # ---------------- Coluna da esquerda: dados do produto ----------------
    with esquerda:
        with st.container(border=True):
            st.markdown("**Identificação**")
            c1, c2 = st.columns(2)
            nome = c1.text_input("Nome do produto *", value=a.get("nome", ""),
                                 placeholder="Ex.: Suporte de headset", key=chave("nome"))
            categoria = c2.selectbox("Categoria", banco.CATEGORIAS,
                                     index=_indice(banco.CATEGORIAS, a.get("categoria")), key=chave("cat"))
            c3, c4 = st.columns(2)
            material = c3.selectbox("Material", banco.MATERIAIS,
                                    index=_indice(banco.MATERIAIS, a.get("material")), key=chave("mat"))
            cor = c4.text_input("Cor(es)", value=a.get("cor", ""), placeholder="Ex.: Azul e branco",
                                key=chave("cor"))

        with st.container(border=True):
            st.markdown("**Produção**  ·  dados do fatiador (Bambu Studio)")

            # ---- Filamentos da peça (produto multicor = um filamento por cor) ----
            opcoes_fil = {"Sem filamento cadastrado (preço padrão)": ""}
            opcoes_fil.update(banco.opcoes_filamentos())
            atuais = banco.filamentos_do_produto(a["codigo"]) if a.get("codigo") else []
            for f in atuais:   # filamento inativo usado pelo produto continua aparecendo na lista
                if f["filamento_codigo"] and f["filamento_codigo"] not in opcoes_fil.values():
                    opcoes_fil[f"{f['filamento_codigo']} (inativo)"] = f["filamento_codigo"]
            codigos_fil = list(opcoes_fil.values())

            qtd_fil = st.number_input(
                "Quantidade de filamentos (cores) na peça", min_value=1, step=1,
                value=max(len(atuais), 1), key=chave("qtdfil"),
                help="Sem limite: informe um filamento por cor usada, inclusive os que você troca "
                     "no AMS durante a impressão.")
            filamentos = []
            for i in range(int(qtd_fil)):
                f_atual = atuais[i] if i < len(atuais) else {"filamento_codigo": "", "gramas": 0.0}
                c1, c2 = st.columns([3, 1])
                rotulo = c1.selectbox(f"Filamento {i + 1}", list(opcoes_fil), key=chave(f"fil{i}"),
                                      index=_indice(codigos_fil, f_atual["filamento_codigo"]))
                gramas_i = c2.number_input("Gramas por peça", min_value=0.0, step=1.0, format="%.1f",
                                           value=float(f_atual["gramas"]), key=chave(f"g{i}"),
                                           help="No Bambu Studio, use o consumo de cada filamento "
                                                "(já inclui a purga da troca de cor).")
                filamentos.append({"filamento_codigo": opcoes_fil[rotulo], "gramas": gramas_i,
                                   "rotulo": rotulo.split(" — ")[0] if opcoes_fil[rotulo] else "preço padrão"})
            gramas = sum(f["gramas"] for f in filamentos)
            if int(qtd_fil) > 1:
                st.caption(f"Total de filamento por peça: {banco.br(gramas, 1)} g")
            usados = [f["filamento_codigo"] for f in filamentos if f["filamento_codigo"]]
            if len(usados) != len(set(usados)):
                st.warning("O mesmo filamento foi escolhido mais de uma vez. Se for a mesma cor, "
                           "some as gramas numa linha só.")

            c1, c2, c3 = st.columns(3)
            tempo_atual = float(a.get("tempo_impressao_h", 0.0))
            horas = c1.number_input("Tempo de impressão (h)", min_value=0, step=1,
                                    value=int(tempo_atual), key=chave("h"))
            minutos = c2.number_input("+ minutos", min_value=0, max_value=59, step=5,
                                      value=int(round((tempo_atual - int(tempo_atual)) * 60)) % 60,
                                      key=chave("m"))
            trabalho = c3.number_input("Seu tempo: preparo + acabamento (min)", min_value=0, step=5,
                                       value=int(a.get("tempo_trabalho_min", 0)), key=chave("mo"))
            minimo = st.number_input("Estoque mínimo (peças)", min_value=0, step=1,
                                     value=int(a.get("estoque_minimo", 0)), key=chave("min"),
                                     help="Abaixo disso o sistema avisa que precisa produzir.")

        with st.container(border=True):
            st.markdown("**Fotos de anúncio**")
            st.caption("Vão para o site automaticamente e ficam guardadas no Drive, em "
                       "10_Sistema_e_Site, numa pasta com o nome do produto.")
            fotos_atuais = banco.fotos_do_produto(a["codigo"]) if a.get("codigo") else banco.fotos_do_produto("")
            remover_ids, opcoes_capa, remover_antiga = [], {}, False
            rotulo_capa_atual = None

            # Fotos que o produto já tem: miniatura, marca de capa e opção de remover
            if not fotos_atuais.empty:
                colunas = st.columns(4)
                for i, f in enumerate(fotos_atuais.itertuples()):
                    rotulo = f"Foto {i + 1}"
                    with colunas[i % 4]:
                        if str(f.miniatura).startswith("data:image"):
                            st.image(banco.imagem_em_bytes(f.miniatura), width="stretch")
                        st.caption(rotulo + ("  ·  capa" if f.capa == "Sim" else ""))
                        if st.checkbox("Remover", key=chave(f"rem_{f.arquivo_id}")):
                            remover_ids.append(f.arquivo_id)
                        else:
                            opcoes_capa[rotulo] = ("atual", f.arquivo_id)
                            if f.capa == "Sim":
                                rotulo_capa_atual = rotulo
            elif imagens.get(a.get("codigo", ""), None):
                # Produto antigo com a imagem simples (antes das fotos de anúncio)
                c1, c2 = st.columns([1, 2])
                c1.image(banco.imagem_em_bytes(imagens[a["codigo"]]), width=150)
                remover_antiga = c2.checkbox("Remover a imagem atual", key=chave("rem"))
                c2.caption("Imagem antiga (miniatura). Ao adicionar fotos de anúncio, a capa passa a ser "
                           "a imagem do produto.")

            # Novas fotos
            liberado = fotos_anuncio.pode_enviar()
            novas = st.file_uploader("Adicionar fotos (JPG, PNG ou WEBP) — pode escolher várias",
                                     type=fotos_anuncio.TIPOS_ACEITOS, accept_multiple_files=True,
                                     key=chave("fotos"), disabled=not liberado,
                                     help="A foto original vai para o Drive. O site recebe a foto em até "
                                          "1200 px, leve para abrir no celular.") or []
            if not liberado:
                st.info("Para enviar fotos, falta ligar o sistema ao Drive (fotos_url e fotos_chave nos "
                        "Secrets). O passo a passo está no LEIA-ME do sistema.")
            if novas:
                colunas = st.columns(4)
                for j, arq in enumerate(novas):
                    rotulo = f"Nova {j + 1}"
                    with colunas[j % 4]:
                        st.image(arq, width="stretch")
                        st.caption(f"{rotulo} · {arq.name}")
                    opcoes_capa[rotulo] = ("nova", j)

            # Escolha da capa (a primeira foto que aparece no site e a imagem do produto no sistema)
            rotulo_escolhido = None
            if opcoes_capa:
                lista_capa = list(opcoes_capa)
                rotulo_escolhido = st.radio(
                    "Foto de capa", lista_capa, horizontal=True, key=chave("capa"),
                    index=lista_capa.index(rotulo_capa_atual) if rotulo_capa_atual in lista_capa else 0,
                    help="A capa aparece no cartão do produto no site e como imagem do produto no sistema.")
            pedido_fotos = {"novas": novas, "remover": remover_ids,
                            "capa": opcoes_capa.get(rotulo_escolhido), "remover_antiga": remover_antiga}

    # ---------------- Coluna da direita: custo e preço ----------------
    with direita:
        tempo_h = horas + minutos / 60
        para_custo = [{"rotulo": f["rotulo"], "gramas": f["gramas"],
                       "preco_kg": banco.preco_filamento_kg(f["filamento_codigo"])}
                      for f in filamentos if f["gramas"] > 0]
        composicao, custo = precificacao.calcular_custo(para_custo, tempo_h, trabalho, p)

        with st.container(border=True):
            st.markdown("**Custo da peça**")
            st.dataframe(interface.estilo_composicao(composicao), hide_index=True, width="stretch",
                         column_config={"Valor": st.column_config.NumberColumn(format="R$ %.2f")})

        with st.container(border=True):
            st.markdown("**Preço de venda**")
            margem_salva = float(a.get("margem_pct", 0) or 0)
            margem = st.number_input("Margem de lucro (%)", min_value=0.0, max_value=95.0, step=5.0,
                                     value=margem_salva if margem_salva > 0 else p["margem_pct"],
                                     key=chave("margem"),
                                     help="Pronta-entrega: 30–50%. Personalizados e peças técnicas: 50–100%.")
            precos = precificacao.precos_por_plataforma(custo, margem, p)
            st.dataframe(precos, hide_index=True, width="stretch",
                         column_config={
                             "Preço sugerido": st.column_config.NumberColumn(format="R$ %.2f"),
                             "Taxas": st.column_config.NumberColumn(format="R$ %.2f"),
                             "Lucro": st.column_config.NumberColumn(format="R$ %.2f"),
                         })
            st.caption(f"Preço = (custo + embalagem R$ {banco.br(p['embalagem'], 2)} + taxa fixa) "
                       f"÷ (1 − taxas − margem). Taxas das plataformas em Configurações.")

            sugerido = round(precificacao.preco_venda_direta(custo, margem, p), 2)
            preco_salvo = float(a.get("preco_venda", 0) or 0)
            modo = st.radio("Preço de venda direta", ["Usar o sugerido", "Definir manualmente"],
                            index=1 if preco_salvo > 0 and abs(preco_salvo - sugerido) > 0.009 else 0,
                            horizontal=True, key=chave("modo"))
            if modo == "Definir manualmente":
                preco = st.number_input("Preço de venda (R$)", min_value=0.0, step=0.50, format="%.2f",
                                        value=preco_salvo if preco_salvo > 0 else sugerido, key=chave("preco"))
            else:
                preco = sugerido
                st.metric("Preço de venda direta", f"R$ {banco.br(preco, 2)}")

    dados = {
        "nome": nome.strip(), "categoria": categoria, "material": material, "cor": cor.strip(),
        # Campos de resumo no produto: filamento principal (o 1º) e total de gramas por peça.
        # A lista completa (um item por filamento) vai em "_filamentos" e é gravada à parte.
        "filamento_codigo": usados[0] if usados else "", "filamento_g": round(gramas, 1),
        "_filamentos": [{"filamento_codigo": f["filamento_codigo"], "gramas": f["gramas"]}
                        for f in filamentos if f["gramas"] > 0],
        "tempo_impressao_h": round(tempo_h, 4), "tempo_trabalho_min": int(trabalho),
        "margem_pct": margem, "custo": round(custo, 2), "preco_venda": round(preco, 2),
        "estoque_minimo": int(minimo),
    }
    return dados, pedido_fotos


def atualizar_site():
    """Depois de salvar um produto, atualiza o catálogo do site (preço, nome e foto podem ter mudado).
    Se algo der errado aqui, o produto continua salvo normalmente."""
    try:
        banco.gerar_catalogo_site()
    except Exception:
        pass


aba_novo, aba_editar, aba_lista = st.tabs(["Cadastrar produto", "Editar produto", "Lista de produtos"])

# =====================================================================
# ABA 1 — CADASTRAR PRODUTO
# =====================================================================
with aba_novo:
    codigo_novo = banco.proximo_codigo(produtos["codigo"], "P")
    st.markdown(f"Novo produto · código **{codigo_novo}**")
    dados, pedido_fotos = formulario("novo")

    if st.button("Salvar produto", type="primary", key="salvar_novo"):
        if not dados["nome"]:
            st.error("Informe o nome do produto.")
        else:
            lista_fil = dados.pop("_filamentos")
            banco.adicionar("produtos", {**dados, "codigo": codigo_novo, "ativo": "Sim",
                                         "criado_em": banco.agora()})
            banco.salvar_composicao(codigo_novo, lista_fil)
            erro = fotos_anuncio.aplicar_alteracoes(codigo_novo, dados["nome"], pedido_fotos) \
                if pedido_fotos["novas"] else None
            atualizar_site()
            st.session_state["novo_versao"] = st.session_state.get("novo_versao", 0) + 1  # limpa o formulário
            if erro:
                st.session_state["aviso_erro"] = erro
            banco.avisar_e_recarregar(f"Produto {codigo_novo} — {dados['nome']} cadastrado.")

# =====================================================================
# ABA 2 — EDITAR PRODUTO
# =====================================================================
with aba_editar:
    if produtos.empty:
        st.info("Nenhum produto cadastrado ainda.")
    else:
        rotulos = {f"{l.codigo} — {l.nome}" + ("  (inativo)" if l.ativo == "Não" else ""): l.codigo
                   for l in produtos.itertuples()}
        escolha = st.selectbox("Produto", list(rotulos), key="editar_escolha")
        atual = produtos[produtos["codigo"] == rotulos[escolha]].iloc[0].to_dict()

        dados, pedido_fotos = formulario("editar", atual)

        c1, c2 = st.columns([1, 3])
        ativo = c1.selectbox("Produto ativo", ["Sim", "Não"], index=0 if atual["ativo"] != "Não" else 1,
                             key=f"editar_ativo_{atual['codigo']}",
                             help="Produtos inativos saem das listas, mas o histórico é preservado.")
        if st.button("Salvar alterações", type="primary", key="salvar_edicao"):
            if not dados["nome"]:
                st.error("Informe o nome do produto.")
            else:
                lista_fil = dados.pop("_filamentos")
                banco.atualizar_linha("produtos", "codigo", atual["codigo"], {**dados, "ativo": ativo})
                banco.salvar_composicao(atual["codigo"], lista_fil)
                if pedido_fotos["remover_antiga"]:
                    banco.remover_imagem(atual["codigo"])
                erro = fotos_anuncio.aplicar_alteracoes(atual["codigo"], dados["nome"], pedido_fotos,
                                                        nome_antigo=atual["nome"])
                atualizar_site()
                st.session_state["editar_versao"] = st.session_state.get("editar_versao", 0) + 1
                if erro:
                    st.session_state["aviso_erro"] = erro
                banco.avisar_e_recarregar(f"Produto {atual['codigo']} atualizado.")

# =====================================================================
# ABA 3 — LISTA DE PRODUTOS
# =====================================================================
with aba_lista:
    if produtos.empty:
        st.info("Nenhum produto cadastrado ainda. Use a aba Cadastrar produto.")
    else:
        c1, c2 = st.columns([2, 1])
        busca = c1.text_input("Buscar por nome, código ou categoria", key="busca_produtos")
        mostrar_inativos = c2.toggle("Mostrar inativos", key="mostrar_inativos")

        tabela = produtos.copy()
        if not mostrar_inativos:
            tabela = tabela[tabela["ativo"] != "Não"]
        if busca:
            texto = busca.lower()
            tabela = tabela[tabela[["codigo", "nome", "categoria"]].apply(
                lambda col: col.str.lower().str.contains(texto, regex=False)).any(axis=1)]

        # Custo recalculado com as Configurações atuais e margem real na venda direta
        tabela["custo_atual"] = tabela.apply(lambda l: precificacao.custo_do_produto(l, p), axis=1) \
            if not tabela.empty else []
        preco = tabela["preco_venda"].where(tabela["preco_venda"] > 0)
        tabela["margem_real"] = (preco - tabela["custo_atual"] - p["embalagem"]) / preco * 100
        tabela["foto"] = tabela["codigo"].map(imagens)
        tabela["filamentos"] = tabela["codigo"].map(banco.descricao_filamentos) if not tabela.empty else []
        qtd_fotos = banco.ler("produto_fotos")["codigo_produto"].value_counts()
        tabela["fotos"] = tabela["codigo"].map(qtd_fotos).fillna(0).astype(int)

        st.dataframe(
            tabela[["foto", "codigo", "nome", "categoria", "cor", "filamentos", "filamento_g", "tempo_impressao_h",
                    "custo_atual", "preco_venda", "margem_real", "fotos", "estoque_minimo", "ativo"]],
            hide_index=True, width="stretch", row_height=60,
            column_config={
                "foto": st.column_config.ImageColumn("Imagem", width="small"),
                "codigo": "Código", "nome": "Produto", "categoria": "Categoria", "cor": "Cor",
                "filamentos": st.column_config.TextColumn("Filamentos", help="Filamento e gramas por peça"),
                "filamento_g": st.column_config.NumberColumn("Total", format="%.0f g"),
                "tempo_impressao_h": st.column_config.NumberColumn("Impressão", format="%.2f h"),
                "custo_atual": st.column_config.NumberColumn("Custo atual", format="R$ %.2f"),
                "preco_venda": st.column_config.NumberColumn("Preço venda direta", format="R$ %.2f"),
                "margem_real": st.column_config.NumberColumn("Margem real", format="%.1f%%"),
                "fotos": st.column_config.NumberColumn("Fotos", format="%d", help="Fotos de anúncio"),
                "estoque_minimo": st.column_config.NumberColumn("Est. mínimo", format="%d"),
                "ativo": "Ativo",
            })
        st.caption("Custo atual = recalculado com os parâmetros de hoje em Configurações. "
                   "Se a margem real ficar abaixo do desejado, revise o preço em Editar produto.")
