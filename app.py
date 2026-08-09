"""
Interface web para transcricao de audio -- versao "a prova de interrupcao".

Como funciona:
  - Voce envia um audio pela pagina.
  - A transcricao roda em SEGUNDO PLANO, independente da aba do navegador.
  - Cada trecho transcrito e gravado EM DISCO na hora (texto + legenda).
  - Se o computador desligar, a aba fechar ou a bateria acabar, o que ja foi
    transcrito NAO se perde -- e voce pode RETOMAR de onde parou.
  - Enquanto trabalha, impede o Mac de hibernar (caffeinate).

Como usar (no Terminal, dentro da pasta do projeto):

    ./iniciar.command          (duplo clique no Finder tambem funciona)

Depois abra http://localhost:5000 (o navegador abre sozinho).
Para parar: volte ao Terminal e pressione Ctrl + C.
"""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import webbrowser

from flask import (
    Flask,
    Response,
    jsonify,
    render_template,
    request,
    send_from_directory,
)

from transcrever import _formatar_tempo, duracao_audio, transcrever_stream

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 * 1024 * 1024  # 3 GB (audios de horas)

PORT = 5000

# Pasta onde os trabalhos ficam salvos (audio + resultados parciais).
PASTA_BASE = os.path.dirname(os.path.abspath(__file__))
PASTA_TRABALHOS = os.path.join(PASTA_BASE, "trabalhos")
os.makedirs(PASTA_TRABALHOS, exist_ok=True)

EXTENSOES_OK = {".mp3", ".m4a", ".wav", ".aac", ".ogg", ".flac", ".mp4", ".aiff", ".wma", ".opus"}

# Controle de quais trabalhos estao rodando agora (evita rodar em duplicidade).
_rodando = set()
_lock = threading.Lock()


# ---------------------------------------------------------------------------
# Utilidades de leitura/escrita dos arquivos de cada trabalho
# ---------------------------------------------------------------------------

def _pasta(job_id):
    return os.path.join(PASTA_TRABALHOS, job_id)


def _escrever_atomico(caminho, conteudo):
    """Grava de forma segura: escreve num arquivo temporario e troca no fim.

    Assim quem le nunca pega um arquivo "pela metade".
    """
    temp = caminho + ".tmp"
    with open(temp, "w", encoding="utf-8") as f:
        f.write(conteudo)
    os.replace(temp, caminho)


def ler_estado(job_id):
    with open(os.path.join(_pasta(job_id), "estado.json"), encoding="utf-8") as f:
        return json.load(f)


def salvar_estado(job_id, estado):
    estado["atualizado_em"] = time.time()
    _escrever_atomico(
        os.path.join(_pasta(job_id), "estado.json"),
        json.dumps(estado, ensure_ascii=False),
    )


def ler_segmentos(job_id):
    caminho = os.path.join(_pasta(job_id), "segmentos.json")
    if os.path.exists(caminho):
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    return []


def salvar_segmentos(job_id, segmentos):
    _escrever_atomico(
        os.path.join(_pasta(job_id), "segmentos.json"),
        json.dumps(segmentos, ensure_ascii=False),
    )


def montar_srt(segmentos):
    """Monta o conteudo .srt a partir da lista de trechos (dicionarios)."""
    linhas = []
    for i, s in enumerate(segmentos, start=1):
        linhas.append(str(i))
        linhas.append(f"{_formatar_tempo(s['start'])} --> {_formatar_tempo(s['end'])}")
        linhas.append(s["text"].strip())
        linhas.append("")
    return "\n".join(linhas)


# ---------------------------------------------------------------------------
# O "trabalhador" que roda em segundo plano
# ---------------------------------------------------------------------------

