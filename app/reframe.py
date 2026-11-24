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


def _frames(src, start, dur, w, h, fps=AN_FPS):
    cmd = [config.FFMPEG, "-v", "error", "-ss", f"{start:.3f}", "-i", str(src), "-t", f"{dur:.3f}",
           "-vf", f"fps={fps},scale={w}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    size = w * h * 3
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        yield np.frombuffer(buf, np.uint8).reshape(h, w, 3)
    p.wait()


def _image_landmarker():
    opts = vision.FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(config.FACE_MODEL)),
        running_mode=vision.RunningMode.IMAGE, num_faces=2, min_face_detection_confidence=0.4)
    return vision.FaceLandmarker.create_from_options(opts)


def _faces_from(res, ox=0.0, oy=0.0, sx=1.0, sy=1.0):
    """Converte landmarks (normalizados no recorte) para coordenadas normalizadas do quadro."""
    faces = []
    for pts in res.face_landmarks:
        xs = np.array([p.x for p in pts]) * sx + ox
        ys = np.array([p.y for p in pts]) * sy + oy
        fx0, fx1, fy0, fy1 = xs.min(), xs.max(), ys.min(), ys.max()
        fh = max(fy1 - fy0, 1e-4)
        mouth = abs(pts[14].y - pts[13].y) * sy / fh      # abertura dos lábios
        faces.append({"cx": float((fx0 + fx1) / 2), "cy": float((fy0 + fy1) / 2),
                      "w": float(fx1 - fx0), "h": float(fh), "mouth": float(mouth)})
    return faces


# Recortes onde procurar rostos pequenos (facecam): grade 3×2 com sobreposição, em frações do quadro
TILES = [(x, y, 0.42, 0.6) for y in (0.0, 0.4) for x in (0.0, 0.29, 0.58)]
TILE_EVERY = 5            # procura em recortes a cada 5 amostras (facecam quase não se move)


def _tile_faces(lm, big):
    H, W = big.shape[:2]
    found = []
    for tx, ty, tw, th in TILES:
        x0, y0, x1, y1 = int(tx * W), int(ty * H), int((tx + tw) * W), int((ty + th) * H)
        crop = np.ascontiguousarray(big[y0:y1, x0:x1])
        res = lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=crop))
        for f in _faces_from(res, tx, ty, tw, th):
            if not any(abs(f["cx"] - g["cx"]) < 0.03 and abs(f["cy"] - g["cy"]) < 0.05 for g in found):
                found.append(f)
    return found


def analyze(src, start, end, src_w, src_h, fps=AN_FPS):
    """Amostra o trecho. Devolve {"samples": [{t, cut, faces}], "gray": [quadros p/ achar bordas]}."""
    BW = 960                                     # resolução para recortes e bordas
    bh = int(round(src_h * BW / src_w / 2) * 2)
    h = int(round(src_h * AN_W / src_w / 2) * 2)
    samples, grays, prev, carry, carry_t = [], [], None, [], 0.0
    with _landmarker() as lm, _image_landmarker() as ilm:
        tile_every = max(1, round(TILE_EVERY * fps / AN_FPS))
        for i, big in enumerate(_frames(src, start, end - start, BW, bh, fps)):
            t = i / fps
            rgb = cv2.resize(big, (AN_W, h), interpolation=cv2.INTER_AREA)
            small = cv2.resize(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), (64, 36)).astype(np.float32)
            cut = prev is not None and float(np.mean(np.abs(small - prev))) > 22
            prev = small
            res = lm.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)),
                                      int(t * 1000))
            faces = _faces_from(res)
            if not faces:
                if i % tile_every == 0:
                    found = _tile_faces(ilm, big)
                    if found:
                        carry, carry_t = [dict(f, mouth=0.0) for f in found], t
                if carry and t - carry_t < 4.0:      # facecam não sai do lugar
                    faces = [dict(f, small=True) for f in carry]
            if i % max(1, round(8 * fps / AN_FPS)) == 0 and len(grays) < 40:
                grays.append(cv2.cvtColor(big, cv2.COLOR_RGB2GRAY))
            samples.append({"t": t, "cut": cut, "faces": faces})
    return {"samples": samples, "gray": grays, "fps": fps}


