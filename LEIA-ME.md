# WT3D — Sistema da Loja · Versão 1.0 (lançamento oficial · 07/12/2026)

> Pacote v05 = **Versão 1.0** do sistema: identidade visual oficial (paleta, fonte Outfit e logo),
> tela de acesso com senha e catálogo do site. Seção 10: o que falta para colocar em funcionamento.

Sistema interno da WT3D: produtos com precificação, estoque de produtos e de filamentos,
clientes, plano de produção com cronograma, configurações de custos e plataformas de venda e
**catálogo do site** (produtos e preços que aparecem na loja virtual).
Tecnologia: Streamlit + GitHub + Google Sheets.

---

## 1. O que o sistema faz

| Menu | Página | O que tem |
|---|---|---|
| Operação | **Início** | Indicadores da loja, estoque em alerta, filamentos em alerta e próximas impressões. |
| Operação | **Plano de Produção** | Cronograma (Gantt), fila de impressão, **edição completa das ordens** (produto, cliente, quantidade, prioridade, prazo, status, observação), nova ordem com cliente, sugestões de reposição e histórico. Ao concluir: peças entram no estoque e o filamento é baixado. |
| Cadastros | **Produtos** | Cadastro e edição com **fotos de anúncio** (várias fotos, escolha da capa, guardadas no Drive e enviadas ao site sozinhas) e **precificação automática** (custo item a item + preço sugerido em cada plataforma). Lista com foto, custo atual e margem real. |
| Cadastros | **Clientes** | Nome, sobrenome, local, telefone, CPF e e-mail (código automático C001…). Busca e edição. Clientes das compras do site são cadastrados sozinhos. |
| Estoque | **Produtos acabados** | Saldo, entradas e saídas, histórico. |
| Estoque | **Filamentos** | Cadastro de filamentos (preço do rolo → preço/kg), entradas em rolos ou gramas, consumo previsto da fila, alertas e histórico. |
| Estoque | **Insumos** | Embalagens, plástico-bolha, iluminação e outros materiais: cadastro (preço pago ÷ quantidade que veio = custo unitário), entradas e saídas, uso previsto da fila, alertas e histórico. O produto escolhe os insumos por peça; o custo entra no preço e a baixa é automática ao concluir a ordem. |
| Loja virtual | **Catálogo do site** | Escolhe quais produtos aparecem no site, com nome, **categorias (filtros do site)**, preço (venda direta, outro preço ou sob consulta), descrição, detalhes, cores, foto e selos. Ao salvar, atualiza a aba `catalogo_site`, que o site lê. |
| Loja virtual | **Pedidos do site** | Pedidos pagos no site (Mercado Pago): lista com filtro, detalhe (cliente, endereço, frete, itens, pagamento), **Criar ordem de produção** (uma por item, com cliente automático e opção de usar o estoque), código de rastreio e situação (pronto, enviado, retirado, cancelado). |
| Sistema | **Configurações** | Parâmetros de custo, custos fixos mensais e **plataformas de venda** (taxa fixa + comissão %). |

## 2. Precificação (modelo de custos WT3D)

**Custo da peça**

```
C = [ Σ(g × p_g) × (1 + perda)
      + h × (kWh × tarifa + depreciação + manutenção + fixo_h)
      + t_MO × valor_h ] × (1 + falhas)
    + Σ(quantidade por peça × custo unitário do insumo)
```

Insumos (embalagem, plástico-bolha, iluminação...) entram depois da reserva de falhas. Se o produto usa um
insumo da categoria **Embalagem**, a "Embalagem por pedido" das Configurações não entra no preço dele
(a embalagem já está no custo — não conta duas vezes).

| Item | De onde vem |
|---|---|
| g, h | Gramas de cada filamento e tempo de impressão do fatiador (cadastro do produto). Produto multicor: quantos filamentos forem usados, um por cor, somados |
| p_g | Preço/kg de cada filamento escolhido ÷ 1000 (ou o preço padrão das Configurações) |
| perda, falhas | Configurações (10% e 10% inicialmente) |
| kWh, tarifa | Configurações (0,1 kWh/h e R$ 1,00/kWh) |
| depreciação | Preço da impressora ÷ vida útil (R$ 3.800 ÷ 4.000 h = R$ 0,95/h) |
| manutenção | Configurações (R$ 0,50/h) |
| fixo_h | Soma dos custos fixos mensais ÷ horas de impressão esperadas no mês |
| t_MO, valor_h | Seu tempo de preparo + acabamento (produto) × valor da sua hora (R$ 30/h) |

