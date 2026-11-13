# Ferramentas de teste

Servem para **conferir mudanças sem gastar horas de GPU**. Não fazem parte do site nem do notebook entregues.

| Quando mudar... | Rode... |
|---|---|
| qualquer coisa em `app/` (API, pré-processamento, HTML/CSS/JS) | `testar_site.ps1` |
| o notebook `treino_colab.ipynb` | `rodar_notebook.py` |

## 1) `testar_site.ps1` — site de ponta a ponta (≈ 2 min)

Usa um **modelo de mentira** (não treinado, com o mesmo contrato do modelo real), então funciona mesmo sem o modelo treinado.

```powershell
# na pasta do projeto; o .parquet pode ser qualquer arquivo do dataset (veja "Amostra de dados" abaixo)
.\ferramentas\testar_site.ps1 -Parquet "C:\caminho\dados_amostra\train-00000-of-00007.parquet"
```

Faz: cria imagens de teste (válidas e inválidas) → confere que o pré-processamento do site é **idêntico** ao do notebook (inclui rotação EXIF) → sobe 3 servidores → roda 38 verificações no Edge (upload, arrastar e colar, os 3 veredictos, erros, tema claro/escuro, celular, banners de aviso, política de segurança ativa). Salva capturas de tela e encerra os servidores.

Requisitos: `.venv` do projeto pronto, Microsoft Edge instalado e internet na 1ª vez (instala o Playwright num ambiente separado, fora do projeto).

## 2) `rodar_notebook.py` — notebook na CPU, em modo teste (≈ 10 min)

Executa todas as células com `MODO_TESTE = True` (poucas imagens, 1 época por modelo). Pega erros de código antes do Colab. **Os números que saem daqui não significam nada.**

**Amostra de dados** (≈ 770 MB, uma vez só):

```powershell
$base = "https://huggingface.co/datasets/Rajarshi-Roy-research/Defactify_Image_Dataset/resolve/main/data"
mkdir dados_amostra
curl.exe -L -o dados_amostra\train-00000-of-00007.parquet "$base/train-00000-of-00007.parquet"
curl.exe -L -o dados_amostra\test-00000-of-00008.parquet  "$base/test-00000-of-00008.parquet"
# o notebook espera os 3 splits; para o teste rápido, reaproveite o de treino como validação
copy dados_amostra\train-00000-of-00007.parquet dados_amostra\validation-00000-of-00002.parquet
```

**Rodar** (precisa dos extras de `requirements-teste.txt` e de internet, para os pesos do ImageNet):

```powershell
.\.venv\Scripts\python.exe -m pip install -r ferramentas\requirements-teste.txt
$env:DEFACTIFY_DIR = "$PWD\dados_amostra"; $env:SAIDA_DIR = "$PWD\saida_teste"; $env:TRABALHO_DIR = "$PWD\trabalho_teste"
.\.venv\Scripts\python.exe -X utf8 ferramentas\rodar_notebook.py notebooks\treino_colab.ipynb
```

Opções: `--ate N` (só até a célula N) e `--reaproveitar-modelos` (reusa os modelos `*_teste` já treinados, ≈ 4 min). O executor **aborta** se o notebook mudar a ponto de a troca para o modo teste deixar de funcionar, para nunca rodar "valendo" por engano. Apague `saida_teste/` e `trabalho_teste/` quando terminar.

## 3) Scripts auxiliares (chamados pelos anteriores)

| arquivo | o que faz |
|---|---|
| `criar_modelo_falso.py` | cria `detector.keras` + `config.json` de mentira (`errado` = com "impressão digital" adulterada) |
| `criar_imagens_teste.py` | gera imagens de teste (formatos, tamanhos, EXIF, corrompidas, > 10 MB, "bomba de descompressão") |
| `paridade_preprocessamento.py` | compara `preparar_imagem` do notebook com a de `app/inferencia.py` |
| `e2e_site.py` | o teste de interface no Edge (Playwright) |
