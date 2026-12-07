/* =====================================================================
   WT3D — PONTE DE FOTOS PARA O GOOGLE DRIVE (Google Apps Script)
   ---------------------------------------------------------------------
   Este código roda NA SUA CONTA do Google (não no Streamlit).
   O Sistema da Loja envia as fotos de anúncio para cá e este script:
     1. procura a pasta "10_Sistema_e_Site" no seu Drive;
     2. cria (ou reaproveita) uma subpasta com o NOME EXATO do produto;
     3. salva a foto nessa subpasta (o arquivo fica no seu nome);
     4. libera a foto para "qualquer pessoa com o link ver" (o site precisa disso);
     5. devolve ao sistema o ID e o link da foto.

   Como instalar (uma vez só) — veja o passo a passo no LEIA-ME.md do sistema:
     a) script.google.com > Novo projeto > apague tudo e cole este código > Salvar;
     b) escolha a função "configurar" no topo e clique em Executar (autorize o acesso);
     c) copie a CHAVE que aparece no "Registro de execução";
     d) Implantar > Nova implantação > tipo "App da Web" >
        Executar como: Eu | Quem pode acessar: Qualquer pessoa > Implantar;
     e) copie o URL do app da Web;
     f) cole URL e CHAVE nos Secrets do Streamlit (fotos_url e fotos_chave).
   ===================================================================== */

// Nome da pasta principal no seu Drive (onde ficam as pastas dos produtos)
const NOME_PASTA_PRINCIPAL = "10_Sistema_e_Site";


/* ---------- Rode UMA VEZ pelo editor: cria a chave secreta e pede a autorização ---------- */
function configurar() {
  const propriedades = PropertiesService.getScriptProperties();
  let chave = propriedades.getProperty("CHAVE");
  if (!chave) {
    // Chave aleatória e longa: só quem tem a chave consegue enviar fotos para o seu Drive
    chave = Utilities.getUuid().replace(/-/g, "") + Utilities.getUuid().replace(/-/g, "");
    propriedades.setProperty("CHAVE", chave);
  }
  const pasta = pastaPrincipal();   // confirma que a pasta existe (e força a autorização do Drive)
  Logger.log("Pasta principal encontrada: " + pasta.getName());
  Logger.log("CHAVE (copie para o Streamlit, campo fotos_chave): " + chave);
}


/* ---------- Recebe os pedidos do Sistema da Loja ---------- */
function doPost(e) {
  try {
    const dados = JSON.parse(e.postData.contents);
    const chave = PropertiesService.getScriptProperties().getProperty("CHAVE");
    if (!chave || dados.chave !== chave) {
      return resposta({ ok: false, erro: "Chave inválida." });
    }

    switch (dados.acao) {
      case "testar":
        return resposta({ ok: true, pasta: pastaPrincipal().getName() });

      case "enviar": {
        const pasta = pastaDoProduto(dados.produto, true);
        const blob = Utilities.newBlob(Utilities.base64Decode(dados.conteudo), dados.tipo, dados.nome);
        const arquivo = pasta.createFile(blob);
        arquivo.setSharing(DriveApp.Access.ANYONE_WITH_LINK, DriveApp.Permission.VIEW);
        return resposta({ ok: true, id: arquivo.getId(), pasta_id: pasta.getId() });
      }

      case "excluir":
        // Vai para a LIXEIRA do Drive (dá para recuperar por 30 dias)
        DriveApp.getFileById(dados.arquivo_id).setTrashed(true);
        return resposta({ ok: true });

      case "renomear_pasta": {
        // Produto mudou de nome: a pasta acompanha (se a pasta com o nome novo ainda não existir)
        const antiga = pastaDoProduto(dados.nome_antigo, false);
        const nova = pastaDoProduto(dados.nome_novo, false);
        if (antiga && !nova) antiga.setName(dados.nome_novo);
        return resposta({ ok: true, renomeada: !!(antiga && !nova) });
      }

      default:
        return resposta({ ok: false, erro: "Ação desconhecida: " + dados.acao });
    }
  } catch (erro) {
    return resposta({ ok: false, erro: String(erro) });
  }
}


/* ---------- Funções de apoio ---------- */

// Pasta "10_Sistema_e_Site" do seu Drive
function pastaPrincipal() {
  const pastas = DriveApp.getFoldersByName(NOME_PASTA_PRINCIPAL);
  if (!pastas.hasNext()) throw new Error("Pasta '" + NOME_PASTA_PRINCIPAL + "' não encontrada no Drive.");
  return pastas.next();
}

// Subpasta com o nome exato do produto (cria se "criar" for verdadeiro)
function pastaDoProduto(nome, criar) {
  const principal = pastaPrincipal();
  const achadas = principal.getFoldersByName(nome);
  if (achadas.hasNext()) return achadas.next();
  return criar ? principal.createFolder(nome) : null;
}

// Resposta em JSON para o sistema
function resposta(objeto) {
  return ContentService.createTextOutput(JSON.stringify(objeto)).setMimeType(ContentService.MimeType.JSON);
}
