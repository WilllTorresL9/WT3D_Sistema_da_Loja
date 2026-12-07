"""
configuracoes.py — Página CONFIGURAÇÕES.

Aba 1: Custos de produção   — energia, impressora, manutenção, sua hora, perda, falhas, embalagem, margem.
Aba 2: Custos fixos mensais — DAS do MEI, internet, anúncios... (divididos pelas horas de impressão do mês).
Aba 3: Plataformas de venda — taxa fixa por item + comissão (%) de cada canal (Shopee, venda direta...).
Aba 4: Fotos (Google Drive)  — situação da ligação que guarda as fotos de anúncio no Drive.

Tudo o que é definido aqui entra automaticamente no cálculo de custo e preço dos produtos.
"""

import pandas as pd
import streamlit as st

import banco
import fotos_anuncio
import interface
import precificacao

interface.cabecalho("Configurações", "Parâmetros de custo, custos fixos e taxas das plataformas de venda.")
banco.mostrar_aviso()

config = banco.carregar_config()
p = precificacao.parametros()

# Resumo do custo de uma hora de máquina
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Energia por hora", f"R$ {banco.br(p['energia_h'], 2)}")
c2.metric("Depreciação por hora", f"R$ {banco.br(p['deprec_h'], 2)}")
c3.metric("Manutenção por hora", f"R$ {banco.br(p['manutencao_h'], 2)}")
c4.metric("Custos fixos por hora", f"R$ {banco.br(p['fixo_h'], 2)}")
c5.metric("Hora de máquina (total)", f"R$ {banco.br(p['maquina_h'], 2)}")

st.write("")
aba_custos, aba_fixos, aba_plataformas, aba_fotos = st.tabs(
    ["Custos de produção", "Custos fixos mensais", "Plataformas de venda", "Fotos (Google Drive)"])

# =====================================================================
# ABA — CUSTOS DE PRODUÇÃO
# =====================================================================
with aba_custos:
    with st.form("form_config", border=True):
        st.markdown("**Material**")
        c1, c2 = st.columns(2)
        preco_kg = c1.number_input("Preço padrão do filamento (R$/kg)", min_value=0.0, step=5.0,
                                   format="%.2f", value=config["preco_filamento_kg"],
                                   help="Usado quando o produto não tem um filamento cadastrado escolhido.")
        perda = c2.number_input("Perda de material (%)", min_value=0.0, max_value=50.0, step=1.0,
                                value=config["perda_pct"], help="Purga, suportes e testes. Referência: 5–10%.")

        st.markdown("**Impressora e energia**")
        c1, c2, c3 = st.columns(3)
        consumo = c1.number_input("Consumo médio (kWh por hora)", min_value=0.0, step=0.01, format="%.3f",
                                  value=config["consumo_kwh_h"],
                                  help="A1 ≈ 0,1 kWh/h. Meça com uma tomada medidora para mais precisão.")
        tarifa = c2.number_input("Tarifa de energia (R$/kWh)", min_value=0.0, step=0.05, format="%.2f",
                                 value=config["tarifa_kwh"], help="Use o valor da sua conta de luz (com impostos).")
        manutencao = c3.number_input("Manutenção e peças (R$ por hora)", min_value=0.0, step=0.10,
                                     format="%.2f", value=config["manutencao_h"])
        c4, c5, c6 = st.columns(3)
        preco_impressora = c4.number_input("Preço da impressora (R$)", min_value=0.0, step=100.0,
                                           format="%.2f", value=config["preco_impressora"])
        vida_util = c5.number_input("Vida útil planejada (horas)", min_value=1.0, step=500.0,
                                    format="%.0f", value=config["vida_util_h"])
        horas_mes = c6.number_input("Horas de impressão esperadas no mês", min_value=1.0, step=10.0,
                                    format="%.0f", value=config["horas_mes"],
                                    help="Os custos fixos do mês são divididos por estas horas.")

        st.markdown("**Trabalho, falhas e venda**")
        c1, c2, c3, c4 = st.columns(4)
        valor_hora = c1.number_input("Valor da sua hora (R$/h)", min_value=0.0, step=5.0, format="%.2f",
                                     value=config["valor_hora"])
        falhas = c2.number_input("Reserva para falhas (%)", min_value=0.0, max_value=50.0, step=1.0,
                                 value=config["falhas_pct"], help="Sobre o subtotal. Referência: 5–15%.")
        embalagem = c3.number_input("Embalagem por pedido (R$)", min_value=0.0, step=0.50, format="%.2f",
                                    value=config["embalagem"])
        margem = c4.number_input("Margem de lucro padrão (%)", min_value=0.0, max_value=95.0, step=5.0,
                                 value=config["margem_pct"],
                                 help="Valor inicial no cadastro de produtos (pode ser ajustado por produto).")

        salvar = st.form_submit_button("Salvar parâmetros", type="primary")

    if salvar:
        banco.salvar_config({
            "preco_filamento_kg": preco_kg, "perda_pct": perda, "consumo_kwh_h": consumo,
            "tarifa_kwh": tarifa, "preco_impressora": preco_impressora, "vida_util_h": vida_util,
            "manutencao_h": manutencao, "horas_mes": horas_mes, "valor_hora": valor_hora,
            "falhas_pct": falhas, "embalagem": embalagem, "margem_pct": margem,
        })
        banco.avisar_e_recarregar("Parâmetros de custo salvos.")