def overlay_box_motion(grays, face, src_w, src_h):
    """Facecam sem moldura: região quase parada (parede do quarto) em volta do rosto,
    no meio do jogo que muda o tempo todo. Devolve [x, y, w, h] na fonte ou None."""
    if len(grays) < 8:
        return None
    H, W = grays[0].shape
    motion = np.stack(grays).astype(np.float32).std(axis=0)
    fx, fy = int(face["cx"] * W), int(face["cy"] * H)
    fw, fh = max(8, int(face["w"] * W)), max(8, int(face["h"] * H))
    # limiar: bem abaixo do movimento típico do jogo
    thr = max(10.0, float(np.percentile(motion, 35)) * 0.6)
    still = (motion < thr).astype(np.uint8)
    k = max(5, fw // 2) | 1                       # fecha o buraco que a pessoa (que se mexe) deixa
    still = cv2.morphologyEx(still, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_RECT, (k, k)))
    still = cv2.morphologyEx(still, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7)))
    still[max(0, fy - fh // 2):fy + fh // 2, max(0, fx - fw // 2):fx + fw // 2] = 1
    n, lab, stats, _ = cv2.connectedComponentsWithStats(still, 8)
    l = lab[min(H - 1, fy), min(W - 1, fx)]
    if l == 0:
        return None
    x, y, w, h, area = stats[l]
    fill = area / float(w * h)
    if not (0.008 < w * h / (W * H) < 0.35) or fill < 0.6 or w < fw * 1.8 or h < fh * 1.4:
        return None
    s = src_w / W
    # a borda da região parada é imprecisa: recua um pouco para não pegar o jogo
    px, py = max(2, int(w * 0.02)), max(3, int(h * 0.05))
    return [float((x + px) * s), float((y + py) * s), float((w - 2 * px) * s), float((h - 2 * py) * s)]


def overlay_box(grays, face, src_w, src_h):
    """Acha o retângulo da facecam: bordas retas que ficam paradas enquanto o jogo se mexe.
    face em coordenadas normalizadas. Devolve [x, y, w, h] em pixels da fonte ou None."""
    if len(grays) < 4:
        return None
    H, W = grays[0].shape
    acc = np.zeros((H, W), np.float32)
    for g in grays:
        acc += cv2.Canny(g, 60, 160) > 0
    persist = acc / len(grays) > 0.75            # aresta presente em 75% dos quadros
    fx, fy = int(face["cx"] * W), int(face["cy"] * H)
    fw, fh = max(8, int(face["w"] * W)), max(8, int(face["h"] * H))
    ys0, ys1 = max(0, fy - fh), min(H, fy + fh)     # faixa vertical em volta do rosto
    xs0, xs1 = max(0, fx - fw), min(W, fx + fw)

    stack = np.stack(grays).astype(np.float32)
    motion = stack.std(axis=0)                   # quanto cada pixel muda (jogo muda muito)

    def is_border(inside, outside):
        if outside.size == 0:
            return True
        return outside.mean() > inside.mean() * 1.4 + 4

    def scan_cols(rng, step):
        for x in rng:
            if persist[ys0:ys1, max(0, x - 1):x + 2].any(axis=1).mean() > 0.8:
                if step < 0:
                    ins, out = motion[ys0:ys1, x + 3:x + 12], motion[ys0:ys1, max(0, x - 12):max(0, x - 3)]
                else:
                    ins, out = motion[ys0:ys1, max(0, x - 12):max(0, x - 3)], motion[ys0:ys1, x + 3:x + 12]
                if is_border(ins, out):
                    return x
        return None

    def scan_rows(rng, step, xs0, xs1):
        for y in rng:
            if persist[max(0, y - 1):y + 2, xs0:xs1].any(axis=0).mean() > 0.8:
                if step < 0:
                    ins, out = motion[y + 3:y + 12, xs0:xs1], motion[max(0, y - 12):max(0, y - 3), xs0:xs1]
                else:
                    ins, out = motion[max(0, y - 12):max(0, y - 3), xs0:xs1], motion[y + 3:y + 12, xs0:xs1]
                if is_border(ins, out):
                    return y
        return None

    left = scan_cols(range(fx - fw, -1, -1), -1)
    right = scan_cols(range(fx + fw, W), 1)
    left = 0 if left is None else left
    right = W if right is None else right
    # cima/baixo: testa na largura toda da facecam (no meio fica o corpo da pessoa, que se mexe)
    m = max(6, (right - left) // 12)
    top = scan_rows(range(fy - fh, -1, -1), -1, left + m, right - m)
    bottom = scan_rows(range(fy + fh, H), 1, left + m, right - m)
    top = 0 if top is None else top
    bottom = H if bottom is None else bottom
    bw, bh = right - left, bottom - top
    # aceitável: contém o rosto com folga e não é a tela inteira
    if bw < fw * 1.8 or bh < fh * 1.5 or bw * bh > 0.5 * W * H:
        return None
    pad = 3
    s = src_w / W
    return [float((left + pad) * s), float((top + pad) * s), float((bw - 2 * pad) * s), float((bh - 2 * pad) * s)]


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


def facecam_box(grays, face, src_w, src_h):
    """Retângulo da facecam: pela moldura (bordas paradas) ou, sem moldura, pela região parada."""
    cam = overlay_box(grays, face, src_w, src_h)
    motion_cam = overlay_box_motion(grays, face, src_w, src_h)
    if cam is None or (motion_cam and motion_cam[2] * motion_cam[3] > cam[2] * cam[3] * 1.25):
        cam = motion_cam or cam
    return cam


def stable_people(samples, min_share=0.25):
    """Grupos de rostos (por posição) presentes em boa parte do trecho. 1 grupo = facecam; 2+ = pessoas no estúdio."""
    groups = {}
    for i, s in enumerate(samples):
        for f in s["faces"]:
            groups.setdefault((round(f["cx"] / 0.08), round(f["cy"] / 0.12)), set()).add(i)
    keys = sorted(groups, key=lambda k: -len(groups[k]))
    merged = []
    for k in keys:                                   # junta células vizinhas (mesma pessoa)
        if any(abs(k[0] - m[0]) <= 1 and abs(k[1] - m[1]) <= 1 for m, _ in merged):
            for j, (m, ids) in enumerate(merged):
                if abs(k[0] - m[0]) <= 1 and abs(k[1] - m[1]) <= 1:
                    merged[j] = (m, ids | groups[k]); break
        else:
            merged.append((k, set(groups[k])))
    n = max(1, len(samples))
    return [(k, ids) for k, ids in merged if len(ids) >= min_share * n]


def _game_shot(samples, grays, src_w, src_h, faces, cam=None):
    """Facecam em cima (proporção da própria facecam), jogo embaixo."""
    face = {k: float(np.median([f[k] for f in faces])) for k in ("cx", "cy", "w", "h")}
    if cam is None:
        cam = facecam_box(grays, face, src_w, src_h)
    if cam is None:                                   # sem borda: caixa em volta do rosto
        cw = min(src_w, face["w"] * src_w * 3.2)
        ch = cw * 0.62
        cam = [float(np.clip(face["cx"] * src_w - cw / 2, 0, src_w - cw)),
               float(np.clip(face["cy"] * src_h - ch * 0.45, 0, src_h - ch)), float(cw), float(ch)]
    # altura do painel conforme a proporção da facecam (entre 1/4 e 1/2 da tela)
    cam_h = int(np.clip(1080 * cam[3] / cam[2], 480, 900)) // 2 * 2
    target = 1080 / cam_h
    x, y, w, h = cam
    if w / h > target:                                # facecam mais larga: corta as laterais
        nw = h * target; x += (w - nw) / 2; w = nw
    else:
        nh = w / target; y += (h - nh) / 2; h = nh
    scr_h = 1920 - cam_h
    gw = min(src_w, src_h * 1080 / scr_h)
    # tela: centraliza o jogo, mas puxa para longe da facecam
    gx = (src_w - gw) / 2
    return {"mode": "game", "cam": [x, y, w, h], "cam_h": cam_h,
            "screen": [float(gx), 0.0, float(gw), float(src_h)],
            "t0": 0.0, "t1": samples[-1]["t"] + 1 / AN_FPS}


def plan(analysis, src_w, src_h, layout="auto", facecam=None):
    """Converte a análise num plano de shots com caixas em pixels da fonte.
    facecam: {"face": rosto, "box": retângulo} achados no vídeo todo, se houver."""
    samples, grays = analysis["samples"], analysis.get("gray", [])
    fps = analysis.get("fps", AN_FPS)
    if not samples:
        return []
    people = stable_people(samples)
    # facecam do projeto já confirmada (find_facecam descarta estúdio): confia nela
    if facecam and facecam.get("face") and layout in ("auto", "game"):
        # facecam conhecida: usa o layout de jogo, a menos que o trecho seja de câmera aberta (rosto grande)
        big = sum(1 for s in samples if any(f["w"] > 0.12 and not f.get("small") for f in s["faces"]))
        if layout == "game" or big < 0.3 * len(samples):
            return [_game_shot(samples, grays, src_w, src_h, [facecam["face"]], facecam.get("box"))]
    small = [f for s in samples for f in s["faces"] if f.get("small")]
    if layout == "game" or (layout == "auto" and len(small) > 0.35 * len(samples) and len(people) < 2):
        faces = small or [f for s in samples for f in s["faces"]]
        # o rosto que mais aparece no mesmo lugar é a facecam (descarta personagens do jogo)
        groups = {}
        for f in faces:
            groups.setdefault((round(f["cx"] / 0.06), round(f["cy"] / 0.08)), []).append(f)
        if groups:
            key = max(groups, key=lambda k: len(groups[k]))
            faces = [f for f in faces if abs(round(f["cx"] / 0.06) - key[0]) <= 1
                     and abs(round(f["cy"] / 0.08) - key[1]) <= 1]
        if faces:
            # usa o rosto mais frequente (mediana da posição)
            return [_game_shot(samples, grays, src_w, src_h, faces)]
    # divide em cenas pelas trocas de câmera (mínimo de 0.4 s entre trocas)
    bounds, last = [0], 0
    for i, s in enumerate(samples):
        if s["cut"] and i - last >= fps * 0.4:
            bounds.append(i); last = i
    bounds.append(len(samples))

    crop_w = src_h * 9 / 16
    shots = []
    for a, b in zip(bounds, bounds[1:]):
        shot = samples[a:b]
        n = len(shot)
        tracks = _tracks(shot)
        t0 = shot[0]["t"]
        t1 = shot[-1]["t"] + 1 / fps
        base = {"t0": t0, "t1": t1}

        mode = layout
        tiny = tracks and all(all(f.get("small") for f in t.values()) for t in tracks.values())
        if layout == "auto" and tiny:
            # plano aberto (rostos só achados nos recortes, sem boca para saber quem fala)
            far = len(tracks) >= 2 and (lambda xs: xs[-1] - xs[0])(sorted(np.median([f["cx"] for f in t.values()]) for t in tracks.values())) * src_w > crop_w * 0.75
            mode = "split" if len(tracks) == 2 and far else ("fit" if len(tracks) >= 3 else "single")
        elif layout == "auto":
            if not tracks:
                mode = "fit"
            else:
                main = max(tracks.values(), key=len)
                med_w = np.median([f["w"] for f in main.values()])
                med_cx = np.median([f["cx"] for f in main.values()])
                big = [t for t in tracks.values() if np.median([f["w"] for f in t.values()]) > 0.06]
                if len(big) >= 2:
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
                bh = min(src_h, max(fh * 3.2, 0.5) * src_h)   # rosto ocupa ~1/3 do painel (mín. meia altura)
                bw = bh * (1080 / 960)
                bw, bh = min(bw, src_w), min(bh, src_w * 960 / 1080)
                x = np.clip(cx * src_w - bw / 2, 0, src_w - bw)
                y = np.clip(cy * src_h - bh * 0.42, 0, src_h - bh)
                boxes.append([float(x), float(y), float(bw), float(bh)])
            shots.append({**base, "mode": "split", "boxes": boxes})
            continue

        # single: escolhe quem fala a cada momento, com histerese
        acts = {k: _activity(tracks[k], n) for k in ids}
        cur = max(ids, key=lambda k: acts[k].mean() + len(tracks[k]) / n * 0.01)
        target, since = [], 0
        for i in range(n):
            best = max(ids, key=lambda k: acts[k][i] if i in tracks[k] else -1)
            if best != cur and i in tracks[best] and acts[best][i] > acts[cur][i] * 1.4 + 0.005:
                since += 1
                if since >= fps * 0.9:       # só troca depois de ~1 s falando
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
            shots.append({"t0": shot[s0]["t"], "t1": shot[s1 - 1]["t"] + 1 / fps, "mode": "single",
                          "crop_w": crop_w, "keys": keys})
    return shots


def sample_stills(src, duration, src_w, src_h, n=48, t0=0.0):
    """Quadros espalhados entre t0 e duration (cinza, 960 px). A facecam fica parada; o jogo muda."""
    BW = 960
    bh = int(round(src_h * BW / src_w / 2) * 2)
    out = []
    for k in range(n):
        t = t0 + (duration - t0) * (k + 0.5) / n
        r = subprocess.run([config.FFMPEG, "-v", "error", "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1",
                            "-vf", f"scale={BW}:{bh},format=gray", "-f", "rawvideo", "-"], capture_output=True)
        if len(r.stdout) == BW * bh:
            out.append(np.frombuffer(r.stdout, np.uint8).reshape(bh, BW))
    return out


def find_facecam(src, duration, src_w, src_h, n=16, t0=0.0):
    """Procura uma facecam pequena e fixa no vídeo todo, com recortes pequenos (o detector
    precisa que o rosto ocupe boa parte da imagem). Devolve {cx, cy, w, h} ou None."""
    tw, th = 0.16, 0.28
    tiles = [(x, y, tw, th) for y in np.arange(0, 1 - th + 1e-6, th / 2) for x in np.arange(0, 1 - tw + 1e-6, tw / 2)]
    found = []
    with _image_landmarker() as lm:
        for k in range(n):
            t = t0 + (duration - t0) * (k + 0.5) / n
            r = subprocess.run([config.FFMPEG, "-v", "error", "-ss", f"{t:.2f}", "-i", str(src), "-frames:v", "1",
                                "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
            if len(r.stdout) != src_w * src_h * 3:
                continue
            img = np.frombuffer(r.stdout, np.uint8).reshape(src_h, src_w, 3)
            frame_faces = []
            for x, y, w, h in tiles:
                x0, y0 = int(x * src_w), int(y * src_h)
                crop = np.ascontiguousarray(img[y0:y0 + int(h * src_h), x0:x0 + int(w * src_w)])
                for f in _faces_from(lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=crop)), x, y, w, h):
                    if not any(abs(f["cx"] - g["cx"]) < 0.03 and abs(f["cy"] - g["cy"]) < 0.05 for g in frame_faces):
                        frame_faces.append(f)
            found.append(frame_faces)
    if not found:
        return None
    groups = {}
    for fi, faces in enumerate(found):
        for f in faces:
            groups.setdefault((round(f["cx"] / 0.05), round(f["cy"] / 0.07)), {})[fi] = f
    if not groups:
        return None
    # junta células vizinhas e pega o lugar onde mais quadros têm rosto
    best_key = max(groups, key=lambda g: len({fi for k in groups if abs(k[0] - g[0]) <= 1 and abs(k[1] - g[1]) <= 1
                                               for fi in groups[k]}))
    faces = [f for k in groups if abs(k[0] - best_key[0]) <= 1 and abs(k[1] - best_key[1]) <= 1 for f in groups[k].values()]
    frames_with = len({fi for k in groups if abs(k[0] - best_key[0]) <= 1 and abs(k[1] - best_key[1]) <= 1 for fi in groups[k]})
    face = {k: float(np.median([f[k] for f in faces])) for k in ("cx", "cy", "w", "h")}
    if frames_with < 0.4 * len(found) or face["w"] > 0.14:
        return None                                   # não é uma facecam fixa e pequena
    fixed = stable_people([{"faces": fs} for fs in found], min_share=0.4)
    if len(fixed) >= 2:
        return None                                   # 2+ pessoas paradas no lugar: é estúdio, não facecam
    return face


def reconcile_box(local, proj, proj_face, face, src_w, src_h):
    """A facecam costuma mudar de lugar, não de tamanho. Se a caixa achada perto do corte tem
    tamanho bem diferente da caixa do vídeo todo, usa a do vídeo todo deslocada até o rosto atual."""
    if not proj:
        return local
    dx, dy = (face["cx"] - proj_face["cx"]) * src_w, (face["cy"] - proj_face["cy"]) * src_h
    x, y, w, h = proj
    moved = [float(np.clip(x + dx, 0, src_w - w)), float(np.clip(y + dy, 0, src_h - h)), w, h]
    if local and abs(local[2] / w - 1) < 0.12 and abs(local[3] / h - 1) < 0.12:
        return local
    return moved


def _fit_aspect(box, aspect, src_w, src_h):
    """Ajusta [x,y,w,h] para a proporção (w/h) pedida, cortando pelo centro e sem sair do quadro."""
    x, y, w, h = box
    if w / h > aspect:
        nw = h * aspect; x += (w - nw) / 2; w = nw
    else:
        nh = w / aspect; y += (h - nh) / 2; h = nh
    w, h = min(w, src_w), min(h, src_h)
    return [float(np.clip(x, 0, src_w - w)), float(np.clip(y, 0, src_h - h)), float(w), float(h)]


def cam_panel_height(cam):
    """Altura do painel da facecam (1080 de largura), pela proporção dela: entre 480 e 900."""
    return int(np.clip(1080 * cam[3] / cam[2], 480, 900)) // 2 * 2


def manual_game_shot(cam, screen, t1, src_w, src_h):
    """Enquadramento definido à mão: facecam em cima, área do jogo embaixo."""
    ch = cam_panel_height(cam)
    return {"mode": "game", "cam": _fit_aspect(cam, 1080 / ch, src_w, src_h), "cam_h": ch,
            "screen": _fit_aspect(screen, 1080 / (1920 - ch), src_w, src_h), "t0": 0.0, "t1": t1, "manual": True}