**Preço ("de dentro para fora")**

```
Preço = (Custo + embalagem + taxa fixa da plataforma) ÷ (1 − comissão% − outras taxas% − margem%)
```

Assim, depois de pagar as taxas da plataforma, sobra exatamente a margem escolhida.
A Shopee cobra por faixa de preço, por isso tem uma linha por faixa em Configurações:
o sistema mostra a faixa em que o preço calculado se encaixa.

> Conferência: suporte de headset, 80 g, 4 h, 15 min, PLA R$ 100/kg, sem custos fixos → **R$ 24,75**
> (igual ao exemplo do modelo).

## 3. Arquivos

```
wt3d-sistema/
├── app.py                  ← arquivo principal (senha de acesso, logo, menu em seções, versão)
├── banco.py                ← leitura e gravação dos dados (Google Sheets ou modo teste)
├── precificacao.py         ← fórmulas de custo e preço
├── interface.py            ← visual: estilo da marca, cabeçalhos e o gráfico de Gantt
├── fotos_anuncio.py        ← fotos de anúncio: envio ao Drive, capa e remoção
├── apps_script/
│   ├── fotos_drive.gs      ← ponte de fotos (Google Apps Script — roda na sua conta do Google)
│   └── avisos_pedidos.gs   ← aviso por e-mail de venda nova do site (Apps Script)
├── ferramentas_windows/
│   ├── instalar_abrir_pasta_wt3d.ps1    ← instala o botão "Abrir pasta" no Windows (uma vez)
│   └── desinstalar_abrir_pasta_wt3d.ps1 ← desfaz o instalador
├── assets/                 ← logos oficiais (Horizontal e Ícone, Colorido e Negativo-Marinho)
├── static/                 ← fonte Outfit (arquivo da fonte + licença OFL)
├── paginas/
│   ├── inicio.py
│   ├── producao.py
│   ├── produtos.py
│   ├── clientes.py
│   ├── estoque.py
│   ├── filamentos.py
│   ├── insumos.py          ← Estoque de insumos (embalagem, plástico-bolha, iluminação...)
│   ├── site.py             ← Catálogo do site (novo na v04)
│   ├── pedidos_site.py     ← Pedidos do site (Mercado Pago)
│   └── configuracoes.py
├── requirements.txt
├── .gitignore
└── .streamlit/
    ├── config.toml          ← tema oficial: paleta WT3D, fonte Outfit, menu em azul-marinho
    └── secrets.toml.exemplo ← modelo da credencial do Google e da senha de acesso
```

Abas da planilha (criadas sozinhas): `produtos`, `movimentacoes`, `producao`, `imagens`, `filamentos`,
`mov_filamentos`, `categorias_site` (categorias do site criadas por você), `produto_filamentos` (filamentos de cada produto e de cada variação de cor), `produto_tamanhos` (variações de tamanho), `produto_fotos` (fotos de anúncio), `clientes`, `configuracoes`, `custos_fixos`, `plataformas`, `site`, `catalogo_site` e `pedidos_site` (privada — escrita pelo site).

**Fotos de anúncio:** em **Produtos** (cadastrar ou editar) você adiciona quantas fotos quiser, escolhe a
**foto de capa** e pode remover fotos. As fotos originais vão para o Google Drive, em
`10_Sistema_e_Site/<nome exato do produto>/` (se o produto mudar de nome, a pasta acompanha; foto removida vai
para a lixeira do Drive). Na planilha (aba `produto_fotos`) ficam o link de cada foto, uma miniatura leve e a
capa. A miniatura da capa vira a imagem do produto nas listas do sistema (aba `imagens`).

