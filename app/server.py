"""Servidor local: http://localhost:8765"""
import json
import queue
import shutil
import threading
import traceback
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import config, ingest, pipeline
from .captions import STYLES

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


threading.Thread(target=worker, daemon=True).start()
_resume()


def _get(pid):
    if not (config.DATA / pid / "project.json").exists():
        raise HTTPException(404, "projeto não encontrado")
    return pipeline.load(pid)


@app.get("/")
def index():
    return FileResponse(config.WEB / "index.html")


@app.get("/api/styles")
def styles():
    return list(STYLES) + ["nenhuma"]


@app.get("/api/projects")
def projects():
    out = []
    for pj in config.DATA.glob("*/project.json"):
        p = json.loads(pj.read_text())
        out.append({k: p.get(k) for k in ("id", "title", "status", "step", "progress", "error", "created")}
                   | {"n_clips": len(p.get("clips", [])),
                      "n_rendered": sum(1 for c in p.get("clips", []) if c.get("file"))})
    return sorted(out, key=lambda x: -x["created"])


@app.post("/api/projects")
async def new_project(url: str = Form(""), file: UploadFile | None = File(None), count: int = Form(10),
                      min_s: int = Form(25), max_s: int = Form(75), instructions: str = Form(""),
                      style: str = Form("classico"), cut_from: str = Form(""), cut_to: str = Form("")):
    try:
        a, b = ingest.parse_time(cut_from), ingest.parse_time(cut_to)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if a is not None and b is not None and b - a < 10:
        raise HTTPException(400, "o trecho precisa ter pelo menos 10 segundos (o fim vem depois do início)")
    opts = {"count": count, "min_s": min_s, "max_s": max_s, "instructions": instructions, "style": style,
            "cut_from": a, "cut_to": b}
    if file and file.filename:
        p = pipeline.create(file.filename, opts)
        dst = pipeline.pdir(p["id"]) / ("upload" + Path(file.filename).suffix.lower())
        with dst.open("wb") as f:
            shutil.copyfileobj(file.file, f, 1024 * 1024)
        p["source"] = str(dst)
        p["title"] = Path(file.filename).stem
        pipeline.save(p)
    elif url.strip():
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
    p = _get(pid)
    p["opts"].update({k: v for k, v in body.items() if k in ("count", "min_s", "max_s", "instructions", "style")})
    p["status"] = "fila"
    pipeline.save(p)
    jobs.put(("process", pid))
    return p


@app.get("/api/projects/{pid}/clips/{cid}/words")
def clip_words(pid: str, cid: str):
    p = _get(pid)
    c = next(x for x in p["clips"] if x["id"] == cid)
    words = json.loads((config.DATA / pid / "words.json").read_text())
    return pipeline.clip_words(words, c["start"], c["end"], c.get("fixes"))


@app.patch("/api/projects/{pid}/clips/{cid}")
def edit_clip(pid: str, cid: str, body: dict):
    p = _get(pid)
    c = next(x for x in p["clips"] if x["id"] == cid)
    dur = p["meta"]["duration"]
    for k in ("start", "end"):
        if k in body:
            c[k] = round(min(max(0.0, float(body[k])), dur), 2)
    if c["end"] - c["start"] < 1:
        raise HTTPException(400, "corte curto demais")
    for k in ("style", "layout", "show_title", "title", "caption"):
        if k in body:
            c[k] = body[k]
    if "word_edits" in body:            # {índice_global: "texto"}
        c.setdefault("fixes", {}).update({str(k): v for k, v in body["word_edits"].items()})
    if c.get("file"):
        c["stale"] = True               # mudou algo depois de renderizar
    pipeline.save(p)
    return c


@app.post("/api/projects/{pid}/clips/{cid}/render")
def render_one(pid: str, cid: str):
    p = _get(pid)
    for c in p["clips"]:
        if c["id"] == cid:
            c["status"], c["stale"], c["error"] = "na fila", False, None
    pipeline.save(p)
    jobs.put(("render", pid, cid))
    return {"ok": True}


@app.post("/api/projects/{pid}/render")
def render_many(pid: str, body: dict):
    p = _get(pid)
    ids = body.get("ids") or [c["id"] for c in p["clips"]]
    for c in p["clips"]:
        if c["id"] in ids:
            c["status"], c["stale"], c["error"] = "na fila", False, None
    pipeline.save(p)
    for cid in ids:
        jobs.put(("render", pid, cid))
    return {"ok": True}


@app.post("/api/projects/{pid}/open")
def open_folder(pid: str):
    import subprocess
    d = config.DATA / pid / "renders"
    d.mkdir(exist_ok=True)
    subprocess.run(["open", str(d)])
    return {"ok": True}


app.mount("/media", StaticFiles(directory=config.DATA), name="media")
