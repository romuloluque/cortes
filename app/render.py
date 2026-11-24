"""Renderiza um corte vertical: decodifica a fonte, enquadra cada quadro, desenha legenda, codifica."""
import subprocess

import cv2
import numpy as np

from . import config, zoom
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


def render(src, src_w, src_h, start, end, shots, words, out_path, style="classico",
           title=None, progress=None, zooms=()):
    dur = end - start
    total = int(dur * FPS)
    dec = subprocess.Popen([config.FFMPEG, "-v", "error", "-ss", f"{start:.3f}", "-i", str(src),
                            "-t", f"{dur:.3f}", "-vf", f"fps={FPS}", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen([config.FFMPEG, "-v", "error", "-y",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", str(src),
                            "-map", "0:v", "-map", "1:a?",
                            "-c:v", "h264_videotoolbox", "-b:v", "8M", "-maxrate", "12M", "-profile:v", "high", "-pix_fmt", "yuv420p",
                            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                            "-movflags", "+faststart", "-shortest", str(out_path)],
                           stdin=subprocess.PIPE)
    caps = CaptionRenderer(words, style) if style != "nenhuma" else None
    fsize = src_w * src_h * 3
    k, prev = 0, None
    for i in range(total + 2):
        buf = dec.stdout.read(fsize)
        if len(buf) < fsize:
            break
        frame = np.frombuffer(buf, np.uint8).reshape(src_h, src_w, 3)
        t = i / FPS
        # troca de cena: no quadro exato em que a imagem muda (perto do limite previsto)
        small = cv2.resize(cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY), (64, 36)).astype(np.float32)
        if k + 1 < len(shots):
            nxt = shots[k + 1]["t0"]
            jump = prev is not None and float(np.mean(np.abs(small - prev))) > 22
            if t >= nxt or (t >= nxt - CUT_WINDOW and jump):
                k += 1
        prev = small
        shot = shots[k] if shots else {"mode": "fit", "t0": 0}
        out, cap_y = compose(frame, shot, max(0.0, t - shot["t0"]))
        out = np.ascontiguousarray(out)
        if zooms:
            z = zoom.factor(t, zooms, 1.2 if shot["mode"] == "game" else 1.13)
            if z > 1.001:
                _punch(out, z, shot["mode"], shot)
        if title and t < 3.0:
            _title(out, title, t)
        if caps:
            ov = caps.frame_overlay(t)
            if ov:
                composite(out, ov, W // 2, cap_y)
        enc.stdin.write(out.tobytes())
        if progress and i % 15 == 0:
            progress(i / max(1, total))
    dec.stdout.close(); dec.wait()
    enc.stdin.close(); enc.wait()
    if enc.returncode != 0:
        raise RuntimeError("falha ao codificar o vídeo")


_title_cache = {}


def _title(frame, text, t):
    """Título no topo nos primeiros 3 s (opcional)."""
    from PIL import Image, ImageDraw
    from .captions import _font
    if text not in _title_cache:
        font = _font("Montserrat.ttf", "ExtraBold", 58)
        words, lines, cur = text.split(), [], ""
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
