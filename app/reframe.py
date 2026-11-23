"""Análise visual de um trecho: trocas de câmera, rostos, quem está falando → plano de enquadramento.

Plano = lista de "shots" (cenas entre trocas de câmera). Cada shot tem um layout:
  single : recorte 9:16 seguindo um rosto (câmera parada se o rosto quase não mexe)
  split  : duas pessoas na mesma cena → uma em cima, outra embaixo
  game   : facecam pequena num canto → facecam em cima, tela/jogo embaixo
  fit    : sem rosto → vídeo inteiro no meio com fundo desfocado
"""
import subprocess

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python import BaseOptions, vision

from . import config

AN_W = 384          # largura usada na análise
AN_FPS = 15         # quadros por segundo analisados


def _landmarker():
    opts = vision.FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(config.FACE_MODEL)),
        running_mode=vision.RunningMode.VIDEO, num_faces=4,
        min_face_detection_confidence=0.5, min_tracking_confidence=0.5)
    return vision.FaceLandmarker.create_from_options(opts)


def _frames(src, start, dur, w, h):
    cmd = [config.FFMPEG, "-v", "error", "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{dur:.3f}",
           "-vf", f"fps={AN_FPS},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    size = w * h * 3
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)
    p.wait()


def analyze(src, start, end, src_w, src_h):
    """Amostra o trecho e devolve [{t, cut, faces:[{cx,cy,w,h,mouth}]}] (coordenadas normalizadas)."""
    w = AN_W
    h = int(round(src_h * w / src_w / 2) * 2)
    samples, prev = [], None
    with _landmarker() as lm:
        for i, rgb in enumerate(_frames(src, start, end - start, w, h)):
            t = i / AN_FPS
            small = cv2.resize(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), (64, 36)).astype(np.float32)
            cut = prev is not None and float(np.mean(np.abs(small - prev))) > 22
            prev = small
            res = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)),
                                      int(t * 1000))
            faces = []
            for pts in res.face_landmarks:
                xs = np.array([p.x for p in pts]); ys = np.array([p.y for p in pts])
                fx0, fx1, fy0, fy1 = xs.min(), xs.max(), ys.min(), ys.max()
                fh = max(fy1 - fy0, 1e-3)
                mouth = abs(pts[14].y - pts[13].y) / fh      # abertura dos lábios
                faces.append({"cx": float((fx0 + fx1) / 2), "cy": float((fy0 + fy1) / 2),
                              "w": float(fx1 - fx0), "h": float(fh), "mouth": float(mouth)})
            samples.append({"t": t, "cut": cut, "faces": faces})
    return samples


def _tracks(shot):
    """Liga os rostos entre quadros pela proximidade. Devolve {track_id: {i: face}}."""
    tracks, last = {}, {}
    nid = 0
    for i, s in enumerate(shot):
        used = set()
        for f in sorted(s["faces"], key=lambda f: -f["w"]):
            best, bd = None, 0.12
            for tid, lf in last.items():
                d = abs(lf["cx"] - f["cx"]) + abs(lf["cy"] - f["cy"]) * 0.5
                if tid not in used and d < bd:
                    best, bd = tid, d
            if best is None:
                best, nid = nid, nid + 1
            used.add(best)
            tracks.setdefault(best, {})[i] = f
            last[best] = f
    # descarta rostos que aparecem em menos de 30% da cena (falsos positivos, gente passando)
    n = len(shot)
    return {k: v for k, v in tracks.items() if len(v) >= max(2, 0.3 * n)}


def _activity(track, n, win=10):
    """Quanto a boca se mexe ao redor de cada quadro (desvio padrão da abertura)."""
    m = np.full(n, np.nan)
    for i, f in track.items():
        m[i] = f["mouth"]
    act = np.zeros(n)
    for i in range(n):
        seg = m[max(0, i - win):i + win + 1]
        seg = seg[~np.isnan(seg)]
        act[i] = seg.std() if len(seg) > 3 else 0
    return act


