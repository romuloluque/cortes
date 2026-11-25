#!/bin/zsh
# Instala o sistema de cortes num Mac com Apple Silicon (M1/M2/M3/M4).
set -e
cd "$(dirname "$0")"

[[ "$(uname -m)" == "arm64" ]] || { echo "Precisa de um Mac com chip Apple (M1 ou mais novo)."; exit 1; }
command -v brew >/dev/null || { echo "Instale o Homebrew primeiro: https://brew.sh"; exit 1; }

echo "→ Instalando ffmpeg, whisper.cpp, yt-dlp, espeak-ng e Python 3.12…"
brew install ffmpeg whisper-cpp yt-dlp python@3.12 espeak-ng

echo "→ Criando ambiente Python…"
/opt/homebrew/bin/python3.12 -m venv .venv
.venv/bin/pip install -q --upgrade pip
.venv/bin/pip install -q -r requirements.txt

echo "→ Instalando a narração por IA (Qwen3-TTS no Mac)…"
/opt/homebrew/bin/python3.12 -m venv .venv-voz
.venv-voz/bin/pip install -q --upgrade pip
.venv-voz/bin/pip install -q -r requirements-voz.txt
echo "  (os modelos de voz, ~2 GB, baixam sozinhos no primeiro uso)"

echo "→ Baixando modelos (~580 MB)…"
mkdir -p models data/projects
[[ -f models/ggml-large-v3-turbo-q5_0.bin ]] || curl -L --progress-bar -o models/ggml-large-v3-turbo-q5_0.bin \
  https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo-q5_0.bin
[[ -f models/face_landmarker.task ]] || curl -sL -o models/face_landmarker.task \
  https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task

if [[ -x "$HOME/.local/bin/claude" ]]; then
  echo "✓ Claude Code encontrado."
else
  echo "⚠ Falta o Claude Code (é ele que escolhe os cortes). Instale com:"
  echo "    curl -fsSL https://claude.ai/install.sh | bash"
  echo "  e rode 'claude' uma vez para entrar na sua conta."
fi
echo "→ Preparando a IA de vídeo do Mac (conversor: 60 fps com quadros criados)…"
mkdir -p bin
xcrun swiftc -O -swift-version 5 tools/vtenhance.swift -o bin/vtenhance 2>/dev/null \
  && echo "✓ IA de vídeo pronta." || echo "⚠ IA de vídeo indisponível (precisa do macOS 26 ou mais novo); o resto funciona normal."
chmod +x cortes.command
echo "✓ Pronto. Para abrir: dois cliques em cortes.command"
