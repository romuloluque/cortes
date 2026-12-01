"""Servidor local: http://localhost:8765"""
import json
import queue
import re
import shutil
import subprocess
import threading
import time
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
# duas filas: uma para baixar/transcrever/IA, outra para renders (2 ao mesmo tempo; prévias passam na frente)
jobs: "queue.Queue[tuple]" = queue.Queue()
rjobs: "queue.PriorityQueue[tuple]" = queue.PriorityQueue()
RENDER_WORKERS = 2
_seq = [0]


def queue_render(pid, cid, preview=False):
    _seq[0] += 1
    rjobs.put((0 if preview else 1, _seq[0], pid, cid, preview))


def worker():
    while True:
        job = jobs.get()
        try:
            if job[0] == "process":
                pipeline.process(job[1])
                p = pipeline.load(job[1])
                if p["status"] == "pronto" and p["opts"].get("auto_render", True):
                    _queue_renders(job[1], [c["id"] for c in p["clips"]])
        except Exception:
            traceback.print_exc()
        finally:
            jobs.task_done()


def render_worker():
    while True:
        _, _, pid, cid, preview = rjobs.get()
        try:
            if (config.DATA / pid / "project.json").exists():
                pipeline.render_clip(pid, cid, preview=preview)
        except Exception:
            traceback.print_exc()
        finally:
            rjobs.task_done()


def _resume():
    """Ao abrir, retoma o que ficou pela metade."""
    for pj in sorted(config.DATA.glob("*/project.json")):
        p = json.loads(pj.read_text())
        if p.get("status") in ("fila", "processando"):
            jobs.put(("process", p["id"]))
        for c in p.get("clips", []):
            if c.get("status") in ("na fila", "analisando", "renderizando"):
                queue_render(p["id"], c["id"])


def _queue_renders(pid, ids, preview=False):
    with pipeline.LOCK:
        p = pipeline.load(pid)
        for c in p["clips"]:
            if c["id"] in ids:
                c["status"], c["error"], c["progress"] = "na fila", None, 0
                if not preview:
                    c["stale"] = False
        pipeline.save(p)
    for cid in ids:
        queue_render(pid, cid, preview)


threading.Thread(target=worker, daemon=True).start()
for _ in range(RENDER_WORKERS):
    threading.Thread(target=render_worker, daemon=True).start()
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
def index(code: str = "", state: str = "", error: str = "", scope: str = ""):
    if state and (code or error):                 # retorno do login do Google (app "Desktop" usa a raiz)
        return _oauth_done(state, code, error)
    return FileResponse(config.WEB / "index.html", headers={"Cache-Control": "no-store"})


@app.get("/convert.js")
def convert_js():
    return FileResponse(config.WEB / "convert.js", media_type="text/javascript", headers={"Cache-Control": "no-store"})


@app.get("/hub.js")
def hub_js():
    return FileResponse(config.WEB / "hub.js", media_type="text/javascript", headers={"Cache-Control": "no-store"})


@app.get("/ds/{name}")
def ds_css(name: str):
    f = config.WEB / "ds" / Path(name).name
    if f.suffix != ".css" or not f.exists():
        raise HTTPException(404)
    return FileResponse(f, media_type="text/css", headers={"Cache-Control": "no-store"})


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
                      auto_render: bool = Form(True), hook_on: bool = Form(True),
                      cut_pauses: bool = Form(True), sfx: bool = Form(True),
                      rights: str = Form(""), rights_note: str = Form("")):
    try:
        a, b = ingest.parse_time(cut_from), ingest.parse_time(cut_to)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if a is not None and b is not None and b - a < 10:
        raise HTTPException(400, "o trecho precisa ter pelo menos 10 segundos (o fim vem depois do início)")
    if rights not in ("proprio", "autorizado"):
        raise HTTPException(400, "diga de onde é o conteúdo: seu ou autorizado pelo criador (obrigatório para monetizar)")
    min_s = max(min_s, config.MONET_MIN)               # padrão monetizável: nunca abaixo de 61 s
    max_s = min(max(max_s, min_s + 15), config.MONET_HARD_MAX)
    opts = {"count": count, "min_s": min_s, "max_s": max_s, "instructions": instructions, "style": style,
            "cut_from": a, "cut_to": b, "auto_render": auto_render,
            "hook_on": hook_on, "cut_pauses": cut_pauses, "sfx": sfx}
    origin = {"rights": rights, "note": rights_note.strip()[:300]}
    if file and file.filename:
        p = pipeline.create(file.filename, opts)
        dst = pipeline.pdir(p["id"]) / ("upload" + Path(file.filename).suffix.lower())
        with dst.open("wb") as f:
            shutil.copyfileobj(file.file, f, 1024 * 1024)
        p["source"] = str(dst)
        p["title"] = Path(file.filename).stem
        p["origin"] = origin
        pipeline.save(p)
    elif url.strip():
        if not re.match(r"https?://", url.strip()):
            raise HTTPException(400, "isso não parece um link (precisa começar com http)")
        p = pipeline.create(url.strip(), opts)
        p["origin"] = origin
        pipeline.save(p)
    else:
        raise HTTPException(400, "mande um link ou um arquivo")
    jobs.put(("process", p["id"]))
    return p


@app.get("/api/projects/{pid}")
def project(pid: str):
    p = _get(pid)
    p["queue"] = jobs.qsize() + rjobs.qsize()
    return p