Por que uma "ponte" em Apps Script: a conta de serviço do sistema não tem espaço próprio no Drive para guardar
arquivos. A ponte roda na **sua** conta do Google, então as fotos ficam no seu nome, na sua pasta.

### Ligar as fotos ao Drive (fazer uma vez)
1. Acesse **script.google.com** com a conta dona da pasta WT3D (Willianstorrespfc@hotmail.com) > **Novo projeto**.
   Dê o nome **WT3D Fotos**.
2. Apague o conteúdo do editor, cole o código de `apps_script/fotos_drive.gs` e clique em **Salvar**.
3. No topo, escolha a função **configurar** e clique em **Executar**. Clique em *Revisar permissões*, escolha a
   sua conta e, no aviso "O Google não verificou este app", clique em *Avançado* > *Acessar WT3D Fotos* > *Permitir*
   (é o seu próprio script).
4. Em **Registro de execução**, copie a **CHAVE**.
5. **Implantar > Nova implantação** > engrenagem > **App da Web** · Executar como: **Eu** · Quem pode acessar:
   **Qualquer pessoa** > **Implantar**. Copie o **URL do app da Web** (termina em `/exec`).
6. No Streamlit Cloud: **Manage app > Settings > Secrets**, adicione no final e salve:
   ```
   fotos_url = "URL do app da Web"
   fotos_chave = "CHAVE copiada"
   ```
7. No sistema: **Configurações > Fotos (Google Drive) > Testar ligação com o Drive**.

Enquanto a ponte não estiver ligada, o envio de fotos fica bloqueado (para nenhuma foto original se perder).
No modo teste (computador, sem planilha) as fotos ficam só como miniatura.

## 4. Testar no computador (modo teste — sem Google Sheets)

1. Descompacte a pasta `wt3d-sistema` dentro da pasta `WT3D` do computador.
2. Abra o terminal dentro da pasta e instale as bibliotecas:
   ```
   pip install -r requirements.txt
   ```
3. Rode o sistema:
   ```
   streamlit run app.py
   ```
4. No menu lateral aparece o aviso **Modo teste** — os dados ficam na pasta `dados`.

## 5. Ligar no Google Sheets

1. Crie uma planilha vazia chamada **WT3D - Sistema da Loja**.
2. Compartilhe a planilha com o e-mail da conta de serviço (`...@....iam.gserviceaccount.com`) como **Editor**.
3. Na pasta `.streamlit`, copie `secrets.toml.exemplo`, renomeie para `secrets.toml` e preencha:
   `planilha_id` (já preenchido), `senha_acesso` e `gcp_json` (cole o conteúdo inteiro do arquivo
   .json da conta de serviço entre as três aspas).
4. Rode de novo `streamlit run app.py` — o aviso de modo teste some.

## 6. Publicar (GitHub + Streamlit Cloud)

1. Crie o repositório **wt3d-sistema** no GitHub (privado) e envie os arquivos.
2. No Streamlit Cloud: **Create app** → repositório → arquivo principal `app.py`.
3. Em **Advanced settings › Secrets**, cole o conteúdo do `secrets.toml`.
4. Com `senha_acesso` preenchida nos Secrets, o sistema abre na **tela de acesso** e só entra com a senha.
   Para mais segurança, deixe também o app **privado** em *Settings › Sharing*, se a sua conta permitir.

## 7. Catálogo do site (loja virtual)

O site da WT3D (Netlify) não tem preços escritos nele: ele lê a aba **`catalogo_site`** da planilha.

- **`site`** — configuração de cada produto na loja virtual (uso interno).
- **`catalogo_site`** — catálogo público, gerado sozinho pelo sistema. **Não edite à mão.**

Ele é atualizado quando você salva em **Catálogo do site**, quando salva um produto em **Produtos**
(o preço de venda direta pode ter mudado) e no botão **Atualizar catálogo agora**.

Entram no catálogo só os produtos **ativos** e com **Mostrar este produto no site** ligado.
Preço: *Preço de venda direta* (do cadastro), *Outro preço* (só para o site) ou *Sob consulta*.
Fotos: as **fotos de anúncio** do produto vão sozinhas (a capa no cartão; todas na janela do produto, coluna
`fotos`). Sem fotos de anúncio, vale a "Foto alternativa" do Catálogo do site ou a miniatura do produto.

