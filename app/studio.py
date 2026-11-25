"""Estúdio: editor de vídeo com linha do tempo (várias faixas), feito para criadores.

Projeto (edit.json):
  format {w, h, fps}, bg, duck (abaixa a música quando alguém fala), loudness (LUFS)
  tracks [{id, kind: video|audio|text, name, role: voice|music|sfx (áudio), muted, hidden}]  (de cima para baixo)
  items  [{id, track, type: video|image|audio|text|caption, start, ...}]
    mídia:  media, in, out (segundos da fonte), speed, volume, fadein, fadeout,
            x, y (deslocamento do centro, fração da tela), scale, rot, opacity, fit: cover|contain, anim
    texto:  text, font, size, color, stroke, stroke_color, box, box_color, shadow, align, anim, dur, x, y, scale
    legenda: words [{w, s, e}] (tempo da linha do tempo), style, y, dur

A prévia é feita no navegador (proxy leve); o render final usa os originais: ffmpeg monta vídeo e áudio e
o Python desenha textos e legendas (as mesmas do gerador de cortes) numa camada transparente por cima.
"""
import base64
import json
import re
import shutil
import subprocess
import threading
import time
import traceback
import uuid
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import config
from .captions import STYLES, CaptionRenderer

DIR = config.ROOT / "data" / "studio"
MEDIA = DIR / "media"
PROJ = DIR / "projects"
LOCK = threading.RLock()
for d in (MEDIA, PROJ):
    d.mkdir(parents=True, exist_ok=True)

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".mts", ".ts", ".flv", ".3gp"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".heic", ".tif", ".tiff"}
AUDIO_EXT = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".opus", ".aif", ".aiff", ".wma"}

FONTS = {   # nome no editor: (arquivo, variação)
    "Montserrat Black": ("Montserrat.ttf", "Black"),
    "Montserrat Bold": ("Montserrat.ttf", "Bold"),
    "Montserrat": ("Montserrat.ttf", "Medium"),
    "Anton": ("Anton.ttf", None),
    "Poppins Black": ("Poppins-Black.ttf", None),
    "Poppins ExtraBold": ("Poppins-ExtraBold.ttf", None),
}


def _read(p, default):
    try:
        return json.loads(p.read_text())
    except Exception:
        return default


def _run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode:
        raise RuntimeError(r.stderr[-500:])
    return r.stdout


# ===================== biblioteca de mídia =====================
def media_list():
    return _read(DIR / "media.json", [])


def _save_media(ms):
    (DIR / "media.json").write_text(json.dumps(ms, ensure_ascii=False))


def media(mid):
    m = next((x for x in media_list() if x["id"] == mid), None)
    if not m:
        raise KeyError(mid)
    return m


def media_update(mid, **kw):
    with LOCK:
        ms = media_list()
        for m in ms:
            if m["id"] == mid:
                m.update(kw)
        _save_media(ms)


def probe(path: Path) -> dict:
    d = json.loads(_run([config.FFPROBE, "-v", "error", "-show_entries",
                         "stream=codec_type,width,height,r_frame_rate:stream_side_data=rotation:stream_tags=rotate:format=duration",
                         "-of", "json", str(path)]))
    out = {"duration": float(d.get("format", {}).get("duration") or 0), "has_audio": False, "has_video": False}
    for st in d.get("streams", []):
        if st.get("codec_type") == "audio":
            out["has_audio"] = True
        elif st.get("codec_type") == "video" and "width" not in out:
            w, h = st.get("width"), st.get("height")
            rot = 0
            for sd in st.get("side_data_list", []) or []:
                rot = int(sd.get("rotation", 0) or 0)
            rot = rot or int((st.get("tags") or {}).get("rotate", 0) or 0)
            if abs(rot) % 180 == 90:
                w, h = h, w                       # vídeo de celular gravado em pé
            num, den = (st.get("r_frame_rate") or "30/1").split("/")
            out.update(width=w, height=h, fps=round(float(num) / float(den or 1), 3), has_video=True)
    return out


