/* =====================================================================
   WT3D — AVISO POR E-MAIL DE VENDA NOVA DO SITE (Google Apps Script)
   ---------------------------------------------------------------------
   Este código roda NA SUA CONTA do Google, sozinho, mesmo com o Sistema
   da Loja fechado (o Streamlit "dorme" quando ninguém está usando).

   O que ele faz, a cada poucos minutos:
     1. abre a planilha do sistema e lê a aba privada "pedidos_site";
     2. procura pedidos com pagamento APROVADO que ainda não foram avisados;
     3. manda um e-mail "Nova venda no site" (sai da sua própria conta do Google);
     4. guarda o número do pedido para não avisar duas vezes.

   Privacidade (LGPD): o e-mail leva só o número do pedido, o primeiro nome
   do cliente, os itens, o total, a forma de pagamento e o tipo de entrega.
   NUNCA leva CPF, telefone ou endereço — esses dados ficam só na planilha
   e no sistema (tela Pedidos do site).

   Este script só LÊ a planilha: não muda nenhuma célula da aba pedidos_site.

   IMPORTANTE: instale numa conta COM Gmail (a da loja, wt3dbr@gmail.com). Numa conta
   Google sem Gmail (ex.: @hotmail.com) o e-mail aparece como "enviado", mas o Gmail
   descarta. A planilha precisa estar compartilhada com essa conta (Leitor basta).

   Como instalar (uma vez só) — passo a passo no LEIA-ME.md do sistema:
     a) script.google.com > Novo projeto "WT3D Avisos" > cole este código > Salvar;
     b) preencha o bloco CONFIGURAÇÃO logo abaixo (ID da planilha e e-mail);
     c) escolha a função "instalar" no topo e clique em Executar (autorize);
     d) escolha "testarAviso" e Executar: deve chegar um e-mail de teste.
   ===================================================================== */


/* ---------- CONFIGURAÇÃO (preencha na sua cópia do script) ---------- */
const CONFIG = {
  // ID da planilha WT3D_Sistema_da_Loja (o trecho do link entre /d/ e /edit)
  PLANILHA_ID: "",
  // Quem recebe o aviso. Para mais de um, separe por vírgula: "a@gmail.com,b@gmail.com"
  EMAIL: "wt3dbr@gmail.com",
  // De quantos em quantos minutos olhar a planilha (1, 5, 10, 15 ou 30)
  MINUTOS: 5,
  // Endereço da tela Pedidos do site (vai no fim do e-mail)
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
  const ids = lerPedidos().filter(pago).map(function (p) { return p.pedido_id; });
  guardarAvisados(ids);

  Logger.log("Aviso instalado: a planilha será verificada a cada " + CONFIG.MINUTOS + " minuto(s).");
  Logger.log("Pedidos pagos que já existiam (sem aviso): " + ids.length);
  Logger.log("Os avisos vão para: " + CONFIG.EMAIL);
}


/* ---------- Rode quando quiser: manda um e-mail de teste ---------- */
function testarAviso() {
  const ok = enviarEmail("WT3D — teste de aviso de vendas",
    "Se você recebeu este e-mail, o aviso de vendas do site está funcionando.\n\n" + CONFIG.LINK_SISTEMA);
  Logger.log("E-mail de teste: " + (ok ? "enviado para " + CONFIG.EMAIL : "não enviado (veja o erro acima)"));
}


/* ---------- Para desligar os avisos ---------- */
function desinstalar() {
  ScriptApp.getProjectTriggers().forEach(function (g) { ScriptApp.deleteTrigger(g); });
  Logger.log("Avisos desligados.");
}


/* ---------- Roda sozinho a cada poucos minutos ---------- */
function verificarPedidos() {
  // Trava: se uma verificação ainda estiver rodando, esta desiste (evita aviso duplicado)
  const trava = LockService.getScriptLock();
  if (!trava.tryLock(20000)) return;
  try {
    const avisados = lerAvisados();
    const novos = lerPedidos().filter(function (p) {
      return pago(p) && avisados.indexOf(p.pedido_id) === -1;
    });
    novos.forEach(function (p) {
      const ok = enviarEmail("WT3D — Nova venda no site: pedido " + p.pedido_id + " · " + reais(p.total),
                             montarMensagem(p));
      // Só marca como avisado se o e-mail saiu; senão tenta de novo na próxima verificação
      if (ok) {
        avisados.push(p.pedido_id);
        guardarAvisados(avisados);
      }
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

// Texto do e-mail
function montarMensagem(p) {
  const nome = (String(p.cliente_nome || "").split(" ")[0]) || "Cliente";
  const formas = { pix: "Pix", cartao: "Cartão", boleto: "Boleto", saldo: "Saldo Mercado Pago" };
  const forma = formas[String(p.forma_pagamento).toLowerCase()] || p.forma_pagamento;
  const retirada = String(p.entrega_tipo).toLowerCase() === "retirada";
  const entrega = retirada ? "Retirada com o vendedor (combinar com o cliente pelo WhatsApp)"
                           : "Envio · " + (p.frete_servico || "frete") + " · " + p.cidade + "/" + p.uf;
  let linhas = [];
  try {
    linhas = JSON.parse(p.itens || "[]").map(function (i) {
      const variacao = [i.cor, i.tamanho].filter(function (v) { return v; }).join(" · ");
      return "  - " + (i.qtd || 1) + "x " + (i.nome || i.codigo) + (variacao ? " (" + variacao + ")" : "");
    });
  } catch (erro) {
    linhas = [];
  }
  if (!linhas.length) linhas = ["  - (itens: ver no sistema)"];
  return [
    "Nova venda no site WT3D",
    "",
    "Pedido: " + p.pedido_id,
    "Cliente: " + nome,
    "Itens:",
    linhas.join("\n"),
    "Total: " + reais(p.total) + " · " + forma,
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

// Envia o e-mail pela sua conta do Google (cota gratuita de cerca de 100 e-mails por dia)
function enviarEmail(assunto, texto) {
  if (!CONFIG.EMAIL) return false;
  try {
    MailApp.sendEmail({ to: CONFIG.EMAIL, subject: assunto, body: texto, name: "WT3D Avisos" });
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