**Ligar ao site (uma vez):** na planilha, *Arquivo > Compartilhar > Publicar na Web* → aba
**catalogo_site** → formato **.csv** → *Publicar*. Cole o link no `js/config.js` do site
(`planilhaCSV`) e publique o site no Netlify de novo. Publique **somente** essa aba.

As categorias do site ficam em `CATEGORIAS_SITE`, no `banco.py`. No cadastro também dá para digitar
uma categoria nova — ela vira filtro no site sozinha.

## 8. Roteiro de teste

1. **Configurações › Custos de produção:** confira os valores do modelo e clique em *Salvar parâmetros*.
   Em *Custos fixos mensais*, zere tudo (para comparar com o exemplo) e salve.
2. **Filamentos › Cadastrar:** PLA, cor Preto, rolo de R$ 100,00 com 1.000 g, estoque inicial 1 rolo.
   Na aba *Saldo* devem aparecer 1,00 kg e R$ 100,00/kg.
3. **Clientes:** cadastre "Maria Souza". Teste um telefone incompleto (o sistema deve recusar).
4. **Produtos › Cadastrar:** "Suporte de headset", filamento F001, 80 g, 4 h, 15 min.
   A composição deve somar **R$ 24,75**; a Shopee deve sugerir **R$ 62,50** (margem 30%, embalagem R$ 2,00).
   Anexe uma foto e salve.
5. **Produtos › Editar:** mude a margem para 50% → preço de venda direta R$ 53,50. Salve.
   Veja a foto e a margem real em *Lista de produtos*.
6. **Plano de Produção › Nova ordem:** 3 peças para Maria Souza.
7. **Fila de produção › Editar ordem:** mude para 5 peças, prioridade Alta, escreva uma observação, salve.
   Depois mude o status para **Concluído** e salve.
8. **Produtos acabados:** saldo 5. **Filamentos:** saída de 440 g (5 × 80 g × 1,10) → saldo 0,56 kg.
9. **Configurações › Plataformas:** altere a comissão de uma faixa da Shopee, salve e veja o preço
   mudar no cadastro do produto.
10. **Catálogo do site:** escolha o "Suporte de headset", ligue *Mostrar este produto no site*,
    marque a categoria *Geek*, deixe *Preço de venda direta* e salve. Na aba *Catálogo publicado*
    ele aparece com R$ 53,50 e a foto. Tente salvar outro produto publicado sem categoria (o sistema avisa).
11. **Produtos › Editar:** mude o preço do suporte e salve. Em *Catálogo do site*, o preço novo já aparece.

### Produtos multicor (vários filamentos)
No cadastro do produto, escolha a **quantidade de filamentos (cores)** — sem limite, inclusive os que você
troca no AMS durante a impressão — e informe, para cada um, o filamento e as **gramas por peça** que o Bambu Studio mostra (o consumo de cada
filamento já inclui a purga da troca de cor). O custo soma cada filamento pelo seu preço; ao concluir uma
ordem, **cada filamento** sai do seu estoque; a previsão de consumo da fila também é feita por filamento.
Produtos cadastrados antes desta versão (um filamento só) continuam funcionando sem recadastro.

### Categorias novas no Catálogo do site
No **Catálogo do site**, digite o nome de uma categoria nova no campo Categorias e tecle Enter. Ao salvar,
ela fica gravada na aba `categorias_site` e passa a aparecer na lista de **todos os produtos**, mesmo que
nenhum produto a use no momento. Para tirar uma categoria da lista, apague a linha dela nessa aba.

### Categorias novas
No campo **Categoria** do cadastro, escolha uma da lista ou **digite o nome de uma nova e tecle Enter**.
A categoria fica gravada no produto e passa a aparecer na lista para os próximos cadastros.

### Variações de cor
Abaixo da cor padrão, em **Variações de cor**, informe quantas cores a mais o produto tem. Cada variação
tem um nome (ex.: Vermelho) e seus próprios **filamentos e gramas por peça**, no mesmo formato da cor
padrão. Na **ordem de produção** você escolhe a cor: o custo, a previsão de consumo da fila, o aviso de
falta e a **baixa de filamento** ao concluir seguem os filamentos dessa cor.

