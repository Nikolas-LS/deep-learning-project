# Detector de Imagens Geradas por IA

Projeto de Deep Learning: uma rede neural convolucional recebe uma imagem e estima se ela é uma **foto real** ou foi **gerada por IA**. Inclui um site simples (Flask + HTML, CSS e JavaScript) para testar imagens.

- **Dataset:** [MS COCOAI / Defactify Image Dataset](https://huggingface.co/datasets/Rajarshi-Roy-research/Defactify_Image_Dataset) ([arXiv 2601.00553](https://arxiv.org/abs/2601.00553)): 96 mil imagens, entre fotos reais do MS COCO e imagens geradas por Stable Diffusion 2.1, SDXL, Stable Diffusion 3, DALL·E 3 e Midjourney v6. Tem 7,5 GB e **não está neste repositório**: o notebook baixa sozinho.
- **Modelo final:** EfficientNetB0 (transfer learning do ImageNet) com *data augmentation*, entrada 224×224.
- **Treino:** Google Colab (GPU). **Uso:** no computador, sem GPU.

## Resultados do modelo final

| teste | AUC | acurácia balanceada | F1 macro | recall real | recall IA |
|---|---|---|---|---|---|
| Limpo | 0,9969 | 97,6 % | 0,9576 | 97,7 % | 97,5 % |
| Oficial (com perturbações) | 0,9959 | 96,6 % | 0,9264 | 98,3 % | 95,0 % |

## Estrutura

```
├── notebooks/treino_modelo_colab.ipynb   # dados, análise, modelos, avaliação e exportação
├── modelo/                               # detector.keras e config.json (saída do notebook)
├── app/
│   ├── app.py                            # servidor Flask (API e arquivos estáticos)
│   ├── inferencia.py                     # carrega o modelo e prevê
│   └── static/                           # site: HTML, CSS, JS e fontes
├── configurar.bat                        # prepara o ambiente em um computador novo
├── iniciar_site.bat                      # inicia o site
└── requirements.txt
```

## Passo 1: treinar no Google Colab (opcional)

O modelo treinado já está em `modelo/`. Para treinar de novo:

1. Envie `notebooks/treino_modelo_colab.ipynb` ao [Colab](https://colab.research.google.com).
2. Selecione a GPU (T4) em **Ambiente de execução → Alterar tipo de ambiente de execução**.
3. Clique em **Executar tudo** e autorize o Google Drive. Leva de 1h30 a 2h. Para um teste rápido, use `MODO_TESTE = True`.
4. Copie `detector.keras` e `config.json` (pasta `detector-ia/export/` do Drive) para `modelo/`.

O notebook compara três modelos: uma CNN simples treinada do zero, a EfficientNetB0 sem augmentation e a EfficientNetB0 com augmentation (final).

## Passo 2: rodar o site (Windows)

1. Clone o repositório em um caminho curto:

```powershell
git clone https://github.com/Nikolas-LS/deep-learning-project.git C:\detector-ia
```

2. Instale o **Python 3.13**:

```powershell
winget install --id Python.Python.3.13 -e --source winget --scope user
```

3. Execute **`configurar.bat`** (cria o ambiente e instala as dependências).
4. Execute **`iniciar_site.bat`**. O site abre em **http://127.0.0.1:5000**: arraste, selecione ou cole uma imagem.

Sem os atalhos, dentro da pasta do projeto:

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app\app.py
```

### Problemas comuns

| Sintoma | Solução |
|---|---|
| `pip install` falha com `No such file or directory ... tensorflow\include\...` | Caminho longo demais. Mova o projeto para `C:\detector-ia` e recrie o `.venv`. |
| Aviso "Modelo não encontrado" | Coloque `detector.keras` e `config.json` em `modelo/`. |
| Erro de versão ao carregar o modelo | Execute `configurar.bat` de novo. As versões precisam ser as do `requirements.txt`. |
| Porta 5000 ocupada | `$env:PORT=5001; .\.venv\Scripts\python.exe app\app.py` |

## Como funciona

1. O navegador envia a imagem para `POST /api/analisar`.
2. O servidor corrige a orientação, recorta o **quadrado central** e redimensiona para 224×224. A normalização dos pixels fica dentro do modelo.
3. O modelo devolve uma pontuação de 0 a 1, comparada com o limiar 0,79 (faixa de incerteza ±0,05):
   - acima da faixa: "Provavelmente gerada por IA";
   - abaixo da faixa: "Provavelmente uma foto real";
   - dentro da faixa: "Resultado inconclusivo".
4. A imagem é processada na memória e **não é gravada** em disco.

O pré-processamento (`preparar_imagem`) é o mesmo no notebook e em `app/inferencia.py`: ao mudar um, mude o outro. Ao iniciar, o site confere se o modelo carregado responde como no treino.

## Decisões de projeto

| decisão | escolha | motivo |
|---|---|---|
| Entrada | recorte quadrado central, 224×224 | no dataset, só as fotos reais são retangulares; o recorte evita esse atalho |
| Modelo | EfficientNetB0, treino em 2 fases | transfer learning, leve o bastante para o site |
| Desbalanceamento (1 real para 5 de IA) | pesos de classe, AUC e acurácia balanceada | a acurácia simples engana |
| Divisão | validação e teste limpo separados por legenda | evita vazamento entre as duas partes |
| Augmentation | espelhar, zoom, brilho, contraste, ruído, baixa resolução, JPEG | o teste oficial tem imagens escurecidas e com ruído |
| Limiar | escolhido na validação | não ajustar no teste |

## Limitações

- O modelo aprendeu com cenas no estilo MS COCO e cinco geradores. Rostos, arte digital e geradores mais novos podem enganá-lo.
- A pontuação é uma **estimativa estatística, não uma prova**.
- Compressão forte, capturas de tela e redimensionamentos reduzem a confiabilidade.
