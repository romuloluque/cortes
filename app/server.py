"""Servidor local: http://localhost:8765"""
import json
import queue
import re
import shutil
import subprocess
import threading
import traceback
import zipfile
from pathlib import Path

import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image

from . import config, ingest, pipeline
from .captions import STYLES, CaptionRenderer, composite

app = FastAPI()
jobs: "queue.Queue[tuple]" = queue.Queue()
current = {"job": None}


def worker():
    while True:
        job = jobs.get()
        current["job"] = job
        try:
            if job[0] == "process":
                pipeline.process(job[1])
                p = pipeline.load(job[1])
                if p["status"] == "pronto" and p["opts"].get("auto_render", True):
                    _queue_renders(job[1], [c["id"] for c in p["clips"]])
            elif job[0] == "render":
                pipeline.render_clip(job[1], job[2])
        except Exception:
            traceback.print_exc()
        finally:
            current["job"] = None
            jobs.task_done()


def _resume():
    """Ao abrir, retoma o que ficou pela metade."""
    for pj in sorted(config.DATA.glob("*/project.json")):
        p = json.loads(pj.read_text())
        if p.get("status") in ("fila", "processando"):
            jobs.put(("process", p["id"]))
        for c in p.get("clips", []):
            if c.get("status") in ("na fila", "analisando", "renderizando"):
                jobs.put(("render", p["id"], c["id"]))


def _queue_renders(pid, ids):
    with pipeline.LOCK:
        p = pipeline.load(pid)
        for c in p["clips"]:
            if c["id"] in ids:
                c["status"], c["stale"], c["error"], c["progress"] = "na fila", False, None, 0
        pipeline.save(p)
    for cid in ids:
        jobs.put(("render", pid, cid))


threading.Thread(target=worker, daemon=True).start()
_resume()


def _get(pid):
    if not re.fullmatch(r"[\w-]+", pid) or not (config.DATA / pid / "project.json").exists():
        raise HTTPException(404, "projeto não encontrado")
    return pipeline.load(pid)


def _clip(p, cid):
    c = next((x for x in p["clips"] if x["id"] == cid), None)
    if not c:
        raise HTTPException(404, "corte não encontrado")
    return c


