# =====================================================================
# WT3D - Instalador do botao "Abrir pasta" do Sistema da Loja (Windows)
# ---------------------------------------------------------------------
# O que faz (uma vez so, sem precisar de administrador):
#   1. Cria a pasta  %LOCALAPPDATA%\WT3D  e grava nela o script  abrir_pasta_wt3d.ps1
#   2. Registra no Windows (so para o seu usuario) o endereco  wt3d-abrir:
#      Assim, ao clicar em "Abrir pasta" no Sistema da Loja, o Windows abre o
#      Explorador na pasta do arquivo de impressao, com o arquivo selecionado.
#
# Seguranca:
#   - So abre PASTAS no Explorador. Nunca executa nem abre arquivos.
#   - So aceita caminhos do proprio computador (C:\..., D:\...). Caminhos de rede
#     (\\servidor\...) e qualquer outra coisa sao ignorados.
#
# Como usar: clique com o botao direito neste arquivo > "Executar com o PowerShell".
# Para desfazer: execute  desinstalar_abrir_pasta_wt3d.ps1  (mesma pasta).
# (Texto sem acentos de proposito: o PowerShell do Windows le melhor assim.)
# =====================================================================

$ErrorActionPreference = 'Stop'

# ---------- 1) Script que abre a pasta (chamado pelo Windows a cada clique) ----------
$pasta = Join-Path $env:LOCALAPPDATA 'WT3D'
$destino = Join-Path $pasta 'abrir_pasta_wt3d.ps1'
New-Item -ItemType Directory -Force -Path $pasta | Out-Null

$abrir = @'
# WT3D - abre no Explorador a pasta do arquivo informado pelo Sistema da Loja.
# Recebe algo como  wt3d-abrir:C%3A%5CWT3D%5Cpeca.3mf
param([string]$Endereco)

$texto = $Endereco -replace '^wt3d-abrir:(//)?', ''
$texto = $texto.TrimEnd('/')
$caminho = [Uri]::UnescapeDataString($texto).Trim().Trim('"').Trim()

# So caminhos locais com letra de unidade (C:\...). Bloqueia rede (\\servidor) e outros enderecos.
if ($caminho -notmatch '^[A-Za-z]:\\') { exit }

# Monta o argumento da pasta para o Explorador (raiz C:\ vai sem aspas; demais entre aspas).
function ArgPasta([string]$p) {
    $p = $p.TrimEnd('\')
    if ($p -match '^[A-Za-z]:$') { return ($p + '\') }
    return ('"' + $p + '"')
}

# Pasta: abre a propria pasta.
if (Test-Path -LiteralPath $caminho -PathType Container) {
    Start-Process -FilePath 'explorer.exe' -ArgumentList (ArgPasta $caminho)
    exit
}
# Arquivo: abre a pasta dele com o arquivo selecionado (/select nunca executa o arquivo).
if (Test-Path -LiteralPath $caminho -PathType Leaf) {
    Start-Process -FilePath 'explorer.exe' -ArgumentList ('/select,"' + $caminho + '"')
    exit
}
# Nao existe mais (arquivo movido/renomeado): abre a pasta mais proxima que ainda existir.
$pai = [System.IO.Path]::GetDirectoryName($caminho)
while ($pai -and -not (Test-Path -LiteralPath $pai -PathType Container)) {
    $pai = [System.IO.Path]::GetDirectoryName($pai)
}
if ($pai) {
    Start-Process -FilePath 'explorer.exe' -ArgumentList (ArgPasta $pai)
}
'@
Set-Content -LiteralPath $destino -Value $abrir -Encoding UTF8

# ---------- 2) Registra o endereco wt3d-abrir: para o seu usuario ----------
$chave = 'HKCU:\Software\Classes\wt3d-abrir'
New-Item -Path $chave -Force | Out-Null
Set-ItemProperty -Path $chave -Name '(default)' -Value 'URL:WT3D Abrir pasta'
New-ItemProperty -Path $chave -Name 'URL Protocol' -Value '' -PropertyType String -Force | Out-Null
New-Item -Path "$chave\shell\open\command" -Force | Out-Null
$comando = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "' + $destino + '" "%1"'
Set-ItemProperty -Path "$chave\shell\open\command" -Name '(default)' -Value $comando

Write-Host ''
Write-Host 'Pronto! O botao "Abrir pasta" do Sistema da Loja WT3D foi instalado neste computador.' -ForegroundColor Green
Write-Host 'Na primeira vez que clicar, o navegador pergunta se pode abrir "WT3D Abrir pasta":'
Write-Host 'marque "Sempre permitir" e clique em Abrir.'
Write-Host ''
Read-Host 'Pressione Enter para fechar'
