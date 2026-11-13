"""Cria um modelo de MENTIRA (só para testar o site): mesma entrada/saída do modelo real.
A pontuação depende do brilho médio da imagem, então imagens diferentes dão pontuações diferentes.
Uso: python criar_modelo_falso.py <pasta_saida>
"""
import json
import os
import sys
from pathlib import Path

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
import keras
from keras import layers

pasta = Path(sys.argv[1])
pasta.mkdir(parents=True, exist_ok=True)

entrada = keras.Input(shape=(224, 224, 3), name="imagem")
x = layers.Rescaling(1 / 255.0)(entrada)
x = layers.GlobalAveragePooling2D()(x)              # (N, 3): média de cada canal 0-1
x = layers.Dense(1, kernel_initializer=keras.initializers.Constant([[1.0], [1.0], [1.0]]),
                 bias_initializer=keras.initializers.Constant(-1.5), name="p_ia", activation="sigmoid")(x)
modelo = keras.Model(entrada, x)
modelo.save(pasta / "detector.keras")

import numpy as np


def entradas_de_conferencia(tamanho):  # cópia da função do notebook
    i, j, c = np.meshgrid(np.arange(tamanho), np.arange(tamanho), np.arange(3), indexing="ij")
    return np.stack([np.zeros((tamanho, tamanho, 3)), np.full((tamanho, tamanho, 3), 127.5),
                     np.broadcast_to(np.linspace(0, 255, tamanho)[None, :, None], (tamanho, tamanho, 3)),
                     (i * 31 + j * 17 + c * 53) % 256]).astype("float32")


esperado = np.asarray(modelo(entradas_de_conferencia(224), training=False)).reshape(-1)
if len(sys.argv) > 2 and sys.argv[2] == "errado":
    esperado = esperado + 0.3          # simula um modelo que responde diferente do treino

config = {
    "teste_de_consistencia": {"esperado": [round(float(v), 5) for v in esperado]},
    "nome_modelo": "MODELO DE TESTE (não treinado)",
    "dataset": "teste",
    "tamanho_entrada": 224,
    "limiar": 0.5,
    "faixa_incerteza": 0.15,
    "metricas_teste": {"acc_bal": 0.9123, "auc": 0.9712},
    "metricas_teste_oficial": {"acc_bal": 0.8421},
    "versao_keras": keras.__version__,
}
(pasta / "config.json").write_text(json.dumps(config, ensure_ascii=False, indent=2), encoding="utf-8")
print("modelo falso criado em", pasta)