@app.patch("/api/projects/{pid}/origin")
def edit_origin(pid: str, body: dict):
    """Origem do conteúdo (direitos e crédito) — obrigatória para publicar."""
    with pipeline.LOCK:
        p = _get(pid)
        o = p.get("origin") or {}
        if "rights" in body:
            if body["rights"] not in ("proprio", "autorizado"):
                raise HTTPException(400, "escolha: conteúdo seu ou autorizado")
            o["rights"] = body["rights"]
        for k in ("channel", "channel_url", "url", "note"):
            if k in body:
                o[k] = str(body[k]).strip()[:300]
        p["origin"] = o
        pipeline.save(p)
    return o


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


@app.get("/api/projects/{pid}/viral")
def project_viral(pid: str):
    _get(pid)
    return pipeline.viral_map(pid)


@app.post("/api/projects/{pid}/viral/refresh")
def project_viral_refresh(pid: str):
    """Busca de novo os sinais e os cortes virais (ex.: projeto antigo, de antes desse recurso)."""
    p = _get(pid)
    from . import viral as _v
    if not _v.is_youtube(p.get("source")):
        raise HTTPException(400, "só funciona com vídeos do YouTube")
    d = config.DATA / pid

    def run():
        try:
            (d / "signals.json").unlink(missing_ok=True)
            (d / "refs.json").unlink(missing_ok=True)
            o = p.get("opts") or {}
            sig = _v.fetch_signals(p["source"], d, float(o.get("cut_from") or 0))
            words = json.loads((d / "words.json").read_text())
            _v.find_refs(d, words, sig)
            with pipeline.LOCK:                        # recalcula os sinais e a nota dos cortes que já existem
                q = pipeline.load(pid)
                sig, refs = _v.load(d)
                en = _v.energy(d)
                for c in q["clips"]:
                    dsc, w = _v.data_score(sig, refs, en, c["start"], c["end"])
                    ai_sc = c.get("score_ai") or c["score"]
                    c.update(score_ai=ai_sc, score_data=dsc, signals=pipeline._sig_summary(w),
                             score=_v.blend(ai_sc, sig, dsc, w))
                q["viral_status"] = "pronto"
                pipeline.save(q)
        except Exception as ex:
            traceback.print_exc()
            with pipeline.LOCK:
                q = pipeline.load(pid); q["viral_status"] = "erro: " + str(ex)[:200]; pipeline.save(q)
    with pipeline.LOCK:
        q = pipeline.load(pid); q["viral_status"] = "buscando"; pipeline.save(q)
    threading.Thread(target=run, daemon=True).start()
    return {"ok": True}


@app.post("/api/projects/{pid}/clips")
def project_add_clip(pid: str, body: dict):
    _get(pid)
    try:
        c = pipeline.add_clip(pid, float(body["start"]), float(body["end"]), body.get("title", ""), body.get("hook", ""),
                              body.get("why", ""), body.get("ref"))
    except (KeyError, ValueError) as e:
        raise HTTPException(400, str(e))
    _queue_renders(pid, [c["id"]])
    return c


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


@app.get("/api/projects/{pid}/clips/{cid}/edit-plan")
def clip_edit_plan(pid: str, cid: str):
    """Prévia do que a edição vai fazer (gancho, pausas, zooms, duração final) — sem renderizar."""
    _clip(_get(pid), cid)
    return pipeline.edit_summary(pid, cid)


@app.get("/api/activity")
def activity():
    """Tudo que está rodando agora, num lugar só."""
    items = []
    for pj in config.DATA.glob("*/project.json"):
        try:
            p = json.loads(pj.read_text())
        except Exception:
            continue
        if p.get("status") in ("fila", "processando"):
            items.append({"kind": "projeto", "title": p["title"], "step": p.get("step") or "na fila",
                          "progress": p.get("progress", 0), "link": f"#{p['id']}"})
        for c in p.get("clips", []):
            if c.get("status") in ("na fila", "analisando", "renderizando"):
                items.append({"kind": "render", "title": c["title"], "step": c["status"],
                              "progress": c.get("progress", 0) if c["status"] == "renderizando" else 0,
                              "link": f"#{p['id']}/{c['id']}", "sub": p["title"]})
    try:
        from . import convert as _cv
        for j in _cv.load():
            if j["status"] in ("na fila", "baixando", "convertendo", "criando quadros (IA)"):
                items.append({"kind": "conversão", "title": j.get("name") or "arquivo", "step": j["status"],
                              "progress": j.get("progress", 0), "link": "#conversor"})
    except Exception:
        pass
    try:
        from . import hub as _hub
        for x in _hub.load_posts():
            if x["status"] in ("na fila", "enviando", "publicando"):
                items.append({"kind": "post", "title": x.get("title") or "post", "step": x["status"],
                              "progress": 0, "link": "#hub"})
    except Exception:
        pass
    return items