def _smooth_x(xs, still_tol=0.035):
    """Câmera parada se o rosto quase não se move; senão segue suave."""
    xs = np.asarray(xs, float)
    if xs.max() - xs.min() < still_tol:
        return np.full_like(xs, np.median(xs))
    k = min(len(xs), int(AN_FPS * 0.8)) | 1
    pad = np.pad(xs, k // 2, mode="edge")
    med = np.array([np.median(pad[i:i + k]) for i in range(len(xs))])
    out = med.copy()
    for i in range(1, len(out)):          # suavização exponencial
        out[i] = out[i - 1] * 0.85 + med[i] * 0.15
    return out


def plan(samples, src_w, src_h, layout="auto"):
    """Converte a análise num plano de shots com caixas em pixels da fonte."""
    if not samples:
        return []
    # divide em cenas pelas trocas de câmera (mínimo de 0.4 s entre trocas)
    bounds, last = [0], 0
    for i, s in enumerate(samples):
        if s["cut"] and i - last >= AN_FPS * 0.4:
            bounds.append(i); last = i
    bounds.append(len(samples))

    crop_w = src_h * 9 / 16
    shots = []
    for a, b in zip(bounds, bounds[1:]):
        shot = samples[a:b]
        n = len(shot)
        tracks = _tracks(shot)
        t0 = shot[0]["t"]
        t1 = shot[-1]["t"] + 1 / AN_FPS
        base = {"t0": t0, "t1": t1}

        mode = layout
        if layout == "auto":
            if not tracks:
                mode = "fit"
            else:
                main = max(tracks.values(), key=len)
                med_w = np.median([f["w"] for f in main.values()])
                med_cx = np.median([f["cx"] for f in main.values()])
                big = [t for t in tracks.values() if np.median([f["w"] for f in t.values()]) > 0.06]
                if len(tracks) == 1 and med_w < 0.13 and (med_cx < 0.3 or med_cx > 0.7):
                    mode = "game"
                elif len(big) >= 2:
                    xs = sorted(np.median([f["cx"] for f in t.values()]) for t in big[:2])
                    mode = "split" if (xs[1] - xs[0]) * src_w > crop_w * 0.75 else "single"
                else:
                    mode = "single"

        if mode == "fit" or (mode != "fit" and not tracks):
            shots.append({**base, "mode": "fit"})
            continue

        ids = sorted(tracks, key=lambda k: -len(tracks[k]))
        if mode == "split" and len(ids) >= 2:
            pair = sorted(ids[:2], key=lambda k: np.median([f["cx"] for f in tracks[k].values()]))
            boxes = []
            for k in pair:
                fs = list(tracks[k].values())
                cx, cy = np.median([f["cx"] for f in fs]), np.median([f["cy"] for f in fs])
                fh = np.median([f["h"] for f in fs])
                bh = min(src_h, fh * src_h * 3.2)          # rosto ocupa ~1/3 do painel
                bw = bh * (1080 / 960)
                bw, bh = min(bw, src_w), min(bh, src_w * 960 / 1080)
                x = np.clip(cx * src_w - bw / 2, 0, src_w - bw)
                y = np.clip(cy * src_h - bh * 0.42, 0, src_h - bh)
                boxes.append([float(x), float(y), float(bw), float(bh)])
            shots.append({**base, "mode": "split", "boxes": boxes})
            continue

        if mode == "game":
            k = ids[0]
            fs = list(tracks[k].values())
            cx, cy = np.median([f["cx"] for f in fs]), np.median([f["cy"] for f in fs])
            fw = np.median([f["w"] for f in fs])
            cam_h = min(src_h, fw * src_w * 2.6 * (640 / 1080))
            cam_w = cam_h * 1080 / 640
            cam_w = min(cam_w, src_w)
            cx_px = np.clip(cx * src_w - cam_w / 2, 0, src_w - cam_w)
            cy_px = np.clip(cy * src_h - cam_h / 2, 0, src_h - cam_h)
            # tela: corta o lado oposto à facecam, proporção do painel de baixo (1080x1280)
            game_w = min(src_w, src_h * 1080 / 1280)
            gx = (src_w - game_w) / 2
            shots.append({**base, "mode": "game", "cam": [float(cx_px), float(cy_px), float(cam_w), float(cam_h)],
                          "screen": [float(gx), 0.0, float(game_w), float(src_h)]})
            continue

        # single: escolhe quem fala a cada momento, com histerese
        acts = {k: _activity(tracks[k], n) for k in ids}
        cur = max(ids, key=lambda k: acts[k].mean() + len(tracks[k]) / n * 0.01)
        target, since = [], 0
        for i in range(n):
            best = max(ids, key=lambda k: acts[k][i] if i in tracks[k] else -1)
            if best != cur and i in tracks[best] and acts[best][i] > acts[cur][i] * 1.4 + 0.005:
                since += 1
                if since >= AN_FPS * 0.9:       # só troca depois de ~1 s falando
                    cur, since = best, 0
            else:
                since = 0
            target.append(cur)
        # agrupa trechos com o mesmo alvo
        segs, s0 = [], 0
        for i in range(1, n + 1):
            if i == n or target[i] != target[s0]:
                segs.append((s0, i, target[s0])); s0 = i
        for s0, s1, k in segs:
            tr = tracks[k]
            xs, last_x = [], None
            for i in range(s0, s1):
                if i in tr:
                    last_x = tr[i]["cx"]
                xs.append(last_x)
            first = next((x for x in xs if x is not None), 0.5)
            xs = [first if x is None else x for x in xs]
            sm = _smooth_x(xs)
            keys = []
            for j, i in enumerate(range(s0, s1)):
                x0 = float(np.clip(sm[j] * src_w - crop_w / 2, 0, src_w - crop_w))
                keys.append([round(shot[i]["t"] - t0, 3), round(x0, 1)])
            shots.append({"t0": shot[s0]["t"], "t1": shot[s1 - 1]["t"] + 1 / AN_FPS, "mode": "single",
                          "crop_w": crop_w, "keys": keys})
    return shots
