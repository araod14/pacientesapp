@echo off
REM ============================================================
REM   Portal de Registro de Pacientes Rescatados
REM   Doble clic en este archivo para iniciar el portal.
REM ============================================================
title Portal de Pacientes - Hospital Perez Carreno
cd /d "%~dp0"

echo Verificando Python...
python --version >nul 2>&1
if errorlevel 1 (
  echo.
  echo  [!] Python NO esta instalado.
  echo      Descargalo en: https://www.python.org/downloads/
  echo      IMPORTANTE: marca "Add Python to PATH" al instalar.
  echo.
  pause
  exit /b
)

echo Instalando Flask (si hace falta)...
python -m pip install --quiet flask

echo.
echo  Iniciando el portal...
echo  Abre tu navegador en:  http://localhost:5000
echo  Para detener: cierra esta ventana.
echo.
python app.py
pause
