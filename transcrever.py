"""
Motor de transcricao de audio.

Usa o faster-whisper (versao otimizada do Whisper, da OpenAI) rodando
localmente no computador. Nenhum audio sai da sua maquina.

Este arquivo pode ser usado de duas formas:

1) Importado pela interface web (app.py).
2) Direto pela linha de comando:

       python transcrever.py caminho/do/audio.mp3
"""

from faster_whisper import WhisperModel

# Guardamos os modelos ja carregados em memoria para nao recarregar a cada uso.
_cache_modelos = {}

# Modelos disponiveis, do mais rapido ao mais preciso.
MODELOS = {
    "rapido": "base",       # ~145 MB - rapido, boa para testes
    "equilibrado": "small",  # ~484 MB - bom equilibrio (padrao)
    "preciso": "medium",     # ~1.5 GB - mais preciso, mais lento
}


def carregar_modelo(nome_amigavel: str = "equilibrado") -> WhisperModel:
    """Carrega (uma unica vez) e devolve o modelo Whisper escolhido."""
    tamanho = MODELOS.get(nome_amigavel, nome_amigavel)
    if tamanho not in _cache_modelos:
        # device="cpu" e compute_type="int8" = compatibilidade e velocidade no Mac.
        _cache_modelos[tamanho] = WhisperModel(
            tamanho, device="cpu", compute_type="int8"
        )
    return _cache_modelos[tamanho]


def _formatar_tempo(segundos: float) -> str:
    """Converte segundos em HH:MM:SS,mmm (formato usado em legendas .srt)."""
    horas = int(segundos // 3600)
    minutos = int((segundos % 3600) // 60)
    seg = int(segundos % 60)
    milis = int((segundos - int(segundos)) * 1000)
    return f"{horas:02d}:{minutos:02d}:{seg:02d},{milis:03d}"


def gerar_srt(segmentos) -> str:
    """Monta o conteudo de um arquivo de legenda .srt a partir dos segmentos."""
    linhas = []
    for i, seg in enumerate(segmentos, start=1):
        linhas.append(str(i))
        linhas.append(f"{_formatar_tempo(seg.start)} --> {_formatar_tempo(seg.end)}")
        linhas.append(seg.text.strip())
        linhas.append("")  # linha em branco entre blocos
    return "\n".join(linhas)


def transcrever_stream(caminho_audio: str, modelo: str = "equilibrado", idioma=None):
    """
    Versao "ao vivo" da transcricao: em vez de esperar terminar tudo, vai
    devolvendo o progresso conforme o audio e processado.

    Cada item devolvido e um dicionario com uma chave "tipo":
        "status"    -> mensagem de andamento (ex.: preparando o modelo)
        "inicio"    -> idioma detectado e duracao total do audio
        "progresso" -> porcentagem concluida + texto parcial ate agora
        "fim"       -> resultado final completo (texto, idioma, duracao, srt)

    Assim a interface consegue mostrar barra de progresso e o texto surgindo.
    """
    yield {"tipo": "status", "mensagem": "Preparando o modelo (na 1a vez pode baixar alguns arquivos, aguarde)..."}
    model = carregar_modelo(modelo)

    yield {"tipo": "status", "mensagem": "Analisando o audio..."}
    segmentos_gen, info = model.transcribe(
        caminho_audio,
        language=idioma,      # None = detecta sozinho
        vad_filter=True,       # ignora trechos de silencio
        beam_size=5,
    )

    duracao = info.duration or 0
    yield {"tipo": "inicio", "idioma": info.language, "duracao": duracao}

    segmentos = []
    partes = []
    for seg in segmentos_gen:
        segmentos.append(seg)
        partes.append(seg.text.strip())
        porcentagem = min(100.0, (seg.end / duracao * 100)) if duracao else 0.0
        yield {
            "tipo": "progresso",
            "porcentagem": round(porcentagem, 1),
            "tempo_atual": round(seg.end, 1),
            "texto_parcial": " ".join(partes).strip(),
        }

    yield {
        "tipo": "fim",
        "texto": " ".join(partes).strip(),
        "idioma": info.language,
        "duracao": duracao,
        "srt": gerar_srt(segmentos),
    }


def transcrever(caminho_audio: str, modelo: str = "equilibrado", idioma=None):
    """
    Transcreve um arquivo de audio e devolve o resultado completo de uma vez.

    (Usado pela linha de comando. A interface web usa transcrever_stream.)

    Retorna um dicionario com o texto, o idioma detectado, a duracao e o .srt.
    """
    final = None
    for evento in transcrever_stream(caminho_audio, modelo=modelo, idioma=idioma):
        if evento["tipo"] == "fim":
            final = evento
    return {chave: final[chave] for chave in ("texto", "idioma", "duracao", "srt")}


if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("Uso: python transcrever.py caminho/do/audio.mp3 [rapido|equilibrado|preciso]")
        sys.exit(1)

    arquivo = sys.argv[1]
    qual_modelo = sys.argv[2] if len(sys.argv) > 2 else "equilibrado"

    print(f"Transcrevendo '{arquivo}' com o modelo '{qual_modelo}'...")
    resultado = transcrever(arquivo, modelo=qual_modelo)
    print(f"\nIdioma detectado: {resultado['idioma']}")
    print(f"Duracao: {resultado['duracao']:.1f}s\n")
    print("--- TEXTO ---")
    print(resultado["texto"])