def add_media(src: Path, name: str, move=False, origin=None, words=None):
    """Copia (ou move) um arquivo para a biblioteca e prepara prévia, miniaturas, onda e transcrição em segundo plano."""
    ext = src.suffix.lower()
    kind = "video" if ext in VIDEO_EXT else "image" if ext in IMAGE_EXT else "audio" if ext in AUDIO_EXT else None
    if not kind:
        raise ValueError("formato não suportado: " + (ext or "sem extensão"))
    mid = "m_" + uuid.uuid4().hex[:10]
    if ext in {".heic", ".tif", ".tiff", ".bmp", ".gif"} and kind == "image":
        dst = MEDIA / f"{mid}.png"
        Image.open(src).convert("RGBA").save(dst)
    else:
        dst = MEDIA / f"{mid}{ext}"
        (shutil.move if move else shutil.copy2)(str(src), str(dst))
    info = probe(dst) if kind != "image" else {}
    if kind == "image":
        with Image.open(dst) as im:
            info = {"width": im.width, "height": im.height, "duration": 5.0, "has_audio": False}
    if kind == "video" and not info.get("has_video"):
        kind = "audio"
    m = {"id": mid, "name": name or src.name, "kind": kind, "file": dst.name, "created": time.time(),
         "origin": origin or {}, **info, "status": "preparando"}
    if words is not None:
        m["words"], m["tx"] = words, "pronto"
    with LOCK:
        ms = media_list()
        ms.append(m)
        _save_media(ms)
    _prep_q.append(mid)
    _prep_ev.set()
    return m


def delete_media(mid):
    with LOCK:
        ms = media_list()
        m = next((x for x in ms if x["id"] == mid), None)
        _save_media([x for x in ms if x["id"] != mid])
    if m:
        for f in MEDIA.glob(mid + "*"):
            f.unlink(missing_ok=True)


