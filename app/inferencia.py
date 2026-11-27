"""Carregamento do modelo e inferência para o site.

O pré-processamento aqui PRECISA ser idêntico ao do notebook de treino
(`notebooks/treino_modelo_colab.ipynb`, função `preparar_imagem`). Os parâmetros ficam
em `modelo/config.json` e são lidos na inicialização.

Contrato do modelo (gerado pelo notebook):
    entrada : float32, shape (N, T, T, 3), valores 0-255 (a normalização é feita
              dentro do modelo)
    saída   : float32, shape (N, 1), pontuação de 0 a 1 = "parece gerada por IA"
"""

from __future__ import annotations

import io
import json
import os
import threading
import time
import warnings
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

# Mantém o terminal limpo e evita o aviso do oneDNN; precisa vir antes de importar o Keras.
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")
os.environ.setdefault("KERAS_BACKEND", "tensorflow")

# Protege contra "bombas de descompressão" (imagens minúsculas em disco, gigantes na memória).
Image.MAX_IMAGE_PIXELS = 60_000_000
warnings.simplefilter("error", Image.DecompressionBombWarning)

FORMATOS_ACEITOS = {"JPEG", "PNG", "WEBP", "MPO", "BMP", "GIF"}

CONFIG_PADRAO = {
    "nome_modelo": "Detector de imagens geradas por IA",
    "tamanho_entrada": 224,
    "limiar": 0.5,
    "faixa_incerteza": 0.15,
}


class ErroImagem(ValueError):
    """A imagem enviada é inválida ou não pode ser processada."""


class ModeloIndisponivel(RuntimeError):
    """O modelo não foi carregado (arquivos ausentes ou incompatíveis)."""


def preparar_imagem(img: Image.Image, tamanho: int = 224) -> np.ndarray:
    """Converte uma imagem PIL no formato de entrada do modelo (uint8, T x T x 3).

    Passos (iguais ao treino): corrige a orientação EXIF, achata transparência em
    fundo branco, converte para RGB, recorta o quadrado central e redimensiona
    com BICUBIC (com antialiasing).
    """
    img = ImageOps.exif_transpose(img)

    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        img = img.convert("RGBA")
        fundo = Image.new("RGBA", img.size, (255, 255, 255, 255))
        fundo.alpha_composite(img)
        img = fundo
    img = img.convert("RGB")

    largura, altura = img.size
    lado = min(largura, altura)
    esquerda = (largura - lado) // 2
    topo = (altura - lado) // 2
    img = img.crop((esquerda, topo, esquerda + lado, topo + lado))
    img = img.resize((tamanho, tamanho), Image.Resampling.BICUBIC)
    return np.asarray(img, dtype=np.uint8)


def entradas_de_conferencia(tamanho: int) -> np.ndarray:
    """4 imagens sintéticas determinísticas (sem sorteio), iguais às do notebook de treino.

    O notebook grava no config.json as respostas do modelo a elas. Ao iniciar, o site recalcula e compara:
    se forem diferentes, o modelo carregado neste computador não é igual ao do treino.
    """
    i, j, c = np.meshgrid(np.arange(tamanho), np.arange(tamanho), np.arange(3), indexing="ij")
    return np.stack([
        np.zeros((tamanho, tamanho, 3)),
        np.full((tamanho, tamanho, 3), 127.5),
        np.broadcast_to(np.linspace(0, 255, tamanho)[None, :, None], (tamanho, tamanho, 3)),
        (i * 31 + j * 17 + c * 53) % 256,
    ]).astype("float32")


TOLERANCIA_CONSISTENCIA = 0.02


