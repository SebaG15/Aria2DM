# Compila Aria2DM.exe y genera Aria2DM-Setup.exe (requiere PyInstaller e Inno Setup)
$ErrorActionPreference = "Stop"

$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $Root

pip install --upgrade pyinstaller PyQt6
pyinstaller --noconfirm --onefile --windowed --name Aria2DM `
  --hidden-import PyQt6.QtWebSockets `
  desktop\ariaflow_qt.py

$ISCC = "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if (Test-Path $ISCC) {
    & $ISCC packaging\windows\ariaflow.iss
    Write-Host "Instalador generado en: $Root\dist\Aria2DM-Setup.exe"
} else {
    Write-Host "Binario generado en: $Root\dist\Aria2DM.exe"
    Write-Host "Instala Inno Setup 6 (https://jrsoftware.org/isdl.php) para empaquetar Aria2DM-Setup.exe."
}
