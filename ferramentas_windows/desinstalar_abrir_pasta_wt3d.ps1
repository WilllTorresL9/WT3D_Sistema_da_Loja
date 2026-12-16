# =====================================================================
# WT3D - Desfaz o instalador do botao "Abrir pasta" (Windows)
# Apaga o registro do endereco wt3d-abrir: do seu usuario e a pasta %LOCALAPPDATA%\WT3D.
# Como usar: botao direito neste arquivo > "Executar com o PowerShell".
# =====================================================================

Remove-Item -Path 'HKCU:\Software\Classes\wt3d-abrir' -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -LiteralPath (Join-Path $env:LOCALAPPDATA 'WT3D\abrir_pasta_wt3d.ps1') -Force -ErrorAction SilentlyContinue

Write-Host ''
Write-Host 'O botao "Abrir pasta" do Sistema da Loja foi removido deste computador.' -ForegroundColor Yellow
Write-Host ''
Read-Host 'Pressione Enter para fechar'
