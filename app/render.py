"""Renderiza um corte vertical: decodifica a fonte, enquadra cada quadro, desenha legenda, codifica."""
import subprocess
import wave
from pathlib import Path

import cv2
import numpy as np

from . import config, edit, sfx, zoom
from .captions import CaptionRenderer, composite

W, H, FPS = config.OUT_W, config.OUT_H, config.OUT_FPS
CUT_WINDOW = 1 / 15 + 0.02


def _cover(img, w, h):
    """Redimensiona para cobrir w×h e corta o centro."""
    ih, iw = img.shape[:2]
    s = max(w / iw, h / ih)
    r = cv2.resize(img, (int(np.ceil(iw * s)), int(np.ceil(ih * s))), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    y0, x0 = (r.shape[0] - h) // 2, (r.shape[1] - w) // 2
    return r[y0:y0 + h, x0:x0 + w]


def _crop(frame, box, w, h):
    x, y, bw, bh = [int(round(v)) for v in box]
    sub = frame[max(0, y):y + bh, max(0, x):x + bw]
    interp = cv2.INTER_AREA if sub.shape[1] > w else cv2.INTER_CUBIC
    return cv2.resize(sub, (w, h), interpolation=interp)


def compose(frame, shot, t_in_shot):
    """Monta o quadro 1080×1920 e devolve (quadro, y da legenda)."""
    sh, sw = frame.shape[:2]
    mode = shot["mode"]
    if mode == "single":
        keys = shot["keys"]
        x0 = float(np.interp(t_in_shot, [k[0] for k in keys], [k[1] for k in keys]))
        cw = shot["crop_w"]
        return _crop(frame, [x0, 0, cw, sh], W, H), int(H * 0.70)
    if mode == "split":
        out = np.empty((H, W, 3), np.uint8)
        out[:960] = _crop(frame, shot["boxes"][0], W, 960)
        out[960:] = _crop(frame, shot["boxes"][1], W, 960)
        out[956:964] = 0
        return out, 960
    if mode == "game":
        ch = shot.get("cam_h", 640)
        out = np.empty((H, W, 3), np.uint8)
        out[:ch] = _crop(frame, shot["cam"], W, ch)
        out[ch:] = _crop(frame, shot["screen"], W, H - ch)
        out[ch - 4:ch + 4] = 0
        return out, ch
    # fit: vídeo inteiro no centro, fundo desfocado
    small = cv2.resize(frame, (sw // 10, sh // 10), interpolation=cv2.INTER_AREA)
    bg = _cover(cv2.GaussianBlur(small, (0, 0), 6), W, H)
    out = (bg.astype(np.float32) * 0.55).astype(np.uint8)
    fh = int(W * sh / sw) // 2 * 2
    y0 = (H - fh) // 2
    out[y0:y0 + fh] = cv2.resize(frame, (W, fh), interpolation=cv2.INTER_AREA)
    return out, min(H - 220, y0 + fh + 170)


def _punch(out, z, mode, shot):
    """Aplica o zoom: no rosto (quem fala), só na facecam (gameplay) ou no centro."""
    if mode == "game":
        ch = shot.get("cam_h", 640)
        region, cy = out[:ch], 0.5
    else:
        region, cy = out, (0.40 if mode == "single" else 0.5)
    h, w = region.shape[:2]
    cw, chh = int(w / z), int(h / z)
    x0 = (w - cw) // 2
    y0 = int(np.clip(h * cy - chh / 2, 0, h - chh))
    region[:] = cv2.resize(region[y0:y0 + chh, x0:x0 + cw], (w, h), interpolation=cv2.INTER_LINEAR)


def _decoder(src, t, dur, fps):
    return subprocess.Popen([config.FFMPEG, "-v", "error", "-hwaccel", "videotoolbox", "-ss", f"{t:.3f}", "-i", str(src),
                             "-t", f"{dur:.3f}", "-vf", f"fps={fps}", "-f", "rawvideo",
                             "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)


def _audio(src, start, end):
    """Áudio do trecho como float32 estéreo 48 kHz."""
    r = subprocess.run([config.FFMPEG, "-v", "error", "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{end - start:.3f}",
                        "-vn", "-ac", "2", "-ar", str(sfx.SR), "-f", "f32le", "-"], capture_output=True)
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()


def _shot_at(shots, t):
    lo = 0
    for i, s in enumerate(shots):
        if s["t0"] <= t + 1e-6:
            lo = i
    return lo


def render(src, src_w, src_h, start, end, shots, words, out_path, style="classico",
           title=None, progress=None, zooms=(), segments=None, sfx_on=True, preview=False):
    """segments: [(s, e, tipo)] relativos ao corte, na ordem de saída (gancho, depois o corpo).
    words e zooms vêm em tempo relativo ao corte (fonte); aqui são levados para o tempo de saída."""
    fps = 15 if preview else FPS
    segs = segments or [(0.0, end - start, "main")]
    ow, oh = (540, 960) if preview else (W, H)
    out_words = edit.remap_words(words, segs, fps)
    out_zooms = sorted({round(t, 2) for z in zooms for t in edit.remap(z, segs, fps)})
    hook_end = edit.boundaries(segs, fps)
    total = int(round(edit.out_duration(segs, fps) * fps))

    tmp_video = Path(str(out_path) + ".v.mp4")
    enc = subprocess.Popen([config.FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{ow}x{oh}", "-r", str(fps), "-i", "-",
                            "-c:v", "h264_videotoolbox", "-b:v", "2M" if preview else "8M",
                            "-maxrate", "3M" if preview else "12M", "-profile:v", "high", "-pix_fmt", "yuv420p",
                            str(tmp_video)], stdin=subprocess.PIPE)
    caps = CaptionRenderer(out_words, style) if style != "nenhuma" else None
    fsize = src_w * src_h * 3
    n_out = 0

    # o gancho é decodificado à parte; o corpo numa passada só, pulando as pausas
    plan = []                                    # (decoder_key, frames da fonte a manter)
    hooks = [(a, b) for a, b, k in segs if k == "hook"]
    body = [(a, b) for a, b, k in segs if k != "hook"]
    jobs = [("hook", a, b, [(a, b)]) for a, b in hooks]
    if body:
        jobs.append(("main", body[0][0], body[-1][1], body))
    for kind, a, b, keep in jobs:
        fa = round(a * fps)
        dec = _decoder(src, start + fa / fps, (round(b * fps) - fa) / fps + 1 / fps, fps)
        keep_f = [(round(x * fps), round(y * fps)) for x, y in keep]
        prev, k = None, 0
        i = fa
        while True:
            buf = dec.stdout.read(fsize)
            if len(buf) < fsize or i >= keep_f[-1][1]:
                break
            if not any(x <= i < y for x, y in keep_f):
                i += 1; prev = None
                continue
            frame = np.frombuffer(buf, np.uint8).reshape(src_h, src_w, 3)
            t_src = i / fps
            t_out = n_out / fps
            small = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY), (64, 36)).astype(np.float32)
            k = _shot_at(shots, t_src) if shots else 0
            # troca de cena exata: se a imagem mudou pouco antes do limite previsto, troca já
            if shots and k + 1 < len(shots) and prev is not None:
                nxt = shots[k + 1]["t0"]
                if nxt - CUT_WINDOW <= t_src < nxt and float(np.mean(np.abs(small - prev))) > 22:
                    k += 1
            prev = small
            shot = shots[k] if shots else {"mode": "fit", "t0": 0}
            out, cap_y = compose(frame, shot, max(0.0, t_src - shot["t0"]))
            out = np.ascontiguousarray(out)
            if out_zooms:
                z = zoom.factor(t_out, out_zooms, 1.2 if shot["mode"] == "game" else 1.13)
                if z > 1.001:
                    _punch(out, z, shot["mode"], shot)
            if hook_end and hook_end <= t_out < hook_end + 0.13:      # flash na virada do gancho
                a_ = 0.55 * (1 - (t_out - hook_end) / 0.13)
                out = (out.astype(np.float32) * (1 - a_) + 255 * a_).astype(np.uint8)
            if title and t_out < 3.0:
                _title(out, title, t_out)
            if caps:
                ov = caps.frame_overlay(t_out)
                if ov:
                    composite(out, ov, W // 2, cap_y)
            if preview:
                out = cv2.resize(out, (ow, oh), interpolation=cv2.INTER_AREA)
            enc.stdin.write(out.tobytes())
            n_out += 1; i += 1
            if progress and n_out % 15 == 0:
                progress(min(0.97, n_out / max(1, total)))
        dec.stdout.close(); dec.wait()
    enc.stdin.close(); enc.wait()
    if enc.returncode != 0:
        raise RuntimeError("falha ao codificar o vídeo")

    # áudio: mesmos pedaços, com micro-fades nas emendas, + efeitos sonoros
    src_audio = _audio(src, start, end)
    sr, parts = sfx.SR, []
    fade = int(0.006 * sr)
    for a, b, _ in segs:
        fa, fb = round(a * fps), round(b * fps)
        chunk = src_audio[int(fa / fps * sr):int(fb / fps * sr)].copy()
        need = int(round((fb - fa) / fps * sr))
        if len(chunk) < need:
            chunk = np.vstack([chunk, np.zeros((need - len(chunk), 2), np.float32)])
        if len(chunk) > 2 * fade:
            ramp = np.linspace(0, 1, fade, dtype=np.float32)[:, None]
            chunk[:fade] *= ramp; chunk[-fade:] *= ramp[::-1]
        parts.append(chunk)
    audio = np.vstack(parts) if parts else np.zeros((1, 2), np.float32)
    if sfx_on:
        events = [(z, "swish") for z in out_zooms]
        if hook_end:
            events.append((hook_end, "whoosh"))
        audio = sfx.mix(audio, events)
    tmp_audio = Path(str(out_path) + ".a.wav")
    with wave.open(str(tmp_audio), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())
    r = subprocess.run([config.FFMPEG, "-v", "error", "-y", "-i", str(tmp_video), "-i", str(tmp_audio),
                        "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "128k" if preview else "192k",
                        "-ar", "48000", "-movflags", "+faststart", "-shortest", str(out_path)], capture_output=True, text=True)
    tmp_video.unlink(missing_ok=True); tmp_audio.unlink(missing_ok=True)
    if r.returncode != 0:
        raise RuntimeError("falha ao juntar áudio e vídeo: " + r.stderr[-500:])
    if progress:
        progress(1.0)
    return total / fps


_title_cache = {}


def _title(frame, text, t):
    """Título no topo nos primeiros 3 s (opcional)."""
    from PIL import Image, ImageDraw
    from .captions import _font
    if text not in _title_cache:
        font = _font("Montserrat.ttf", "ExtraBold", 58)
        import re as _re
        clean_text = _re.sub(r"[\U00010000-\U0010FFFF\u2600-\u27BF\uFE0F\u200D]", "", text).strip()
        words, lines, cur = clean_text.split(), [], ""
        for w in words:
            if font.getlength((cur + " " + w).strip()) > 900:
                lines.append(cur); cur = w
            else:
                cur = (cur + " " + w).strip()
        lines.append(cur)
        lh = 74
        img = Image.new("RGBA", (W - 80, lh * len(lines) + 48), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([0, 0, img.width - 1, img.height - 1], radius=26, fill=(255, 255, 255, 240))
        for j, l in enumerate(lines):
            d.text((img.width / 2, 24 + j * lh + lh / 2), l, font=font, fill=(10, 10, 10, 255), anchor="mm")
        _title_cache[text] = np.array(img)
    img = _title_cache[text]
    fade = min(1.0, t / 0.15, (3.0 - t) / 0.25)
    if fade < 1:
        img = img.copy(); img[:, :, 3] = (img[:, :, 3] * max(0, fade)).astype(np.uint8)
    composite(frame, (img, 1.0), W // 2, 200 + img.shape[0] // 2)
