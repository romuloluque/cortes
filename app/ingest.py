"""Baixa (yt-dlp) ou copia o vídeo, extrai o áudio e transcreve com whisper.cpp."""
import json
import re
import shutil
import subprocess
from pathlib import Path

from . import config


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        raise RuntimeError(f"{Path(cmd[0]).name} falhou:\n{(r.stderr or r.stdout)[-2000:]}")
    return r.stdout


def probe(path: Path) -> dict:
    out = run([config.FFPROBE, "-v", "error", "-select_streams", "v:0",
               "-show_entries", "stream=width,height,r_frame_rate:format=duration",
               "-of", "json", str(path)])
    d = json.loads(out)
    st = d["streams"][0]
    num, den = st["r_frame_rate"].split("/")
    return {"width": st["width"], "height": st["height"],
            "fps": float(num) / float(den), "duration": float(d["format"]["duration"])}


def download(url: str, pdir: Path) -> str:
    """Baixa até 1080p. Devolve o título."""
    title = run([config.YTDLP, "--no-warnings", "--print", "%(title)s", "--skip-download", url]).strip()
    run([config.YTDLP, "-q", "--no-warnings", "--no-playlist",
         "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/bv*[height<=1080]+ba/b",
         "--merge-output-format", "mp4", "-o", str(pdir / "source.%(ext)s"), url])
    src = next(pdir.glob("source.*"))
    if src.suffix != ".mp4":
        run([config.FFMPEG, "-v", "error", "-y", "-i", str(src), "-c", "copy", str(pdir / "source.mp4")])
        src.unlink()
    return title.splitlines()[-1] if title else url


def import_file(path: Path, pdir: Path):
    dst = pdir / "source.mp4"
    if path.suffix.lower() in (".mp4", ".mov", ".m4v"):
        shutil.move(str(path), dst) if path.parent == pdir else shutil.copy(path, dst)
    else:
        run([config.FFMPEG, "-v", "error", "-y", "-i", str(path), "-c:v", "libx264",
             "-preset", "veryfast", "-crf", "18", "-c:a", "aac", str(dst)])
        if path.parent == pdir:
            path.unlink()


def extract_audio(pdir: Path):
    run([config.FFMPEG, "-v", "error", "-y", "-i", str(pdir / "source.mp4"),
         "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(pdir / "audio.wav")])


def transcribe(pdir: Path, language="pt"):
    """Gera words.json: [{"w": palavra, "s": início, "e": fim}] e segments.json."""
    run([config.WHISPER_BIN, "-m", str(config.WHISPER_MODEL), "-f", str(pdir / "audio.wav"),
         "-l", language, "-ojf", "-of", str(pdir / "whisper"), "-t", "8", "-np"])
    return parse_whisper(pdir)


def parse_whisper(pdir: Path):
    raw = json.loads((pdir / "whisper.json").read_text())
    words, segments = [], []
    for seg in raw["transcription"]:
        seg_words = []
        for tok in seg.get("tokens", []):
            txt = tok["text"]
            if txt.startswith("[_") or txt.startswith("<|"):
                continue
            s, e = tok["offsets"]["from"] / 1000, tok["offsets"]["to"] / 1000
            if txt.startswith(" ") or not seg_words:
                seg_words.append({"w": txt.strip(), "s": s, "e": e})
            else:  # continuação da palavra (sub-token ou pontuação)
                seg_words[-1]["w"] += txt
                seg_words[-1]["e"] = e
        seg_words = [w for w in seg_words if w["w"]]
        if not seg_words:
            continue
        segments.append({"s": seg_words[0]["s"], "e": seg_words[-1]["e"],
                         "text": seg["text"].strip(), "i0": len(words)})
        words.extend(seg_words)
    # remove alucinações típicas do whisper em silêncio
    junk = re.compile(r"^(legendas? pela comunidade|obrigad[oa] por assistir|inscreva-se)", re.I)
    segments = [s for s in segments if not junk.match(s["text"])]
    (pdir / "words.json").write_text(json.dumps(words, ensure_ascii=False))
    (pdir / "segments.json").write_text(json.dumps(segments, ensure_ascii=False))
    return words, segments
