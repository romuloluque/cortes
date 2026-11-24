import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.environ.get("CORTES_DATA", ROOT / "data" / "projects"))
MODELS = ROOT / "models"
FONTS = ROOT / "assets" / "fonts"
WEB = ROOT / "web"

WHISPER_BIN = "/opt/homebrew/bin/whisper-cli"
WHISPER_MODEL = MODELS / "ggml-large-v3-turbo-q5_0.bin"
FACE_MODEL = MODELS / "face_landmarker.task"

FFMPEG = "/opt/homebrew/bin/ffmpeg"
FFPROBE = "/opt/homebrew/bin/ffprobe"
YTDLP = "/opt/homebrew/bin/yt-dlp"
CLAUDE = str(Path.home() / ".local" / "bin" / "claude")

# Saída vertical
OUT_W, OUT_H, OUT_FPS = 1080, 1920, 30

# Modelo do Claude que escolhe os cortes (o mais capaz) e o que revisa legendas
CLAUDE_SELECT_MODEL = "opus"
CLAUDE_FIX_MODEL = "sonnet"

DATA.mkdir(parents=True, exist_ok=True)

# Padrão monetizável (obrigatório): TikTok só paga vídeos acima de 1 min; YouTube Shorts aceita até 3 min.
MONET_MIN = 61          # duração mínima do vídeo final (s)
MONET_MAX = 90          # duração-alvo máxima dos cortes (s)
MONET_HARD_MAX = 175    # limite absoluto (Shorts: até 180 s)
