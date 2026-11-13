"""Confere que o pré-processamento do site (app/inferencia.py) é IDÊNTICO ao do notebook de treino.
Extrai a função `preparar_imagem` direto do .ipynb e compara a saída nas imagens de teste.
Uso: python paridade_preprocessamento.py <notebook.ipynb> <pasta_imgs> <pasta_app>
"""
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

nb_path, pasta_imgs, pasta_app = sys.argv[1], Path(sys.argv[2]), sys.argv[3]

# --- função do notebook ---
nb = json.load(open(nb_path, encoding="utf-8"))
codigo = next("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code" and "def preparar_imagem" in "".join(c["source"]))
ns = {"np": np, "Image": Image, "ImageOps": ImageOps, "TAMANHO": 224}
exec(codigo.split("def estatisticas")[0], ns)
func_nb = ns["preparar_imagem"]

# --- função do site ---
sys.path.insert(0, pasta_app)
from inferencia import preparar_imagem as func_app  # noqa: E402

ok = True
for arq in sorted(pasta_imgs.iterdir()):
    if arq.suffix.lower() not in {".jpg", ".png", ".webp", ".gif"} or arq.name.startswith(("bomba", "corrompida", "texto", "vazia", "grande")):
        continue
    a = func_nb(Image.open(arq))
    b = func_app(Image.open(arq))
    igual = a.shape == b.shape == (224, 224, 3) and a.dtype == b.dtype == np.uint8 and np.array_equal(a, b)
    ok &= igual
    print(f"{arq.name:28s} {'IGUAL' if igual else 'DIFERENTE !!!'}  shape={a.shape}")

# --- EXIF: o cartão 200x100 (orientação 6) deve virar 100x200 em pé: topo azul, base vermelha ---
cartao = func_app(Image.open(pasta_imgs / "exif_rotacionada.jpg"))
topo, base = cartao[10, 112], cartao[213, 112]
print("EXIF  topo (esperado azul):", topo.tolist(), "| base (esperado vermelho):", base.tolist())
ok &= topo[2] > 200 and topo[0] < 60 and base[0] > 200 and base[2] < 60
print("\nRESULTADO:", "OK, pré-processamentos idênticos e EXIF correto" if ok else "FALHOU")
sys.exit(0 if ok else 1)
