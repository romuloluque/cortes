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


class Stalled(RuntimeError):
    pass


def _stream(cmd, pattern, on_progress, watch=None, stall=120, poll=None):
    """Roda um comando e chama on_progress(0..1) a cada porcentagem que ele imprimir.
    watch: função que devolve quantos bytes já foram gravados. Se não crescer por `stall` segundos, mata o
    processo e levanta Stalled (antes, um link do YouTube que caía deixava o download parado para sempre).
    poll: função chamada a cada 2 s (ex.: progresso estimado pelo tamanho do arquivo)."""
    import threading
    import time
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    tail, state = [], {"stalled": False}

    def watchdog():
        last, t = -1, time.time()
        while p.poll() is None:
            time.sleep(2)
            n = watch() if watch else 0
            if poll:
                try:
                    poll(n)
                except Exception:
                    pass
            if n != last:
                last, t = n, time.time()
            elif watch and time.time() - t > stall:
                state["stalled"] = True
                p.kill()
                for c in _children(p.pid):            # o ffmpeg que o yt-dlp abriu também
                    subprocess.run(["kill", "-9", str(c)], capture_output=True)
                return
    threading.Thread(target=watchdog, daemon=True).start()
    for line in p.stdout:
        tail = (tail + [line])[-30:]
        m = re.search(pattern, line)
        if m and on_progress:
            on_progress(min(1.0, float(m.group(1)) / 100))
    p.wait()
    if state["stalled"]:
        raise Stalled(f"o download ficou {stall} s parado")
    if p.returncode != 0:
        raise RuntimeError(f"{Path(cmd[0]).name} falhou:\n{''.join(tail)[-2000:]}")


def _children(pid):
    r = subprocess.run(["pgrep", "-P", str(pid)], capture_output=True, text=True)
    out = [int(x) for x in r.stdout.split()]
    return out + [g for c in out for g in _children(c)]


FMT = "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/bv*[height<=1080]+ba/b"


def _fmt_info(url):
    """(kbit/s, tamanho aproximado em bytes) do formato que vai ser baixado."""
    try:
        out = run([config.YTDLP, "--no-warnings", "--no-playlist", "-f", FMT, "--print", "%(tbr)s %(filesize_approx)s", url])
        kb, sz = (out.strip().splitlines()[-1].split() + ["NA"])[:2]
        return (float(kb) if kb != "NA" else None), (int(float(sz)) if sz not in ("NA", "None") else None)
    except Exception:
        return None, None


def download(url: str, pdir: Path, on_progress=None, section=None, tries=3):
    """Baixa até 1080p (vídeo e áudio separados; o progresso soma os dois).
    Trecho: baixa o vídeo inteiro com várias conexões (~20 MB/s) e corta no Mac em segundos. Baixar só o trecho
    obriga o ffmpeg a usar 1 conexão, que o YouTube limita (~170 KB/s: horas). Esse modo lento só é usado se
    faltar espaço em disco para o vídeo inteiro. Se travar ou cair, tenta de novo com um link novo."""
    part = {"n": 0, "last": 0.0}

    def prog(x):
        if x < part["last"] - 0.5:          # começou o 2º arquivo (áudio)
            part["n"] += 1
        part["last"] = x
        if on_progress:
            on_progress(min(1.0, x * 0.95 if part["n"] == 0 else 0.95 + x * 0.05))

    def written():
        return sum(f.stat().st_size for f in pdir.glob("source.*") if f.exists())

    extra, poll, trim_after = ["-N", "8"], None, None   # 8 pedaços ao mesmo tempo
    if section:
        a, b = section
        kbps, size = _fmt_info(url)
        free = shutil.disk_usage(pdir).free
        if size and size * 1.15 + 3e9 < free:      # cabe o vídeo inteiro: baixa rápido e corta depois
            trim_after = (a, b)
        else:                                      # pouco espaço: só o trecho, pelo ffmpeg (lento)
            extra = ["--download-sections", f"*{a:.0f}-{b:.0f}" if b else f"*{a:.0f}-inf",
                     # se a conexão cair, o ffmpeg reconecta; se não voltar em 30 s, dá erro em vez de travar
                     "--downloader-args", "ffmpeg_i:-reconnect 1 -reconnect_streamed 1 -reconnect_on_network_error 1 "
                                          "-reconnect_delay_max 20 -rw_timeout 30000000"]
            if kbps and b:                         # o ffmpeg não informa %: estima pelo tamanho gravado
                est = kbps * 1000 / 8 * (b - a)
                poll = lambda n: on_progress and n and on_progress(min(0.97, n / est))
    mode = "trecho" if section and not trim_after else "inteiro"
    mf = pdir / ".download-mode"
    if mf.exists() and mf.read_text() != mode:     # sobra de outro modo não pode ser continuada
        for f in pdir.glob("source.*"):
            f.unlink(missing_ok=True)
    mf.write_text(mode)
    last_err = None
    for attempt in range(tries):
        if section and not trim_after:            # trecho pelo ffmpeg não continua de onde parou: recomeça limpo
            for f in pdir.glob("source.*"):        # (download completo o yt-dlp continua sozinho do .part)
                f.unlink(missing_ok=True)
        try:
            _stream([config.YTDLP, "--no-warnings", "--no-playlist", "--newline", *extra,
                     "--progress-template", "download:PCT %(progress._percent_str)s",
                     "-f", FMT, "--merge-output-format", "mp4", "-o", str(pdir / "source.%(ext)s"), url],
                    r"PCT\s+([\d.]+)%", prog, watch=written, stall=120, poll=poll)
            break
        except RuntimeError as e:                 # Stalled ou erro de rede: tenta de novo com link novo
            last_err = e
            print(f"download falhou (tentativa {attempt + 1}/{tries}):", str(e)[:200])
    else:
        raise RuntimeError(f"o download falhou {tries} vezes: {last_err}")
    if not (pdir / "source.mp4").exists():
        src = next(f for f in pdir.glob("source.*") if not f.name.endswith((".part", ".ytdl")))
        run([config.FFMPEG, "-v", "error", "-y", "-i", str(src), "-c", "copy", str(pdir / "source.mp4")])
        src.unlink()
    if trim_after:
        trim_source(pdir, *trim_after)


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
