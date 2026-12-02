@echo off
setlocal

set "PROJECT_DIR=%~dp0"
set "VENV_PYTHON=%PROJECT_DIR%.venv\Scripts\python.exe"

if not exist "%VENV_PYTHON%" (
    echo No se encontro el interprete Python en .venv.
    echo Instala el entorno con: uv venv
    pause
    exit /b 1
)

cd /d "%PROJECT_DIR%"

echo Iniciando servidor local en http://localhost:8765 ...
echo.
start "" "http://localhost:8765"

"%VENV_PYTHON%" -m http.server 8765
