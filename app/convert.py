"""Conversor: muda a qualidade/formato de vídeos e transforma vídeo em áudio (ffmpeg)."""
import json
import re
import subprocess
import threading
import time
import traceback
import uuid
from pathlib import Path

from . import config, ingest

DIR = config.DATA.parent / "converter"
JOBS = DIR / "jobs.json"
LOCK = threading.RLock()

VIDEO_FORMATS = {   # nome: (extensão, codec de vídeo, codec de áudio)
    "mp4": (".mp4", "h264", "aac"),
    "mp4_hevc": (".mp4", "hevc", "aac"),
    "mov": (".mov", "h264", "aac"),
    "webm": (".webm", "vp9", "opus"),
}
AUDIO_FORMATS = {   # nome: (extensão, argumentos)
    "mp3": (".mp3", ["-c:a", "libmp3lame"]),
    "m4a": (".m4a", ["-c:a", "aac"]),
    "wav": (".wav", ["-c:a", "pcm_s16le"]),
    "flac": (".flac", ["-c:a", "flac"]),
    "opus": (".opus", ["-c:a", "libopus"]),
}
QUALITY_VT = {"maxima": 80, "alta": 68, "equilibrada": 55, "leve": 42}       # VideoToolbox -q:v
QUALITY_VP9 = {"maxima": 24, "alta": 30, "equilibrada": 34, "leve": 40}      # VP9 -crf


def load() -> list:
    try:
        return json.loads(JOBS.read_text())
    except Exception:
        return []


def save(jobs):
    DIR.mkdir(parents=True, exist_ok=True)
    tmp = JOBS.with_suffix(".tmp")
    tmp.write_text(json.dumps(jobs, ensure_ascii=False, indent=1))
    tmp.replace(JOBS)


def update(jid, **kw):
    with LOCK:
        jobs = load()
        for j in jobs:
            if j["id"] == jid:
                j.update(kw)
        save(jobs)


def get(jid):
    return next((j for j in load() if j["id"] == jid), None)


def create(source: dict, mode: str, opts: dict) -> dict:
    j = {"id": "cv_" + uuid.uuid4().hex[:10], "created": time.time(), "source": source, "mode": mode, "opts": opts,
         "status": "na fila", "progress": 0, "error": None, "output": None}
    (DIR / j["id"]).mkdir(parents=True, exist_ok=True)
    with LOCK:
        jobs = load(); jobs.insert(0, j); save(jobs)
    return j


def safe_name(s):
    s = re.sub(r'[\\/:*?"<>|]+', "", s).strip().strip(".")
    return (s or "arquivo")[:90]


def probe(path: Path) -> dict:
    r = subprocess.run([config.FFPROBE, "-v", "error", "-show_entries",
                        "format=duration,size,bit_rate:stream=codec_type,codec_name,width,height,r_frame_rate,bit_rate",
                        "-of", "json", str(path)], capture_output=True, text=True)
    d = json.loads(r.stdout or "{}")
    fmt = d.get("format", {})
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), None)
    fps = None
    if v and v.get("r_frame_rate", "0/0") != "0/0":
        n, dd = v["r_frame_rate"].split("/")
        fps = round(float(n) / float(dd), 2) if float(dd) else None
    return {"duration": float(fmt.get("duration") or 0), "size": int(fmt.get("size") or path.stat().st_size),
            "width": v and v.get("width"), "height": v and v.get("height"), "fps": fps,
            "vcodec": v and v.get("codec_name"), "acodec": a and a.get("codec_name"), "has_audio": bool(a)}


