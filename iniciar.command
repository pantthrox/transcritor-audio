#!/bin/bash
# Lancador do Transcritor de Audio.
# Voce pode dar DUPLO CLIQUE neste arquivo no Finder para abrir a aplicacao.

# Entra na pasta onde este arquivo esta.
cd "$(dirname "$0")" || exit 1

# Na primeira vez, prepara o ambiente e instala o necessario.
if [ ! -d ".venv" ]; then
    echo "Preparando o aplicativo pela primeira vez (isso leva alguns minutos)..."
    python3 -m venv .venv
    .venv/bin/pip install --upgrade pip
    .venv/bin/pip install -r requirements.txt
fi

# Inicia a aplicacao (ela abre o navegador sozinha).
echo "Iniciando o Transcritor de Audio..."
.venv/bin/python app.py
