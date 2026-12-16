"""
app.py — Arquivo PRINCIPAL do Sistema da Loja WT3D.

É este arquivo que o Streamlit executa. Ele:
  1. configura a página (título, ícone da aba do navegador, largura);
  2. pede a senha de acesso (quando ela estiver definida nos segredos);
  3. aplica a identidade visual da marca e mostra o logo no menu;
  4. monta o menu lateral com as páginas do sistema.

Para rodar no computador:  streamlit run app.py
"""

import hmac
import importlib
import os
import sys

import streamlit as st


def _recarregar_modulos_alterados():
    """Recarrega os arquivos de apoio do sistema (banco.py, precificacao.py...) quando eles mudam.
    Motivo: ao publicar uma atualização no GitHub, o Streamlit Cloud executa as páginas novas, mas pode
    manter na memória a versão antiga desses arquivos (erro AttributeError: função nova "não existe").
    A ordem importa: banco primeiro, porque os outros dependem dele."""
    for nome in ("banco", "interface", "precificacao", "fotos_anuncio"):
        modulo = sys.modules.get(nome)
        arquivo = getattr(modulo, "__file__", None)
        if not arquivo or not os.path.exists(arquivo):
            continue
        data_arquivo = os.path.getmtime(arquivo)
        # Versão na memória sem marca (carregada antes desta proteção) ou com data diferente: recarrega
        if getattr(modulo, "_wt3d_data_arquivo", None) != data_arquivo:
            modulo = importlib.reload(modulo)
            modulo._wt3d_data_arquivo = data_arquivo


import banco  # noqa: E402
import interface  # noqa: E402

_recarregar_modulos_alterados()

VERSAO = "1.0"                      # versão oficial de lançamento
DATA_LANCAMENTO = "07/12/2026"

# Arquivos do logo (pasta assets, copiados de 02_Identidade_Visual/Logo/PNG)
LOGO_MENU = "assets/WT3D_Logo_Horizontal_Negativo-Marinho.png"   # menu lateral (fundo marinho)
ICONE_MENU = "assets/WT3D_Icone_Negativo-Marinho.png"            # menu recolhido
ICONE_ABA = "assets/WT3D_Icone_Colorido.png"                     # ícone da aba do navegador
LOGO_ENTRADA = "assets/WT3D_Logo_Horizontal_Colorido.png"        # tela de acesso (fundo claro)

# 1. Configuração geral da página (tem que ser o primeiro comando do Streamlit)
st.set_page_config(page_title="WT3D | Sistema da Loja", page_icon=ICONE_ABA, layout="wide")
interface.aplicar_estilo()


# 2. Senha de acesso
def senha_definida():
    """A senha fica nos segredos (secrets.toml / Secrets do Streamlit Cloud), campo senha_acesso."""
    try:
        return bool(st.secrets.get("senha_acesso", ""))
    except Exception:
        return False


def tela_de_acesso():
    """Mostra a tela de entrada e só libera o sistema com a senha correta."""
    if st.session_state.get("autenticado"):
        return True
    _, meio, _ = st.columns([1, 1.2, 1])
    with meio:
        st.write("")
        st.write("")
        st.image(LOGO_ENTRADA, width="stretch")
        with st.form("form_acesso", border=True):
            st.markdown("**Sistema da Loja** · acesso restrito")
            senha = st.text_input("Senha", type="password")
            entrar = st.form_submit_button("Entrar", type="primary", width="stretch")
        if entrar:
            # hmac.compare_digest compara a senha de forma segura
            if hmac.compare_digest(senha, str(st.secrets["senha_acesso"])):
                st.session_state["autenticado"] = True
                st.rerun()
            st.error("Senha incorreta.")
        st.caption(f"Construindo camada por camada. · Versão {VERSAO}")
    return False


if senha_definida() and not tela_de_acesso():
    st.stop()

# 3. Logo no menu lateral
st.logo(LOGO_MENU, size="large", icon_image=ICONE_MENU)

# 4. Aviso de venda nova do site: conta os pedidos pagos que ainda não viraram ordem.
#    - O número aparece no menu ("Pedidos do site (2)").
#    - Com o sistema aberto, um vigia no menu lateral olha a planilha a cada minuto e, quando entra
#      venda nova, mostra um aviso no canto da tela (sem recarregar a página que você está usando).
#    O aviso por e-mail, com o sistema fechado, é feito pelo script apps_script/avisos_pedidos.gs.
def contar_aguardando():
    """Pedidos pagos e ainda 'novo' (0 se a planilha não responder — o resto do sistema segue)."""
    try:
        return len(banco.pedidos_aguardando())
    except Exception:
        return 0


def avisar_se_aumentou(quantidade):
    """Mostra o aviso no canto da tela quando o número de pedidos aguardando aumenta."""
    anterior = st.session_state.get("pedidos_aguardando_vistos")
    if anterior is not None and quantidade > anterior:
        st.toast(f"Nova venda no site: {quantidade} pedido(s) aguardando produção.",
                 icon=":material/shopping_bag:", duration="long")
    st.session_state["pedidos_aguardando_vistos"] = quantidade


@st.fragment(run_every="60s")
def vigia_de_pedidos():
    """Roda sozinho a cada 60 s enquanto o sistema está aberto (só este pedacinho do menu)."""
    banco.ler.clear("pedidos_site")   # relê só a aba de pedidos (as outras continuam na memória)
    quantidade = contar_aguardando()
    avisar_se_aumentou(quantidade)
    if quantidade:
        st.caption(f"Pedidos do site aguardando: {quantidade}")


aguardando = contar_aguardando()
avisar_se_aumentou(aguardando)
titulo_pedidos = f"Pedidos do site ({aguardando})" if aguardando else "Pedidos do site"

# 5. Menu lateral organizado em seções (ícones discretos do Google Material)
menu = st.navigation({
    "Operação": [
        st.Page("paginas/inicio.py", title="Início", icon=":material/dashboard:", default=True),
        st.Page("paginas/producao.py", title="Plano de Produção", icon=":material/event_note:"),
    ],
    "Cadastros": [
        st.Page("paginas/produtos.py", title="Produtos", icon=":material/inventory_2:"),
        st.Page("paginas/clientes.py", title="Clientes", icon=":material/group:"),
    ],
    "Estoque": [
        st.Page("paginas/estoque.py", title="Produtos acabados", icon=":material/warehouse:"),
        st.Page("paginas/filamentos.py", title="Filamentos", icon=":material/layers:"),
        st.Page("paginas/insumos.py", title="Insumos", icon=":material/package_2:"),
    ],
    "Loja virtual": [
        st.Page("paginas/site.py", title="Catálogo do site", icon=":material/storefront:"),
        st.Page("paginas/pedidos_site.py", title=titulo_pedidos, icon=":material/shopping_bag:",
                url_path="pedidos_site"),
    ],
    "Sistema": [
        st.Page("paginas/configuracoes.py", title="Configurações", icon=":material/settings:"),
    ],
})

# Rodapé do menu lateral
with st.sidebar:
    vigia_de_pedidos()
    if not banco.usando_google_sheets():
        st.info("Modo teste: os dados ficam na pasta `dados` do computador.",
                icon=":material/science:")
    if senha_definida() and st.button("Sair", icon=":material/logout:", type="tertiary"):
        st.session_state["autenticado"] = False
        st.rerun()
    st.caption(f"Construindo camada por camada.  \nVersão {VERSAO} · lançada em {DATA_LANCAMENTO}")

# 6. Abre a página escolhida no menu
menu.run()