@app.patch("/api/projects/{pid}/clips/{cid}")
def edit_clip(pid: str, cid: str, body: dict):
    with pipeline.LOCK:
        p = _get(pid)
        c = _clip(p, cid)
        dur = p["meta"]["duration"]
        new = {k: round(min(max(0.0, float(body[k])), dur), 2) for k in ("start", "end") if k in body}
        if body.get("extend_min"):                 # padrão monetizável: estende até a duração mínima
            words = json.loads((config.DATA / pid / "words.json").read_text())
            e2 = pipeline.extend_to_min(words, c["start"], c["end"], dur)
            if e2 is None:
                raise HTTPException(400, "não há fala suficiente depois deste corte para chegar a 61 s")
            new["end"] = round(e2, 2)
        s, e = new.get("start", c["start"]), new.get("end", c["end"])
        if e - s < 3:
            raise HTTPException(400, "o corte precisa ter pelo menos 3 segundos")
        before = json.dumps({k: c.get(k) for k in ("start", "end", "style", "layout", "show_title", "title", "fixes", "manual", "zoom", "hook_on", "cut_pauses", "sfx")})
        c.update(new)
        for k in ("style", "layout", "show_title", "title", "caption", "zoom", "hook_on", "cut_pauses", "sfx"):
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
        after = json.dumps({k: c.get(k) for k in ("start", "end", "style", "layout", "show_title", "title", "fixes", "manual", "zoom", "hook_on", "cut_pauses", "sfx")})
        if c.get("file") and before != after and set(body) - {"caption"}:
            c["stale"] = True               # mudou algo que aparece no vídeo
        pipeline.save(p)
    return c


@app.post("/api/projects/{pid}/clips/{cid}/render")
def render_one(pid: str, cid: str):
    _clip(_get(pid), cid)
    _queue_renders(pid, [cid])
    return {"ok": True}


@app.post("/api/projects/{pid}/clips/{cid}/preview")
def preview_one(pid: str, cid: str):
    """Prévia rápida (540p, 15 fps): passa na frente da fila."""
    _clip(_get(pid), cid)
    _queue_renders(pid, [cid], preview=True)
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


@app.post("/api/projects/{pid}/compilation")
def make_compilation(pid: str, body: dict | None = None):
    """Compilado longo (horizontal, 8–12 min) com os melhores cortes: conta horas assistidas no YouTube."""
    p = _get(pid)
    if not [c for c in p["clips"] if c.get("file")]:
        raise HTTPException(400, "renderize alguns cortes antes")
    threading.Thread(target=pipeline.compile_long, args=(pid, (body or {}).get("ids")), daemon=True).start()
    return {"ok": True}


@app.post("/api/projects/{pid}/open")
def open_folder(pid: str):
    _get(pid)
    d = config.DATA / pid / "renders"
    d.mkdir(exist_ok=True)
    subprocess.run(["open", str(d)])
    return {"ok": True}


# ======================= HUB (redes sociais, direto nas APIs oficiais) =======================
from fastapi.responses import HTMLResponse, RedirectResponse  # noqa: E402

from . import channels, hub, social  # noqa: E402

hub.start_monitor()
channels.start(lambda pid: jobs.put(("process", pid)))

PROVIDERS = {"google": ["youtube"], "meta": ["instagram", "facebook"], "tiktok": ["tiktok"]}


def _hub(fn, *a, **kw):
    try:
        return fn(*a, **kw)
    except (hub.HubError, social.SocialError) as e:
        raise HTTPException(400, str(e))


@app.get("/api/hub/state")
def hub_state():
    d = social.load()
    apps = {k: {"configured": bool(v.get("id") and v.get("secret")), "id_hint": (v.get("id") or "")[:10]}
            for k, v in d["apps"].items()}
    return {"apps": apps, "accounts": social.public_accounts(), "redirects": social.REDIRECT,
            "timezone": hub.settings().get("timezone", "America/Sao_Paulo")}


@app.post("/api/hub/apps/{provider}")
def hub_save_app(provider: str, body: dict):
    if provider not in PROVIDERS:
        raise HTTPException(404)
    d = social.load()
    if body.get("remove"):
        d["apps"].pop(provider, None)
    else:
        i, sec = (body.get("id") or "").strip(), (body.get("secret") or "").strip()
        if not i or not sec:
            raise HTTPException(400, "preencha os dois campos")
        d["apps"][provider] = {"id": i, "secret": sec}
    social.save(d)
    return hub_state()


@app.get("/oauth/{provider}/start")
def oauth_start(provider: str):
    try:
        return RedirectResponse(social.auth_url(provider))
    except social.SocialError as e:
        return HTMLResponse(f"<p style='font-family:system-ui'>{e}</p>", 400)


def _oauth_done(state, code, error=None, error_description=None):
    if error or not code:
        msg = error_description or error or "login cancelado"
        return RedirectResponse(f"{social.APP}/#hub/contas?erro=" + __import__("urllib.parse").parse.quote(msg))
    try:
        ids = social.finish_auth(state, code)
        return RedirectResponse(f"{social.APP}/#hub/contas?ok={len(ids)}")
    except Exception as e:
        traceback.print_exc()
        return RedirectResponse(f"{social.APP}/#hub/contas?erro=" + __import__("urllib.parse").parse.quote(str(e)[:300]))


@app.get("/oauth/meta/callback")
def oauth_meta(state: str = "", code: str = "", error: str = "", error_description: str = ""):
    return _oauth_done(state, code, error, error_description)


@app.get("/oauth/tiktok/callback/")
def oauth_tiktok(state: str = "", code: str = "", error: str = "", error_description: str = ""):
    return _oauth_done(state, code, error, error_description)


@app.delete("/api/hub/accounts/{acc_id}")
def hub_remove_account(acc_id: str):
    d = social.load()
    d["accounts"] = [a for a in d["accounts"] if a["id"] != acc_id]
    social.save(d)
    return {"ok": True}