class Detector:
    """Carrega `detector.keras` + `config.json` e responde análises de imagens."""

    def __init__(self, pasta_modelo: str | os.PathLike):
        self.pasta = Path(pasta_modelo)
        self.config = dict(CONFIG_PADRAO)
        self.modelo = None
        self.erro: str | None = None
        self.aviso: str | None = None
        self._trava = threading.Lock()
        self._carregar()

    # ------------------------------------------------------------------ carga
    def _carregar(self) -> None:
        arquivo_modelo = self.pasta / "detector.keras"
        arquivo_config = self.pasta / "config.json"

        if not arquivo_modelo.exists():
            self.erro = (
                f"Modelo não encontrado em '{arquivo_modelo}'. Treine o modelo no Colab "
                "(notebooks/treino_modelo_colab.ipynb) e copie 'detector.keras' e 'config.json' "
                "para a pasta 'modelo/'."
            )
            return

        if arquivo_config.exists():
            try:
                self.config.update(json.loads(arquivo_config.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError) as e:
                self.erro = f"Não consegui ler '{arquivo_config}': {e}"
                return

        try:
            import keras  # noqa: PLC0415  (importação tardia: o TensorFlow demora a carregar)

            self.modelo = keras.saving.load_model(arquivo_modelo, compile=False)
            tamanho = int(self.config["tamanho_entrada"])
            self.modelo(np.zeros((1, tamanho, tamanho, 3), dtype="float32"), training=False)  # aquecimento
            self._conferir_consistencia(tamanho)
        except Exception as e:  # noqa: BLE001
            self.modelo = None
            versao_treino = self.config.get("versao_keras", "?")
            self.erro = (
                f"Falha ao carregar o modelo ({type(e).__name__}: {e}). Se o erro for de "
                f"versão, instale no PC uma versão do Keras igual ou mais nova que a do "
                f"treino (Keras {versao_treino})."
            )

    def _conferir_consistencia(self, tamanho: int) -> None:
        """Compara as respostas do modelo às imagens de conferência com as gravadas no treino (config.json)."""
        esperado = (self.config.get("teste_de_consistencia") or {}).get("esperado")
        if not esperado:
            return
        esperado = np.asarray(esperado, dtype="float64")
        obtido = np.asarray(self.modelo(entradas_de_conferencia(tamanho), training=False)).reshape(-1).astype("float64")
        diferenca = float(np.max(np.abs(obtido - esperado))) if obtido.shape == esperado.shape else float("inf")
        if diferenca > TOLERANCIA_CONSISTENCIA:
            self.aviso = (
                "Atenção: neste computador o modelo responde de forma diferente do treino "
                f"(diferença {diferenca:.3f}). Provável incompatibilidade de versão do Keras/TensorFlow "
                f"(o treino usou Keras {self.config.get('versao_keras', '?')}). Os resultados podem estar errados."
            )

    @property
    def pronto(self) -> bool:
        return self.modelo is not None

    # ------------------------------------------------------------------- info
    def info(self) -> dict:
        c = self.config
        return {
            "modelo_carregado": self.pronto,
            "erro": self.erro,
            "aviso": self.aviso,
            "nome_modelo": c.get("nome_modelo"),
            "dataset": c.get("dataset"),
            "tamanho_entrada": c.get("tamanho_entrada"),
            "limiar": c.get("limiar"),
            "metricas_teste": c.get("metricas_teste", {}),
            "metricas_teste_oficial": c.get("metricas_teste_oficial", {}),
            "versao_keras": c.get("versao_keras"),
        }

    # --------------------------------------------------------------- inferência
    def analisar(self, conteudo: bytes) -> dict:
        if not self.pronto:
            raise ModeloIndisponivel(self.erro or "Modelo não carregado.")

        inicio = time.perf_counter()
        try:
            img = Image.open(io.BytesIO(conteudo))
            formato = img.format
            if formato not in FORMATOS_ACEITOS:
                raise ErroImagem("Formato não suportado. Envie uma imagem JPG, PNG ou WEBP.")
            img.load()  # decodifica agora para pegar arquivos corrompidos/truncados
        except ErroImagem:
            raise
        except (UnidentifiedImageError, OSError, SyntaxError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning) as e:
            if isinstance(e, (Image.DecompressionBombError, Image.DecompressionBombWarning)):
                raise ErroImagem("A imagem tem pixels demais para ser analisada com segurança.") from e
            raise ErroImagem("Não consegui abrir o arquivo como imagem. Ele pode estar corrompido.") from e

        largura, altura = img.size
        tamanho = int(self.config["tamanho_entrada"])
        entrada = preparar_imagem(img, tamanho).astype("float32")[None, ...]

        with self._trava:
            pontuacao = float(np.asarray(self.modelo(entrada, training=False)).reshape(-1)[0])

        limiar = float(self.config["limiar"])
        margem = float(self.config["faixa_incerteza"])
        if pontuacao >= limiar + margem:
            veredito = "ia"
        elif pontuacao <= limiar - margem:
            veredito = "real"
        else:
            veredito = "incerto"

        avisos = []
        if min(largura, altura) < 256:
            avisos.append("Imagem de baixa resolução: a confiabilidade do resultado pode ser menor.")
        if largura != altura and max(largura, altura) / min(largura, altura) > 2.5:
            avisos.append("Imagem muito alongada: só o quadrado central foi analisado.")

        return {
            "veredito": veredito,
            "pontuacao_ia": round(pontuacao, 4),
            "limiar": round(limiar, 4),
            "largura": largura,
            "altura": altura,
            "avisos": avisos,
            "tempo_ms": round((time.perf_counter() - inicio) * 1000),
        }
