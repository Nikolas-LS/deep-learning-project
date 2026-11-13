<#
  Testa o site de ponta a ponta com um modelo de MENTIRA (não treinado), sem precisar do modelo real:
    1) cria imagens de teste (válidas e inválidas) a partir de um arquivo .parquet do dataset;
    2) cria modelos de mentira com o mesmo contrato do modelo real;
    3) sobe 3 servidores (com modelo, sem modelo e com modelo "inconsistente");
    4) confere que o pré-processamento do site é idêntico ao do notebook;
    5) roda o teste de interface no Edge (Playwright) e encerra os servidores.

  Uso (a partir da pasta do projeto):
    .\ferramentas\testar_site.ps1 -Parquet "C:\caminho\train-00000-of-00007.parquet"

  Requisitos: .venv do projeto pronto, Microsoft Edge instalado e internet na 1ª vez (instala o Playwright).
#>
param(
  [Parameter(Mandatory = $true)][string]$Parquet,
  [string]$Trabalho = (Join-Path $env:TEMP "detector-testes"),
  [string]$PythonApp = ".\.venv\Scripts\python.exe"
)

# Obs.: não usar $ErrorActionPreference = "Stop": no Windows PowerShell 5.1 qualquer aviso que o TensorFlow escreve no
# stderr viraria erro fatal. Por isso o código de saída de cada comando é conferido explicitamente.
function Conferir($acao) { if ($LASTEXITCODE -ne 0) { throw "Falhou: $acao (código $LASTEXITCODE)" } }
$raiz = (Resolve-Path ".").Path
$py = (Resolve-Path $PythonApp).Path
$ferr = Join-Path $raiz "ferramentas"
New-Item -ItemType Directory -Force $Trabalho | Out-Null
$imgs = Join-Path $Trabalho "imgs"
$saida = Join-Path $Trabalho "capturas"

Write-Host "`n[1/5] Imagens de teste e modelos de mentira"
& $py -X utf8 -I "$ferr\criar_imagens_teste.py" $imgs $Parquet | Out-Null
Conferir "criar imagens de teste"
& $py -X utf8 -I "$ferr\criar_modelo_falso.py" (Join-Path $Trabalho "modelo_ok") | Out-Null
Conferir "criar modelo de mentira"
& $py -X utf8 -I "$ferr\criar_modelo_falso.py" (Join-Path $Trabalho "modelo_errado") errado | Out-Null
Conferir "criar modelo de mentira inconsistente"
New-Item -ItemType Directory -Force (Join-Path $Trabalho "modelo_vazio") | Out-Null

Write-Host "[2/5] Pré-processamento: site x notebook"
& $py -X utf8 -I "$ferr\paridade_preprocessamento.py" (Join-Path $raiz "notebooks\treino_colab.ipynb") $imgs (Join-Path $raiz "app")
if ($LASTEXITCODE -ne 0) { throw "O pré-processamento do site difere do notebook." }

Write-Host "`n[3/5] Ambiente do Playwright"
$venvE2E = Join-Path $Trabalho "venv_e2e"
if (-not (Test-Path "$venvE2E\Scripts\python.exe")) {
  python -m venv $venvE2E
  Conferir "criar o ambiente do Playwright"
  & "$venvE2E\Scripts\python.exe" -m pip install --quiet --upgrade pip
  & "$venvE2E\Scripts\python.exe" -m pip install --quiet playwright
  Conferir "instalar o Playwright"
}

Write-Host "[4/5] Subindo servidores (portas 5057, 5058 e 5059)"
$procs = @()
function Subir($porta, $pastaModelo) {
  $env:PASTA_MODELO = $pastaModelo; $env:PORT = "$porta"; $env:PYTHONIOENCODING = "utf-8"
  $p = Start-Process -FilePath $py -ArgumentList @("-X", "utf8", (Join-Path $raiz "app\app.py")) `
       -RedirectStandardOutput (Join-Path $Trabalho "servidor_$porta.log") -RedirectStandardError (Join-Path $Trabalho "servidor_$porta.err.log") `
       -PassThru -WindowStyle Hidden
  for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Seconds 2
    try { $null = Invoke-WebRequest -UseBasicParsing "http://127.0.0.1:$porta/api/info" -TimeoutSec 3; break } catch { }
  }
  return $p
}
$codigo = 1
try {
  $procs += Subir 5057 (Join-Path $Trabalho "modelo_ok")
  $procs += Subir 5058 (Join-Path $Trabalho "modelo_vazio")
  $procs += Subir 5059 (Join-Path $Trabalho "modelo_errado")

  Write-Host "[5/5] Teste de interface no Edge"
  & "$venvE2E\Scripts\python.exe" -X utf8 "$ferr\e2e_site.py" $imgs $saida
  $codigo = $LASTEXITCODE
}
finally {
  foreach ($p in $procs) { if ($p -and -not $p.HasExited) { Stop-Process -Id $p.Id -Force -ErrorAction SilentlyContinue } }
}
Write-Host "`nCapturas de tela em: $saida"
if ($codigo -eq 0) { Write-Host "RESULTADO: tudo certo." -ForegroundColor Green } else { Write-Host "RESULTADO: houve falhas (veja acima)." -ForegroundColor Red }
exit $codigo