@app.post("/api/hub/settings")
def hub_save_settings(body: dict):
    st = hub.settings()
    if body.get("timezone"):
        st["timezone"] = body["timezone"]
    hub.save_settings(st)
    return hub_state()


@app.get("/api/hub/accounts/{acc_id}/metrics")
def hub_account_metrics(acc_id: str):
    return _hub(hub.account_metrics, acc_id)


@app.get("/api/hub/accounts/{acc_id}/tiktok-info")
def hub_tiktok_info(acc_id: str):
    """Dados do criador exigidos pelo TikTok antes de postar (apelido, privacidade permitida, limites)."""
    acc = social.account(acc_id)
    if not acc or acc["platform"] != "tiktok":
        raise HTTPException(404)
    return _hub(social.tt_creator_info, acc)


@app.get("/api/hub/videos")
def hub_videos():
    """Cortes renderizados de todos os projetos, para escolher o que postar."""
    out = []
    for pj in config.DATA.glob("*/project.json"):
        p = json.loads(pj.read_text())
        for c in p.get("clips", []):
            if c.get("file") and (pj.parent / "renders" / c["file"]).exists():
                out.append({"project": p["id"], "project_title": p["title"], "clip": c["id"], "title": c["title"],
                            "caption": c.get("caption", ""), "hook": c.get("hook", ""), "score": c.get("score"),
                            "duration": c.get("out_duration") or (c["end"] - c["start"]),
                            "url": f"/media/{p['id']}/renders/{c['file']}", "rendered_at": c.get("rendered_at", 0),
                            "thumb": f"/api/projects/{p['id']}/clips/{c['id']}/thumb.jpg?v={c['file']}",
                            "origin": p.get("origin") or {}, "stale": bool(c.get("stale")),
                            "monetizable": config.MONET_MIN <= (c.get("out_duration") or (c["end"] - c["start"])) <= 180})
    from . import studio as _st
    for sp in _st.projects():                     # vídeos exportados do Editor
        for x in sp.get("exports") or []:
            if (_st.PROJ / sp["id"] / "exports" / x["file"]).exists():
                out.append({"project": "studio:" + sp["id"], "project_title": "Editor · " + sp["name"], "clip": x["file"],
                            "title": sp["name"], "caption": "", "hook": "", "score": None, "duration": x["duration"],
                            "url": f"/studio-exports/{sp['id']}/{x['file']}", "rendered_at": x["at"],
                            "thumb": f"/api/studio/projects/{sp['id']}/exports/{x['file']}/thumb.jpg",
                            "origin": _st.origin(sp), "stale": False,
                            "monetizable": config.MONET_MIN <= x["duration"] <= 180})
    return sorted(out, key=lambda v: (not v["monetizable"], -v["rendered_at"]))


@app.get("/api/hub/posts")
def hub_posts():
    return hub.load_posts()


@app.post("/api/hub/posts")
async def hub_new_post(data: str = Form(...), video: UploadFile | None = File(None), cover: UploadFile | None = File(None)):
    d = json.loads(data)
    if not d.get("targets"):
        raise HTTPException(400, "escolha pelo menos uma conta")
    for t in d["targets"]:
        acc = social.account(t.get("account"))
        if acc and acc["platform"] == "tiktok" and (t.get("options") or {}).get("mode") == "direct" \
                and not (t.get("options") or {}).get("privacy"):
            raise HTTPException(400, "TikTok: escolha quem pode ver o vídeo")
    ck = d.get("checklist") or {}
    if not (ck.get("rights") and ck.get("music") and ck.get("transform")):
        raise HTTPException(400, "confirme o checklist de monetização antes de publicar")
    if d.get("scheduled"):
        try:
            if hub.to_utc(d["scheduled"], d.get("timezone")) < time.time() + 11 * 60:
                raise HTTPException(400, "agende para pelo menos 11 minutos à frente")
        except ValueError:
            raise HTTPException(400, "data/hora inválida")
    hub.DIR.mkdir(parents=True, exist_ok=True)
    hub.COVERS.mkdir(parents=True, exist_ok=True)
    src = d.get("source") or {}
    if video and video.filename:
        up = hub.DIR / "uploads"; up.mkdir(exist_ok=True)
        dst = up / f"{int(time.time())}-{re.sub(r'[^\w.-]', '_', video.filename)}"
        with dst.open("wb") as f:
            shutil.copyfileobj(video.file, f, 1024 * 1024)
        d["video"] = str(dst)
    elif str(src.get("project", "")).startswith("studio:") and src.get("clip"):
        from . import studio as _st
        sp = _sget(_st.project, src["project"][7:])
        f = _st.PROJ / sp["id"] / "exports" / Path(src["clip"]).name
        if not f.exists():
            raise HTTPException(400, "essa exportação não existe mais")
        origin = _st.origin(sp)
        if origin.get("rights") not in ("proprio", "autorizado"):
            raise HTTPException(400, "o projeto usa material de origem não definida: defina a origem nos projetos de cortes usados")
        d["video"], d["origin"] = str(f), origin
        d["source"] = {"studio": sp["id"], "file": f.name, "title": sp["name"]}
        d["thumb"] = f"/api/studio/projects/{sp['id']}/exports/{f.name}/thumb.jpg"
    elif src.get("project") and src.get("clip"):
        p = _get(src["project"])
        c = _clip(p, src["clip"])
        if not c.get("file"):
            raise HTTPException(400, "esse corte ainda não foi renderizado")
        if c.get("stale"):
            raise HTTPException(400, "esse corte tem alterações não renderizadas: renderize antes de publicar")
        origin = p.get("origin") or {}
        if origin.get("rights") not in ("proprio", "autorizado"):
            raise HTTPException(400, "defina a origem do conteúdo do projeto (seu ou autorizado) antes de publicar")
        d["video"] = str(config.DATA / p["id"] / "renders" / c["file"])
        d["source"] = {"project": p["id"], "clip": c["id"], "hook": c.get("hook"), "score": c.get("score"),
                       "title": c.get("title"), "game": "game" in (c.get("modes") or [])}
        d["origin"] = origin
        d["thumb"] = f"/api/projects/{p['id']}/clips/{c['id']}/thumb.jpg?v={c['file']}"
    else:
        raise HTTPException(400, "escolha um vídeo")
    if video and video.filename:
        if (d.get("origin") or {}).get("rights") not in ("proprio", "autorizado"):
            raise HTTPException(400, "diga de onde é o vídeo: seu ou autorizado pelo criador")
    # padrão monetizável: duração do vídeo final entre 61 s e ~3 min
    dur = convert.probe(Path(d["video"]))["duration"]
    if dur < config.MONET_MIN - 0.5:
        raise HTTPException(400, f"o vídeo tem {dur:.0f} s: o padrão monetizável exige pelo menos {config.MONET_MIN} s (o TikTok só paga acima de 1 min)")
    if dur > 180 and any((social.account(t["account"]) or {}).get("platform") == "youtube" for t in d["targets"]):
        raise HTTPException(400, f"o vídeo tem {dur:.0f} s: Shorts do YouTube vão até 3 min")
    if cover and cover.filename:
        cf = hub.COVERS / f"{int(time.time() * 1000)}.jpg"
        cf.write_bytes(await cover.read())
        d["cover_file"] = str(cf)
        d.setdefault("thumb", "/api/hub/cover/" + cf.name)
    return _hub(hub.new_post, d)


