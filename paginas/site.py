"""
site.py — Página CATÁLOGO DO SITE.

Aqui você escolhe o que aparece na loja virtual (site no Netlify):
  Aba 1: Configurar produto — publicar ou não, nome, categorias (filtros do site), preço,
         descrição, detalhes, cores, selos de Destaque e Personalizável.
         As fotos vêm das fotos de anúncio cadastradas em Produtos (capa primeiro).
  Aba 2: Catálogo publicado — prévia do que o site mostra, botão de atualizar e como ligar ao site.

Como funciona: ao salvar, o sistema regrava a aba "catalogo_site" da planilha.
O site lê essa aba (publicada na web) toda vez que alguém abre a página.
O preço de venda direta vem do cadastro em Produtos — mudou lá, muda no site.
"""

import streamlit as st

import banco
import interface

interface.cabecalho("Catálogo do site", "O que aparece na loja virtual e por qual preço.")
banco.mostrar_aviso()

produtos = banco.ler("produtos")
ativos = produtos[produtos["ativo"] != "Não"].drop_duplicates("codigo", keep="last")
catalogo = banco.montar_catalogo_site()
fotos = banco.imagens_por_codigo()

# ---------------- Indicadores do topo ----------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Produtos ativos", len(ativos))
c2.metric("Publicados no site", len(catalogo))
c3.metric("Com preço no site", int((catalogo["preco"] != "").sum()))
c4.metric("Sem foto", int((catalogo["imagem"] == "").sum()),
          help="Produtos publicados sem foto aparecem no site com a imagem padrão 'Foto em breve'.")
st.write("")


def _linhas(texto):
    """Converte 'a; b' (formato antigo) ou texto com quebras de linha em uma lista."""
    texto = str(texto)
    partes = texto.splitlines() if "\n" in texto else texto.split(";")
    return [p.strip() for p in partes if p.strip()]


aba_config, aba_catalogo = st.tabs(["Configurar produto", "Catálogo publicado"])

