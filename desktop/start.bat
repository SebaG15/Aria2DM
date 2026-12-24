@echo off
setlocal
set "SCRIPT_DIR=%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo ERROR: Python 3 no esta instalado o no esta en el PATH.
    pause
    exit /b 1
)

where aria2c >nul 2>nul
if errorlevel 1 (
    if not exist "%SCRIPT_DIR%bin\aria2c.exe" (
        echo AVISO: aria2c no encontrado. Puedes instalarlo con:
        echo   powershell -ExecutionPolicy Bypass -File "%SCRIPT_DIR%install_aria2.ps1"
    )
)

python "%SCRIPT_DIR%aria2dm_qt.py" %*
pause
