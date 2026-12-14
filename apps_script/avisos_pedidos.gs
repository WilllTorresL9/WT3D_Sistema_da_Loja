/* =====================================================================
   WT3D — AVISO DE VENDA NOVA DO SITE (Google Apps Script)
   ---------------------------------------------------------------------
   Este código roda NA SUA CONTA do Google, sozinho, mesmo com o Sistema
   da Loja fechado (o Streamlit "dorme" quando ninguém está usando).

   O que ele faz, a cada poucos minutos:
     1. abre a planilha do sistema e lê a aba privada "pedidos_site";
     2. procura pedidos com pagamento APROVADO que ainda não foram avisados;
     3. manda uma mensagem para o WhatsApp da loja (serviço gratuito CallMeBot)
        e um e-mail de reserva;
     4. guarda o número do pedido para não avisar duas vezes.

   Privacidade (LGPD): a mensagem leva só o número do pedido, o primeiro nome
   do cliente, os itens, o total e o tipo de entrega. NUNCA leva CPF, telefone
   ou endereço — esses dados ficam só na planilha e no sistema.

   Este script só LÊ a planilha: não muda nenhuma célula da aba pedidos_site.

   Como instalar (uma vez só) — passo a passo no LEIA-ME.md do sistema:
     a) script.google.com > Novo projeto "WT3D Avisos" > cole este código > Salvar;
     b) preencha o bloco CONFIGURAÇÃO logo abaixo (planilha, número, e-mail);
     c) Configurações do projeto (engrenagem) > Propriedades do script >
        adicionar CALLMEBOT_APIKEY = a chave que o CallMeBot mandou no WhatsApp;
     d) escolha a função "instalar" no topo e clique em Executar (autorize);
     e) escolha "testarAviso" e Executar: deve chegar uma mensagem de teste.
   ===================================================================== */


/* ---------- CONFIGURAÇÃO (preencha na sua cópia do script) ---------- */
const CONFIG = {
  // ID da planilha WT3D_Sistema_da_Loja (o trecho do link entre /d/ e /edit)
  PLANILHA_ID: "",
  // WhatsApp que recebe o aviso: + 55 + DDD + número (o mesmo que ativou o CallMeBot)
  WHATSAPP: "+5511975690073",
  // E-mail de reserva (deixe "" para não mandar e-mail)
  EMAIL: "wt3dbr@gmail.com",
  // De quantos em quantos minutos olhar a planilha (1, 5, 10, 15 ou 30)
  MINUTOS: 5,
  // Endereço da tela Pedidos do site (vai no fim da mensagem)
  LINK_SISTEMA: "https://wt3d-sistema-da-loja.streamlit.app/pedidos_site",
};

const NOME_ABA = "pedidos_site";
const MAX_GUARDADOS = 500;   // quantos números de pedido avisados ficam guardados


/* ---------- Rode UMA VEZ: marca os pedidos antigos como avisados e liga o relógio ---------- */
function instalar() {
  // 1) Liga a verificação automática (apaga a antiga, se houver, para não duplicar)
  ScriptApp.getProjectTriggers()
    .filter(function (g) { return g.getHandlerFunction() === "verificarPedidos"; })
    .forEach(function (g) { ScriptApp.deleteTrigger(g); });
  ScriptApp.newTrigger("verificarPedidos").timeBased().everyMinutes(CONFIG.MINUTOS).create();

  // 2) Pedidos que já existem hoje não geram aviso (só os que entrarem daqui para frente)
  const pedidos = lerPedidos();
  const ids = pedidos.filter(pago).map(function (p) { return p.pedido_id; });
  guardarAvisados(ids);

  Logger.log("Aviso instalado: a planilha será verificada a cada " + CONFIG.MINUTOS + " minuto(s).");
  Logger.log("Pedidos pagos que já existiam (sem aviso): " + ids.length);
  Logger.log("WhatsApp: " + (apikey() ? "chave do CallMeBot encontrada" : "SEM chave do CallMeBot (só e-mail)"));
}


/* ---------- Rode quando quiser: manda uma mensagem de teste ---------- */
function testarAviso() {
  const texto = "*WT3D — teste de aviso*\nSe você recebeu esta mensagem, o aviso de vendas do site está funcionando.";
  const zap = enviarWhatsApp(texto);
  const mail = enviarEmail("WT3D — teste de aviso de vendas", texto.replace(/\*/g, ""));
  Logger.log("WhatsApp: " + (zap ? "enviado" : "não enviado") + " · E-mail: " + (mail ? "enviado" : "não enviado"));
}


/* ---------- Para desligar os avisos ---------- */
function desinstalar() {
  ScriptApp.getProjectTriggers().forEach(function (g) { ScriptApp.deleteTrigger(g); });
  Logger.log("Avisos desligados.");
}


/* ---------- Roda sozinho a cada poucos minutos ---------- */
function verificarPedidos() {
  // Trava: se uma verificação ainda estiver rodando, esta espera ou desiste (evita aviso duplicado)
  const trava = LockService.getScriptLock();
  if (!trava.tryLock(20000)) return;
  try {
    const avisados = lerAvisados();
    const novos = lerPedidos().filter(function (p) {
      return pago(p) && avisados.indexOf(p.pedido_id) === -1;
    });
    novos.forEach(function (p) {
      const texto = montarMensagem(p);
      const zap = enviarWhatsApp(texto);
      const mail = enviarEmail("WT3D — Nova venda no site: pedido " + p.pedido_id, texto.replace(/\*/g, ""));
      // Só marca como avisado se pelo menos um aviso saiu; senão tenta de novo na próxima vez
      if (zap || mail) {
        avisados.push(p.pedido_id);
        guardarAvisados(avisados);
      }
      Utilities.sleep(1500);   // pausa entre mensagens (o CallMeBot não gosta de rajadas)
    });
  } finally {
    trava.releaseLock();
  }
}


