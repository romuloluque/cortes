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


def video_info(url: str) -> dict:
    """Título, canal e link do vídeo original (para dar crédito na descrição)."""
    out = run([config.YTDLP, "--no-warnings", "--no-playlist", "--skip-download", "--print",
               "%(title)s\t%(channel,uploader)s\t%(channel_url,uploader_url)s\t%(webpage_url)s", url])
    line = (out.strip().splitlines() or [""])[-1].split("\t")
    line += [""] * (4 - len(line))
    clean = lambda v: "" if v in ("NA", "None") else v
    return {"title": clean(line[0]) or url, "channel": clean(line[1]), "channel_url": clean(line[2]), "url": clean(line[3]) or url}


def video_title(url: str) -> str:
    out = run([config.YTDLP, "--no-warnings", "--no-playlist", "--print", "%(title)s", "--skip-download", url])
    return out.strip().splitlines()[-1] if out.strip() else url


def _stream(cmd, pattern, on_progress):
    """Roda um comando e chama on_progress(0..1) a cada porcentagem que ele imprimir."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    tail = []
    for line in p.stdout:
        tail = (tail + [line])[-30:]
        m = re.search(pattern, line)
        if m and on_progress:
            on_progress(min(1.0, float(m.group(1)) / 100))
    p.wait()
    if p.returncode != 0:
        raise RuntimeError(f"{Path(cmd[0]).name} falhou:\n{''.join(tail)[-2000:]}")


def download(url: str, pdir: Path, on_progress=None, section=None):
    """Baixa até 1080p (vídeo e áudio separados; o progresso soma os dois)."""
    part = {"n": 0, "last": 0.0}

    def prog(x):
        if x < part["last"] - 0.5:          # começou o 2º arquivo (áudio)
            part["n"] += 1
        part["last"] = x
        if on_progress:
            on_progress(min(1.0, x * 0.95 if part["n"] == 0 else 0.95 + x * 0.05))

    extra = []
    if section:                                   # baixa só o trecho pedido
        a, b = section
        extra = ["--download-sections", f"*{a:.0f}-{b:.0f}" if b else f"*{a:.0f}-inf"]
    _stream([config.YTDLP, "--no-warnings", "--no-playlist", "--newline", *extra,
             "--progress-template", "download:PCT %(progress._percent_str)s",
             "-f", "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/bv*[height<=1080]+ba/b",
             "--merge-output-format", "mp4", "-o", str(pdir / "source.%(ext)s"), url],
            r"PCT\s+([\d.]+)%", prog)
    if not (pdir / "source.mp4").exists():
        src = next(f for f in pdir.glob("source.*") if not f.name.endswith((".part", ".ytdl")))
        run([config.FFMPEG, "-v", "error", "-y", "-i", str(src), "-c", "copy", str(pdir / "source.mp4")])
        src.unlink()


def parse_time(txt) -> float | None:
    """'1:02:03', '62:03', '3723' ou '' → segundos (None se vazio)."""
    txt = str(txt or "").strip().replace(",", ".")
    if not txt:
        return None
    parts = txt.split(":")
    if len(parts) > 3 or not all(re.fullmatch(r"\d+(\.\d+)?", x) for x in parts):
        raise ValueError(f"tempo inválido: {txt!r} (use 1:02:03, 62:03 ou 3723)")
    sec = 0.0
    for x in parts:
        sec = sec * 60 + float(x)
    return sec


def trim_source(pdir: Path, start: float, end: float | None):
    """Corta source.mp4 para o trecho [start, end] sem recodificar."""
    src, tmp = pdir / "source.mp4", pdir / "source.trim.mp4"
    cmd = [config.FFMPEG, "-v", "error", "-y", "-ss", f"{start:.3f}", "-i", str(src)]
    if end:
        cmd += ["-t", f"{end - start:.3f}"]
    run(cmd + ["-c", "copy", "-avoid_negative_ts", "make_zero", "-movflags", "+faststart", str(tmp)])
    tmp.replace(src)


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


def transcribe(pdir: Path, language="pt", on_progress=None):
    """Gera words.json: [{"w": palavra, "s": início, "e": fim}] e segments.json."""
    _stream([config.WHISPER_BIN, "-m", str(config.WHISPER_MODEL), "-f", str(pdir / "audio.wav"),
             "-l", language, "-ojf", "-of", str(pdir / "whisper"), "-t", "8", "-np", "-pp",
             "-bs", "1", "-bo", "1"],
            r"progress\s*=\s*(\d+)%", on_progress)
    return parse_whisper(pdir)


# o whisper censura palavrões (principalmente em inglês) com asteriscos; a legenda mostra a palavra real
UNCENSOR = {
    "f": ["fuck", "fucking", "fucked", "fucker", "fucks", "foda", "fodase", "foda-se"],
    "s": ["shit", "shitty"], "b": ["bitch", "bitches", "buceta"], "a": ["asshole", "ass"],
    "d": ["damn", "dick"], "p": ["porra", "puta", "puto", "pussy"], "c": ["caralho", "cacete", "cunt", "cock"],
    "m": ["merda", "motherfucker"], "v": ["viado"],
}


def uncensor(word: str) -> str:
    m = re.match(r"^([\"'(¿¡]*)([A-Za-zÀ-ÿ]+)\*+([A-Za-zÀ-ÿ-]*)([.,!?…:;\"')]*)$", word)
    if not m:
        return word
    pre, head, tail, post = m.groups()
    n_stars = len(word) - len(pre) - len(head) - len(tail) - len(post)
    for cand in UNCENSOR.get(head[0].lower(), []):
        if (cand.lower().startswith(head.lower()) and cand.lower().endswith(tail.lower())
                and len(cand) == len(head) + n_stars + len(tail)):
            full = cand if head[0].islower() else cand[0].upper() + cand[1:]
            return pre + full + post
    return word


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
        seg_words = [dict(w, w=uncensor(w["w"])) for w in seg_words if w["w"]]
        if not seg_words:
            continue
        segments.append({"s": seg_words[0]["s"], "e": seg_words[-1]["e"],
                         "text": " ".join(w["w"] for w in seg_words), "i0": len(words)})
        words.extend(seg_words)
    # remove alucinações típicas do whisper em silêncio
    junk = re.compile(r"^(legendas? pela comunidade|obrigad[oa] por assistir|inscreva-se)", re.I)
    segments = [s for s in segments if not junk.match(s["text"])]
    (pdir / "words.json").write_text(json.dumps(words, ensure_ascii=False))
    (pdir / "segments.json").write_text(json.dumps(segments, ensure_ascii=False))
    return words, segments
