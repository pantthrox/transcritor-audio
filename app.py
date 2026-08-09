"""
Interface web para transcricao de audio.

Sobe um servidor local e abre uma pagina no navegador onde voce arrasta
um arquivo de audio (mp3, m4a, wav, etc.) e recebe o texto transcrito.

Como usar (no Terminal, dentro da pasta do projeto):

    ./iniciar.command          (duplo clique no Finder tambem funciona)

ou manualmente:

    .venv/bin/python app.py

Depois abra http://localhost:5000 (o navegador abre sozinho).
Para parar: volte ao Terminal e pressione Ctrl + C.
"""

import json
import os
import tempfile
import threading
import webbrowser

from flask import Flask, Response, jsonify, render_template, request, stream_with_context

from transcrever import transcrever_stream

app = Flask(__name__)

# Limite de tamanho do upload: 500 MB (audios longos cabem tranquilo).
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024

PORT = 5000

# Extensoes de audio aceitas (o decodificador entende essas e mais algumas).
EXTENSOES_OK = {".mp3", ".m4a", ".wav", ".aac", ".ogg", ".flac", ".mp4", ".aiff", ".wma", ".opus"}


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/transcrever", methods=["POST"])
def rota_transcrever():
    if "audio" not in request.files:
        return jsonify({"erro": "Nenhum arquivo enviado."}), 400

    arquivo = request.files["audio"]
    if arquivo.filename == "":
        return jsonify({"erro": "Nenhum arquivo selecionado."}), 400

    extensao = os.path.splitext(arquivo.filename)[1].lower()
    if extensao not in EXTENSOES_OK:
        return (
            jsonify(
                {
                    "erro": f"Formato '{extensao}' nao suportado. "
                    f"Use: {', '.join(sorted(EXTENSOES_OK))}"
                }
            ),
            400,
        )

    modelo = request.form.get("modelo", "equilibrado")
    idioma = request.form.get("idioma") or None  # "" vira None (auto)

    # Salva o arquivo enviado num local temporario para o motor processar.
    with tempfile.NamedTemporaryFile(delete=False, suffix=extensao) as temp:
        arquivo.save(temp.name)
        caminho_temp = temp.name

    def gerar_eventos():
        """Emite o progresso como NDJSON (uma linha JSON por atualizacao)."""
        try:
            for evento in transcrever_stream(caminho_temp, modelo=modelo, idioma=idioma):
                yield json.dumps(evento, ensure_ascii=False) + "\n"
        except Exception as e:  # informa o erro para a pagina, sem derrubar tudo
            yield json.dumps({"tipo": "erro", "erro": f"Falha ao transcrever: {e}"}) + "\n"
        finally:
            try:
                os.remove(caminho_temp)
            except OSError:
                pass

    resposta = Response(
        stream_with_context(gerar_eventos()),
        mimetype="application/x-ndjson",
    )
    # Evita que o navegador/servidor "segurem" os dados: entrega na hora.
    resposta.headers["Cache-Control"] = "no-cache"
    resposta.headers["X-Accel-Buffering"] = "no"
    return resposta


def abrir_navegador():
    webbrowser.open(f"http://localhost:{PORT}")


if __name__ == "__main__":
    print("=" * 55)
    print("  Transcritor de Audio rodando!")
    print(f"  Abra no navegador: http://localhost:{PORT}")
    print("  Para parar: pressione Ctrl + C")
    print("=" * 55)
    # Abre o navegador so quando NAO for o processo de recarga do Flask.
    if not os.environ.get("WERKZEUG_RUN_MAIN"):
        threading.Timer(1.5, abrir_navegador).start()
    app.run(port=PORT, debug=False, threaded=True)
