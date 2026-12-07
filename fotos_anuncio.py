"""
fotos_anuncio.py — FOTOS DE ANÚNCIO dos produtos.

Como funciona:
  - As fotos originais vão para o Google Drive do Willians, numa pasta com o NOME EXATO do produto
    dentro de "10_Sistema_e_Site". Quem faz isso é a "ponte" em Google Apps Script
    (arquivo apps_script/fotos_drive.gs), que roda na conta do Willians.
    Motivo: a conta de serviço do sistema não tem espaço próprio no Drive para guardar arquivos.
  - Na planilha (aba "produto_fotos") ficam: o ID do arquivo no Drive, o link usado pelo site,
    uma miniatura leve (para mostrar no sistema sem depender do Drive) e qual é a CAPA.
  - A miniatura da capa também vira a imagem do produto nas listas do sistema.
  - Toda alteração atualiza o catálogo do site (aba catalogo_site).

Segredos usados (Streamlit > Settings > Secrets):
  fotos_url   = URL do app da Web do Apps Script (termina em /exec)
  fotos_chave = CHAVE mostrada ao rodar a função "configurar" no Apps Script

Modo teste (sem planilha do Google): as fotos ficam só como miniatura na pasta "dados",
para testar no computador.
"""

import base64
import io

import streamlit as st

import banco

TIPOS_ACEITOS = ["jpg", "jpeg", "png", "webp"]
LIMITE_MINIATURA = 24000          # tamanho máximo da miniatura guardada na planilha (caracteres)
LADO_MINIATURA = 360              # miniatura com até 360 px no maior lado
LIMITE_ORIGINAL = 12 * 1024 * 1024  # fotos acima de 12 MB são reduzidas antes de ir ao Drive


# =====================================================================
# 1. CONFIGURAÇÃO DA PONTE COM O DRIVE
# =====================================================================

def _segredo(nome):
    try:
        return str(st.secrets.get(nome, "")).strip().strip('"').strip("'").strip()
    except Exception:
        return ""   # sem arquivo de segredos (modo teste)


def drive_configurado():
    """True quando o URL e a chave da ponte do Drive estão nos Secrets."""
    return bool(_segredo("fotos_url")) and bool(_segredo("fotos_chave"))


def pode_enviar():
    """Pode enviar fotos? Com a planilha do Google, só com o Drive configurado
    (para as fotos originais não se perderem). No modo teste, sempre (só miniaturas)."""
    return drive_configurado() or not banco.usando_google_sheets()


def _chamar(acao, **dados):
    """Envia um pedido para a ponte do Apps Script e devolve a resposta (dicionário)."""
    import requests

    resposta = requests.post(_segredo("fotos_url"), json={"acao": acao, "chave": _segredo("fotos_chave"), **dados},
                             timeout=180)
    try:
        conteudo = resposta.json()
    except ValueError:
        raise RuntimeError("A ponte do Drive não respondeu como esperado. Confira o fotos_url nos Secrets "
                           "e se a implantação está como 'Qualquer pessoa'.")
    if not conteudo.get("ok"):
        raise RuntimeError(f"Drive: {conteudo.get('erro', 'erro desconhecido')}")
    return conteudo


def testar_drive():
    """Testa a ligação com o Drive. Devolve (ok, mensagem)."""
    if not drive_configurado():
        return False, "Ponte do Drive ainda não configurada (fotos_url e fotos_chave nos Secrets)."
    try:
        resposta = _chamar("testar")
        return True, f"Ligação com o Drive funcionando. Pasta principal: {resposta.get('pasta')}."
    except Exception as erro:
        return False, f"Falha na ligação com o Drive: {erro}"


# =====================================================================
# 2. PREPARO DAS IMAGENS
# =====================================================================

def _preparar_original(conteudo, nome):
    """Devolve (bytes, tipo MIME, extensão). Fotos muito grandes são reduzidas para 2400 px (JPEG)."""
    from PIL import Image, ImageOps

    extensao = nome.rsplit(".", 1)[-1].lower() if "." in nome else "jpg"
    extensao = "jpg" if extensao == "jpeg" else extensao
    tipos = {"jpg": "image/jpeg", "png": "image/png", "webp": "image/webp"}
    if len(conteudo) <= LIMITE_ORIGINAL and extensao in tipos:
        return conteudo, tipos[extensao], extensao

    imagem = ImageOps.exif_transpose(Image.open(io.BytesIO(conteudo))).convert("RGB")
    imagem.thumbnail((2400, 2400))
    buffer = io.BytesIO()
    imagem.save(buffer, format="JPEG", quality=90, optimize=True)
    return buffer.getvalue(), "image/jpeg", "jpg"


def _miniatura(conteudo):
    """Miniatura leve (texto data:image...) para mostrar no sistema."""
    return banco.preparar_imagem(io.BytesIO(conteudo), lado_max=LADO_MINIATURA, limite=LIMITE_MINIATURA)


def link_drive(arquivo_id):
    """Link direto da foto no Drive, entregue com até 1200 px (bom para o site e leve para o celular)."""
    return f"https://lh3.googleusercontent.com/d/{arquivo_id}=w1200"


# =====================================================================
# 3. OPERAÇÕES (enviar, remover, capa, renomear pasta)
# =====================================================================