@app.get("/api/hub/cover/{name}")
def hub_cover(name: str):
    f = hub.COVERS / Path(name).name
    if not f.exists():
        raise HTTPException(404)
    return FileResponse(f)


@app.post("/api/hub/posts/{post_id}/retry")
def hub_retry(post_id: str):
    if not hub.get_post(post_id):
        raise HTTPException(404)
    hub.retry(post_id)
    return {"ok": True}


@app.post("/api/hub/posts/{post_id}/refresh")
def hub_refresh(post_id: str):
    p = hub.get_post(post_id)
    if not p:
        raise HTTPException(404)
    hub.refresh_metrics(p)
    return hub.get_post(post_id)


@app.patch("/api/hub/posts/{post_id}")
def hub_edit(post_id: str, body: dict):
    _hub(hub.edit_scheduled, post_id, body)
    return hub.get_post(post_id)


@app.delete("/api/hub/posts/{post_id}")
def hub_cancel(post_id: str):
    p = hub.get_post(post_id)
    if not p:
        raise HTTPException(404)
    if p["status"] in ("agendado", "parcial") and any(t["status"] == "agendado" for t in p["targets"]):
        _hub(hub.cancel, post_id)
    else:
        with hub.LOCK:
            hub.save_posts([x for x in hub.load_posts() if x["id"] != post_id])
    return {"ok": True}


# ======================= CANAIS =======================

@app.get("/api/channels")
def list_channels():
    return channels.load()


@app.post("/api/channels")
def add_channel(body: dict):
    url = (body.get("url") or "").strip()
    if not re.match(r"https?://", url):
        raise HTTPException(400, "cole o link do canal")
    opts = {k: body[k] for k in ("count", "min_s", "max_s", "style", "instructions", "hook_on", "cut_pauses", "sfx",
                                 "auto_render", "max_hours") if k in body}
    opts.setdefault("auto_render", True)
    try:
        return channels.add(url, opts, body.get("name", ""))
    except Exception as e:
        raise HTTPException(400, f"não consegui ler esse canal: {e}")


@app.patch("/api/channels/{chid}")
def edit_channel(chid: str, body: dict):
    with channels.LOCK:
        chs = channels.load()
        for ch in chs:
            if ch["id"] == chid:
                for k in ("enabled", "name"):
                    if k in body:
                        ch[k] = body[k]
                if "opts" in body:
                    ch["opts"].update(body["opts"])
                if body.get("check_now"):
                    ch["last_check"] = 0
        channels.save(chs)
    return next((c for c in chs if c["id"] == chid), None)


@app.post("/api/channels/{chid}/latest")
def channel_cut_latest(chid: str):
    """Corta agora o vídeo mais recente do canal (mesmo já visto)."""
    ch = next((c for c in channels.load() if c["id"] == chid), None)
    if not ch:
        raise HTTPException(404)
    vids = [v for v in channels.latest(ch["url"], 3) if v["live_status"] not in ("is_live", "is_upcoming")]
    if not vids:
        raise HTTPException(400, "nenhum vídeo pronto nesse canal")
    v = vids[0]
    o = dict(ch["opts"])
    if o.get("max_hours") and v.get("duration") and v["duration"] > o["max_hours"] * 3600:
        o["cut_to"] = o["max_hours"] * 3600
    p = pipeline.create(v["url"], o)
    p["title"], p["channel"] = v["title"], ch["id"]
    pipeline.save(p)
    jobs.put(("process", p["id"]))
    return p


