# 🎙️ Transcritor de Áudio

Aplicação para **transcrever áudios em texto** (mp3, m4a, wav e outros
formatos comuns) com uma **interface web simples de arrastar-e-soltar**.

Roda **100% no seu computador** — o áudio nunca é enviado para a internet.
Ideal para conteúdo sensível.

Baseado no **[faster-whisper](https://github.com/SYSTRAN/faster-whisper)**, uma
versão otimizada do modelo Whisper (da OpenAI).

## ✨ O que faz

- 📁 Você arrasta um arquivo de áudio na página.
- 📝 Recebe o texto transcrito.
- 🌍 Detecta o idioma automaticamente (ou você pode fixar português/inglês/espanhol).
- 💾 Baixa o resultado como `.txt` ou como legenda `.srt` (com marcações de tempo).
- ⚙️ Escolhe a qualidade: **Rápido**, **Equilibrado** ou **Preciso**.
- 🛡️ **À prova de interrupção** — pensado para áudios longos (reuniões de horas).

## 🛡️ Áudios longos, sem medo de perder o trabalho

Transcrever um áudio de 1, 2 ou 3 horas demora. Este app foi feito para que
você **nunca perca o que já foi transcrito**, mesmo se algo der errado:

- A transcrição roda **em segundo plano**, separada da janela do navegador.
  Pode fechar a aba ou perder a conexão — ela continua.
- Cada trecho é **gravado no disco na hora**. Se o Mac desligar, a bateria
  acabar ou o app fechar, o que já foi feito fica salvo.
- Ao reabrir o app, um aviso mostra a transcrição não concluída com um botão
  **"Retomar"**, que continua **exatamente de onde parou** (sem refazer tudo).
- Enquanto trabalha, o app **impede o Mac de hibernar** (via `caffeinate`).

> Onde fica salvo: numa pasta `trabalhos/` dentro do projeto (fica só no seu
> computador, não vai para o GitHub).

## ▶️ Como usar (jeito fácil)

Dê **duplo clique** no arquivo **`iniciar.command`**.

- Na **primeira vez**, ele prepara tudo sozinho (leva alguns minutos).
- Depois, o navegador abre automaticamente em `http://localhost:5000`.
- Arraste seu áudio, clique em **Transcrever** e pronto.

> Na 1ª transcrição, o programa também baixa o modelo de IA (uma vez só).
> Para **parar**, feche a janela do Terminal que abriu ou pressione `Ctrl + C`.

## ▶️ Como usar (pelo Terminal)

```bash
cd transcritor-audio
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python app.py
```

Também dá para transcrever direto pela linha de comando, sem a página web:

```bash
.venv/bin/python transcrever.py caminho/do/audio.mp3 equilibrado
```

## 🎧 Formatos de áudio aceitos

mp3, m4a, wav, aac, ogg, flac, mp4, aiff, wma, opus

## 📁 Estrutura do projeto

| Arquivo                  | Para que serve                                    |
| ------------------------ | ------------------------------------------------- |
| `app.py`                 | O servidor web e a página de upload               |
| `transcrever.py`         | O motor de transcrição (pode rodar sozinho no CLI)|
| `templates/index.html`   | A interface web (arrastar e soltar)               |
| `requirements.txt`       | Lista das bibliotecas necessárias                 |
| `iniciar.command`        | Atalho para abrir o app com duplo clique          |

## 🛠️ Tecnologias

- 🐍 **Python 3**
- 🤖 **faster-whisper** (transcrição por IA, local)
- 🌐 **Flask** (servidor web)

## ⚡ Sobre a velocidade

A transcrição roda no processador do seu Mac. Áudios longos ou o modo
**Preciso** demoram mais. Se quiser mais velocidade, use o modo **Rápido**
ou **Equilibrado**.

---

Feito com a ajuda do **Claude Code**.