### Variações de tamanho
Cada produto tem um **tamanho padrão** (campo "Tamanho padrão (medidas)"), usado quando o produto não
tem variação ou quando a ordem não escolhe um tamanho. Em **Variações de tamanho**, cada tamanho tem
nome, medidas, **consumo total (g)** e **tempo de impressão** do Bambu Studio (na cor padrão) e o
**preço de venda** (0 = usar o sugerido). Nas outras cores, as gramas de cada filamento são ajustadas na
mesma proporção (ex.: tamanho com 45 g sobre 20 g do padrão = 2,25 vezes o consumo de cada filamento).
A tabela **Custo e preço por variação** mostra o custo e o preço de cada combinação de cor e tamanho.
Na ordem de produção, o tamanho escolhido define o tempo no cronograma e o filamento baixado.

### Estoque por cor e tamanho
Em **Estoque › Produtos acabados**, a aba **Saldo por cor e tamanho** mostra quantas peças prontas existem
de cada combinação (e quantas estão na fila). A entrada de uma ordem concluída vai para a cor e o tamanho
da ordem. Em **Registrar entrada ou saída** você escolhe a cor e o tamanho; o sistema mostra o saldo dessa
variação e não deixa sair mais peças do que existem nela. O saldo por produto (primeira aba) é a soma de
todas as variações. Movimentações antigas, sem cor e tamanho, contam como cor padrão e tamanho padrão.
O estoque mínimo e as sugestões de reposição continuam por produto.

### Tamanhos no site
O catálogo do site leva a coluna `tamanhos` (ex.: `Padrão (8 cm)=34.90; Grande (12 cm)=49.90`): o
tamanho padrão com o preço do catálogo e cada variação com o seu preço. O site (v08 em diante) mostra o
campo Tamanho na página do produto e "a partir de" no cartão.

### Envio e Pedidos do site (Mercado Pago)
Contrato completo: documento do Projeto `claude/especificacao-sistema-vendas-site.md`.

- **Produtos › Envio:** peso embalado (g) e embalagem C × L × A (cm) do tamanho padrão, e de cada tamanho
  (0 = usa os do padrão). Sem esses dados o site não mostra o botão Comprar; a lista de produtos avisa
  "Sem dados de envio".
- **`catalogo_site`** ganhou `peso_g`, `embalagem_cm` (`15x10x8`) e `envio_tamanhos`
  (`Padrão (8 cm)=180|15x10x8; Grande (12 cm)=320|20x15x12`; `Rótulo=` quando faltam dados).
- **`pedidos_site`** é escrita pelo site quando o pagamento é confirmado. O sistema só muda
  `status_pedido`, `ordens`, `codigo_rastreio` e `atualizado_em`, célula por célula, e nunca regrava a aba.
  **Nunca publique essa aba na web** (tem CPF e endereço — LGPD).
- **Pedidos do site:** "Criar ordem de produção" só com pagamento aprovado. Se houver peças prontas da
  mesma cor e tamanho, você escolhe quantas saem do estoque (saída "Venda") e o resto vira ordem.
  Cancelar cancela as ordens ainda na fila; o estorno é feito no Mercado Pago. Pedido de retirada tem o
  botão "Abrir WhatsApp do cliente" para combinar dia e local.
- **Configurações › Plataformas:** "Mercado Pago (site) — Pix" (0,99%), "— Cartão de crédito" (4,98%, na
  hora; 4,49% em 14 dias e 3,99% em 30 dias, se mudar o prazo) e "— Boleto" (R$ 3,99). Sem mensalidade.

### Aviso de venda nova (e-mail e sistema)
- **No sistema (aberto):** o menu mostra "Pedidos do site (N)" e, a cada minuto, um vigia no menu lateral
  olha a planilha; quando entra venda paga, aparece o aviso "Nova venda no site" no canto da tela.