@app.delete("/api/channels/{chid}")
def delete_channel(chid: str):
    with channels.LOCK:
        channels.save([c for c in channels.load() if c["id"] != chid])
    return {"ok": True}


# ======================= CONVERSOR =======================
from . import convert  # noqa: E402

convert.start()


@app.get("/api/convert")
def convert_list():
    return convert.load()


@app.post("/api/convert")
async def convert_new(options: str = Form(...), url: str = Form(""), clips: str = Form(""),
                      files: list[UploadFile] | None = File(None)):
    """Cria uma conversão por arquivo/link/corte. options = {"mode": "video"|"audio", ...}."""
    o = json.loads(options)
    mode = o.pop("mode", "video")
    if mode not in ("video", "audio"):
        raise HTTPException(400, "modo inválido")
    fmts = convert.AUDIO_FORMATS if mode == "audio" else convert.VIDEO_FORMATS
    if o.get("format") not in fmts:
        raise HTTPException(400, "formato inválido")
    if o.get("target_mb") not in (None, ""):
        try:
            o["target_mb"] = float(o["target_mb"])
            assert 1 <= o["target_mb"] <= 20000
        except Exception:
            raise HTTPException(400, "tamanho-alvo inválido")
    else:
        o["target_mb"] = None
    created = []
    for f in files or []:
        if not f.filename:
            continue
        j = convert.create({"type": "file", "name": Path(f.filename).stem}, mode, o)
        dst = convert.DIR / j["id"] / ("input" + Path(f.filename).suffix.lower())
        with dst.open("wb") as out:
            shutil.copyfileobj(f.file, out, 1024 * 1024)
        convert.update(j["id"], source={"type": "file", "name": Path(f.filename).stem, "path": str(dst)},
                       name=Path(f.filename).stem)
        created.append(j["id"])
    for line in [u.strip() for u in url.splitlines() if u.strip()]:
        if not re.match(r"https?://", line):
            raise HTTPException(400, f"link inválido: {line[:60]}")
        j = convert.create({"type": "url", "url": line}, mode, o)
        created.append(j["id"])
    for ref in [r for r in clips.split(",") if r]:
        if ref.count(":") != 1:
            raise HTTPException(400, "corte inválido")
        pid, cid = ref.split(":")
        p = _get(pid)
        c = _clip(p, cid)
        if not c.get("file"):
            continue
        j = convert.create({"type": "clip", "name": c["title"], "path": str(config.DATA / pid / "renders" / c["file"])}, mode, o)
        convert.update(j["id"], name=c["title"])
        created.append(j["id"])
    if not created:
        raise HTTPException(400, "escolha um arquivo, cole um link ou selecione um corte")
    for jid in created:
        convert.enqueue(jid)
    return {"created": created}


@app.post("/api/convert/{jid}/retry")
def convert_retry(jid: str):
    j = convert.get(jid)
    if not j or j["status"] != "erro":
        raise HTTPException(400, "só dá para tentar de novo o que deu erro")
    convert.update(jid, status="na fila", progress=0, error=None)
    convert.enqueue(jid)
    return {"ok": True}


@app.delete("/api/convert/{jid}")
def convert_delete(jid: str):
    if not re.fullmatch(r"cv_[0-9a-f]+", jid):
        raise HTTPException(404)
    with convert.LOCK:
        convert.save([j for j in convert.load() if j["id"] != jid])
    shutil.rmtree(convert.DIR / jid, ignore_errors=True)
    return {"ok": True}


@app.post("/api/convert/open")
def convert_open():
    convert.DIR.mkdir(parents=True, exist_ok=True)
    subprocess.run(["open", str(convert.DIR)])
    return {"ok": True}


@app.get("/convert-files/{jid}/{name}")
def convert_file(jid: str, name: str, dl: int = 0):
    f = convert.DIR / Path(jid).name / Path(name).name
    if not f.exists():
        raise HTTPException(404)
    return FileResponse(f, filename=f.name if dl else None)


# ===================== Estúdio (editor) e Voz (narração por IA) =====================
from . import studio, voz  # noqa: E402

voz.start()
studio.start()


def _studio_js_route(name):
    return FileResponse(config.WEB / name, media_type="text/javascript", headers={"Cache-Control": "no-store"})


@app.get("/studio.js")
def studio_js():
    return _studio_js_route("studio.js")


@app.get("/voz.js")
def voz_js():
    return _studio_js_route("voz.js")


def _sget(fn, *a):
    try:
        return fn(*a)
    except KeyError:
        raise HTTPException(404, "não encontrado")
    except ValueError as e:
        raise HTTPException(400, str(e))


# --- voz ---
@app.get("/api/voz/voices")
def voz_voices():
    return {"voices": voz.voices(), "presets": voz.PRESETS, "bases": voz.BR_BASES, "installed": voz.PY.exists()}


@app.post("/api/voz/voices/design")
def voz_design(body: dict):
    return _sget(voz.create_designed, body.get("name"), body.get("instruct"), body.get("sample"))


@app.post("/api/voz/voices/clone")
async def voz_clone(name: str = Form(""), consent: str = Form(""), file: UploadFile = File(...)):
    tmp = voz.DIR / f"up-{int(time.time() * 1000)}{Path(file.filename or 'a.wav').suffix[:6]}"
    with tmp.open("wb") as f:
        shutil.copyfileobj(file.file, f, 1024 * 1024)
    try:
        return await _to_thread(voz.create_cloned, name, tmp, consent in ("1", "true", "sim"))
    finally:
        tmp.unlink(missing_ok=True)