def _worker(job_id):
    caffeinate = None
    try:
        # Impede o Mac de hibernar enquanto esta transcricao roda.
        try:
            caffeinate = subprocess.Popen(["caffeinate", "-i", "-s"])
        except Exception:
            caffeinate = None

        estado = ler_estado(job_id)
        estado["status"] = "processando"
        estado["erro"] = None
        salvar_estado(job_id, estado)

        total = estado.get("duracao", 0) or 0
        segmentos = ler_segmentos(job_id)
        checkpoint = estado.get("checkpoint", 0.0) or 0.0

        audio = estado["audio_path"]
        modelo = estado["modelo"]
        idioma = estado["idioma_sel"] or None

        caminho_txt = os.path.join(_pasta(job_id), "transcricao.txt")
        caminho_srt = os.path.join(_pasta(job_id), "legenda.srt")

        for ev in transcrever_stream(audio, modelo=modelo, idioma=idioma, inicio_em=checkpoint):
            tipo = ev["tipo"]

            if tipo == "status":
                estado["mensagem"] = ev["mensagem"]
                salvar_estado(job_id, estado)

            elif tipo == "inicio":
                estado["idioma"] = ev["idioma"]
                if not total:
                    total = ev.get("duracao", 0) or 0
                    estado["duracao"] = total
                estado["mensagem"] = "Transcrevendo..."
                salvar_estado(job_id, estado)

            elif tipo == "progresso":
                segmentos.append(
                    {"start": ev["seg_inicio"], "end": ev["seg_fim"], "text": ev["seg_texto"]}
                )
                # Grava tudo em disco a cada trecho (a rede de seguranca).
                salvar_segmentos(job_id, segmentos)
                texto = " ".join(s["text"] for s in segmentos).strip()
                _escrever_atomico(caminho_txt, texto)
                _escrever_atomico(caminho_srt, montar_srt(segmentos))

                estado["checkpoint"] = ev["seg_fim"]
                estado["porcentagem"] = round(
                    min(100.0, (ev["seg_fim"] / total * 100) if total else 0.0), 1
                )
                salvar_estado(job_id, estado)

            elif tipo == "fim":
                estado["status"] = "concluido"
                estado["porcentagem"] = 100.0
                estado["mensagem"] = "Concluido"
                salvar_estado(job_id, estado)

    except Exception as e:
        try:
            estado = ler_estado(job_id)
            estado["status"] = "erro"
            estado["erro"] = str(e)
            salvar_estado(job_id, estado)
        except Exception:
            pass
    finally:
        if caffeinate:
            try:
                caffeinate.terminate()
            except Exception:
                pass
        with _lock:
            _rodando.discard(job_id)


def iniciar_worker(job_id):
    """Dispara o trabalhador em segundo plano, se ja nao estiver rodando."""
    with _lock:
        if job_id in _rodando:
            return False
        _rodando.add(job_id)
    threading.Thread(target=_worker, args=(job_id,), daemon=True).start()
    return True


# ---------------------------------------------------------------------------
# Rotas (paginas e chamadas que o navegador faz)
# ---------------------------------------------------------------------------

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/iniciar", methods=["POST"])
def rota_iniciar():
    if "audio" not in request.files or request.files["audio"].filename == "":
        return jsonify({"erro": "Nenhum arquivo enviado."}), 400

    arquivo = request.files["audio"]
    extensao = os.path.splitext(arquivo.filename)[1].lower()
    if extensao not in EXTENSOES_OK:
        return jsonify({"erro": f"Formato '{extensao}' nao suportado."}), 400

    modelo = request.form.get("modelo", "equilibrado")
    idioma = request.form.get("idioma") or ""

    # Salva o upload num temporario para medir o tamanho e calcular a identidade.
    with tempfile.NamedTemporaryFile(delete=False, suffix=extensao) as temp:
        arquivo.save(temp.name)
        caminho_temp = temp.name
    tamanho = os.path.getsize(caminho_temp)

    # A identidade do trabalho vem do nome+tamanho+modelo+idioma. Assim, reenviar
    # o MESMO arquivo com as MESMAS opcoes reencontra o trabalho e retoma.
    base = f"{arquivo.filename}|{tamanho}|{modelo}|{idioma}"
    job_id = hashlib.sha1(base.encode("utf-8")).hexdigest()[:16]
    pasta = _pasta(job_id)

    # Ja existe um trabalho para este arquivo?
    if os.path.exists(os.path.join(pasta, "estado.json")):
        os.remove(caminho_temp)  # nao precisamos do upload de novo
        estado = ler_estado(job_id)
        if estado.get("status") == "concluido":
            return jsonify({"job_id": job_id, "status": "concluido"})
        iniciar_worker(job_id)
        return jsonify({"job_id": job_id, "status": "retomando"})

    # Trabalho novo: cria a pasta e guarda o audio de forma permanente.
    os.makedirs(pasta, exist_ok=True)
    destino_audio = os.path.join(pasta, "audio" + extensao)
    shutil.move(caminho_temp, destino_audio)

    estado = {
        "status": "iniciado",
        "nome_original": arquivo.filename,
        "audio_path": destino_audio,
        "modelo": modelo,
        "idioma_sel": idioma,
        "idioma": None,
        "duracao": duracao_audio(destino_audio),
        "checkpoint": 0.0,
        "porcentagem": 0.0,
        "mensagem": "Iniciando...",
        "erro": None,
        "criado_em": time.time(),
    }
    salvar_estado(job_id, estado)
    iniciar_worker(job_id)
    return jsonify({"job_id": job_id, "status": "iniciado"})