def enviar_fotos(codigo, nome_produto, arquivos, ao_avancar=None):
    """Envia as fotos para o Drive (pasta com o nome do produto) e registra na planilha.
    Devolve a lista de IDs, na mesma ordem dos arquivos (para escolher a capa depois).
    'ao_avancar(i, total)' é chamado a cada foto (para a barra de progresso)."""
    existentes = banco.fotos_do_produto(codigo)
    proxima = int(existentes["ordem"].max()) + 1 if not existentes.empty else 1
    data = banco.agora_dt().strftime("%Y-%m-%d")
    ids = []

    for i, arquivo in enumerate(arquivos):
        conteudo = arquivo.getvalue()
        original, tipo, extensao = _preparar_original(conteudo, arquivo.name)
        # Padrão de nomes da WT3D: AAAA-MM-DD_Descricao-curta_vNN.ext
        nome_arquivo = f"{data}_{codigo}_Foto-anuncio_{proxima:02d}.{extensao}"

        if drive_configurado():
            resposta = _chamar("enviar", produto=nome_produto, nome=nome_arquivo, tipo=tipo,
                               conteudo=base64.b64encode(original).decode())
            arquivo_id, url = resposta["id"], link_drive(resposta["id"])
        else:   # modo teste: sem Drive, guarda só a miniatura
            arquivo_id, url = f"local-{codigo}-{proxima:02d}", ""

        banco.adicionar("produto_fotos", {
            "codigo_produto": codigo, "arquivo_id": arquivo_id, "arquivo_nome": nome_arquivo, "url": url,
            "miniatura": _miniatura(conteudo), "capa": "Não", "ordem": proxima, "enviado_em": banco.agora(),
        })
        ids.append(arquivo_id)
        proxima += 1
        if ao_avancar:
            ao_avancar(i + 1, len(arquivos))
    return ids


def remover_fotos(codigo, arquivo_ids):
    """Tira as fotos do produto. No Drive, elas vão para a lixeira (recuperáveis por 30 dias)."""
    if not arquivo_ids:
        return
    if drive_configurado():
        for arquivo_id in arquivo_ids:
            if not str(arquivo_id).startswith("local-"):
                try:
                    _chamar("excluir", arquivo_id=arquivo_id)
                except Exception:
                    pass   # se o arquivo já foi apagado no Drive, segue em frente
    fotos = banco.ler("produto_fotos")
    manter = ~((fotos["codigo_produto"] == codigo) & (fotos["arquivo_id"].isin(arquivo_ids)))
    banco.salvar_tudo("produto_fotos", fotos[manter])


def definir_capa(codigo, arquivo_id=None):
    """Marca a foto de capa. Sem escolha (ou se a escolhida não existe mais), a capa atual continua;
    sem capa, a primeira foto vira capa. A miniatura da capa vira a imagem do produto no sistema."""
    fotos = banco.ler("produto_fotos")
    do_produto = fotos["codigo_produto"] == codigo
    if not do_produto.any():
        return
    ids = fotos.loc[do_produto, "arquivo_id"].tolist()
    if arquivo_id not in ids:
        atual = fotos.loc[do_produto & (fotos["capa"] == "Sim"), "arquivo_id"].tolist()
        ordem = fotos.loc[do_produto].sort_values("ordem")["arquivo_id"].tolist()
        arquivo_id = atual[0] if atual else ordem[0]

    fotos.loc[do_produto, "capa"] = "Não"
    fotos.loc[do_produto & (fotos["arquivo_id"] == arquivo_id), "capa"] = "Sim"
    banco.salvar_tudo("produto_fotos", fotos)

    miniatura = fotos.loc[do_produto & (fotos["arquivo_id"] == arquivo_id), "miniatura"].iloc[0]
    if str(miniatura).startswith("data:image"):
        banco.gravar_imagem_texto(codigo, miniatura)


def renomear_pasta(nome_antigo, nome_novo):
    """O produto mudou de nome: a pasta do Drive acompanha."""
    if drive_configurado() and nome_antigo and nome_novo and nome_antigo != nome_novo:
        _chamar("renomear_pasta", nome_antigo=nome_antigo, nome_novo=nome_novo)


def aplicar_alteracoes(codigo, nome_produto, pedido, nome_antigo=""):
    """Aplica tudo o que foi pedido no formulário do produto, na ordem certa:
    renomear a pasta, remover fotos, enviar as novas e definir a capa.
    'pedido' = {"novas": [arquivos], "remover": [ids], "capa": ("atual", id) | ("nova", posição na lista de novas)}
    Devolve uma mensagem de erro (ou None se deu tudo certo)."""
    try:
        renomear_pasta(nome_antigo, nome_produto)
        remover_fotos(codigo, pedido.get("remover", []))
        ids_novos = []
        if pedido.get("novas"):
            barra = st.progress(0.0, text="Enviando fotos para o Drive...")
            ids_novos = enviar_fotos(codigo, nome_produto, pedido["novas"],
                                     lambda i, total: barra.progress(i / total, text=f"Foto {i} de {total} enviada"))
        tipo, valor = pedido.get("capa") or (None, None)
        if tipo == "nova":
            valor = ids_novos[valor] if valor is not None and valor < len(ids_novos) else None
        definir_capa(codigo, valor)
        if banco.fotos_do_produto(codigo).empty and pedido.get("remover"):
            banco.remover_imagem(codigo)   # tirou todas as fotos: o produto fica sem imagem
    except Exception as erro:
        return f"O produto foi salvo, mas houve um problema com as fotos: {erro}"
    return None