# =====================================================================
# ABA — CUSTOS FIXOS MENSAIS
# =====================================================================
with aba_fixos:
    st.caption("Adicione, edite ou exclua linhas diretamente na tabela (use a última linha para incluir). "
               "O total é dividido pelas horas de impressão esperadas no mês.")
    fixos = banco.custos_fixos()
    editado = st.data_editor(
        fixos, key="editor_fixos", num_rows="dynamic", hide_index=True, width="stretch",
        column_config={
            "descricao": st.column_config.TextColumn("Descrição", required=True),
            "valor": st.column_config.NumberColumn("Valor mensal (R$)", min_value=0, format="R$ %.2f"),
        })
    total = float(pd.to_numeric(editado["valor"], errors="coerce").fillna(0).sum())
    c1, c2 = st.columns(2)
    c1.metric("Total de custos fixos no mês", f"R$ {banco.br(total, 2)}")
    c2.metric("Custo fixo por hora de impressão",
              f"R$ {banco.br(total / config['horas_mes'] if config['horas_mes'] else 0, 2)}")
    if st.button("Salvar custos fixos", type="primary"):
        banco.salvar_tudo("custos_fixos", editado.dropna(subset=["descricao"]).fillna({"valor": 0}))
        banco.avisar_e_recarregar("Custos fixos salvos.")

# =====================================================================
# ABA — PLATAFORMAS DE VENDA
# =====================================================================
with aba_plataformas:
    st.caption("Cada plataforma tem uma taxa fixa por item vendido e uma comissão em %. "
               "Use \"Outras taxas\" para frete grátis, anúncios ou impostos sobre a venda. "
               "Plataformas que cobram por faixa de preço (como a Shopee) têm uma linha por faixa: "
               "o sistema usa a faixa em que o preço calculado se encaixa. "
               "\"Até\" = 0 significa sem limite.")
    tabela = banco.plataformas()
    editado = st.data_editor(
        tabela, key="editor_plataformas", num_rows="dynamic", hide_index=True, width="stretch",
        column_config={
            "nome": st.column_config.TextColumn("Plataforma", required=True, width="large"),
            "taxa_fixa": st.column_config.NumberColumn("Taxa fixa por item (R$)", min_value=0, format="R$ %.2f"),
            "comissao_pct": st.column_config.NumberColumn("Comissão (%)", min_value=0, max_value=100, format="%.1f%%"),
            "outras_pct": st.column_config.NumberColumn("Outras taxas (%)", min_value=0, max_value=100, format="%.1f%%"),
            "faixa_de": st.column_config.NumberColumn("Faixa de preço: de (R$)", min_value=0, format="R$ %.2f"),
            "faixa_ate": st.column_config.NumberColumn("Até (R$)", min_value=0, format="R$ %.2f"),
            "ativo": st.column_config.SelectboxColumn("Ativa", options=["Sim", "Não"]),
        })
    st.caption("Valores iniciais da Shopee conforme a política de comissão vigente desde 01/10/2026. "
               "Vendedor CPF com mais de 450 pedidos em 90 dias paga R$ 3,00 a mais por item: "
               "nesse caso, some à taxa fixa. Confira sempre na Central do Vendedor.")
    if st.button("Salvar plataformas", type="primary"):
        limpo = editado.dropna(subset=["nome"]).fillna(
            {"taxa_fixa": 0, "comissao_pct": 0, "outras_pct": 0, "faixa_de": 0, "faixa_ate": 0, "ativo": "Sim"})
        banco.salvar_tudo("plataformas", limpo)
        banco.avisar_e_recarregar("Plataformas de venda salvas.")

# =====================================================================
# ABA — FOTOS (GOOGLE DRIVE)
# =====================================================================
with aba_fotos:
    st.markdown("As fotos de anúncio dos produtos ficam no seu Google Drive, em **10_Sistema_e_Site**, "
                "numa pasta com o nome exato de cada produto. Quem salva as fotos lá é uma pequena "
                "ponte em Google Apps Script que roda na sua conta.")
    if fotos_anuncio.drive_configurado():
        st.success("Ponte do Drive configurada nos Secrets.")
        if st.button("Testar ligação com o Drive", key="testar_drive"):
            ok, mensagem = fotos_anuncio.testar_drive()
            (st.success if ok else st.error)(mensagem)
    elif banco.usando_google_sheets():
        st.warning("Ponte do Drive ainda não configurada: o envio de fotos fica bloqueado até colar "
                   "fotos_url e fotos_chave nos Secrets do Streamlit.")
    else:
        st.info("Modo teste: as fotos ficam só como miniatura no computador (sem Drive).")
    with st.expander("Como configurar (fazer uma vez)"):
        st.markdown("""
1. Acesse **script.google.com** com a conta dona da pasta WT3D e clique em **Novo projeto**.
2. Apague o conteúdo, cole o código do arquivo `apps_script/fotos_drive.gs` (no GitHub do sistema) e salve.
3. No topo, escolha a função **configurar** e clique em **Executar**. Autorize o acesso ao Drive.
4. Em **Registro de execução**, copie a **CHAVE**.
5. **Implantar > Nova implantação > App da Web** · Executar como: **Eu** · Quem pode acessar: **Qualquer pessoa** > Implantar. Copie o **URL do app da Web**.
6. No Streamlit (**Manage app > Settings > Secrets**), adicione:

```
fotos_url = "URL do app da Web"
fotos_chave = "CHAVE copiada"
```
7. Volte aqui e clique em **Testar ligação com o Drive**.
""")
