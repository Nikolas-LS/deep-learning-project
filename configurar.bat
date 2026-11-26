@echo off
rem Prepara o projeto em um computador novo: cria o .venv e instala as dependencias.
cd /d "%~dp0"

set "PY="
py -3.13 -c "" >nul 2>nul && set "PY=py -3.13"
if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" set PY="%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if not defined PY if exist "%ProgramFiles%\Python313\python.exe" set PY="%ProgramFiles%\Python313\python.exe"

if not defined PY (
  echo Python 3.13 nao encontrado. Instale com o comando abaixo e rode este arquivo de novo:
  echo   winget install --id Python.Python.3.13 -e --source winget --scope user
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Criando o ambiente virtual...
  %PY% -m venv .venv
)

".venv\Scripts\python.exe" -c "" >nul 2>nul
if errorlevel 1 (
  echo A pasta .venv nao funciona neste computador. Apague a pasta .venv e rode este arquivo de novo.
  pause
  exit /b 1
)

echo Instalando as dependencias. O download e grande e pode demorar alguns minutos...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo A instalacao falhou. Veja "Problemas comuns" no README.md.
  pause
  exit /b 1
)

echo.
echo Tudo pronto. Agora abra o arquivo iniciar_site.bat
pause
