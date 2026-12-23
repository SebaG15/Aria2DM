# Instala aria2 en Windows usando winget o Chocolatey
$ErrorActionPreference = "Stop"

if (Get-Command aria2c -ErrorAction SilentlyContinue) {
    Write-Host "aria2c ya está instalado:"
    aria2c --version | Select-Object -First 1
    exit 0
}

if (Get-Command winget -ErrorAction SilentlyContinue) {
    Write-Host "Instalando aria2 con winget..."
    winget install --id aria2.aria2 -e --accept-source-agreements --accept-package-agreements
} elseif (Get-Command choco -ErrorAction SilentlyContinue) {
    Write-Host "Instalando aria2 con Chocolatey..."
    choco install aria2 -y
} else {
    Write-Error "No se encontró winget ni choco. Descarga aria2 desde https://github.com/aria2/aria2/releases"
    exit 1
}

Write-Host "Instalación completada. Reinicia la terminal para usar aria2c."
