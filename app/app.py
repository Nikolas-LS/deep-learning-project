"""Servidor web do Detector de Imagens IA (Flask).

Rodar:   python app/app.py            (a partir da pasta do projeto)
Abrir:   http://127.0.0.1:5000

O front-end é HTML/CSS/JS puro em `app/static/`; o Flask só serve esses arquivos e
expõe a API usada pelo JavaScript:
    GET  /api/info      -> status e metadados do modelo
    POST /api/analisar  -> campo de formulário "imagem"; devolve o veredito em JSON
"""

from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory
from werkzeug.exceptions import RequestEntityTooLarge

from inferencia import Detector, ErroImagem, ModeloIndisponivel

RAIZ = Path(__file__).resolve().parent
PASTA_MODELO = Path(os.environ.get("PASTA_MODELO", RAIZ.parent / "modelo"))
LIMITE_UPLOAD = 10 * 1024 * 1024  # 10 MB

app = Flask(__name__, static_folder=str(RAIZ / "static"), static_url_path="/static")
app.config["MAX_CONTENT_LENGTH"] = LIMITE_UPLOAD
app.json.ensure_ascii = False

detector = Detector(PASTA_MODELO)


@app.get("/")
def pagina_inicial():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/api/info")
def api_info():
    return jsonify(detector.info())


@app.post("/api/analisar")
def api_analisar():
    arquivo = request.files.get("imagem")
    if arquivo is None or arquivo.filename == "":
        return jsonify(erro="Nenhuma imagem foi enviada."), 400

    conteudo = arquivo.read()
    if not conteudo:
        return jsonify(erro="O arquivo está vazio."), 400

    try:
        return jsonify(detector.analisar(conteudo))
    except ErroImagem as e:
        return jsonify(erro=str(e)), 400
    except ModeloIndisponivel as e:
        return jsonify(erro=str(e)), 503


@app.errorhandler(RequestEntityTooLarge)
def arquivo_grande(_):
    return jsonify(erro=f"A imagem passa do limite de {LIMITE_UPLOAD // (1024 * 1024)} MB."), 413


@app.errorhandler(404)
def nao_encontrado(_):
    return jsonify(erro="Página não encontrada."), 404


@app.errorhandler(405)
def metodo_nao_permitido(_):
    return jsonify(erro="Método não permitido."), 405


@app.errorhandler(500)
def erro_interno(_):
    return jsonify(erro="Erro interno ao analisar a imagem."), 500


@app.after_request
def cabecalhos_de_seguranca(resposta):
    resposta.headers["X-Content-Type-Options"] = "nosniff"
    resposta.headers["Referrer-Policy"] = "no-referrer"
    resposta.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' blob: data:; style-src 'self'; "
        "script-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
    )
    if request.path.startswith("/api/"):
        resposta.headers["Cache-Control"] = "no-store"
    return resposta


if __name__ == "__main__":
    porta = int(os.environ.get("PORT", "5000"))
    print(f"\n  Detector de Imagens IA -> http://127.0.0.1:{porta}\n")
    if not detector.pronto:
        print(f"  ATENCAO: {detector.erro}\n")
    # debug=False: o recarregador do Flask carregaria o TensorFlow duas vezes.
    app.run(host="127.0.0.1", port=porta, debug=False, threaded=True)