- **Com o sistema fechado:** o script `apps_script/avisos_pedidos.gs` roda na sua conta do Google a cada
  5 minutos e manda um **e-mail** "Nova venda no site" para wt3dbr@gmail.com (dá para pôr mais de um e-mail,
  separados por vírgula). Avisa só pagamento **aprovado** e só uma vez por pedido. O e-mail não leva CPF,
  telefone nem endereço. Ative as notificações do app do Gmail no celular para ver na hora.

Instalar (uma vez):
1. **Use uma conta com Gmail** (a da loja, wt3dbr@gmail.com). Numa conta Google sem Gmail (ex.: e-mail
   @hotmail.com) o e-mail sai como "enviado", mas o Gmail descarta (falha na verificação DMARC). Compartilhe a
   planilha com essa conta como **Leitor**. Depois: script.google.com (nessa conta) › Novo projeto › nome
   **WT3D Avisos** › apague tudo e cole o `avisos_pedidos.gs`.
2. No bloco `CONFIG`, preencha `PLANILHA_ID` (o trecho do link da planilha entre `/d/` e `/edit`) e confira
   o `EMAIL` › Salvar.
3. No topo do editor, escolha **instalar** › Executar › autorize (planilha, envio de e-mail e acionadores).
   Pedidos que já existem não geram aviso.
4. Escolha **testarAviso** › Executar: deve chegar o e-mail "WT3D — teste de aviso de vendas".
Para desligar: execute **desinstalar**. Para olhar a cada 1 minuto: mude `MINUTOS: 1` e execute instalar
de novo.

### Tela de produtos e apresentação do preço (16/12/2026)
- A tela usa a **largura toda** do monitor. No cadastro do produto, os campos ficam em menos linhas
  (Identificação numa linha; tempos, tamanho e estoque mínimo numa linha; Insumos ao lado do Envio e do
  Arquivo de impressão).
- O painel **de custo e preço fica fixo à direita** enquanto o formulário rola (rola sozinho por dentro,
  se precisar).
- **Preço de venda direta:** margem, sugerido/manual e três números — Custo da peça, Preço e Lucro (com %).
- **Para onde vai o preço:** escolha o canal (venda direta ou o preço sugerido de cada plataforma). Uma barra
  colorida e uma lista mostram quanto vai para Material (filamento + perda), Máquina (energia, depreciação,
  manutenção), Custos fixos, Mão de obra, Reserva para falhas, Insumos e embalagem, Lucro e Taxas da
  plataforma — em R$ e em % do preço, com o cálculo resumido embaixo de cada nome.
- Os detalhes continuam disponíveis em **Ver o cálculo item a item**, **Preço sugerido em cada plataforma** e
  **Custo e preço por variação**.

### Insumos (Estoque › Insumos)
- **Cadastrar insumo:** nome, categoria (Embalagem, Proteção (plástico-bolha), Iluminação, Fixação, Etiqueta e
  adesivo, Outros — ou digite uma nova), unidade (un, m, folha...), preço pago na compra e quantidade que veio.
  Custo unitário = preço ÷ quantidade (ex.: R$ 60 por 50 caixas = R$ 1,20 a caixa). Estoque inicial opcional.
- **Produtos › seção Insumos:** escolha os insumos e a quantidade **por peça** (vale para todas as cores e
  tamanhos). O custo aparece na tabela Custo da peça, linha a linha.
- **Ordem concluída:** a quantidade usada (por peça × peças) sai sozinha do estoque de insumos.
- Editar o preço de um insumo muda o custo de todos os produtos que o usam (lista de produtos = custo atual).

### Arquivo de impressão e botão "Abrir pasta"
- **Produtos › Arquivo de impressão:** cole o caminho do .3mf/.stl. No Windows: selecione o arquivo, segure
  **Shift**, botão direito › **Copiar como caminho**, e cole (as aspas saem sozinhas). Nada vai para a nuvem:
  o sistema guarda só o texto do caminho.
- **Abrir pasta** (no cadastro e na coluna Arquivo da lista de produtos) abre o Explorador na pasta do
  arquivo, com ele selecionado. Se o arquivo foi movido, abre a pasta mais próxima que ainda existir.