def _prepare(mid):
    """Prévia leve (H.264 540p com quadro-chave a cada 0,5 s: arrastar a agulha fica instantâneo), miniaturas e onda."""
    m = media(mid)
    src = MEDIA / m["file"]
    upd = {}
    if m["kind"] == "video":
        proxy = MEDIA / f"{mid}.proxy.mp4"
        short = min(m.get("width") or 540, m.get("height") or 540)
        scale = "scale=-2:540" if (m.get("width") or 0) >= (m.get("height") or 0) else "scale=540:-2"
        cmd = [config.FFMPEG, "-v", "error", "-y", "-hwaccel", "videotoolbox", "-i", str(src),
               "-vf", (scale + ":flags=bilinear," if short > 540 else "") + "format=yuv420p",
               "-c:v", "h264_videotoolbox", "-b:v", "1800k", "-g", "15", "-r", str(min(30, m.get("fps") or 30)),
               "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-movflags", "+faststart", str(proxy)]
        _run(cmd)
        upd["proxy"] = proxy.name
        # tira de miniaturas: 1 quadro a cada `step` s, 160 px de altura, numa imagem só
        n = int(min(240, max(1, m["duration"] // 1)))
        step = max(m["duration"] / n, 0.5)
        n = max(1, int(m["duration"] / step))
        th = MEDIA / f"{mid}.strip.jpg"
        _run([config.FFMPEG, "-v", "error", "-y", "-i", str(proxy), "-vf",
              f"fps=1/{step:.3f},scale=-2:90,tile={n}x1", "-frames:v", "1", "-q:v", "6", str(th)])
        upd.update(strip=th.name, strip_step=step, strip_n=n)
    if m["kind"] == "image":
        th = MEDIA / f"{mid}.thumb.jpg"
        im = Image.open(src).convert("RGB")
        im.thumbnail((320, 320))
        im.save(th, quality=80)
        upd["thumb"] = th.name
    elif m["kind"] == "video":
        th = MEDIA / f"{mid}.thumb.jpg"
        _run([config.FFMPEG, "-v", "error", "-y", "-ss", f"{min(1.0, m['duration'] / 3):.2f}", "-i", str(src),
              "-frames:v", "1", "-vf", "scale=320:-2", "-q:v", "4", str(th)])
        upd["thumb"] = th.name
    if m.get("has_audio"):
        upd["wave"] = waveform(src, m["duration"])
    upd["status"] = "pronto"
    media_update(mid, **upd)
    if m.get("has_audio") and not m.get("words") and m["duration"] <= 4 * 3600:
        _tx_q.append(mid)
        _tx_ev.set()


def waveform(path, dur, per_sec=25):
    """Picos do áudio (0–255), `per_sec` por segundo, em base64."""
    p = subprocess.run([config.FFMPEG, "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                       capture_output=True)
    a = np.frombuffer(p.stdout, np.int16).astype(np.float32) / 32768
    if not len(a):
        return ""
    hop = max(1, 8000 // per_sec)
    n = len(a) // hop
    peaks = np.abs(a[:n * hop]).reshape(n, hop).max(1)
    peaks = np.sqrt(np.clip(peaks, 0, 1))                 # escala perceptiva: fala baixa ainda aparece
    return base64.b64encode((peaks * 255).astype(np.uint8).tobytes()).decode()


def _transcribe(mid):
    from . import voz
    m = media(mid)
    media_update(mid, tx="transcrevendo")
    try:
        words = voz.transcribe(MEDIA / m["file"])
        media_update(mid, words=words, tx="pronto")
    except Exception as e:
        traceback.print_exc()
        media_update(mid, tx="erro", tx_error=str(e)[:200])


_prep_q, _prep_ev = [], threading.Event()
_tx_q, _tx_ev = [], threading.Event()


def _loop(q, ev, fn, on_err=None):
    while True:
        ev.wait()
        while q:
            mid = q.pop(0)
            try:
                fn(mid)
            except KeyError:
                pass
            except Exception as e:
                traceback.print_exc()
                on_err and on_err(mid, e)
        ev.clear()


def start():
    threading.Thread(target=_loop, args=(_prep_q, _prep_ev, _prepare,
                                         lambda mid, e: media_update(mid, status="erro", error=str(e)[:300])),
                     daemon=True).start()
    threading.Thread(target=_loop, args=(_tx_q, _tx_ev, _transcribe), daemon=True).start()
    for m in media_list():
        if m.get("status") == "preparando":
            _prep_q.append(m["id"])
        elif m.get("tx") == "transcrevendo":
            _tx_q.append(m["id"])
    _prep_ev.set(); _tx_ev.set()
    for p in projects():
        r = p.get("render") or {}
        if r.get("status") in ("na fila", "renderizando"):
            set_render(p["id"], status="erro", error="o app fechou no meio do render: renderize de novo")


# ===================== projetos =====================
FORMATS = {"9:16": (1080, 1920), "16:9": (1920, 1080), "1:1": (1080, 1080), "4:5": (1080, 1350)}


def new_project(name="Projeto sem nome", fmt="9:16"):
    w, h = FORMATS.get(fmt, FORMATS["9:16"])
    sid = "s_" + uuid.uuid4().hex[:10]
    p = {"id": sid, "name": name, "created": time.time(), "updated": time.time(),
         "format": {"w": w, "h": h, "fps": 30, "ratio": fmt}, "bg": "#000000", "duck": True, "loudness": -14,
         "tracks": [{"id": "t_txt", "kind": "text", "name": "Texto"},
                    {"id": "t_v2", "kind": "video", "name": "Vídeo 2"},
                    {"id": "t_v1", "kind": "video", "name": "Vídeo 1"},
                    {"id": "t_voz", "kind": "audio", "name": "Narração", "role": "voice"},
                    {"id": "t_mus", "kind": "audio", "name": "Música", "role": "music"},
                    {"id": "t_sfx", "kind": "audio", "name": "Efeitos", "role": "sfx"}],
         "items": []}
    save_project(p)
    return p


def _pfile(sid):
    if not re.fullmatch(r"s_[0-9a-f]+", sid or ""):
        raise KeyError(sid)
    return PROJ / sid / "edit.json"


def project(sid):
    p = _read(_pfile(sid), None)
    if not p:
        raise KeyError(sid)
    return p


def projects():
    out = [_read(f, None) for f in PROJ.glob("*/edit.json")]
    return sorted([p for p in out if p], key=lambda p: -p.get("updated", 0))


def save_project(p):
    f = _pfile(p["id"])
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(p, ensure_ascii=False))
    tmp.replace(f)


def put_project(sid, body):
    """Salva o que o editor mandou (mantém o estado do render, que é do servidor)."""
    with LOCK:
        old = project(sid)
        keep = {k: old[k] for k in ("id", "created", "render", "exports") if k in old}
        p = {**body, **keep, "updated": time.time()}
        save_project(p)
        return p


def delete_project(sid):
    _pfile(sid)
    shutil.rmtree(PROJ / sid, ignore_errors=True)


def set_render(sid, **kw):
    with LOCK:
        p = project(sid)
        p["render"] = {**(p.get("render") or {}), **kw}
        save_project(p)
        return p


def origin(p):
    """Origem do conteúdo do projeto: a mais restritiva das mídias usadas (envios do usuário contam como próprios)."""
    rights = set()
    ms = {m["id"]: m for m in media_list()}
    for i in p.get("items", []):
        if i.get("media") in ms:
            rights.add((ms[i["media"]].get("origin") or {}).get("rights") or "")
    if not rights or rights <= {"proprio"}:
        return {"rights": "proprio"}
    if rights <= {"proprio", "autorizado"}:
        creds = [(ms[i["media"]].get("origin") or {}) for i in p.get("items", []) if i.get("media") in ms]
        c = next((o for o in creds if o.get("rights") == "autorizado"), {})
        return {**c, "rights": "autorizado"}
    return {"rights": ""}


def duration(p):
    return max([i["start"] + item_len(i) for i in p["items"]] or [0])


def item_len(i):
    if i["type"] in ("text", "caption"):
        return float(i.get("dur", 3))
    if i["type"] == "image":
        return float(i.get("dur", 5))
    return max(0.04, (i["out"] - i["in"]) / float(i.get("speed") or 1))


# ===================== desenho de textos =====================
@lru_cache(maxsize=64)
def _font(name, size):
    f, var = FONTS.get(name, FONTS["Montserrat Black"])
    font = ImageFont.truetype(str(config.FONTS / f), max(8, int(size)))
    if var:
        try:
            font.set_variation_by_name(var)
        except Exception:
            pass
    return font


def _hex(c, a=255):
    c = (c or "#ffffff").lstrip("#")
    if len(c) == 3:
        c = "".join(x * 2 for x in c)
    try:
        return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16), a)
    except ValueError:
        return (255, 255, 255, a)


def text_image(it, W):
    """RGBA do texto (sem animação), na escala da saída."""
    k = W / 1080
    size = float(it.get("size", 90)) * k * float(it.get("scale", 1) or 1)
    font = _font(it.get("font", "Montserrat Black"), size)
    txt = it.get("text", "")
    if it.get("upper"):
        txt = txt.upper()
    maxw = W * 0.88
    lines = []
    for para in txt.split("\n"):            # quebra automática de linha
        cur = ""
        for w in para.split(" "):
            t = (cur + " " + w).strip()
            if cur and font.getlength(t) > maxw:
                lines.append(cur); cur = w
            else:
                cur = t
        lines.append(cur)
    asc, desc = font.getmetrics()
    lh = int((asc + desc) * 1.08)
    stroke = int(float(it.get("stroke", 0)) * k)
    padx, pady = (int(size * 0.35), int(size * 0.18)) if it.get("box") else (stroke + 8, stroke + 6)
    tw = int(max([font.getlength(l) for l in lines] or [1]))
    sh = int(size * 0.06) if it.get("shadow") else 0
    Wi, Hi = tw + padx * 2 + sh, lh * len(lines) + pady * 2 + sh
    img = Image.new("RGBA", (max(1, Wi), max(1, Hi)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if it.get("box"):
        d.rounded_rectangle([0, 0, Wi - 1 - sh, Hi - 1 - sh], radius=int(size * 0.28), fill=_hex(it.get("box_color", "#000000"), 210))
    al = it.get("align", "center")
    if sh:
        shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
        sd = ImageDraw.Draw(shadow)
    for n, l in enumerate(lines):
        lw = font.getlength(l)
        x = padx + (0 if al == "left" else (tw - lw) if al == "right" else (tw - lw) / 2)
        y = pady + n * lh
        if sh:
            sd.text((x + sh, y + sh), l, font=font, fill=(0, 0, 0, 170), stroke_width=stroke, stroke_fill=(0, 0, 0, 170))
        d.text((x, y), l, font=font, fill=_hex(it.get("color", "#ffffff")),
               stroke_width=stroke, stroke_fill=_hex(it.get("stroke_color", "#000000")))
    if sh:
        shadow = shadow.filter(ImageFilter.GaussianBlur(sh * 0.8))
        img = Image.alpha_composite(shadow, img)
    return np.array(img)


def _paste(dst, src, cx, cy, alpha=1.0):
    """Cola RGBA `src` sobre RGBA `dst` (operador 'over'), centralizado em (cx, cy)."""
    h, w = src.shape[:2]
    H, W = dst.shape[:2]
    x0, y0 = int(round(cx - w / 2)), int(round(cy - h / 2))
    sx0, sy0 = max(0, -x0), max(0, -y0)
    X0, Y0, X1, Y1 = max(0, x0), max(0, y0), min(W, x0 + w), min(H, y0 + h)
    if X1 <= X0 or Y1 <= Y0:
        return
    s = src[sy0:sy0 + Y1 - Y0, sx0:sx0 + X1 - X0].astype(np.float32)
    d = dst[Y0:Y1, X0:X1].astype(np.float32)
    sa = s[..., 3:4] / 255 * alpha
    da = d[..., 3:4] / 255
    oa = sa + da * (1 - sa)
    rgb = (s[..., :3] * sa + d[..., :3] * da * (1 - sa)) / np.maximum(oa, 1e-6)
    dst[Y0:Y1, X0:X1, :3] = rgb.astype(np.uint8)
    dst[Y0:Y1, X0:X1, 3:4] = (oa * 255).astype(np.uint8)


def _anim(it, t, L):
    """(escala, alpha, dy em fração da tela, fração de letras visíveis) da animação de entrada/saída."""
    a = it.get("anim", "pop")
    sc, al, dy, chars = 1.0, 1.0, 0.0, 1.0
    if a == "pop":
        u = min(1, t / 0.14)
        sc = 0.75 + 0.25 * (1 - (1 - u) ** 3) + 0.06 * np.sin(min(1, t / 0.22) * np.pi)
    elif a == "fade":
        al = min(1, t / 0.25, max(0, (L - t) / 0.25))
    elif a == "slide":
        u = min(1, t / 0.3)
        dy, al = 0.06 * (1 - u) ** 3, u
    elif a == "typewriter":
        chars = min(1, t / max(0.3, min(L * 0.6, 0.05 * len(it.get("text", "")))))
    if a != "fade" and L - t < 0.12:
        al = max(0, (L - t) / 0.12)
    return sc, al, dy, chars


class Overlays:
    """Camada RGBA com textos e legendas para cada quadro."""

    def __init__(self, p, hidden_tracks):
        self.W, self.H = p["format"]["w"], p["format"]["h"]
        order = {t["id"]: n for n, t in enumerate(p["tracks"])}
        its = [i for i in p["items"] if i["type"] in ("text", "caption") and i["track"] not in hidden_tracks]
        self.items = sorted(its, key=lambda i: -order.get(i["track"], 0))     # faixa de cima por último
        self.cache = {}
        self.caps = {}
        self.k = min(self.W, self.H) / 1080

    def empty(self):
        return not self.items

    def frame(self, t):
        act = [i for i in self.items if i["start"] <= t < i["start"] + item_len(i)]
        if not act:
            return None
        out = np.zeros((self.H, self.W, 4), np.uint8)
        for it in act:
            lt = t - it["start"]
            cx = self.W / 2 + float(it.get("x", 0)) * self.W
            if it["type"] == "caption":
                cr = self.caps.get(it["id"])
                if cr is None:
                    ws = [dict(w, s=w["s"] - it["start"], e=w["e"] - it["start"]) for w in it.get("words", [])]
                    cr = self.caps[it["id"]] = CaptionRenderer(ws, it.get("style", "classico") if it.get("style") in STYLES else "classico")
                ov = cr.frame_overlay(lt)
                if ov:
                    img, sc = ov
                    sc *= self.k * float(it.get("scale", 1) or 1)
                    if abs(sc - 1) > 0.01:
                        img = np.array(Image.fromarray(img).resize((max(1, int(img.shape[1] * sc)), max(1, int(img.shape[0] * sc))), Image.BILINEAR))
                    _paste(out, img, cx, float(it.get("y", 0.72)) * self.H)
                continue
            L = item_len(it)
            sc, al, dy, chars = _anim(it, lt, L)
            if chars < 1:
                n = int(len(it.get("text", "")) * chars)
                key = (it["id"], n)
                if key not in self.cache:
                    self.cache[key] = text_image(dict(it, text=it.get("text", "")[:n] or " "), self.W)
                img = self.cache[key]
            else:
                key = (it["id"], -1)
                if key not in self.cache:
                    self.cache[key] = text_image(it, self.W)
                img = self.cache[key]
            if abs(sc - 1) > 0.01:
                img = np.array(Image.fromarray(img).resize((max(1, int(img.shape[1] * sc)), max(1, int(img.shape[0] * sc))), Image.BILINEAR))
            _paste(out, img, cx, (0.5 + float(it.get("y", 0)) + dy) * self.H, al * float(it.get("opacity", 1)))
        return out


# ===================== render =====================
def _atempo(sp):
    out = []
    while sp > 2.0:
        out.append("atempo=2.0"); sp /= 2
    while sp < 0.5:
        out.append("atempo=0.5"); sp /= 0.5
    out.append(f"atempo={sp:.4f}")
    return out


def color_filters(it):
    """Cor do item (mesmos controles da prévia): brilho, contraste, saturação, temperatura, vinheta, fundo verde."""
    f = []
    b, c, s = float(it.get("bright", 0) or 0), float(it.get("contrast", 1) or 1), float(it.get("sat", 1) if it.get("sat") is not None else 1)
    if abs(b) > 0.001 or abs(c - 1) > 0.001 or abs(s - 1) > 0.001:
        f.append(f"eq=brightness={b * 0.5:.3f}:contrast={c:.3f}:saturation={s:.3f}")
    t = float(it.get("temp", 0) or 0)
    if abs(t) > 0.01:
        f.append(f"colortemperature=temperature={6500 - t * 2800:.0f}:mix=0.85")
    if it.get("vignette"):
        f.append("vignette=angle=PI/4.5")
    if it.get("chroma"):
        f.append(f"format=rgba,colorkey=0x{(it.get('chroma_color') or '#00ff00').lstrip('#')}:{float(it.get('chroma_sim', 0.32)):.2f}:0.08")
    return ",".join(f) + ("," if f else "")


def build(p, out: Path, quality="alta", res=None, fps=None):
    """Monta o comando do ffmpeg. Devolve (cmd, duração, overlays|None)."""
    W, H = p["format"]["w"], p["format"]["h"]
    if res:                                         # 4K/720p: mantém a proporção
        k = int(res) / min(W, H)
        W, H = int(round(W * k / 2)) * 2, int(round(H * k / 2)) * 2
    FPS = int(fps or p["format"].get("fps", 30))
    dur = duration(p)
    if dur <= 0:
        raise ValueError("a linha do tempo está vazia")
    tracks = {t["id"]: t for t in p["tracks"]}
    hidden = {t["id"] for t in p["tracks"] if t.get("hidden")}
    muted = {t["id"] for t in p["tracks"] if t.get("muted")}
    order = {t["id"]: n for n, t in enumerate(p["tracks"])}
    inputs, fl, n_in = [], [], 0
    fl.append(f"color=c={p.get('bg', '#000000').replace('#', '0x')}:s={W}x{H}:r={FPS}:d={dur:.3f},format=yuv420p[b0]")
    last, vi = "b0", 0
    groups = {"voice": [], "music": [], "sfx": []}
    vis = [i for i in p["items"] if i["type"] in ("video", "image") and i["track"] not in hidden]
    vis.sort(key=lambda i: (-order.get(i["track"], 0), i["start"]))   # de baixo para cima
    aud = [i for i in p["items"] if i["type"] in ("video", "audio") and i["track"] not in muted
           and float(i.get("volume", 1)) > 0.001]
    src_idx = {}
    for it in vis + [a for a in aud if a not in vis]:
        m = media(it["media"])
        f = MEDIA / m["file"]
        L = item_len(it)
        if it["type"] == "image":
            if it.get("anim") == "kenburns":
                inputs += ["-i", str(f)]
            else:
                inputs += ["-loop", "1", "-framerate", str(FPS), "-t", f"{L:.3f}", "-i", str(f)]
        else:
            inputs += ["-ss", f"{float(it['in']):.3f}", "-t", f"{float(it['out']) - float(it['in']):.3f}", "-i", str(f)]
        src_idx[it["id"]] = n_in
        n_in += 1
    for it in vis:
        m = media(it["media"])
        k = src_idx[it["id"]]
        L, sp = item_len(it), float(it.get("speed") or 1)
        sw, sh = m.get("width") or W, m.get("height") or H
        s0 = (max if it.get("fit", "cover") == "cover" else min)(W / sw, H / sh) * float(it.get("scale", 1) or 1)
        dw, dh = max(2, int(round(sw * s0 / 2)) * 2), max(2, int(round(sh * s0 / 2)) * 2)
        ch = [f"[{k}:v]"]
        if it["type"] == "image" and it.get("anim") == "kenburns":
            nfr = max(1, int(L * FPS))
            ch.append(f"scale={dw * 2}:{dh * 2},zoompan=z='1+0.12*on/{nfr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                      f":d={nfr}:s={dw}x{dh}:fps={FPS},")
        else:
            ch.append(f"setpts=(PTS-STARTPTS)/{sp:.4f}," if it["type"] == "video" else "setpts=PTS-STARTPTS,")
            ch.append(f"fps={FPS},scale={dw}:{dh}:flags=lanczos,")
        ch.append(color_filters(it))
        ch.append("format=yuva420p")
        op = float(it.get("opacity", 1))
        if op < 0.999:
            ch.append(f",colorchannelmixer=aa={op:.3f}")
        if float(it.get("rot", 0) or 0):
            a = float(it["rot"]) * np.pi / 180
            ch.append(f",rotate={a:.5f}:ow=rotw({a:.5f}):oh=roth({a:.5f}):c=none")
        fi, fo = float(it.get("fadein", 0) or 0), float(it.get("fadeout", 0) or 0)
        if fi > 0:
            ch.append(f",fade=t=in:st=0:d={fi:.3f}:alpha=1")
        if fo > 0:
            ch.append(f",fade=t=out:st={max(0, L - fo):.3f}:d={fo:.3f}:alpha=1")
        ch.append(f",trim=duration={L:.3f},setpts=PTS+{it['start']:.3f}/TB[v{vi}]")
        fl.append("".join(ch))
        cx, cy = W / 2 + float(it.get("x", 0)) * W, H / 2 + float(it.get("y", 0)) * H
        fl.append(f"[{last}][v{vi}]overlay=x='{cx:.1f}-w/2':y='{cy:.1f}-h/2':eof_action=pass"
                  f":enable='between(t,{it['start']:.3f},{it['start'] + L:.3f})'[b{vi + 1}]")
        last = f"b{vi + 1}"
        vi += 1
    for n, it in enumerate(aud):
        m = media(it["media"])
        if not m.get("has_audio"):
            continue
        k, L, sp = src_idx[it["id"]], item_len(it), float(it.get("speed") or 1)
        ch = [f"[{k}:a]aformat=sample_rates=48000:channel_layouts=stereo,asetpts=PTS-STARTPTS"]
        if abs(sp - 1) > 0.001:
            ch += _atempo(sp)
        ch.append(f"volume={float(it.get('volume', 1)):.3f}")
        if it.get("denoise"):
            ch.append("afftdn=nf=-25")
        if it.get("voice_fx"):                         # voz de estúdio: corta grave, comprime, brilho
            ch += ["highpass=f=80", "acompressor=threshold=0.09:ratio=3.5:attack=8:release=120:makeup=2",
                   "equalizer=f=3500:t=q:w=1.2:g=3"]
        fi, fo = float(it.get("fadein", 0) or 0), float(it.get("fadeout", 0) or 0)
        if fi > 0:
            ch.append(f"afade=t=in:st=0:d={fi:.3f}")
        if fo > 0:
            ch.append(f"afade=t=out:st={max(0, L - fo):.3f}:d={fo:.3f}")
        ms = int(round(it["start"] * 1000))
        ch.append(f"atrim=duration={L:.3f},adelay={ms}|{ms}")
        fl.append(",".join(ch) + f"[a{n}]")
        role = (tracks.get(it["track"]) or {}).get("role") or "voice"
        groups["music" if role == "music" else "sfx" if role == "sfx" else "voice"].append(f"[a{n}]")
    mixed = []
    for g, labels in groups.items():
        if labels:
            fl.append("".join(labels) + (f"amix=inputs={len(labels)}:normalize=0:dropout_transition=0" if len(labels) > 1 else "anull") + f"[g{g}]")
            mixed.append(g)
    if "music" in mixed and "voice" in mixed and p.get("duck", True):
        fl.append("[gvoice]asplit=2[gv1][gvsc]")
        fl.append("[gmusic][gvsc]sidechaincompress=threshold=0.025:ratio=10:attack=30:release=450:makeup=1[gmd]")
        parts = ["[gv1]", "[gmd]"] + (["[gsfx]"] if "sfx" in mixed else [])
    else:
        parts = [f"[g{g}]" for g in mixed]
    lufs = float(p.get("loudness", -14))
    if parts:
        fl.append("".join(parts) + (f"amix=inputs={len(parts)}:normalize=0:dropout_transition=0," if len(parts) > 1 else "")
                  + f"apad,atrim=duration={dur:.3f},loudnorm=I={lufs}:TP=-1.5:LRA=11,aresample=48000[aout]")
    else:
        fl.append(f"anullsrc=r=48000:cl=stereo,atrim=duration={dur:.3f}[aout]")
    ov = Overlays(dict(p, format={**p["format"], "w": W, "h": H}), hidden)
    if not ov.empty():
        inputs += ["-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "pipe:0"]
        fl.append(f"[{last}][{n_in}:v]overlay=0:0:format=auto,format=yuv420p[vout]")
    else:
        fl.append(f"[{last}]format=yuv420p[vout]")
        ov = None
    q = {"maxima": 85, "alta": 72, "equilibrada": 60, "leve": 48}.get(quality, 72)
    cmd = [config.FFMPEG, "-v", "error", "-y", "-progress", "pipe:2", "-nostats", *inputs,
           "-filter_complex", ";".join(fl), "-map", "[vout]", "-map", "[aout]", "-t", f"{dur:.3f}",
           "-c:v", "h264_videotoolbox", "-q:v", str(q), "-profile:v", "high", "-pix_fmt", "yuv420p",
           "-r", str(FPS), "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", str(out)]
    return cmd, dur, ov, (W, H, FPS)


def render(sid, quality="alta", res=None, fps=None):
    p = project(sid)
    d = PROJ / sid / "exports"
    d.mkdir(parents=True, exist_ok=True)
    name = re.sub(r"[^\w\- ]+", "", p.get("name") or "video").strip()[:60] or "video"
    out = d / f"{name} {time.strftime('%Y-%m-%d %H%M%S')}.mp4"
    tmp = d / "render.tmp.mp4"
    set_render(sid, status="renderizando", progress=0, error=None, started=time.time())
    cmd, dur, ov, (W, H, FPS) = build(p, tmp, quality, res, fps)
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE if ov else subprocess.DEVNULL, stderr=subprocess.PIPE, text=False)
    err, last = [], [0.0]

    def read_err():
        for line in proc.stderr:
            s = line.decode("utf-8", "replace").strip()
            if s.startswith("out_time_us="):
                try:
                    x = int(s.split("=")[1]) / 1e6 / dur
                    if x - last[0] > 0.01:
                        last[0] = x
                        set_render(sid, progress=round(min(0.99, x), 3))
                except ValueError:
                    pass
            elif "=" not in s:
                err.append(s)
    th = threading.Thread(target=read_err, daemon=True)
    th.start()
    if ov:
        blank = np.zeros((H, W, 4), np.uint8).tobytes()
        try:
            for f in range(int(np.ceil(dur * FPS))):
                fr = ov.frame(f / FPS)
                proc.stdin.write(blank if fr is None else fr.tobytes())
            proc.stdin.close()
        except BrokenPipeError:
            pass
    proc.wait()
    th.join(timeout=5)
    if proc.returncode:
        tmp.unlink(missing_ok=True)
        raise RuntimeError("render: " + " ".join(err)[-500:])
    tmp.replace(out)
    with LOCK:
        p = project(sid)
        p.setdefault("exports", []).append({"file": out.name, "at": time.time(), "duration": dur,
                                            "w": W, "h": H, "fps": FPS, "size": out.stat().st_size})
        p["render"] = {"status": "pronto", "progress": 1, "file": out.name, "done": time.time()}
        save_project(p)
    return out


_rq: list = []
_rev = threading.Event()


def queue_render(sid, **kw):
    set_render(sid, status="na fila", progress=0, error=None)
    _rq.append((sid, kw))
    _rev.set()


def _render_loop():
    while True:
        _rev.wait()
        while _rq:
            sid, kw = _rq.pop(0)
            try:
                render(sid, **kw)
            except Exception as e:
                traceback.print_exc()
                try:
                    set_render(sid, status="erro", error=str(e)[:400])
                except KeyError:
                    pass
        _rev.clear()


threading.Thread(target=_render_loop, daemon=True).start()
