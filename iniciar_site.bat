@echo off
rem Inicia o site do detector e abre o navegador depois de alguns segundos.
rem (o TensorFlow demora um pouco para carregar o modelo)
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Ambiente virtual nao encontrado. Veja o "Passo 2" do README.md.
  pause
  exit /b 1
)

start "" /b cmd /c "ping -n 16 127.0.0.1 >nul & start http://127.0.0.1:5000"
".venv\Scripts\python.exe" app\app.py
pause