# =====================================================================
# ABA 1 — CONFIGURAR PRODUTO NO SITE
# =====================================================================
with aba_config:
    if ativos.empty:
        st.info("Nenhum produto ativo. Cadastre os produtos primeiro em Cadastros > Produtos.")
    else:
        publicados = set(catalogo["codigo"])
        rotulos = {f"{l.codigo} — {l.nome}" + ("  (no site)" if l.codigo in publicados else ""): l.codigo
                   for l in ativos.itertuples()}
        escolha = st.selectbox("Produto", list(rotulos), key="site_escolha")
        codigo = rotulos[escolha]
        produto = ativos[ativos["codigo"] == codigo].iloc[0]
        atual = banco.config_site(codigo)

        def chave(campo):
            """Chave única por produto: ao trocar de produto, o formulário recarrega os valores."""
            return f"site_{campo}_{codigo}"

        esquerda, direita = st.columns([3, 2], gap="large")

        # ---------------- Coluna da esquerda: textos e categorias ----------------
        with esquerda:
            with st.container(border=True):
                st.markdown("**Publicação**")
                publicar = st.toggle("Mostrar este produto no site", value=atual["publicar"] == "Sim",
                                     key=chave("pub"))
                nome_site = st.text_input("Nome no site", value=atual["nome_site"] or produto["nome"],
                                          key=chave("nome"))
                categorias_salvas = [c.strip() for c in str(atual["categorias"]).split(";") if c.strip()]
                # Padrão + todas as categorias já criadas (em qualquer produto) + as deste produto
                opcoes_cat = banco.categorias_site()
                opcoes_cat += [c for c in categorias_salvas if c not in opcoes_cat]
                categorias = st.multiselect("Categorias (filtros do site)", opcoes_cat,
                                            default=categorias_salvas, key=chave("cat"),
                                            accept_new_options=True,
                                            help="Pode escolher mais de uma. Para criar uma categoria nova, "
                                                 "digite o nome e tecle Enter: ao salvar, ela fica na lista "
                                                 "para os próximos produtos.")
                c1, c2 = st.columns(2)
                destaque = c1.checkbox("Selo Destaque", value=atual["destaque"] == "Sim", key=chave("dest"),
                                       help="Produtos em destaque aparecem primeiro no site.")
                personalizavel = c2.checkbox("Selo Personalizável", value=atual["personalizavel"] == "Sim",
                                             key=chave("pers"))

            with st.container(border=True):
                st.markdown("**Textos do site**")
                descricao = st.text_area("Descrição curta", value=atual["descricao"], height=90,
                                         key=chave("desc"),
                                         placeholder="Ex.: Ursinho com textura de tricô e gorro de Papai Noel...")
                c1, c2 = st.columns(2)
                detalhes = c1.text_area("Detalhes (um por linha)", value="\n".join(_linhas(atual["detalhes"])),
                                        height=130, key=chave("det"),
                                        placeholder="Impressão 3D multicor\nMaterial: PLA")
                cores = c2.text_area("Opções de cor (uma por linha)", value="\n".join(_linhas(atual["cores"])),
                                     height=130, key=chave("cores"),
                                     help="O cliente escolhe a cor no site. Deixe vazio para não mostrar a escolha.")

        # ---------------- Coluna da direita: preço e foto ----------------
        with direita:
            with st.container(border=True):
                st.markdown("**Preço no site**")
                preco_cadastro = float(produto["preco_venda"])
                preco_modo = st.radio("Como mostrar o preço", banco.PRECO_MODOS,
                                      index=banco.PRECO_MODOS.index(atual["preco_modo"])
                                      if atual["preco_modo"] in banco.PRECO_MODOS else 0,
                                      key=chave("modo"))
                preco_site = float(atual["preco_site"] or 0)
                if preco_modo == "Preço de venda direta":
                    if preco_cadastro > 0:
                        st.metric("Preço exibido", f"R$ {banco.br(preco_cadastro, 2)}")
                        st.caption("Vem do cadastro em Produtos. Se mudar lá, muda no site.")
                    else:
                        st.warning("Este produto ainda não tem preço de venda em Produtos. "
                                   "Enquanto isso, o site mostra 'Sob consulta'.")
                elif preco_modo == "Outro preço":
                    preco_site = st.number_input("Preço no site (R$)", min_value=0.0, step=0.50, format="%.2f",
                                                 value=preco_site if preco_site > 0 else preco_cadastro,
                                                 key=chave("preco"))
                    if preco_cadastro > 0:
                        st.caption(f"Preço de venda direta no cadastro: R$ {banco.br(preco_cadastro, 2)}.")
                else:
                    st.caption("O site mostra 'Sob consulta' e o valor é passado no WhatsApp.")

            with st.container(border=True):
                st.markdown("**Fotos no site**")
                fotos_anuncio = banco.fotos_do_produto(codigo)
                if not fotos_anuncio.empty:
                    colunas = st.columns(3)
                    for i, f in enumerate(fotos_anuncio.itertuples()):
                        if str(f.miniatura).startswith("data:image"):
                            colunas[i % 3].image(banco.imagem_em_bytes(f.miniatura), width="stretch",
                                                 caption="Capa" if f.capa == "Sim" else None)
                    st.caption(f"{len(fotos_anuncio)} foto(s) de anúncio, a capa primeiro. Para adicionar, "
                               "remover ou trocar a capa, use Cadastros > Produtos > Editar produto.")
                else:
                    foto_sistema = fotos.get(codigo)
                    if foto_sistema:
                        st.image(banco.imagem_em_bytes(foto_sistema), width=160)
                        st.caption("Imagem cadastrada em Produtos (usada se o campo abaixo ficar vazio).")
                    else:
                        st.caption("Este produto ainda não tem fotos de anúncio. Envie em "
                                   "Cadastros > Produtos.")
                imagem = st.text_input("Foto alternativa (opcional)", value=atual["imagem"], key=chave("img"),
                                       placeholder="ursinho-natalino.jpg  ou  https://...",
                                       help="Só é usada se o produto não tiver fotos de anúncio. Nome do "
                                            "arquivo na pasta img/produtos do site, ou um link de imagem.")

        if st.button("Salvar e atualizar o site", type="primary", key=chave("salvar")):
            if not nome_site.strip():
                st.error("Informe o nome do produto no site.")
            elif publicar and not categorias:
                st.error("Escolha pelo menos uma categoria para o produto aparecer nos filtros do site.")
            else:
                banco.registrar_categorias_site(categorias)   # categoria nova fica para os próximos produtos
                banco.salvar_config_site(codigo, {
                    "publicar": "Sim" if publicar else "Não", "nome_site": nome_site.strip(),
                    "categorias": ";".join(c.strip() for c in categorias), "preco_modo": preco_modo,
                    "preco_site": round(preco_site, 2) if preco_modo == "Outro preço" else 0.0,
                    "descricao": descricao.strip(), "detalhes": detalhes.strip(), "cores": cores.strip(),
                    "imagem": imagem.strip(), "destaque": "Sim" if destaque else "Não",
                    "personalizavel": "Sim" if personalizavel else "Não",
                })
                situacao = "publicado no site" if publicar else "fora do site"
                banco.avisar_e_recarregar(f"{codigo} — {nome_site.strip()} salvo ({situacao}). "
                                          "Catálogo do site atualizado.")