@app.route("/status/<job_id>")
def rota_status(job_id):
    if not os.path.exists(os.path.join(_pasta(job_id), "estado.json")):
        return jsonify({"erro": "Trabalho nao encontrado."}), 404

    estado = ler_estado(job_id)

    # Le o texto parcial/final direto do disco.
    texto = ""
    caminho_txt = os.path.join(_pasta(job_id), "transcricao.txt")
    if os.path.exists(caminho_txt):
        with open(caminho_txt, encoding="utf-8") as f:
            texto = f.read()

    with _lock:
        rodando = job_id in _rodando

    return jsonify(
        {
            "status": estado.get("status"),
            "rodando": rodando,
            "porcentagem": estado.get("porcentagem", 0.0),
            "idioma": estado.get("idioma"),
            "duracao": estado.get("duracao", 0.0),
            "checkpoint": estado.get("checkpoint", 0.0),
            "mensagem": estado.get("mensagem", ""),
            "erro": estado.get("erro"),
            "nome": estado.get("nome_original"),
            "texto": texto,
        }
    )


@app.route("/trabalhos")
def rota_trabalhos():
    """Lista trabalhos que NAO foram concluidos, para oferecer 'Retomar'."""
    itens = []
    if os.path.isdir(PASTA_TRABALHOS):
        for job_id in os.listdir(PASTA_TRABALHOS):
            caminho_estado = os.path.join(PASTA_TRABALHOS, job_id, "estado.json")
            if not os.path.exists(caminho_estado):
                continue
            try:
                estado = ler_estado(job_id)
            except Exception:
                continue
            if estado.get("status") != "concluido":
                itens.append(
                    {
                        "job_id": job_id,
                        "nome": estado.get("nome_original"),
                        "porcentagem": estado.get("porcentagem", 0.0),
                        "status": estado.get("status"),
                    }
                )
    itens.sort(key=lambda x: x.get("porcentagem", 0), reverse=True)
    return jsonify(itens)


@app.route("/retomar/<job_id>", methods=["POST"])
def rota_retomar(job_id):
    if not os.path.exists(os.path.join(_pasta(job_id), "estado.json")):
        return jsonify({"erro": "Trabalho nao encontrado."}), 404
    iniciar_worker(job_id)
    return jsonify({"job_id": job_id, "status": "retomando"})


@app.route("/baixar/<job_id>/<tipo>")
def rota_baixar(job_id, tipo):
    arquivos = {"txt": "transcricao.txt", "srt": "legenda.srt"}
    if tipo not in arquivos:
        return "Tipo invalido", 400
    return send_from_directory(
        _pasta(job_id), arquivos[tipo], as_attachment=True
    )


def abrir_navegador():
    webbrowser.open(f"http://localhost:{PORT}")


if __name__ == "__main__":
    print("=" * 55)
    print("  Transcritor de Audio rodando!")
    print(f"  Abra no navegador: http://localhost:{PORT}")
    print("  Para parar: pressione Ctrl + C")
    print("=" * 55)
    if not os.environ.get("WERKZEUG_RUN_MAIN"):
        threading.Timer(1.5, abrir_navegador).start()
    app.run(port=PORT, debug=False, threaded=True)
