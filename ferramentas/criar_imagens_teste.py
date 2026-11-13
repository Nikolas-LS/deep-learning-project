"""Gera imagens de teste (válidas e inválidas) para exercitar a API do site.
Uso: python criar_imagens_teste.py <pasta_saida> <parquet_com_imagens_reais>
"""
import io
import sys
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from PIL import Image

pasta = Path(sys.argv[1])
pasta.mkdir(parents=True, exist_ok=True)

# 1) imagens do dataset (real, SD 2.1, SDXL, SD 3, DALL-E 3, Midjourney)
pf = pq.ParquetFile(sys.argv[2])
lote = next(pf.iter_batches(batch_size=6, columns=["Image", "Label_B"])).to_pydict()
nomes = ["real", "sd21", "sdxl", "sd3", "dalle3", "midjourney"]
for img, b in zip(lote["Image"], lote["Label_B"]):
    (pasta / f"{nomes[b]}.jpg").write_bytes(img["bytes"])

rng = np.random.default_rng(0)
base = Image.open(pasta / "real.jpg").convert("RGB")

# 2) formatos
base.save(pasta / "foto.png")
base.save(pasta / "foto.webp", quality=90)
base.convert("P").save(pasta / "foto.gif")
rgba = base.convert("RGBA")
alfa = np.zeros((base.size[1], base.size[0]), dtype=np.uint8)
alfa[:, : base.size[0] // 2] = 255                    # metade transparente
rgba.putalpha(Image.fromarray(alfa))
rgba.save(pasta / "transparente.png")

# 3) tamanhos
Image.fromarray(rng.integers(0, 255, (4000, 6000, 3), dtype=np.uint8)).save(pasta / "enorme_6000x4000.jpg", quality=60)
base.resize((64, 64)).save(pasta / "minuscula_64.png")
base.resize((3000, 300)).save(pasta / "alongada_3000x300.jpg")
Image.new("RGB", (10000, 10000), (200, 200, 200)).save(pasta / "bomba_10000x10000.png", optimize=False)

# 4) orientação EXIF (cartão 200x100 com orientação 6 = girar 90° horário)
cartao = Image.new("RGB", (200, 100), (255, 0, 0))
cartao.paste((0, 0, 255), (0, 0, 100, 100))             # metade esquerda azul
exif = Image.Exif()
exif[0x0112] = 6
cartao.save(pasta / "exif_rotacionada.jpg", exif=exif)

# 5) inválidos
dados = (pasta / "real.jpg").read_bytes()
(pasta / "corrompida.jpg").write_bytes(dados[: len(dados) // 3])
(pasta / "texto.jpg").write_text("isto não é uma imagem")
(pasta / "vazia.jpg").write_bytes(b"")
(pasta / "doc.pdf").write_bytes(b"%PDF-1.4 fake")
# > 10 MB (ruído PNG incompressível)
Image.fromarray(rng.integers(0, 255, (2500, 2500, 3), dtype=np.uint8)).save(pasta / "grande_acima_10mb.png")

for arq in sorted(pasta.iterdir()):
    print(f"{arq.name:28s} {arq.stat().st_size / 1024:10.0f} KB")