- **Instalar uma vez em cada computador** (navegador nenhum deixa um site abrir pastas sozinho):
  1. Baixe `ferramentas_windows/instalar_abrir_pasta_wt3d.ps1`.
  2. Botão direito no arquivo › **Executar com o PowerShell** (se perguntar sobre a política de execução,
     responda Sim). Não precisa de administrador.
  3. No primeiro clique em "Abrir pasta", o Chrome pergunta se pode abrir o aplicativo: marque
     **Sempre permitir** e clique em Abrir.
  - Segurança: o instalador só registra o endereço `wt3d-abrir:` para o seu usuário. Ele só abre **pastas**
    no Explorador (nunca executa arquivos) e só aceita caminhos do próprio computador (C:\..., D:\...).
  - Para desfazer: `desinstalar_abrir_pasta_wt3d.ps1` (mesmo jeito).

## 9. Identidade visual (Versão 1.0)

| Elemento | Padrão aplicado |
|---|---|
| Menu lateral | Azul-marinho `#0B1B3A`, logo **Horizontal Negativo-Marinho** (regra da marca: em fundo escuro, versão negativa) |
| Menu recolhido | **Ícone Negativo-Marinho** |
| Aba do navegador | **Ícone Colorido** |
| Tela de acesso | Logo **Horizontal Colorido** sobre fundo branco |
| Botões, abas e destaques | Azul WT3D `#1E6BFF` |
| Textos | Azul-marinho `#0B1B3A` |
| Campos e cabeçalho das tabelas | Gelo `#F4F8FF` |
| Indicadores | Cartões brancos com filete azul à esquerda |
| Cronograma | Azul WT3D (em impressão) e Azul claro `#5AA9FF` (planejado) |
| Fonte | **Outfit** (incluída no sistema, não depende do Google Fonts) |

Sem emojis; ícones discretos só no menu. Para trocar um logo, substitua o arquivo de mesmo nome na pasta `assets`.

## 10. O que falta para colocar em funcionamento

**No Google (planilha e conta de serviço)**
1. Criar a planilha **WT3D - Sistema da Loja** no Google Drive (sugestão: dentro de `10_Sistema_e_Site`).
2. Criar (ou reaproveitar) a conta de serviço no Google Cloud, com as APIs **Google Sheets** e **Google Drive**
   ativadas, e baixar a chave JSON.
3. Compartilhar a planilha com o e-mail da conta de serviço como **Editor**.

**No GitHub e no Streamlit Cloud**
4. Criar o repositório **privado** `wt3d-sistema` e enviar todo o conteúdo da pasta (inclusive `assets`,
   `static` e `.streamlit/config.toml`). O `.gitignore` já impede o envio do `secrets.toml`.
5. No Streamlit Cloud: **Create app** → repositório → `app.py`.
6. Em **Secrets**, colar o `planilha_id`, os dados da chave JSON e a `senha_acesso` (senha forte).
7. Abrir o endereço do app, entrar com a senha e conferir se o aviso "Modo teste" sumiu.

**Dados iniciais (no próprio sistema)**
8. **Configurações:** conferir os parâmetros com valores reais (tarifa da conta de luz, custos fixos do mês,
   horas de impressão esperadas) e as taxas da Shopee na Central do Vendedor.
9. **Filamentos:** cadastrar os rolos que você tem, com preço e estoque inicial.
10. **Produtos:** cadastrar os produtos com gramas e tempo do Bambu Studio, foto e preço.
11. **Catálogo do site:** marcar os produtos para publicar (nome, categorias, preço, textos e foto).

**Ligar o site ao sistema**
12. Na planilha: *Arquivo › Compartilhar › Publicar na Web* → escolher **somente a aba `catalogo_site`**
    → formato **CSV** → Publicar. (Nunca publique a planilha inteira: as outras abas têm custos e clientes.)
13. Copiar o link gerado e colar no site, em `js/config.js`, campo `planilhaCSV`; publicar o site de novo no Netlify.
14. Abrir o site e conferir produtos, preços e fotos.

## 11. Próximos passos

- Ideias: usuários com senhas individuais, pedidos/vendas por cliente (com baixa de estoque e faturamento), cálculo de projeto e modelagem por hora, pedido mínimo e desconto por lote.