# =====================================================================
# ABA 2 — CATÁLOGO PUBLICADO
# =====================================================================
with aba_catalogo:
    if catalogo.empty:
        st.info("Nenhum produto publicado ainda. Use a aba Configurar produto e ligue "
                "'Mostrar este produto no site'.")
    else:
        tabela = catalogo.copy()
        # Miniatura para a prévia (só as imagens guardadas no sistema aparecem aqui)
        tabela["foto"] = tabela["imagem"].where(tabela["imagem"].str.startswith(("data:", "http")), None)
        tabela["preco_txt"] = tabela["preco"].apply(
            lambda v: f"R$ {banco.br(float(v), 2)}" if v else "Sob consulta")
        def _origem(linha):
            qtd = len([f for f in str(linha["fotos"]).split("|") if f.strip()])
            if qtd:
                return f"{qtd} foto(s) de anúncio"
            v = linha["imagem"]
            return "Sem foto" if not v else "Miniatura do sistema" if v.startswith("data:") else "Arquivo/link"
        tabela["foto_origem"] = tabela.apply(_origem, axis=1)
        st.dataframe(
            tabela[["foto", "codigo", "nome", "categorias", "preco_txt", "destaque",
                    "personalizavel", "foto_origem"]],
            hide_index=True, width="stretch", row_height=60,
            column_config={
                "foto": st.column_config.ImageColumn("Imagem", width="small"),
                "codigo": "Código", "nome": "Nome no site", "categorias": "Categorias",
                "preco_txt": "Preço no site", "destaque": "Destaque", "personalizavel": "Personalizável",
                "foto_origem": "Foto",
            })

    c1, c2 = st.columns([1, 1])
    if c1.button("Atualizar catálogo agora", key="site_atualizar",
                 help="Use depois de mudar preços em Produtos ou ativar/inativar produtos."):
        banco.gerar_catalogo_site()
        banco.avisar_e_recarregar("Catálogo do site atualizado.")
    c2.download_button("Baixar catálogo (.csv)", catalogo.to_csv(index=False).encode("utf-8"),
                       file_name="catalogo_site.csv", mime="text/csv", key="site_baixar",
                       help="Cópia do que o site lê. Útil para conferir ou testar.")

    with st.expander("Como ligar este catálogo ao site (fazer uma vez)"):
        st.markdown("""
1. Abra a planilha do sistema no Google Sheets.
2. **Arquivo > Compartilhar > Publicar na Web**.
3. Em **Link**, escolha a aba **catalogo_site** e o formato **Valores separados por vírgula (.csv)** > **Publicar**.
4. Copie o link e cole no site, em `js/config.js`, no campo `planilhaCSV`.
5. Publique o site no Netlify de novo (só desta vez).

Publique **somente a aba catalogo_site**. As outras abas têm custos e clientes e não devem ficar públicas.
Depois de ligado, o Google pode levar alguns minutos para mostrar as mudanças no site.
""")
