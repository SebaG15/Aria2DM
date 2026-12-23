# Instalador completo de Aria2DM para Windows
$ErrorActionPreference = "Stop"

$SrcDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$InstallDir = Join-Path $env:LOCALAPPDATA "Aria2DM"

Write-Host "=== Instalador de Aria2DM (Windows) ==="

# 1. Instalar aria2c si no está presente
& (Join-Path $SrcDir "desktop\install_aria2.ps1")

# 2. Verificar Python 3
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "Python 3 no está instalado o no está en el PATH. Descárgalo desde https://www.python.org/downloads/"
    exit 1
}

# 3. Copiar archivos al directorio de instalación
Write-Host "Instalando Aria2DM en $InstallDir..."
New-Item -ItemType Directory -Force -Path $InstallDir | Out-Null
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue (Join-Path $InstallDir "desktop"), (Join-Path $InstallDir "extension")
Copy-Item -Recurse -Force (Join-Path $SrcDir "desktop") (Join-Path $InstallDir "desktop")
Copy-Item -Recurse -Force (Join-Path $SrcDir "extension") (Join-Path $InstallDir "extension")

# 4. Crear accesos directos en el Escritorio y Menú Inicio
$WshShell = New-Object -ComObject WScript.Shell
$Target = Join-Path $InstallDir "desktop\start.bat"
$StartMenuDir = Join-Path $env:APPDATA "Microsoft\Windows\Start Menu\Programs"

foreach ($ShortcutPath in @(
    (Join-Path ([Environment]::GetFolderPath("Desktop")) "Aria2DM.lnk"),
    (Join-Path $StartMenuDir "Aria2DM.lnk")
)) {
    $Shortcut = $WshShell.CreateShortcut($ShortcutPath)
    $Shortcut.TargetPath = $Target
    $Shortcut.WorkingDirectory = Join-Path $InstallDir "desktop"
    $Shortcut.Description = "Aria2 Download Manager (Aria2DM)"
    $Shortcut.Save()
}

Write-Host ""
Write-Host "=== Instalación completada ==="
Write-Host "Accesos directos creados en el Escritorio y el Menú Inicio."
Write-Host "Extensión de Chrome disponible en:"
Write-Host "  $InstallDir\extension"
Write-Host "Cárgala en chrome://extensions/ con el Modo de desarrollador activo."
