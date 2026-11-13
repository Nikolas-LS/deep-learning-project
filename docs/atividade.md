# A atividade (enunciado da disciplina de Deep Learning)

> Texto repassado pelo(a) estudante, organizado aqui para consulta ao escrever o relatório e preparar a apresentação.

Desenvolva um projeto prático aplicando técnicas de Deep Learning para resolver um problema escolhido livremente.

## Instruções

1. **Escolha do problema e objetivo.** Cada um deve escolher um problema ou questão que deseja investigar.
2. **Seleção do dataset.**
   - O dataset deve ser **único para cada aluno**. Não será permitido o uso de datasets iguais, portanto cada aluno deve **comentar na atividade** qual dataset vai usar, para os demais colegas verem. Em caso de repetição, tem preferência quem comentou primeiro.
   - Pode ser obtido na internet ou ser um dataset original criado pelo aluno.
   - Não pode ser nenhum dataset usado em aula.
   - Deve ter uma quantidade razoável de dados para análise e modelagem.
3. **Pré-processamento e exploração dos dados.** Pode incluir limpeza, normalização ou padronização e, se necessário, manipulação dos dados para melhorar a performance do modelo.
4. **Desenvolvimento do modelo de Deep Learning.** Escolha de um modelo adequado; divisão dos dados em treino e teste; treinamento do modelo.
5. **Avaliação do modelo.** Aplicar métricas (ex.: acurácia, matriz de confusão); analisar os resultados, interpretando o desempenho e propondo melhorias ou ajustes (se necessário).

## Entrega e avaliação

| item | nota | conteúdo |
|---|---|---|
| **Relatório** | 1 | Problema e objetivo do projeto. Descrição do dataset e justificativa da escolha. Análise exploratória e pré-processamento. Descrição do modelo escolhido e processo de treinamento. Resultados e análise da performance do modelo. |
| **Código** | 2 | Entregar o código desenvolvido **e o dataset utilizado**. |
| **Apresentação** | 3 | Apresentar o projeto para a turma, na aula. Formato livre. |

## O que o estudante já viu em aula (não pode ser usado como dataset)

German Credit (árvore de decisão e Naive Bayes), Iris (rede Dense), `sentimentos_ptbr.csv` (texto/embeddings) e Fashion-MNIST (CNN). Os notebooks de aula estão na pasta acima de `detector-ia/`.

## Escolhas deste projeto

- **Problema:** detectar se uma imagem é real ou gerada por IA (qualquer gerador), com visão computacional.
- **Dataset:** MS COCOAI / Defactify (96 mil imagens, 7,5 GB). O estudante informou que já comentou a escolha na atividade.
- **Entrega do dataset:** são 7,5 GB. Ainda precisa combinar com o professor se o link do Hugging Face (o notebook baixa sozinho) basta.