async def _to_thread(fn, *a):
    import asyncio
    try:
        return await asyncio.to_thread(fn, *a)
    except KeyError:
        raise HTTPException(404, "não encontrado")
    except (ValueError, RuntimeError) as e:
        raise HTTPException(400, str(e))


@app.post("/api/voz/voices/brasileira")
async def voz_brazilian(body: dict):
    return await _to_thread(voz.create_brazilian, body.get("key"), body.get("name"))


@app.post("/api/voz/voices/{vid}/pick")
async def voz_pick(vid: str, body: dict):
    return await _to_thread(voz.pick_candidate, vid, body.get("file", ""))


@app.post("/api/voz/voices/{vid}/more")
def voz_more(vid: str):
    _sget(voz.more_candidates, vid)
    return {"ok": True}


@app.get("/api/voz/voices/{vid}/cand/{name}")
def voz_cand(vid: str, name: str):
    _sget(voz.voice, vid)
    f = voz.VOICES / vid / Path(name).name
    if not f.exists() or not f.name.startswith("cand"):
        raise HTTPException(404)
    return FileResponse(f)


@app.patch("/api/voz/voices/{vid}")
def voz_edit_voice(vid: str, body: dict):
    return _sget(voz.update_voice, vid, body)


@app.delete("/api/voz/voices/{vid}")
def voz_del_voice(vid: str):
    _sget(voz.delete_voice, vid)
    return {"ok": True}


@app.get("/api/voz/voices/{vid}/ref.wav")
def voz_ref(vid: str):
    _sget(voz.voice, vid)
    return FileResponse(voz.VOICES / vid / "ref.wav")


@app.get("/api/voz/pronuncias")
def voz_pron():
    return voz.pronunciations()


@app.put("/api/voz/pronuncias")
def voz_pron_save(body: dict):
    return voz.save_pronunciations(body)


@app.post("/api/voz/texto")
def voz_texto(body: dict):
    """Como o texto vai ser falado (prévia da conversão de números, siglas e pronúncias)."""
    from . import comandos, texto
    try:
        segs = comandos.parse(body.get("text", ""))["segments"]
    except ValueError as e:
        raise HTTPException(400, str(e))
    out = []
    for sg in segs:
        if "pause" in sg:
            out.append(f"  ⏸ {sg['pause']:g} s  ".replace(".", ","))
            continue
        t = texto.normalize(sg["text"], voz.pronunciations())
        tags = ([f"{sg['speed']:g}×".replace(".", ",")] if sg["speed"] != 1 else []) + \
               ([("+" if sg["gain"] > 0 else "") + f"{sg['gain']:g} dB"] if sg["gain"] else [])
        out.append(f"⟨{' '.join(tags)}: {t.strip()}⟩" if tags else t.strip())
    return {"spoken": re.sub(r"[ \t]+", " ", " ".join(out)).strip()}


@app.get("/api/voz/jobs")
def voz_jobs():
    return list(reversed(voz.jobs()))


@app.post("/api/voz/jobs")
def voz_speak(body: dict):
    return _sget(voz.speak, body.get("text"), body.get("voice"), body.get("speed", 1), body.get("title"), body.get("project"),
                 body.get("opts"))


@app.delete("/api/voz/jobs/{jid}")
def voz_del_job(jid: str):
    voz.delete_job(jid)
    return {"ok": True}


@app.get("/voz-files/{name}")
def voz_file(name: str, dl: int = 0):
    f = voz.OUT / Path(name).name
    if not f.exists() or f.suffix != ".wav":
        raise HTTPException(404)
    return FileResponse(f, filename=f.name if dl else None)


# --- estúdio: mídia ---
@app.get("/api/studio/media")
def st_media():
    return [{k: v for k, v in m.items() if k != "words"} | {"words_n": len(m.get("words") or [])} for m in studio.media_list()]


@app.get("/api/studio/media/{mid}")
def st_media_one(mid: str):
    return _sget(studio.media, mid)


@app.post("/api/studio/media")
async def st_upload(files: list[UploadFile] = File(...)):
    out = []
    for up in files:
        tmp = studio.DIR / f"up-{uuid4hex()}{Path(up.filename or 'x').suffix.lower()[:6]}"
        with tmp.open("wb") as f:
            shutil.copyfileobj(up.file, f, 1024 * 1024)
        try:
            out.append(await _to_thread(studio.add_media, tmp, up.filename or tmp.name, True, {"rights": "proprio"}))
        finally:
            tmp.unlink(missing_ok=True)
    return out


def uuid4hex():
    import uuid
    return uuid.uuid4().hex[:10]


