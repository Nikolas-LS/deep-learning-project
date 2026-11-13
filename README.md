# Detector de Imagens Geradas por IA

Projeto de Deep Learning: uma rede neural convolucional que recebe uma imagem e estima se ela é uma **foto real** ou foi **gerada por IA**, mais um site simples (HTML, CSS e JS) para testar imagens.

- **Dataset:** [MS COCOAI / Defactify Image Dataset](https://huggingface.co/datasets/Rajarshi-Roy-research/Defactify_Image_Dataset) (96 mil imagens: fotos reais do MS COCO + imagens geradas por Stable Diffusion 2.1, SDXL, Stable Diffusion 3, DALL·E 3 e Midjourney v6). Artigo: [arXiv 2601.00553](https://arxiv.org/abs/2601.00553). Tem 7,5 GB e **não está nesta pasta**: o notebook baixa sozinho.
- **Modelo final:** EfficientNetB0 (transfer learning do ImageNet) com *data augmentation*, entrada 224×224.
- **Treino:** Google Colab (GPU gratuita). **Uso:** no seu PC, sem GPU.

## Estado atual (12/11/2026)

- **Feito e testado em escala reduzida:** o notebook rodou de ponta a ponta na CPU, em modo teste, com amostras reais do dataset; o site passou em 38 verificações automáticas no navegador (upload, arrastar e colar, os 3 veredictos, erros, tema claro/escuro, celular) e em testes da API (vários formatos, imagem de 6000×4000, arquivo corrompido, arquivo acima de 10 MB, "bomba de descompressão").
- **Ainda não feito:** o treino de verdade no Colab (GPU + dataset completo). **Por isso ainda não existem números reais de desempenho**: os que aparecem nos testes locais não significam nada.
- **Próximo passo:** treinar no Colab (Passo 1), copiar o modelo para `modelo/` (Passo 2), testar com imagens suas e então escrever o relatório e preparar a apresentação com os resultados reais (veja "Próximos passos e entrega").

## Estrutura

```
detector-ia/
├── notebooks/treino_colab.ipynb   # tudo do treino: dados, análise, modelos, avaliação, exportação
├── modelo/                        # coloque aqui detector.keras e config.json (saída do notebook)
├── app/
│   ├── app.py                     # servidor Flask (API + arquivos estáticos)
│   ├── inferencia.py              # carrega o modelo e prevê (mesmo pré-processamento do treino)
│   └── static/                    # site: index.html, css/estilo.css, js/app.js
├── ferramentas/                   # testes automáticos do site e do notebook (veja ferramentas/LEIAME.md)
├── docs/atividade.md              # enunciado da disciplina e critérios de nota
├── CLAUDE.md                      # contexto para continuar o trabalho com o Claude Code
├── iniciar_site.bat               # atalho para subir o site
├── requirements.txt
└── README.md
```

## Passo 1 — Treinar no Google Colab

1. Abra [colab.research.google.com](https://colab.research.google.com) → **Arquivo → Fazer upload de notebook** → escolha `notebooks/treino_colab.ipynb`.
2. **Ambiente de execução → Alterar tipo de ambiente de execução → GPU (T4)**.
3. *(Recomendado)* Faça primeiro um teste rápido: na célula de parâmetros troque `MODO_TESTE = False` por `True` e rode tudo (baixa só ~1 GB e leva poucos minutos). Os arquivos do teste levam o sufixo `_teste` e **nunca** se misturam com os do treino de verdade. Depois volte para `False`.
4. **Ambiente de execução → Executar tudo.** Autorize o acesso ao Google Drive. Tempo estimado de 1h30 a 2h.
5. No fim, o notebook baixa `modelo_para_o_site.zip` e também deixa tudo no seu Drive em `detector-ia/`:
   - `export/detector.keras` e `export/config.json` → **são os dois arquivos do site**
   - `figuras/` → gráficos para o relatório e a apresentação
   - `comparacao_modelos.csv` → tabela de métricas
   - `modelos/` → modelos treinados (se a sessão cair, o notebook retoma de onde parou)

> Se a sessão do Colab cair no meio, execute de novo: o pré-processamento recomeça (cerca de 15 min), mas os modelos já treinados são reaproveitados.

### O que o notebook compara

| modelo | para quê |
|---|---|
| CNN simples (do zero) | *baseline* |
| EfficientNetB0 sem augmentation | efeito do transfer learning |
| EfficientNetB0 com augmentation | **modelo final**; efeito do augmentation, principalmente no teste perturbado |

Avaliação em dois testes: **teste limpo** (metade da validação, separada por legenda) e **teste oficial** (45 mil imagens, parte delas escurecida ou com ruído). Há também robustez a perturbações controladas, análise por gerador, análise de erros e Grad-CAM.

### O que descobrimos sobre o dataset (análise inicial)

Medido em amostras reais dos arquivos do Hugging Face. O notebook refaz essas análises, com gráficos, na seção 5.

- **Formato:** tudo JPEG RGB com a mesma tabela de quantização, então o formato do arquivo não entrega a classe.
- **Atalho de proporção e resolução:** as fotos reais são retangulares (~640×480); **todas** as imagens de IA são quadradas, cada gerador com sua resolução: SD 2.1 = 768, SDXL e SD 3 = 1024, DALL·E 3 = 270, Midjourney v6 = 436. Por isso o pré-processamento recorta o **quadrado central** antes de redimensionar (esticar a imagem denunciaria a classe).
- **Desbalanceamento:** 1 foto real para cada 5 imagens de IA (≈ 83 % IA) em todos os splits. Responder sempre "IA" já daria ≈ 83 % de acurácia; por isso as métricas principais são AUC, acurácia balanceada, F1 macro e recall por classe, e o treino usa pesos de classe.
- **O teste oficial é perturbado** (treino e validação são limpos). Nas amostras: os arquivos 0 e 1 do teste têm brilho ≈ metade; os arquivos 2 e 3 têm arquivos JPEG ≈ 2× maiores (ruído), mas o ruído some depois da redução para 224 px; os arquivos 4 a 7 parecem normais. Por isso o notebook usa **dois testes** (limpo e oficial) e *data augmentation* que imita essas perturbações.

### Verificações automáticas (contra erros silenciosos)

- **No notebook:** antes de exportar, ele confere que a cópia float32 e o arquivo recarregado do disco dão as mesmas respostas do modelo treinado, e que o pré-processamento reproduz os arrays do treino. Se algo divergir, a exportação é interrompida.
- **No site:** ao iniciar, ele recalcula as respostas do modelo a 4 imagens sintéticas e compara com as gravadas no `config.json`. Se forem diferentes (por exemplo, versão do Keras incompatível), aparece um aviso na página.

### Teste com imagens suas (seção 12 do notebook)

Para medir como o modelo se sai **fora do dataset**: no Google Drive, crie `detector-ia/teste_externo/real/` (fotos do seu celular) e `detector-ia/teste_externo/ia/` (imagens geradas por ChatGPT, Gemini, Midjourney, Copilot...) e execute a seção 12. Rende uma boa discussão de generalização no relatório e na apresentação.

## Passo 2 — Rodar o site no seu PC (Windows)

1. Copie `detector.keras` e `config.json` para a pasta `modelo/`.
2. No PowerShell, dentro da pasta do projeto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app\app.py
```

3. Abra **http://127.0.0.1:5000** no navegador, arraste uma imagem (ou clique, ou cole com Ctrl+V) e veja o resultado.

Atalho: dê dois cliques em `iniciar_site.bat` (usa o `.venv`, sobe o servidor e abre o navegador).

Testado com Python 3.13, TensorFlow 2.21 e Keras 3.15. Neste computador o ambiente virtual já está criado em `.venv` (se você mover a pasta, recrie-o com os comandos acima).

### Problemas comuns

| Sintoma | Causa e solução |
|---|---|
| `pip install` falha com `No such file or directory ... tensorflow\include\...` | Caminho da pasta longo demais (limite de 260 caracteres do Windows). Mova o projeto para um caminho curto, como `C:\detector-ia`, e recrie o `.venv`. |
| Banner "Modelo não encontrado" no site | Faltam `detector.keras` e `config.json` na pasta `modelo/`. |
| Erro de versão ao carregar o modelo | Instale um Keras igual ou mais novo que o do Colab. A versão usada no treino está em `modelo/config.json` (`versao_keras`). |
| Porta 5000 ocupada | `$env:PORT=5001; python app\app.py` |

## Como funciona

1. O navegador envia a imagem para `POST /api/analisar`.
2. O servidor corrige a orientação, recorta o **quadrado central**, redimensiona para 224×224 e passa para o modelo. A normalização dos pixels já está dentro do modelo.
3. O modelo devolve uma **pontuação de 0 a 1** ("parece gerada por IA"). Com o limiar escolhido no treino (`config.json`):
   - acima do limiar + faixa de incerteza → "Provavelmente gerada por IA"
   - abaixo do limiar − faixa → "Provavelmente uma foto real"
   - no meio → "Resultado inconclusivo"
4. A imagem é processada na memória e **não é gravada** em disco.

## Limitações (importante)

- O modelo aprendeu com cenas do dia a dia (estilo MS COCO) e com 5 geradores de 2023–2024. Rostos, arte digital e geradores mais novos podem enganá-lo.
- A pontuação é uma **estimativa estatística, não uma prova**.
- Compressão forte, prints e redimensionamentos reduzem a confiabilidade.
- No dataset original, as imagens reais são retangulares e as de IA são sempre quadradas (cada gerador com sua resolução). O pré-processamento (recorte quadrado central) reduz esse atalho, mas não elimina todos os rastros de resolução. O notebook documenta isso na análise exploratória.

## Decisões de projeto (úteis para o relatório)

| decisão | escolha | por quê |
|---|---|---|
| Entrada | 224×224, recorte quadrado central | evita o atalho de proporção; tamanho nativo do EfficientNetB0 |
| Modelo final | EfficientNetB0 pré-treinado no ImageNet; 2 fases (só a camada final, depois a rede inteira) | transfer learning funciona bem com 42 mil imagens e é leve o bastante para o site |
| Perda | entropia cruzada binária com peso de classe | classes na proporção 1:5 |
| Parada do treino | AUC na validação (EarlyStopping + ReduceLROnPlateau) | AUC não é afetada pelo desbalanceamento |
| Divisão dos dados | treino oficial; validação e teste limpo = duas metades da validação oficial, separadas por legenda; teste oficial intacto | sem vazamento entre as 6 imagens de uma mesma legenda; um teste limpo e um perturbado |
| Data augmentation | espelhar, zoom, brilho (inclui × 0,5), contraste, ruído, baixa resolução, JPEG | o teste oficial e a web trazem imagens de qualidade variada |
| Limiar | escolhido na validação (maximiza a acurácia balanceada) e fixo nos testes | evita ajustar no teste |
| "Resultado inconclusivo" | faixa em torno do limiar, escolhida na validação | honestidade sobre a incerteza |
| Site | Flask no servidor; HTML, CSS e JS puros no navegador | pedido do projeto; simples de rodar |

## Notas técnicas (armadilhas já resolvidas)

- **Não recrie o EfficientNetB0 com `weights=None` para copiar pesos.** No Keras 3 o modelo criado com `weights="imagenet"` tem uma camada `Rescaling` a mais; a cópia ficava diferente da original sem nenhum erro (diferença de até 0,35 nas respostas). O notebook recria com `imagenet` e sobrescreve os pesos.
- **Não passe `name=` ao EfficientNetB0:** o Keras usa o nome para montar a URL dos pesos do ImageNet.
- **Camada `Normalization` do EfficientNet:** no Keras 3 ela guarda média e variância num "instantâneo" que só é atualizado ao carregar arquivos; por isso o notebook chama `finalizar_normalizacao()` depois de `set_weights()`.
- **Mixed precision:** o treino usa float16 na GPU, mas o modelo exportado é float32 (roda em qualquer PC); o notebook confere que as respostas batem.
- **Pré-processamento idêntico:** `preparar_imagem` existe no notebook e em `app/inferencia.py`. Se mudar um, mude o outro (e retreine, se a geometria mudar).
- **Windows:** caminho longo quebra a instalação do TensorFlow (veja "Problemas comuns").

## Próximos passos e entrega

1. Rodar o notebook no Colab e conferir os resultados (se aparecer erro, leve a mensagem completa para o Claude corrigir e revalide com `ferramentas/rodar_notebook.py`).
2. Copiar `detector.keras` e `config.json` para `modelo/` e testar o site, inclusive com imagens suas.
3. **Relatório (nota 1):** problema e objetivo; dataset e justificativa; análise exploratória e pré-processamento; modelo e treinamento; resultados e análise. O notebook gera figuras e tabelas para cada item (`detector-ia/figuras/` no Drive).
4. **Código (nota 2):** esta pasta (notebook, site, README) **e o dataset**. O dataset tem 7,5 GB: combine com o professor se entregar o link do Hugging Face (o notebook baixa sozinho) é suficiente.
5. **Apresentação (nota 3):** formato livre. Sugestão: demonstração ao vivo do site, achados sobre o dataset, comparação dos 3 modelos e limitações. Detalhes do enunciado em `docs/atividade.md`.

## Levar o projeto para outro computador

- **Pelo GitHub:** `git clone https://github.com/Nikolas-LS/deep-learning-project.git`. O repositório não inclui a `.venv` nem o modelo treinado (`modelo/*.keras`, que vem do Google Drive). Recrie o ambiente com os comandos do Passo 2, num caminho curto.
- Ou copie a pasta `detector-ia/` **sem a `.venv`** (ela tem caminhos absolutos e ~2 GB; o resto do projeto tem menos de 1 MB).
- Os modelos treinados e as figuras ficam no seu Google Drive (`detector-ia/`), acessíveis de qualquer lugar.
- Para continuar com o Claude Code, abra a conversa **dentro da pasta `detector-ia/`**: o `CLAUDE.md` carrega o contexto do projeto e da atividade.