@app.get("/")
def index():
    return FileResponse(config.WEB / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/api/styles")
def styles():
    return list(STYLES) + ["nenhuma"]


@app.get("/api/style-preview/{style}.png")
def style_preview(style: str):
    """Amostra do estilo de legenda, para escolher visualmente."""
    if style not in STYLES:
        raise HTTPException(404)
    cache = config.DATA.parent / "cache" / f"style-{style}.png"
    if not cache.exists():
        cache.parent.mkdir(exist_ok=True)
        words = [{"w": "ISSO", "s": 0, "e": 0.3}, {"w": "MUDA", "s": 0.3, "e": 0.6}, {"w": "TUDO", "s": 0.6, "e": 0.9}]
        cr = CaptionRenderer(words, style)
        canvas = np.zeros((300, 1080, 3), np.uint8)
        canvas[:] = (38, 41, 48)
        img = cr._image(0, 1)
        composite(canvas, (img, 1.0), 540, 150)
        Image.fromarray(canvas).resize((540, 150), Image.LANCZOS).save(cache)
    return FileResponse(cache, headers={"Cache-Control": "max-age=86400"})


@app.get("/api/projects")
def projects():
    out = []
    for pj in config.DATA.glob("*/project.json"):
        p = json.loads(pj.read_text())
        clips = p.get("clips", [])
        out.append({k: p.get(k) for k in ("id", "title", "status", "step", "progress", "error", "created")}
                   | {"n_clips": len(clips),
                      "n_rendered": sum(1 for c in clips if c.get("file")),
                      "n_rendering": sum(1 for c in clips if c.get("status") in ("na fila", "analisando", "renderizando")),
                      "has_source": (pj.parent / "source.mp4").exists()})
    return sorted(out, key=lambda x: -x["created"])


@app.post("/api/projects")
async def new_project(url: str = Form(""), file: UploadFile | None = File(None), count: int = Form(10),
                      min_s: int = Form(25), max_s: int = Form(75), instructions: str = Form(""),
                      style: str = Form("classico"), cut_from: str = Form(""), cut_to: str = Form(""),
                      auto_render: bool = Form(True)):
    try:
        a, b = ingest.parse_time(cut_from), ingest.parse_time(cut_to)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if a is not None and b is not None and b - a < 10:
        raise HTTPException(400, "o trecho precisa ter pelo menos 10 segundos (o fim vem depois do início)")
    if min_s >= max_s:
        raise HTTPException(400, "a duração mínima precisa ser menor que a máxima")
    opts = {"count": count, "min_s": min_s, "max_s": max_s, "instructions": instructions, "style": style,
            "cut_from": a, "cut_to": b, "auto_render": auto_render}
    if file and file.filename:
        p = pipeline.create(file.filename, opts)
        dst = pipeline.pdir(p["id"]) / ("upload" + Path(file.filename).suffix.lower())
        with dst.open("wb") as f:
            shutil.copyfileobj(file.file, f, 1024 * 1024)
        p["source"] = str(dst)
        p["title"] = Path(file.filename).stem
        pipeline.save(p)
    elif url.strip():
        if not re.match(r"https?://", url.strip()):
            raise HTTPException(400, "isso não parece um link (precisa começar com http)")
        p = pipeline.create(url.strip(), opts)
    else:
        raise HTTPException(400, "mande um link ou um arquivo")
    jobs.put(("process", p["id"]))
    return p


@app.get("/api/projects/{pid}")
def project(pid: str):
    p = _get(pid)
    p["queue"] = jobs.qsize()
    return p


@app.delete("/api/projects/{pid}")
def delete_project(pid: str):
    _get(pid)
    shutil.rmtree(config.DATA / pid)
    return {"ok": True}


@app.post("/api/projects/{pid}/redo")
def redo(pid: str, body: dict):
    """Pede novos cortes (com outras instruções), reaproveitando a transcrição."""
    with pipeline.LOCK:
        p = _get(pid)
        p["opts"].update({k: v for k, v in body.items()
                          if k in ("count", "min_s", "max_s", "instructions", "style", "auto_render")})
        p["status"], p["step"], p["progress"] = "fila", "", 0
        pipeline.save(p)
    jobs.put(("process", pid))
    return p


@app.get("/api/projects/{pid}/clips/{cid}/words")
def clip_words(pid: str, cid: str, pad: float = 0):
    """Palavras do corte (com correções). pad = segundos extras antes/depois, para ajustar o corte."""
    p = _get(pid)
    c = _clip(p, cid)
    words = json.loads((config.DATA / pid / "words.json").read_text())
    s, e = max(0, c["start"] - pad), c["end"] + pad
    out = pipeline.clip_words(words, s, e, c.get("fixes"))
    for w in out:                       # tempo absoluto no vídeo original
        w["s"], w["e"] = round(w["s"] + s, 3), round(w["e"] + s, 3)
    return out


@app.patch("/api/projects/{pid}/clips/{cid}")
def edit_clip(pid: str, cid: str, body: dict):
    with pipeline.LOCK:
        p = _get(pid)
        c = _clip(p, cid)
        dur = p["meta"]["duration"]
        new = {k: round(min(max(0.0, float(body[k])), dur), 2) for k in ("start", "end") if k in body}
        s, e = new.get("start", c["start"]), new.get("end", c["end"])
        if e - s < 3:
            raise HTTPException(400, "o corte precisa ter pelo menos 3 segundos")
        before = json.dumps({k: c.get(k) for k in ("start", "end", "style", "layout", "show_title", "title", "fixes", "manual", "zoom")})
        c.update(new)
        for k in ("style", "layout", "show_title", "title", "caption", "zoom"):
            if k in body:
                c[k] = body[k]
        if body.get("layout") and body["layout"] != "game" and "manual" not in body:
            c["manual"] = None              # escolheu outro layout: descarta o ajuste manual
        if "manual" in body:                # enquadramento à mão: {"cam": [x,y,w,h], "screen": [x,y,w,h]} ou null
            m = body["manual"]
            if m:
                W, H = p["meta"]["width"], p["meta"]["height"]
                cam, scr = _valid_box(m.get("cam"), W, H), _valid_box(m.get("screen"), W, H)
                if not cam or not scr:
                    raise HTTPException(400, "enquadramento inválido")
                m = {"cam": cam, "screen": scr}
            targets = p["clips"] if body.get("apply_all") else [c]
            for t in targets:
                t["manual"] = m
                if m:
                    t["layout"] = "game"
                if t.get("file") and t is not c:
                    t["stale"] = True
        if "word_edits" in body:            # {índice_global: "texto"}
            c.setdefault("fixes", {}).update({str(k): v for k, v in body["word_edits"].items()})
        after = json.dumps({k: c.get(k) for k in ("start", "end", "style", "layout", "show_title", "title", "fixes", "manual", "zoom")})
        if c.get("file") and before != after and set(body) - {"caption"}:
            c["stale"] = True               # mudou algo que aparece no vídeo
        pipeline.save(p)
    return c


@app.post("/api/projects/{pid}/clips/{cid}/render")
def render_one(pid: str, cid: str):
    _clip(_get(pid), cid)
    _queue_renders(pid, [cid])
    return {"ok": True}


@app.post("/api/projects/{pid}/render")
def render_many(pid: str, body: dict):
    p = _get(pid)
    ids = body.get("ids") or [c["id"] for c in p["clips"]]
    _queue_renders(pid, ids)
    return {"ok": True}


def _thumb(src: Path, t: float, out: Path, vf: str):
    if not out.exists():
        out.parent.mkdir(exist_ok=True)
        subprocess.run([config.FFMPEG, "-v", "error", "-y", "-ss", f"{max(0, t):.2f}", "-i", str(src),
                        "-frames:v", "1", "-vf", vf, "-q:v", "4", str(out)], check=False)
    if not out.exists():
        raise HTTPException(404)
    return FileResponse(out, headers={"Cache-Control": "max-age=31536000"})


@app.get("/api/projects/{pid}/thumb.jpg")
def project_thumb(pid: str):
    p = _get(pid)
    d = config.DATA / pid
    if not (d / "source.mp4").exists():
        raise HTTPException(404)
    t = p.get("meta", {}).get("duration", 60) * 0.15 if p.get("meta") else 5
    return _thumb(d / "source.mp4", t, d / "thumbs" / "project.jpg", "scale=320:-2")


@app.get("/api/projects/{pid}/frame.jpg")
def frame(pid: str, t: float = 0):
    """Quadro inteiro do vídeo original (960 px), para ajustar o enquadramento à mão."""
    p = _get(pid)
    d = config.DATA / pid
    t = min(max(0.0, t), p["meta"]["duration"] - 0.1)
    return _thumb(d / "source.mp4", t, d / "thumbs" / f"frame-{t:.1f}.jpg", "scale=960:-2")


def _valid_box(b, W, H):
    if not (isinstance(b, list) and len(b) == 4 and all(isinstance(v, (int, float)) for v in b)):
        return None
    x, y, w, h = [float(v) for v in b]
    w, h = min(max(w, 40), W), min(max(h, 40), H)
    return [min(max(0.0, x), W - w), min(max(0.0, y), H - h), w, h]


@app.get("/api/projects/{pid}/clips/{cid}/thumb.jpg")
def clip_thumb(pid: str, cid: str):
    """Miniatura vertical: do vídeo renderizado, ou um recorte central da fonte enquanto não renderiza."""
    p = _get(pid)
    c = _clip(p, cid)
    d = config.DATA / pid
    if c.get("file") and (d / "renders" / c["file"]).exists():
        return _thumb(d / "renders" / c["file"], 1.2, d / "thumbs" / f"{Path(c['file']).stem}.jpg", "scale=360:-2")
    key = f"{cid}-src-{c['start']:.2f}"
    return _thumb(d / "source.mp4", c["start"] + 1.2, d / "thumbs" / f"{key}.jpg",
                  "crop=ih*9/16:ih,scale=360:-2")


def _safe_name(s):
    s = re.sub(r'[\\/:*?"<>|]+', "", s).strip()
    return (s or "corte")[:80]


@app.get("/api/projects/{pid}/zip")
def zip_all(pid: str):
    p = _get(pid)
    d = config.DATA / pid / "renders"
    files = [(c, d / c["file"]) for c in sorted(p["clips"], key=lambda c: -c["score"])
             if c.get("file") and (d / c["file"]).exists()]
    if not files:
        raise HTTPException(400, "nenhum corte renderizado ainda")
    out = config.DATA / pid / "cortes.zip"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:     # mp4 já é comprimido
        posts = []
        for n, (c, f) in enumerate(files, 1):
            name = f"{n:02d} - {_safe_name(c['title'])}.mp4"
            z.write(f, name)
            posts.append(f"{name}\n{c['title']}\n{c.get('caption', '')}\n")
        z.writestr("textos dos posts.txt", "\n".join(posts))
    return FileResponse(out, media_type="application/zip",
                        filename=_safe_name(p["title"])[:50] + " - cortes.zip")


@app.post("/api/projects/{pid}/open")
def open_folder(pid: str):
    _get(pid)
    d = config.DATA / pid / "renders"
    d.mkdir(exist_ok=True)
    subprocess.run(["open", str(d)])
    return {"ok": True}


app.mount("/media", StaticFiles(directory=config.DATA), name="media")