/* =====================================================================
   Funções de apoio
   ===================================================================== */

// Lê a aba pedidos_site e devolve uma lista de pedidos {coluna: valor}
function lerPedidos() {
  if (!CONFIG.PLANILHA_ID) throw new Error("Preencha CONFIG.PLANILHA_ID com o ID da planilha.");
  const aba = SpreadsheetApp.openById(CONFIG.PLANILHA_ID).getSheetByName(NOME_ABA);
  if (!aba || aba.getLastRow() < 2) return [];
  const valores = aba.getDataRange().getValues();   // números chegam como número (sem vírgula/ponto trocados)
  const cabecalho = valores[0].map(function (c) { return String(c).trim(); });
  return valores.slice(1).map(function (linha) {
    const p = {};
    cabecalho.forEach(function (coluna, i) {
      const v = linha[i];
      p[coluna] = typeof v === "number" ? v : String(v === null || v === undefined ? "" : v).trim();
    });
    p.pedido_id = String(p.pedido_id || "").trim();
    return p;
  }).filter(function (p) { return p.pedido_id; });
}

// Venda confirmada = pagamento aprovado (Pix ou boleto ainda pendentes não geram aviso)
function pago(p) {
  return String(p.status_pagamento || "").toLowerCase() === "aprovado";
}

// Texto do aviso (WhatsApp aceita *negrito*)
function montarMensagem(p) {
  const nome = (p.cliente_nome || "").split(" ")[0] || "Cliente";
  const formas = { pix: "Pix", cartao: "Cartão", boleto: "Boleto", saldo: "Saldo Mercado Pago" };
  const forma = formas[String(p.forma_pagamento).toLowerCase()] || p.forma_pagamento;
  const retirada = String(p.entrega_tipo).toLowerCase() === "retirada";
  const entrega = retirada ? "Retirada com o vendedor (combinar pelo WhatsApp)"
                           : "Envio · " + (p.frete_servico || "frete") + " · " + p.cidade + "/" + p.uf;
  let linhas = [];
  try {
    linhas = JSON.parse(p.itens || "[]").map(function (i) {
      const variacao = [i.cor, i.tamanho].filter(function (v) { return v; }).join(" · ");
      return "• " + (i.qtd || 1) + "x " + (i.nome || i.codigo) + (variacao ? " (" + variacao + ")" : "");
    });
  } catch (erro) {
    linhas = [];
  }
  if (!linhas.length) linhas = ["• (itens: ver no sistema)"];
  return [
    "*WT3D — Nova venda no site*",
    "Pedido *" + p.pedido_id + "* · " + nome,
    linhas.join("\n"),
    "Total: *" + reais(p.total) + "* · " + forma,
    "Entrega: " + entrega,
    "",
    "Criar a ordem de produção: " + CONFIG.LINK_SISTEMA,
  ].join("\n");
}

// 120.5 (número) ou "120,50" (texto) -> "R$ 120,50"
function reais(valor) {
  let numero = valor;
  if (typeof valor !== "number") {
    const texto = String(valor || "0");
    // texto com vírgula = formato brasileiro (1.234,56); sem vírgula = ponto decimal (1234.56)
    numero = parseFloat(texto.indexOf(",") >= 0 ? texto.replace(/\./g, "").replace(",", ".") : texto) || 0;
  }
  const partes = numero.toFixed(2).split(".");
  return "R$ " + partes[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".") + "," + partes[1];
}

// Chave do CallMeBot (fica nas Propriedades do script, nunca no código)
function apikey() {
  return PropertiesService.getScriptProperties().getProperty("CALLMEBOT_APIKEY") || "";
}

// Manda a mensagem pelo CallMeBot. Devolve true se o serviço aceitou.
function enviarWhatsApp(texto) {
  if (!apikey() || !CONFIG.WHATSAPP) return false;
  const url = "https://api.callmebot.com/whatsapp.php?phone=" + encodeURIComponent(CONFIG.WHATSAPP)
            + "&apikey=" + encodeURIComponent(apikey()) + "&text=" + encodeURIComponent(texto);
  try {
    const resposta = UrlFetchApp.fetch(url, { muteHttpExceptions: true });
    const ok = resposta.getResponseCode() === 200 && !/error|apikey is invalid/i.test(resposta.getContentText());
    if (!ok) Logger.log("CallMeBot recusou: " + resposta.getResponseCode() + " " + resposta.getContentText().slice(0, 200));
    return ok;
  } catch (erro) {
    Logger.log("CallMeBot fora do ar: " + erro);
    return false;
  }
}

// E-mail de reserva (sai da sua conta do Google; cota gratuita de ~100 por dia)
function enviarEmail(assunto, texto) {
  if (!CONFIG.EMAIL) return false;
  try {
    MailApp.sendEmail(CONFIG.EMAIL, assunto, texto);
    return true;
  } catch (erro) {
    Logger.log("E-mail não enviado: " + erro);
    return false;
  }
}

// Lista dos pedidos já avisados (guardada nas Propriedades do script)
function lerAvisados() {
  try {
    return JSON.parse(PropertiesService.getScriptProperties().getProperty("AVISADOS") || "[]");
  } catch (erro) {
    return [];
  }
}

function guardarAvisados(lista) {
  PropertiesService.getScriptProperties().setProperty("AVISADOS", JSON.stringify(lista.slice(-MAX_GUARDADOS)));
}
