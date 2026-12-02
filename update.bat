@echo off
setlocal enabledelayedexpansion

set "PROJECT_DIR=%~dp0"
set "VENV_PYTHON=%PROJECT_DIR%.venv\Scripts\python.exe"
set "LOG_DIR=%PROJECT_DIR%logs"
set "TODAY=%date:~-4,4%-%date:~-10,2%-%date:~-7,2%"
set "LOG_FILE=%LOG_DIR%\update-%TODAY%.log"

if not exist "%LOG_DIR%" mkdir "%LOG_DIR%"

echo. >> "%LOG_FILE%"
echo ===== Actualizacion %date% %time% ===== >> "%LOG_FILE%"

cd /d "%PROJECT_DIR%"

"%VENV_PYTHON%" extract.py >> "%LOG_FILE%" 2>&1
if %ERRORLEVEL% neq 0 (
    echo [FAIL] extract.py fallo con codigo %ERRORLEVEL% >> "%LOG_FILE%"
    echo [FAIL] La actualizacion no se publico. Revisar log: %LOG_FILE%
    exit /b %ERRORLEVEL%
)

echo [PASS] Actualizacion completada y estructura validada. >> "%LOG_FILE%"