@app.post("/api/studio/media/import")
def st_import(body: dict):
    """Traz para a biblioteca: um corte renderizado, uma narração ou um efeito sonoro gerado."""
    kind = body.get("from")
    if kind == "corte":
        p = _get(body.get("project", ""))
        c = _clip(p, body.get("clip", ""))
        if not c.get("file"):
            raise HTTPException(400, "esse corte ainda não foi renderizado")
        f = config.DATA / p["id"] / "renders" / c["file"]
        return _sget(studio.add_media, f, c.get("title") or c["file"], False, p.get("origin") or {})
    if kind == "voz":
        j = voz.job(body.get("job", ""))
        if not j or j.get("status") != "pronto":
            raise HTTPException(400, "essa narração ainda não está pronta")
        return _sget(studio.add_media, voz.OUT / j["file"], "Narração: " + (j.get("title") or "")[:50], False,
                     {"rights": "proprio"}, voz.words_of(j["id"]))
    if kind == "sfx":
        from . import sfx as _sfx
        import wave
        name = body.get("name", "whoosh")
        tmp = studio.DIR / f"sfx-{name}-{uuid4hex()}.wav"
        try:
            a = _sfx.get(name)[0]
        except KeyError:
            raise HTTPException(400, "efeito desconhecido")
        a = (np.clip(a, -1, 1) * 32767).astype(np.int16)
        with wave.open(str(tmp), "wb") as w:
            w.setnchannels(a.shape[1] if a.ndim > 1 else 1); w.setsampwidth(2); w.setframerate(_sfx.SR)
            w.writeframes(a.tobytes())
        return _sget(studio.add_media, tmp, {"whoosh": "Whoosh", "swish": "Swish", "pop": "Pop", "boom": "Impacto", "ding": "Ding"}.get(name, name), True, {"rights": "proprio"})
    raise HTTPException(400, "origem desconhecida")


@app.delete("/api/studio/media/{mid}")
def st_media_del(mid: str):
    studio.delete_media(mid)
    return {"ok": True}


@app.post("/api/studio/media/{mid}/transcribe")
def st_media_tx(mid: str):
    m = _sget(studio.media, mid)
    if not m.get("has_audio"):
        raise HTTPException(400, "essa mídia não tem áudio")
    studio._tx_q.append(mid); studio._tx_ev.set()
    studio.media_update(mid, tx="na fila")
    return {"ok": True}


@app.get("/studio-media/{name}")
def st_media_file(name: str):
    f = studio.MEDIA / Path(name).name
    if not f.exists():
        raise HTTPException(404)
    return FileResponse(f, headers={"Cache-Control": "max-age=86400"})


# --- estúdio: projetos ---
@app.get("/api/studio/projects")
def st_projects():
    return [{k: p.get(k) for k in ("id", "name", "updated", "format", "render", "exports")} |
            {"duration": studio.duration(p), "n": len(p.get("items", []))} for p in studio.projects()]


@app.post("/api/studio/projects")
def st_new(body: dict):
    p = studio.new_project(body.get("name") or "Projeto sem nome", body.get("ratio") or "9:16")
    for x in body.get("add") or []:            # começar já com mídias (ex.: um corte)
        m = _sget(studio.media, x)
        t = "t_v1" if m["kind"] in ("video", "image") else "t_voz"
        start = max([i["start"] + studio.item_len(i) for i in p["items"] if i["track"] == t] or [0])
        it = {"id": "i_" + uuid4hex(), "track": t, "type": m["kind"], "media": m["id"], "start": start,
              "in": 0, "out": m.get("duration") or 5, "speed": 1, "volume": 1, "x": 0, "y": 0, "scale": 1, "fit": "cover"}
        if m["kind"] == "image":
            it["dur"] = 5
        p["items"].append(it)
    studio.save_project(p)
    return p


@app.get("/api/studio/projects/{sid}")
def st_get(sid: str):
    return _sget(studio.project, sid)


@app.put("/api/studio/projects/{sid}")
def st_put(sid: str, body: dict):
    return _sget(studio.put_project, sid, body)


@app.delete("/api/studio/projects/{sid}")
def st_del(sid: str):
    _sget(studio.delete_project, sid)
    return {"ok": True}


@app.post("/api/studio/projects/{sid}/render")
def st_render(sid: str, body: dict | None = None):
    b = body or {}
    p = _sget(studio.project, sid)
    if studio.duration(p) <= 0:
        raise HTTPException(400, "a linha do tempo está vazia")
    if (p.get("render") or {}).get("status") in ("na fila", "renderizando"):
        raise HTTPException(400, "já está renderizando")
    studio.queue_render(sid, quality=b.get("quality", "alta"), res=b.get("res"), fps=b.get("fps"))
    return {"ok": True}


@app.get("/api/studio/projects/{sid}/render")
def st_render_state(sid: str):
    p = _sget(studio.project, sid)
    return {"render": p.get("render") or {}, "exports": p.get("exports") or []}


@app.get("/studio-exports/{sid}/{name}")
def st_export_file(sid: str, name: str, dl: int = 0):
    f = studio.PROJ / Path(sid).name / "exports" / Path(name).name
    if not f.exists():
        raise HTTPException(404)
    return FileResponse(f, filename=f.name if dl else None)


@app.get("/api/studio/projects/{sid}/exports/{name}/thumb.jpg")
def st_export_thumb(sid: str, name: str):
    f = studio.PROJ / Path(sid).name / "exports" / Path(name).name
    if not f.exists():
        raise HTTPException(404)
    return _thumb(f, 1.0, studio.PROJ / Path(sid).name / "thumbs" / (Path(name).stem + ".jpg"), "scale=320:-2")


@app.get("/api/studio/fonts")
def st_fonts():
    return list(studio.FONTS)


@app.get("/fonts/{name}")
def font_file(name: str):
    f = config.FONTS / Path(name).name
    if not f.exists():
        raise HTTPException(404)
    return FileResponse(f, headers={"Cache-Control": "max-age=86400"})


app.mount("/media", StaticFiles(directory=config.DATA), name="media")