def _run_ffmpeg(cmd, duration, on_progress):
    """Roda o ffmpeg lendo o progresso (out_time) para mostrar a porcentagem."""
    p = subprocess.Popen(cmd + ["-progress", "pipe:1", "-nostats"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    err = []
    threading.Thread(target=lambda: err.extend(p.stderr.readlines()), daemon=True).start()
    for line in p.stdout:
        if line.startswith("out_time_us=") and duration:
            try:
                on_progress(min(0.99, int(line.split("=")[1]) / 1e6 / duration))
            except ValueError:
                pass
    p.wait()
    if p.returncode != 0:
        raise RuntimeError("ffmpeg: " + "".join(err)[-600:])


def video_cmd(src: Path, out: Path, info: dict, o: dict):
    ext, vc, ac = VIDEO_FORMATS[o.get("format", "mp4")]
    cmd = [config.FFMPEG, "-v", "error", "-y", "-hwaccel", "videotoolbox", "-i", str(src)]
    vf = []
    res = o.get("resolution", "original")
    if res != "original" and info.get("height"):
        target = int(res)
        # mantém a proporção; a "altura" é o lado menor (funciona para vídeo vertical também)
        if (info["width"] or 0) >= (info["height"] or 0):
            vf.append(f"scale=-2:{target}:flags=lanczos")
        else:
            vf.append(f"scale={target}:-2:flags=lanczos")
    if o.get("fps") and o["fps"] != "original":
        vf.append(f"fps={o['fps']}")
    if o.get("enhance"):
        vf += ["hqdn3d=1.5:1.5:6:6", "unsharp=5:5:0.6:5:5:0.0"]
    if vf:
        cmd += ["-vf", ",".join(vf)]
    target_mb = o.get("target_mb")
    a_kbps = 128 if target_mb else 192
    if target_mb and info.get("duration"):
        # tamanho-alvo: bitrate = tamanho / duração (com 4% de folga para o contêiner)
        total_kbps = float(target_mb) * 8 * 1024 * 0.96 / info["duration"]
        v_kbps = max(150, int(total_kbps - a_kbps))
        if vc == "vp9":
            cmd += ["-c:v", "libvpx-vp9", "-b:v", f"{v_kbps}k", "-row-mt", "1", "-deadline", "good", "-cpu-used", "4"]
        else:
            cmd += ["-c:v", "libx264" if vc == "h264" else "libx265", "-b:v", f"{v_kbps}k",
                    "-maxrate", f"{int(v_kbps * 1.25)}k", "-bufsize", f"{v_kbps * 2}k", "-preset", "medium"]
            if vc == "hevc":
                cmd += ["-tag:v", "hvc1"]
    else:
        q = o.get("quality", "alta")
        if vc == "vp9":
            cmd += ["-c:v", "libvpx-vp9", "-crf", str(QUALITY_VP9[q]), "-b:v", "0", "-row-mt", "1",
                    "-deadline", "good", "-cpu-used", "4"]
        else:   # hardware do Mac: rápido
            cmd += ["-c:v", f"{'h264' if vc == 'h264' else 'hevc'}_videotoolbox", "-q:v", str(QUALITY_VT[q])]
            if vc == "hevc":
                cmd += ["-tag:v", "hvc1"]
    cmd += ["-pix_fmt", "yuv420p"]
    if info.get("has_audio"):
        cmd += ["-c:a", "libopus" if ac == "opus" else "aac", "-b:a", f"{a_kbps}k"]
    else:
        cmd += ["-an"]
    if ext in (".mp4", ".mov"):
        cmd += ["-movflags", "+faststart"]
    return cmd + [str(out)], ext


def audio_cmd(src: Path, out: Path, o: dict):
    ext, args = AUDIO_FORMATS[o.get("format", "mp3")]
    cmd = [config.FFMPEG, "-v", "error", "-y", "-i", str(src), "-vn"] + args
    if o.get("format") in ("mp3", "m4a", "opus"):
        cmd += ["-b:a", f"{int(o.get('bitrate', 192))}k"]
    af = []
    if o.get("normalize"):
        af.append("loudnorm=I=-14:TP=-1.5:LRA=11")
    if af:
        cmd += ["-af", ",".join(af)]
    if o.get("mono"):
        cmd += ["-ac", "1"]
    if o.get("format") in ("mp3", "m4a", "opus", "flac"):
        cmd += ["-ar", "48000" if o.get("format") == "opus" else "44100"]
    return cmd + [str(out)], ext


def run(jid):
    j = get(jid)
    d = DIR / jid
    last = [0.0]

    def prog(x):
        if x - last[0] >= 0.02 or x >= 1:
            last[0] = x
            update(jid, progress=round(x, 3))

    try:
        src = j["source"]
        if src["type"] == "url":
            update(jid, status="baixando", progress=0)
            title = ingest.video_title(src["url"])
            update(jid, name=title)
            if j["mode"] == "audio":                     # só o áudio: muito mais rápido
                fmt = "bestaudio[ext=m4a]/bestaudio"
            else:
                h = j["opts"].get("resolution", "original")
                cap = 2160 if h == "original" else max(int(h), 1080)
                fmt = f"bv*[height<={cap}]+ba/b[height<={cap}]/b"
            ingest._stream([config.YTDLP, "--no-warnings", "--no-playlist", "--newline",
                            "--progress-template", "download:PCT %(progress._percent_str)s", "-f", fmt,
                            "--merge-output-format", "mkv", "-o", str(d / "input.%(ext)s"), src["url"]],
                           r"PCT\s+([\d.]+)%", lambda x: prog(x * 0.999))
            inp = next(f for f in d.glob("input.*") if not f.name.endswith((".part", ".ytdl")))
            base = safe_name(title)
        else:
            inp = Path(src["path"])
            base = safe_name(src.get("name") or inp.stem)
        info = probe(inp)
        update(jid, status="convertendo", progress=0, input_info=info, name=j.get("name") or base)
        if j["mode"] == "audio":
            if not info["has_audio"]:
                raise RuntimeError("esse vídeo não tem áudio")
            cmd, ext = audio_cmd(inp, d / "tmp", j["opts"])
        else:
            if not info.get("width"):
                raise RuntimeError("isso não é um vídeo")
            cmd, ext = video_cmd(inp, d / "tmp", info, j["opts"])
        out = d / (base + ext)
        cmd[-1] = str(d / ("saida" + ext))
        last[0] = 0
        _run_ffmpeg(cmd, info["duration"], prog)
        (d / ("saida" + ext)).replace(out)
        if src["type"] == "url":
            inp.unlink(missing_ok=True)
        update(jid, status="pronto", progress=1, output=out.name, output_info=probe(out), done_at=time.time())
    except Exception as e:
        traceback.print_exc()
        update(jid, status="erro", error=str(e)[-500:])


_q = []
_cv = threading.Condition()


def enqueue(jid):
    with _cv:
        _q.append(jid)
        _cv.notify()


def _worker():
    while True:
        with _cv:
            while not _q:
                _cv.wait()
            jid = _q.pop(0)
        if get(jid):
            run(jid)


def start():
    threading.Thread(target=_worker, daemon=True).start()
    for j in load():                                   # retoma o que ficou pela metade
        if j["status"] in ("na fila", "baixando", "convertendo"):
            enqueue(j["id"])
