"""Executa as células de código de um .ipynb em um único processo (sem Jupyter), para testar o notebook FORA do Colab.

Roda em MODO_TESTE reduzido (poucas imagens, 1 época por modelo). Serve para pegar erros de código antes de gastar
horas de GPU. Os números que saem daqui não significam nada.

Uso (a partir da pasta do projeto):
    .\\.venv\\Scripts\\python.exe -X utf8 ferramentas\\rodar_notebook.py notebooks\\treino_colab.ipynb [--ate N] [--reaproveitar-modelos]

Variáveis de ambiente (veja ferramentas\\LEIAME.md):
    DEFACTIFY_DIR  pasta com os .parquet de amostra (train-*, validation-*, test-*)
    SAIDA_DIR      onde gravar figuras, modelos e export (em vez do Google Drive)
    TRABALHO_DIR   onde gravar o cache de pré-processamento

Opções:
    --ate N                  executa só até a célula de índice N
    --reaproveitar-modelos   carrega os modelos *_teste já salvos em vez de treinar de novo (acelera reexecuções)
"""
import argparse
import json
import os
import sys
import time
import traceback

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
os.environ.setdefault("TF_ENABLE_ONEDNN_OPTS", "0")

ap = argparse.ArgumentParser()
ap.add_argument("notebook")
ap.add_argument("--ate", type=int, default=10**9)
ap.add_argument("--reaproveitar-modelos", action="store_true")
args = ap.parse_args()

nb = json.load(open(args.notebook, encoding="utf-8"))
fonte_total = "\n".join("".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code")

# Trocas de texto que ligam o MODO_TESTE e diminuem os conjuntos. Se o notebook mudar e uma troca deixar de casar,
# aborta: rodar "valendo" por engano (7,5 GB, horas) é pior do que um erro.
TROCAS = {
    "MODO_TESTE = False": "MODO_TESTE = True",
    'N_TESTE = {"train": 1200, "validation": 600, "test": 600}': 'N_TESTE = {"train": 480, "validation": 360, "test": 320}',
}
if args.reaproveitar_modelos:
    TROCAS["and not REFAZER and not MODO_TESTE"] = "and not REFAZER"
ausentes = [a for a in TROCAS if a not in fonte_total]
if ausentes:
    sys.exit(f"ERRO: o notebook mudou e estas linhas não existem mais: {ausentes}. Atualize TROCAS em {__file__}.")

for var in ("DEFACTIFY_DIR", "SAIDA_DIR", "TRABALHO_DIR"):
    if not os.environ.get(var):
        sys.exit(f"ERRO: defina a variável de ambiente {var} (veja ferramentas\\LEIAME.md).")

ns = {"__name__": "__main__"}
t_total = time.time()
for i, cel in enumerate(nb["cells"]):
    if cel["cell_type"] != "code" or i > args.ate:
        continue
    codigo = "".join(cel["source"])
    for a, b in TROCAS.items():
        codigo = codigo.replace(a, b)
    primeira = codigo.strip().split("\n")[0][:70]
    print(f"\n=== [{i}] {primeira}", flush=True)
    t0 = time.time()
    try:
        exec(compile(codigo, f"<celula {i}>", "exec"), ns)
    except Exception:
        print(f"\n!!! ERRO na célula {i}:")
        traceback.print_exc()
        sys.exit(1)
    print(f"--- ok ({time.time() - t0:.1f}s)", flush=True)
print(f"\nTUDO OK em {(time.time() - t_total) / 60:.1f} min")
