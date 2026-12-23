# Compila AriaFlow.exe y genera AriaFlow-Setup.exe (requiere PyInstaller e Inno Setup)
$ErrorActionPreference = "Stop"

$Root = Resolve-Path (Join-Path $PSScriptRoot "..\..")
Set-Location $Root

pip install --upgrade pyinstaller
pyinstaller --noconfirm --onefile --windowed --name AriaFlow desktop\ariaflow_gui.py

$ISCC = "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if (Test-Path $ISCC) {
    & $ISCC packaging\windows\ariaflow.iss
    Write-Host "Instalador generado en: $Root\dist\AriaFlow-Setup.exe"
} else {
    Write-Host "Binario generado en: $Root\dist\AriaFlow.exe"
    Write-Host "Instala Inno Setup 6 (https://jrsoftware.org/isdl.php) para empaquetar AriaFlow-Setup.exe."
}
