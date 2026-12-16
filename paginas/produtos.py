"""
produtos.py — Página PRODUTOS.

Aba 1: Cadastrar produto — dados, categoria (dá para criar nova), filamentos da cor padrão,
        insumos (embalagem, plástico-bolha, iluminação...), caminho do arquivo de impressão
        (com o botão Abrir pasta), envio, variações de cor (cada uma com seus filamentos),
        tamanho padrão e variações de tamanho, fotos de anúncio (com capa) e precificação.
Aba 2: Editar produto   — mesmo formulário, já preenchido com o produto escolhido.
Aba 3: Lista de produtos — visão geral com foto, custo atual, preço e margem.

A precificação segue o modelo de custos da WT3D (veja precificacao.py).
Os parâmetros (energia, impressora, sua hora, taxas das plataformas...) ficam em Configurações.
"""

import pandas as pd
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


def editor_filamentos(chave, atuais, opcoes_fil, rotulo_qtd="Quantidade de filamentos (cores) na peça"):
    """Editor de filamentos (usado na cor padrão e em cada variação de cor).
    chave(campo) gera as chaves dos campos; atuais = [{filamento_codigo, gramas}].
    Devolve a lista [{filamento_codigo, gramas, rotulo}]."""
    codigos_fil = list(opcoes_fil.values())
    qtd_fil = st.number_input(
        rotulo_qtd, min_value=1, step=1, value=max(len(atuais), 1), key=chave("qtdfil"),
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
    total = sum(f["gramas"] for f in filamentos)
    if int(qtd_fil) > 1:
        st.caption(f"Total de filamento por peça: {banco.br(total, 1)} g")
    usados = [f["filamento_codigo"] for f in filamentos if f["filamento_codigo"]]
    if len(usados) != len(set(usados)):
        st.warning("O mesmo filamento foi escolhido mais de uma vez. Se for a mesma cor, "
                   "some as gramas numa linha só.")
    return filamentos


def editor_insumos(chave, atuais):
    """Editor dos insumos do produto (quantidade POR PEÇA). atuais = [{insumo_codigo, quantidade}].
    Devolve a lista [{insumo_codigo, quantidade}] (só as linhas com insumo e quantidade > 0)."""
    opcoes = banco.opcoes_insumos()
    for i in atuais:   # insumo que ficou inativo mas o produto ainda usa
        if i["insumo_codigo"] not in opcoes.values():
            opcoes[f"{i['insumo_codigo']} (inativo)"] = i["insumo_codigo"]
    if not opcoes:
        st.info("Nenhum insumo cadastrado ainda. Cadastre em Estoque › Insumos (embalagem, plástico-bolha, "
                "iluminação...) e depois escolha aqui.")
        return []
    codigos = list(opcoes.values())
    qtd = st.number_input("Quantidade de insumos no produto", min_value=0, step=1, value=len(atuais),
                          key=chave("qtdins"), help="0 = o produto não usa insumos.")
    escolhidos = []
    for i in range(int(qtd)):
        atual = atuais[i] if i < len(atuais) else {"insumo_codigo": "", "quantidade": 1.0}
        c1, c2 = st.columns([3, 1.2], vertical_alignment="bottom")
        rotulo = c1.selectbox(f"Insumo {i + 1}", list(opcoes), key=chave(f"ins{i}"),
                              index=_indice(codigos, atual["insumo_codigo"]))
        qtd_i = c2.number_input("Qtd. por peça", min_value=0.0, step=1.0, format="%.2f",
                                value=float(atual["quantidade"]), key=chave(f"insq{i}"),
                                help="Na unidade do insumo (un, m, folha...). Ex.: 1 caixa; 0,30 m de plástico-bolha.")
        escolhidos.append({"insumo_codigo": opcoes[rotulo], "quantidade": qtd_i})
    usados = [i["insumo_codigo"] for i in escolhidos]
    if len(usados) != len(set(usados)):
        st.warning("O mesmo insumo foi escolhido mais de uma vez. Some as quantidades numa linha só.")
    return [i for i in escolhidos if i["quantidade"] > 0]


def _para_custo(filamentos, fator=1.0):
    """Filamentos do formulário no formato do cálculo de custo (com o preço por kg de cada um)."""
    return [{"rotulo": f["rotulo"], "gramas": f["gramas"] * fator,
             "preco_kg": banco.preco_filamento_kg(f["filamento_codigo"])}
            for f in filamentos if f["gramas"] > 0]


def formulario(prefixo, atual=None):
    """Desenha o formulário do produto (cadastro ou edição) com a calculadora de preço ao lado.
    Devolve: dados do produto e o pedido de fotos (novas, removidas e capa)."""
    a = atual or {}
    versao = st.session_state.get(f"{prefixo}_versao", 0)
    sufixo = f"{versao}_{a.get('codigo', 'novo')}"   # muda a chave = formulário recarrega os valores

    def chave(campo):
        return f"{prefixo}_{campo}_{sufixo}"

    # Formulário à esquerda (mais largo) e painel de custo/preço à direita, que acompanha a rolagem
    esquerda, direita = st.columns([13, 7], gap="large")

    # ---------------- Coluna da esquerda: dados do produto ----------------
    with esquerda:
        with st.container(border=True):
            st.markdown("**Identificação**")
            c1, c2, c3, c4 = st.columns([3, 2, 1.3, 2])
            nome = c1.text_input("Nome do produto *", value=a.get("nome", ""),
                                 placeholder="Ex.: Suporte de headset", key=chave("nome"))
            # Categoria: escolha uma da lista ou digite uma nova e tecle Enter (fica salva para os próximos)
            categorias = banco.categorias_produtos()
            if a.get("categoria") and a["categoria"] not in categorias:
                categorias.append(a["categoria"])
            categoria = c2.selectbox("Categoria", categorias, key=chave("cat"),
                                     index=_indice(categorias, a.get("categoria")),
                                     accept_new_options=True,
                                     help="Para criar uma categoria nova, digite o nome e tecle Enter. "
                                          "Ela passa a aparecer na lista para os próximos produtos.")
            material = c3.selectbox("Material", banco.MATERIAIS,
                                    index=_indice(banco.MATERIAIS, a.get("material")), key=chave("mat"))
            cor = c4.text_input("Cor padrão", value=a.get("cor", ""), placeholder="Ex.: Azul e branco",
                                key=chave("cor"),
                                help="Nome da cor principal do produto. Outras cores entram em "
                                     "Variações de cor, mais abaixo.")

        # Opções de filamento (inclui os inativos que este produto ainda usa)
        opcoes_fil = {"Sem filamento cadastrado (preço padrão)": ""}
        opcoes_fil.update(banco.opcoes_filamentos())
        atuais = banco.filamentos_do_produto(a["codigo"]) if a.get("codigo") else []
        variacoes_atuais = banco.variacoes_cor(a["codigo"]) if a.get("codigo") else []
        tamanhos_atuais = banco.tamanhos_do_produto(a["codigo"]) if a.get("codigo") else []
        for f in atuais + [f for v in variacoes_atuais for f in v["filamentos"]]:
            if f["filamento_codigo"] and f["filamento_codigo"] not in opcoes_fil.values():
                opcoes_fil[f"{f['filamento_codigo']} (inativo)"] = f["filamento_codigo"]

        with st.container(border=True):
            st.markdown("**Produção**  ·  cor padrão e tamanho padrão  ·  dados do fatiador (Bambu Studio)")
            filamentos = editor_filamentos(chave, atuais, opcoes_fil)
            gramas = sum(f["gramas"] for f in filamentos)
            usados = [f["filamento_codigo"] for f in filamentos if f["filamento_codigo"]]

            c1, c2, c3, c4, c5 = st.columns([1, 1, 1.1, 1.6, 1.1], vertical_alignment="bottom")
            tempo_atual = float(a.get("tempo_impressao_h", 0.0))
            horas = c1.number_input("Impressão (h)", min_value=0, step=1,
                                    value=int(tempo_atual), key=chave("h"))
            minutos = c2.number_input("+ minutos", min_value=0, max_value=59, step=5,
                                      value=int(round((tempo_atual - int(tempo_atual)) * 60)) % 60,
                                      key=chave("m"))
            trabalho = c3.number_input("Seu tempo (min)", min_value=0, step=5,
                                       value=int(a.get("tempo_trabalho_min", 0)), key=chave("mo"),
                                       help="Seu tempo de preparo + acabamento por peça (vira mão de obra).")
            tamanho_padrao = c4.text_input("Tamanho padrão (medidas)", value=a.get("tamanho_padrao", ""),
                                           placeholder="Ex.: 8 x 5 x 1 cm", key=chave("tampad"),
                                           help="Tamanho usado quando o produto não tem variação de tamanho "
                                                "ou quando a ordem não escolhe um tamanho.")
            minimo = c5.number_input("Estoque mínimo", min_value=0, step=1,
                                     value=int(a.get("estoque_minimo", 0)), key=chave("min"),
                                     help="Abaixo disso o sistema avisa que precisa produzir.")

        # Insumos e envio lado a lado
        col_ins, col_env = st.columns(2)
        with col_ins:
            # ---------- Insumos: embalagem, plástico-bolha, iluminação... (custo entra no preço) ----------
            with st.container(border=True):
                st.markdown("**Insumos**  ·  por peça")
                st.caption("Materiais que vão junto com a peça. O custo (quantidade × custo unitário) entra no "
                           "custo da peça, e ao concluir a ordem o que foi usado sai do estoque de insumos.")
                insumos = editor_insumos(chave, banco.insumos_do_produto(a["codigo"]) if a.get("codigo") else [])
                insumos_custo = precificacao.insumos_para_custo(insumos)
                if insumos_custo:
                    total_ins = sum(i["quantidade"] * i["custo_unit"] for i in insumos_custo)
                    st.caption(f"Custo dos insumos por peça: R$ {banco.br(total_ins, 2)}")

        with col_env:
            # ---------- Envio: peso embalado e embalagem (para o frete do site) ----------
            with st.container(border=True):
                st.markdown("**Envio**  ·  tamanho padrão, já embalado")
                st.caption("Para o frete do site. Sem peso ou sem as 3 medidas, o site mostra "
                           "\"Consultar pelo WhatsApp\" no lugar de Comprar.")
                c_atual, l_atual, a_atual = banco.ler_embalagem(a.get("embalagem_cm", ""))
                c1, c2, c3, c4 = st.columns(4, vertical_alignment="bottom")
                peso_g = c1.number_input("Peso embalado (g)", min_value=0, step=10, value=int(a.get("peso_g", 0) or 0),
                                         key=chave("peso"), help="Peso da peça já dentro da embalagem, pronto para envio.")
                emb_c = c2.number_input("Comprimento (cm)", min_value=0.0, step=0.5, format="%.1f",
                                        value=float(c_atual), key=chave("embc"))
                emb_l = c3.number_input("Largura (cm)", min_value=0.0, step=0.5, format="%.1f",
                                        value=float(l_atual), key=chave("embl"))
                emb_a = c4.number_input("Altura (cm)", min_value=0.0, step=0.5, format="%.1f",
                                        value=float(a_atual), key=chave("emba"))
                embalagem_cm = banco.texto_embalagem(emb_c, emb_l, emb_a)
                if not banco.tem_dados_envio(peso_g, embalagem_cm):
                    st.caption("Sem dados de envio: o produto aparece no site, mas a compra fica pelo WhatsApp.")

        with col_env:
            # ---------- Arquivo de impressão: só o caminho no computador (nada vai para a nuvem) ----------
            with st.container(border=True):
                st.markdown("**Arquivo de impressão**  ·  só o caminho")
                c1, c2 = st.columns([1.7, 1], vertical_alignment="bottom")
                caminho = banco.limpar_caminho(c1.text_input(
                    "Caminho do arquivo (.3mf ou .stl)", value=a.get("arquivo_impressao", ""),
                    key=chave("arquivo"),
                    placeholder=r"Ex.: C:\Users\Willians\Desktop\WT3D\05_Produtos\P001\Impressao\peca.3mf",
                    help="No Windows: selecione o arquivo, segure Shift, clique com o botão direito e escolha "
                         "\"Copiar como caminho\". Cole aqui (as aspas são retiradas sozinhas)."))
                if caminho:
                    c2.link_button("Abrir pasta", banco.link_abrir_pasta(caminho), icon=":material/folder_open:",
                                   width="stretch",
                                   help="Abre a pasta do arquivo no Explorador do Windows, com o arquivo selecionado. "
                                        "Funciona no computador onde o instalador \"Abrir pasta WT3D\" foi executado "
                                        "(na primeira vez, marque \"Sempre permitir\" no navegador).")
                else:
                    c2.button("Abrir pasta", icon=":material/folder_open:", disabled=True, width="stretch",
                              key=chave("abrir_off"), help="Cole o caminho do arquivo para liberar o botão.")

        # ---------- Variações de cor: cada cor com seus filamentos e gramas ----------
        with st.container(border=True):
            st.markdown("**Variações de cor**")
            st.caption("Outras cores do mesmo produto. Cada variação tem seus filamentos e gramas por peça, "
                       "como a cor padrão. A ordem de produção escolhe a cor, e o custo e a baixa de "
                       "filamento seguem essa cor.")
            qtd_var = st.number_input("Variações de cor (além da cor padrão)", min_value=0, step=1,
                                      value=len(variacoes_atuais), key=chave("qtdvar"))
            variacoes = []
            for v in range(int(qtd_var)):
                v_atual = variacoes_atuais[v] if v < len(variacoes_atuais) else {"nome": "", "filamentos": []}
                with st.container(border=True):
                    nome_v = st.text_input(f"Nome da variação {v + 1}", value=v_atual["nome"],
                                           placeholder="Ex.: Vermelho", key=chave(f"var{v}_nome"))
                    fil_v = editor_filamentos(lambda campo, v=v: chave(f"var{v}_{campo}"),
                                              v_atual["filamentos"], opcoes_fil,
                                              rotulo_qtd="Filamentos nesta cor")
                variacoes.append({"nome": nome_v.strip(), "filamentos": fil_v})
            nomes_var = [v["nome"] for v in variacoes]
            if any(not n for n in nomes_var):
                st.warning("Dê um nome a cada variação de cor (variação sem nome não é salva).")
            if len([n for n in nomes_var if n]) != len(set(n for n in nomes_var if n)):
                st.warning("Há variações de cor com o mesmo nome. Use nomes diferentes.")

        # ---------- Variações de tamanho ----------
        with st.container(border=True):
            st.markdown("**Variações de tamanho**")
            st.caption("Outros tamanhos do mesmo produto. Informe o consumo total e o tempo do Bambu Studio "
                       "na cor padrão: nas outras cores, as gramas de cada filamento são ajustadas na "
                       "mesma proporção.")
            qtd_tam = st.number_input("Variações de tamanho (além do tamanho padrão)", min_value=0, step=1,
                                      value=len(tamanhos_atuais), key=chave("qtdtam"))
            tamanhos = []
            for t in range(int(qtd_tam)):
                t_atual = tamanhos_atuais[t] if t < len(tamanhos_atuais) else \
                    {"tamanho": "", "medidas": "", "gramas_total": 0.0, "tempo_h": 0.0, "preco_venda": 0.0,
                     "peso_g": 0, "embalagem_cm": ""}
                with st.container(border=True):
                    c1, c2 = st.columns(2)
                    nome_t = c1.text_input(f"Tamanho {t + 1}", value=t_atual["tamanho"],
                                           placeholder="Ex.: Grande", key=chave(f"tam{t}_nome"))
                    medidas_t = c2.text_input("Medidas", value=t_atual["medidas"],
                                              placeholder="Ex.: 12 x 8 x 1 cm", key=chave(f"tam{t}_med"))
                    c1, c2, c3, c4 = st.columns(4)
                    gramas_t = c1.number_input("Consumo total (g)", min_value=0.0, step=1.0, format="%.1f",
                                               value=float(t_atual["gramas_total"]), key=chave(f"tam{t}_g"),
                                               help="Total de filamento por peça neste tamanho, na cor padrão.")
                    horas_t = c2.number_input("Impressão (h)", min_value=0, step=1,
                                              value=int(t_atual["tempo_h"]), key=chave(f"tam{t}_h"))
                    min_t = c3.number_input("+ minutos", min_value=0, max_value=59, step=5,
                                            value=int(round((t_atual["tempo_h"] - int(t_atual["tempo_h"])) * 60)) % 60,
                                            key=chave(f"tam{t}_m"))
                    preco_t = c4.number_input("Preço (R$)", min_value=0.0, step=0.50, format="%.2f",
                                              value=float(t_atual["preco_venda"]), key=chave(f"tam{t}_p"),
                                              help="Preço de venda direta deste tamanho. 0 = usar o preço "
                                                   "sugerido (tabela Custo e preço por variação).")
                    # Envio deste tamanho (0 = usa o peso / a embalagem do tamanho padrão)
                    ec, el, ea = banco.ler_embalagem(t_atual.get("embalagem_cm", ""))
                    c1, c2, c3, c4 = st.columns(4, vertical_alignment="bottom")
                    peso_t = c1.number_input("Peso embalado (g)", min_value=0, step=10,
                                             value=int(t_atual.get("peso_g", 0) or 0), key=chave(f"tam{t}_peso"),
                                             help="0 = usa o peso do tamanho padrão.")
                    ec = c2.number_input("Embalagem: comprimento (cm)", min_value=0.0, step=0.5, format="%.1f",
                                         value=float(ec), key=chave(f"tam{t}_embc"),
                                         help="0 = usa a embalagem do tamanho padrão.")
                    el = c3.number_input("Largura (cm)", min_value=0.0, step=0.5, format="%.1f",
                                         value=float(el), key=chave(f"tam{t}_embl"))
                    ea = c4.number_input("Altura (cm)", min_value=0.0, step=0.5, format="%.1f",
                                         value=float(ea), key=chave(f"tam{t}_emba"))
                tamanhos.append({"tamanho": nome_t.strip(), "medidas": medidas_t.strip(),
                                 "gramas_total": gramas_t, "tempo_h": horas_t + min_t / 60,
                                 "preco_manual": preco_t, "peso_g": int(peso_t),
                                 "embalagem_cm": banco.texto_embalagem(ec, el, ea)})
            nomes_tam = [t["tamanho"] for t in tamanhos]
            if any(not n for n in nomes_tam):
                st.warning("Dê um nome a cada tamanho (tamanho sem nome não é salvo).")
            if len([n for n in nomes_tam if n]) != len(set(n for n in nomes_tam if n)):
                st.warning("Há tamanhos com o mesmo nome. Use nomes diferentes.")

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

    # ---------------- Coluna da direita: painel de custo e preço (fica fixo na tela ao rolar) ----------------
    with direita, st.container(key=f"painel_preco_{prefixo}"):
        tempo_h = horas + minutos / 60
        composicao, custo = precificacao.calcular_custo(_para_custo(filamentos), tempo_h, trabalho, p,
                                                        insumos_custo)
        grupos = precificacao.custo_por_grupo(composicao)
        # Embalagem por pedido: 0 se o produto já tem insumo de Embalagem (não conta duas vezes)
        embalagem = precificacao.embalagem_aplicada(p, insumos)

        with st.container(border=True):
            st.markdown("**Preço de venda direta**")
            c1, c2 = st.columns(2)
            margem_salva = float(a.get("margem_pct", 0) or 0)
            margem = c1.number_input("Margem de lucro (%)", min_value=0.0, max_value=95.0, step=5.0,
                                     value=margem_salva if margem_salva > 0 else p["margem_pct"],
                                     key=chave("margem"),
                                     help="Parte do PREÇO que fica de lucro. Pronta-entrega: 30–50%. "
                                          "Personalizados e peças técnicas: 50–100%.")
            sugerido = round(precificacao.preco_venda_direta(custo, margem, p, embalagem), 2)
            preco_salvo = float(a.get("preco_venda", 0) or 0)
            modo = c2.radio("Preço", ["Usar o sugerido", "Definir manualmente"],
                            index=1 if preco_salvo > 0 and abs(preco_salvo - sugerido) > 0.009 else 0,
                            key=chave("modo"), help=f"Sugerido com a margem escolhida: R$ {banco.br(sugerido, 2)}")
            if modo == "Definir manualmente":
                preco = st.number_input("Preço de venda (R$)", min_value=0.0, step=0.50, format="%.2f",
                                        value=preco_salvo if preco_salvo > 0 else sugerido, key=chave("preco"))
            else:
                preco = sugerido

            # Os três números que importam, lado a lado
            custo_total = custo + embalagem
            lucro_direto = preco - custo_total
            m1, m2, m3 = st.columns(3)
            m1.metric("Custo da peça", f"R$ {banco.br(custo_total, 2)}",
                      help="Produção + insumos + embalagem por pedido (quando entra).")
            m2.metric("Preço", f"R$ {banco.br(preco, 2)}")
            m3.metric("Lucro", f"R$ {banco.br(lucro_direto, 2)}",
                      f"{banco.br(lucro_direto / preco * 100, 0)}%" if preco > 0 else None,
                      delta_color="normal" if lucro_direto >= 0 else "inverse")

        # ---------- Para onde vai o preço (venda direta ou cada plataforma) ----------
        precos = precificacao.precos_por_plataforma(custo, margem, p, embalagem=embalagem)
        canais = {"Venda direta (preço acima)": (preco, 0.0)}
        for _, linha in precos.iterrows():
            if pd.notna(linha["Preço sugerido"]):   # plataformas em que o preço sugerido pôde ser calculado
                canais[f"{linha['Plataforma']} (sugerido)"] = (float(linha["Preço sugerido"]), float(linha["Taxas"]))
        with st.container(border=True):
            st.markdown("**Para onde vai o preço**")
            canal = st.selectbox("Canal de venda", list(canais), key=chave("canal"),
                                 help="Mostra a divisão do preço na venda direta ou no preço sugerido de cada "
                                      "plataforma (com as taxas dela).")
            preco_canal, taxas_canal = canais[canal]
            lucro_canal = preco_canal - custo_total - taxas_canal
            nomes_ins = ", ".join(f"{i['rotulo'].split(' — ', 1)[-1]} ({banco.br(i['quantidade'], 2)} {i['unidade']})"
                                  for i in insumos_custo)
            det_emb = (f"embalagem por pedido R$ {banco.br(embalagem, 2)} (Configurações)" if embalagem > 0
                       else "embalagem já no insumo de Embalagem" if insumos_custo else "")
            partes = [
                {"nome": "Material", "valor": grupos["Material"],
                 "detalhe": (f"{banco.br(gramas, 0)} g de filamento + {banco.br(p['perda_pct'], 0)}% de perda"
                             if gramas > 0 else "nenhum filamento informado")},
                {"nome": "Máquina", "valor": grupos["Máquina"],
                 "detalhe": f"{banco.br(tempo_h, 2)} h × R$ {banco.br(p['energia_h'] + p['deprec_h'] + p['manutencao_h'], 2)}/h "
                            "(energia, depreciação e manutenção)"},
                {"nome": "Custos fixos", "valor": grupos["Custos fixos"],
                 "detalhe": f"{banco.br(tempo_h, 2)} h × R$ {banco.br(p['fixo_h'], 2)}/h "
                            f"(R$ {banco.br(p['total_fixos_mes'], 2)} no mês ÷ {banco.br(p['horas_mes'], 0)} h)"},
                {"nome": "Mão de obra", "valor": grupos["Mão de obra"],
                 "detalhe": f"{int(trabalho)} min × R$ {banco.br(p['valor_hora'], 2)}/h (preparo e acabamento)"},
                {"nome": "Reserva para falhas", "valor": grupos["Reserva para falhas"],
                 "detalhe": f"{banco.br(p['falhas_pct'], 0)}% sobre os custos acima (menos insumos)"},
                {"nome": "Insumos e embalagem", "valor": grupos["Insumos"] + embalagem,
                 "detalhe": " + ".join(t for t in (nomes_ins, det_emb) if t) or "nenhum insumo"},
                {"nome": "Lucro", "valor": lucro_canal,
                 "detalhe": f"{banco.br(lucro_canal / preco_canal * 100, 0)}% do preço" if preco_canal > 0 else ""},
                {"nome": "Taxas da plataforma", "valor": taxas_canal, "detalhe": "comissão e taxa fixa do canal"},
            ]
            interface.divisao_preco(partes, preco_canal)
            if lucro_canal < 0:
                st.warning("Neste canal o preço não cobre o custo. Aumente o preço ou a margem.")

        with st.expander("Ver o cálculo item a item"):
            st.dataframe(interface.estilo_composicao(composicao), hide_index=True, width="stretch",
                         column_order=["Item", "Cálculo", "Valor"],
                         column_config={"Valor": st.column_config.NumberColumn(format="R$ %.2f")})
            st.caption("Os parâmetros (energia, impressora, sua hora, custos fixos, falhas) ficam em Configurações.")

        with st.expander("Preço sugerido em cada plataforma"):
            st.dataframe(precos, hide_index=True, width="stretch",
                         column_config={
                             "Preço sugerido": st.column_config.NumberColumn(format="R$ %.2f"),
                             "Taxas": st.column_config.NumberColumn(format="R$ %.2f"),
                             "Lucro": st.column_config.NumberColumn(format="R$ %.2f"),
                         })
            st.caption("Preço = (custo da peça + embalagem + taxa fixa) ÷ (1 − taxas − margem). "
                       "Taxas das plataformas em Configurações.")

        # ---------- Custo e preço de cada combinação de cor e tamanho ----------
        cores_validas = [("Cor padrão", filamentos)] + [(v["nome"], v["filamentos"]) for v in variacoes if v["nome"]]
        tam_validos = [t for t in tamanhos if t["tamanho"]]
        for t in tam_validos:   # proporção do consumo em relação ao tamanho padrão (cor padrão)
            t["fator"] = t["gramas_total"] / gramas if gramas > 0 and t["gramas_total"] > 0 else 1.0
            t["tempo_usado"] = t["tempo_h"] if t["tempo_h"] > 0 else tempo_h * t["fator"]
            _, custo_t = precificacao.calcular_custo(_para_custo(filamentos, t["fator"]), t["tempo_usado"],
                                                     trabalho, p, insumos_custo)
            t["sugerido"] = round(precificacao.preco_venda_direta(custo_t, margem, p, embalagem), 2)
            t["preco_venda"] = t["preco_manual"] if t["preco_manual"] > 0 else t["sugerido"]
        if len(cores_validas) > 1 or tam_validos:
            linhas = []
            tamanhos_tab = [{"tamanho": "Tamanho padrão", "fator": 1.0, "tempo_usado": tempo_h,
                             "preco_venda": preco}] + tam_validos
            for nome_cor, fil_cor in cores_validas:
                for t in tamanhos_tab:
                    _, custo_v = precificacao.calcular_custo(_para_custo(fil_cor, t["fator"]),
                                                             t["tempo_usado"], trabalho, p, insumos_custo)
                    linhas.append({
                        "Cor": nome_cor, "Tamanho": t["tamanho"],
                        "Filamento": sum(f["gramas"] for f in fil_cor) * t["fator"],
                        "Tempo": t["tempo_usado"], "Custo": custo_v,
                        "Sugerido": precificacao.preco_venda_direta(custo_v, margem, p, embalagem),
                        "Preço": t["preco_venda"],
                    })
            with st.expander("Custo e preço por variação (cor e tamanho)", expanded=True):
                st.dataframe(linhas, hide_index=True, width="stretch", column_config={
                    "Filamento": st.column_config.NumberColumn(format="%.1f g"),
                    "Tempo": st.column_config.NumberColumn(format="%.2f h"),
                    "Custo": st.column_config.NumberColumn(format="R$ %.2f"),
                    "Sugerido": st.column_config.NumberColumn("Sugerido", format="R$ %.2f",
                                                              help="Preço sugerido de venda direta com a margem acima"),
                    "Preço": st.column_config.NumberColumn("Preço de venda", format="R$ %.2f",
                                                           help="Preço do tamanho (o mesmo para todas as cores)"),
                })
                st.caption("O preço de venda é por tamanho e vale para todas as cores. Para definir o preço "
                           "de um tamanho, preencha o campo Preço dele (0 = usar o sugerido).")

    dados = {
        "nome": nome.strip(), "categoria": categoria, "material": material, "cor": cor.strip(),
        # Campos de resumo no produto: filamento principal (o 1º) e total de gramas por peça.
        # A lista completa (um item por filamento) vai em "_filamentos" e é gravada à parte.
        "filamento_codigo": usados[0] if usados else "", "filamento_g": round(gramas, 1),
        "_filamentos": [{"filamento_codigo": f["filamento_codigo"], "gramas": f["gramas"]}
                        for f in filamentos if f["gramas"] > 0],
        "tempo_impressao_h": round(tempo_h, 4), "tempo_trabalho_min": int(trabalho),
        "margem_pct": margem, "custo": round(custo, 2), "preco_venda": round(preco, 2),
        "estoque_minimo": int(minimo), "tamanho_padrao": tamanho_padrao.strip(),
        "peso_g": int(peso_g), "embalagem_cm": embalagem_cm, "arquivo_impressao": caminho,
        # Insumos (gravados à parte, na aba produto_insumos)
        "_insumos": insumos,
        # Variações (gravadas à parte, nas abas produto_filamentos e produto_tamanhos)
        "_variacoes": [{"nome": v["nome"], "filamentos": [{"filamento_codigo": f["filamento_codigo"],
                                                           "gramas": f["gramas"]} for f in v["filamentos"]]}
                       for v in variacoes if v["nome"]],
        "_tamanhos": [{k: t[k] for k in ("tamanho", "medidas", "gramas_total", "tempo_h", "preco_venda",
                                          "peso_g", "embalagem_cm")}
                      for t in tam_validos],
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
            lista_fil, lista_ins = dados.pop("_filamentos"), dados.pop("_insumos")
            variacoes, tamanhos = dados.pop("_variacoes"), dados.pop("_tamanhos")
            banco.adicionar("produtos", {**dados, "codigo": codigo_novo, "ativo": "Sim",
                                         "criado_em": banco.agora()})
            banco.salvar_composicao(codigo_novo, lista_fil, variacoes)
            banco.salvar_insumos_produto(codigo_novo, lista_ins)
            banco.salvar_tamanhos(codigo_novo, tamanhos)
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
                lista_fil, lista_ins = dados.pop("_filamentos"), dados.pop("_insumos")
                variacoes, tamanhos = dados.pop("_variacoes"), dados.pop("_tamanhos")
                banco.atualizar_linha("produtos", "codigo", atual["codigo"], {**dados, "ativo": ativo})
                banco.salvar_composicao(atual["codigo"], lista_fil, variacoes)
                banco.salvar_insumos_produto(atual["codigo"], lista_ins)
                banco.salvar_tamanhos(atual["codigo"], tamanhos)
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
        embalagens = tabela["codigo"].map(lambda c: precificacao.embalagem_do_produto(c, p)) \
            if not tabela.empty else []
        tabela["margem_real"] = (preco - tabela["custo_atual"] - embalagens) / preco * 100
        tabela["insumos"] = tabela["codigo"].map(banco.descricao_insumos) if not tabela.empty else []
        tabela["pasta"] = tabela["arquivo_impressao"].map(banco.link_abrir_pasta) if not tabela.empty else []
        tabela["foto"] = tabela["codigo"].map(imagens)
        tabela["filamentos"] = tabela["codigo"].map(banco.descricao_filamentos) if not tabela.empty else []
        tabela["cores_var"] = tabela["codigo"].map(
            lambda c: ", ".join(v["nome"] for v in banco.variacoes_cor(c))) if not tabela.empty else []
        tabela["tamanhos_var"] = tabela.apply(
            lambda l: ", ".join([str(l["tamanho_padrao"]).strip() or "Padrão"] +
                                [t["tamanho"] for t in banco.tamanhos_do_produto(l["codigo"])]), axis=1) \
            if not tabela.empty else []
        tabela["envio"] = tabela.apply(
            lambda l: "OK" if banco.tem_dados_envio(l["peso_g"], l["embalagem_cm"]) else "Sem dados de envio",
            axis=1) if not tabela.empty else []
        qtd_fotos = banco.ler("produto_fotos")["codigo_produto"].value_counts()
        tabela["fotos"] = tabela["codigo"].map(qtd_fotos).fillna(0).astype(int)

        st.dataframe(
            tabela[["foto", "codigo", "nome", "categoria", "cor", "cores_var", "tamanhos_var", "filamentos",
                    "filamento_g", "insumos", "tempo_impressao_h",
                    "custo_atual", "preco_venda", "margem_real", "pasta", "fotos", "envio", "estoque_minimo",
                    "ativo"]],
            hide_index=True, width="stretch", row_height=60,
            column_config={
                "foto": st.column_config.ImageColumn("Imagem", width="small"),
                "codigo": "Código", "nome": "Produto", "categoria": "Categoria", "cor": "Cor padrão",
                "cores_var": st.column_config.TextColumn("Outras cores", help="Variações de cor"),
                "tamanhos_var": st.column_config.TextColumn("Tamanhos", help="Tamanho padrão e variações"),
                "filamentos": st.column_config.TextColumn("Filamentos", help="Filamento e gramas por peça"),
                "filamento_g": st.column_config.NumberColumn("Total", format="%.0f g"),
                "insumos": st.column_config.TextColumn("Insumos", help="Insumos e quantidade por peça"),
                "pasta": st.column_config.LinkColumn("Arquivo", display_text="Abrir pasta",
                                                     help="Abre a pasta do arquivo de impressão (precisa do "
                                                          "instalador \"Abrir pasta WT3D\" no computador)"),
                "tempo_impressao_h": st.column_config.NumberColumn("Impressão", format="%.2f h"),
                "custo_atual": st.column_config.NumberColumn("Custo atual", format="R$ %.2f"),
                "preco_venda": st.column_config.NumberColumn("Preço venda direta", format="R$ %.2f"),
                "margem_real": st.column_config.NumberColumn("Margem real", format="%.1f%%"),
                "fotos": st.column_config.NumberColumn("Fotos", format="%d", help="Fotos de anúncio"),
                "envio": st.column_config.TextColumn("Envio", help="Peso embalado e medidas da embalagem para o "
                                                     "frete do site. Sem dados: a compra no site fica pelo WhatsApp."),
                "estoque_minimo": st.column_config.NumberColumn("Est. mínimo", format="%d"),
                "ativo": "Ativo",
            })
        st.caption("Custo, filamento e tempo da lista são os da cor padrão e do tamanho padrão (com os insumos). "
                   "Custo atual = recalculado com os parâmetros de hoje em Configurações. "
                   "Se a margem real ficar abaixo do desejado, revise o preço em Editar produto.")
