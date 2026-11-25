"""Orquestra um projeto: entrada → transcrição → escolha dos cortes → renderização."""
import json
import threading
import time
import uuid

import numpy as np
from pathlib import Path

from . import ai, config, viral, edit, ingest, reframe, render, zoom


LOCK = threading.RLock()          # protege project.json (servidor e worker gravam nele)


def pdir(pid) -> Path:
    return config.DATA / pid


def load(pid) -> dict:
    return json.loads((pdir(pid) / "project.json").read_text())


def save(p: dict):
    p["updated"] = time.time()
    with LOCK:
        tmp = pdir(p["id"]) / "project.json.tmp"
        tmp.write_text(json.dumps(p, ensure_ascii=False, indent=1))
        tmp.replace(pdir(p["id"]) / "project.json")


def create(source: str, opts: dict) -> dict:
    pid = time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
    pdir(pid).mkdir(parents=True)
    p = {"id": pid, "source": source, "title": source, "status": "fila", "step": "",
         "progress": 0, "error": None, "opts": opts, "clips": [], "created": time.time()}
    save(p)
    return p


def step(p, name, progress=None):
    if p.get("step") != name:
        p["step_started"] = time.time()
    p["status"], p["step"] = "processando", name
    if progress is not None:
        p["progress"] = progress
    save(p)


def extend_to_min(words, s, e, duration):
    """Padrão monetizável: o corte precisa ter pelo menos MONET_MIN s no vídeo final.
    Estende até o fim de uma frase (com folga para o corte de pausas). None se não der."""
    import re as _re
    target = config.MONET_MIN + 5
    if e - s >= target:
        return e
    for w in words:
        if w["s"] < e:
            continue
        if w["e"] - s > config.MONET_HARD_MAX:
            break
        if w["e"] - s >= target and _re.search(r"[.!?…]$", w["w"]):
            return min(duration, w["e"] + 0.35)
    return None


def _sig_summary(w):
    if not w:
        return {}
    r = (w.get("refs") or [None])[0]
    return {"heat": w.get("heat"), "comments": w.get("comments", 0), "likes": w.get("likes", 0),
            "top_comment": w.get("top_comment"), "energy": w.get("energy"),
            "ref": {k: r[k] for k in ("id", "title", "views", "url", "channel")} if r else None}


def _history():
    try:
        from . import hub
        return hub.performance_examples()
    except Exception:
        return ""


def throttle(p, name, x):
    """Atualiza o progresso no máximo a cada 1%."""
    if abs(x - p.get("progress", 0)) >= 0.01 or x >= 1:
        step(p, name, round(x, 3))


def clip_words(words, start, end, fixes=None):
    out = []
    for i, w in enumerate(words):
        if w["s"] >= start - 0.05 and w["e"] <= end + 0.05:
            txt = (fixes or {}).get(str(i), w["w"])
            out.append({"i": i, "w": txt, "s": round(w["s"] - start, 3), "e": round(w["e"] - start, 3)})
    return out


def process(pid):
    """Da entrada até a lista de cortes sugeridos (sem renderizar)."""
    p = load(pid)
    d = pdir(pid)
    try:
        sig_thread = None if (d / "signals.json").exists() else viral.collect(p, d)   # em paralelo ao download
        if not (d / "source.mp4").exists():
            a, b = p["opts"].get("cut_from"), p["opts"].get("cut_to")
            sec = (a or 0.0, b) if (a or b) else None
            step(p, "baixando o vídeo" if p["source"].startswith("http") else "preparando o vídeo", 0.0)
            if p["source"].startswith("http"):
                if p["title"] == p["source"] or not p.get("origin"):
                    info = ingest.video_info(p["source"])
                    if p["title"] == p["source"]:
                        p["title"] = info["title"]
                    p["origin"] = {**info, **(p.get("origin") or {})}
                    save(p)
                ingest.download(p["source"], d, lambda x: throttle(p, "baixando o vídeo", x), section=sec)
            else:
                ingest.import_file(Path(p["source"]), d)
                if sec:
                    step(p, "cortando o trecho", 0.5)
                    ingest.trim_source(d, *sec)
        p["meta"] = ingest.probe(d / "source.mp4")
        if not (d / "words.json").exists():
            step(p, "transcrevendo o áudio", 0.0)
            ingest.extract_audio(d)
            ingest.transcribe(d, p["opts"].get("language", "pt"),
                              lambda x: throttle(p, "transcrevendo o áudio", x))
        words = json.loads((d / "words.json").read_text())
        segments = json.loads((d / "segments.json").read_text())

        # sinais de viralização: mais repetidos, comentários com tempo, energia do áudio, Shorts que já viralizaram
        if sig_thread:
            step(p, "lendo os sinais do YouTube (mais repetidos, comentários)", 0.0)
            sig_thread.join(timeout=300)
        sig, refs = viral.load(d)
        if sig and not (d / "refs.json").exists():
            step(p, "procurando cortes deste vídeo que já viralizaram", 0.0)
            try:
                viral.find_refs(d, words, sig, lambda x: throttle(p, "procurando cortes deste vídeo que já viralizaram", x))
            except Exception as ex:
                print("busca de cortes virais falhou:", ex)
            sig, refs = viral.load(d)
        en = viral.energy(d)
        annotated = viral.annotate(segments, sig, refs, en) if (sig or en) else None

        step(p, "a IA está escolhendo os melhores trechos", 0.5)
        o = p["opts"]
        clips = ai.select_clips(segments, p["meta"]["duration"], n=int(o.get("count", 10)),
                                min_s=max(config.MONET_MIN + 4, int(o.get("min_s", config.MONET_MIN))),
                                max_s=max(config.MONET_MIN + 20, int(o.get("max_s", config.MONET_MAX))),
                                instructions=o.get("instructions", ""), history=_history(),
                                annotated=annotated, refs=refs)
        out = []
        for n, c in enumerate(clips):
            s, e = ai.snap_clip(c, words, p["meta"]["duration"])
            e = extend_to_min(words, s, e, p["meta"]["duration"])
            if e is None or any(s < x["end"] - 1 and e > x["start"] + 1 for x in out):
                continue                     # não dá para chegar na duração mínima monetizável
            ai_sc = int(c.get("score", 0))
            dsc, w = viral.data_score(sig, refs, en, s, e)
            out.append({"id": f"c{n + 1:02d}", "start": round(s, 2), "end": round(e, 2),
                        "orig_start": round(s, 2), "orig_end": round(e, 2),
                        "score": viral.blend(ai_sc, sig, dsc, w), "score_ai": ai_sc,
                        "score_data": dsc, "notas": c.get("notas") if isinstance(c.get("notas"), dict) else {},
                        "evidencia": c.get("evidencia", ""), "signals": _sig_summary(w),
                        "title": c.get("title", ""),
                        "hook": c.get("hook", ""), "why": c.get("why", ""), "caption": c.get("caption", ""),
                        "style": o.get("style", "classico"), "layout": "auto", "show_title": False, "zoom": True,
                        "hook_on": o.get("hook_on", True), "cut_pauses": o.get("cut_pauses", True), "sfx": o.get("sfx", True),
                        "fixes": {}, "status": "sugerido", "file": None})

        step(p, "revisando as legendas", 0.9)
        try:
            cw = {c["id"]: [w["w"] for w in clip_words(words, c["start"], c["end"])] for c in out}
            idx = {c["id"]: [w["i"] for w in clip_words(words, c["start"], c["end"])] for c in out}
            fixes, zw, hooks = ai.fix_captions(cw, p["title"])
            for c in out:
                n = len(idx[c["id"]])
                c["fixes"] = {str(idx[c["id"]][i]): w for i, w in fixes.get(c["id"], {}).items() if 0 <= i < n}
                c["zoom_words"] = [idx[c["id"]][i] for i in zw.get(c["id"], []) if 0 <= i < n]
                h = hooks.get(c["id"])
                if h and 0 <= h[0] <= h[1] < n:
                    c["hook_words"] = [idx[c["id"]][h[0]], idx[c["id"]][h[1]]]
        except Exception as ex:          # revisão é um bônus; não derruba o projeto
            print("revisão de legendas falhou:", ex)

        p["clips"] = out
        p["status"], p["step"], p["progress"] = "pronto", "", 1
        save(p)
    except Exception as ex:
        p["status"], p["error"] = "erro", str(ex)
        save(p)
        raise


def add_clip(pid, start, end, title="", hook="", why="", ref=None):
    """Novo corte num trecho escolhido (ex.: o trecho de um Short que já viralizou), já no padrão monetizável."""
    d = pdir(pid)
    words = json.loads((d / "words.json").read_text())
    with LOCK:
        p = load(pid)
        dur = p["meta"]["duration"]
        s, e = ai.snap_clip({"start": start, "end": end}, words, dur)
        if e - s > config.MONET_HARD_MAX:
            e = s + config.MONET_MAX
            s, e = ai.snap_clip({"start": s, "end": e}, words, dur)
        e2 = extend_to_min(words, s, e, dur)
        if e2 is None:
            raise ValueError("não dá para chegar em 61 s a partir desse ponto")
        e = e2
        sig, refs = viral.load(d)
        en = viral.energy(d)
        dsc, w = viral.data_score(sig, refs, en, s, e)
        o = p["opts"]
        n = 1 + max([int(c["id"][1:]) for c in p["clips"] if c["id"][1:].isdigit()] or [0])
        cw = clip_words(words, s, e)
        c = {"id": f"c{n:02d}", "start": round(s, 2), "end": round(e, 2), "orig_start": round(s, 2), "orig_end": round(e, 2),
             "score": dsc or 70, "score_ai": None, "score_data": dsc, "notas": {}, "evidencia": why,
             "signals": _sig_summary(w), "title": title or " ".join(x["w"] for x in cw[:8]),
             "hook": hook or " ".join(x["w"] for x in cw[:12]), "why": why or "Trecho escolhido por você",
             "caption": "", "style": o.get("style", "classico"), "layout": "auto", "show_title": False, "zoom": True,
             "hook_on": o.get("hook_on", True), "cut_pauses": o.get("cut_pauses", True), "sfx": o.get("sfx", True),
             "fixes": {}, "status": "sugerido", "file": None}
        if ref:
            c["from_ref"] = ref
        p["clips"].append(c)
        save(p)

    def review():                                   # correção de legenda, zoom e gancho (bônus, em segundo plano)
        try:
            idx = [x["i"] for x in cw]
            fixes, zw, hooks = ai.fix_captions({c["id"]: [x["w"] for x in cw]}, p["title"])
            with LOCK:
                q = load(pid)
                cc = next(x for x in q["clips"] if x["id"] == c["id"])
                cc["fixes"] = {str(idx[i]): w for i, w in fixes.get(c["id"], {}).items() if 0 <= i < len(idx)}
                cc["zoom_words"] = [idx[i] for i in zw.get(c["id"], []) if 0 <= i < len(idx)]
                h = hooks.get(c["id"])
                if h and 0 <= h[0] <= h[1] < len(idx):
                    cc["hook_words"] = [idx[h[0]], idx[h[1]]]
                save(q)
        except Exception as ex:
            print("revisão do corte novo falhou:", ex)
    threading.Thread(target=review, daemon=True).start()
    return c


def viral_map(pid):
    """Dados para o mapa de viralidade do projeto."""
    d = pdir(pid)
    sig, refs = viral.load(d)
    en = viral.energy(d)
    k = max(1, len(en) // 400)                      # no máximo ~400 pontos de energia
    return {"heatmap": sig.get("heatmap") or [], "stats": sig.get("stats") or {},
            "comments": sorted(sig.get("comments") or [], key=lambda c: -c["likes"])[:80],
            "energy": [max(en[i:i + k]) for i in range(0, len(en), k)], "energy_step": k, "refs": refs,
            "has_youtube": bool(sig)}


_PLOCKS: dict = {}


def plock(pid):
    """Trava por projeto para arquivos compartilhados (stills, facecam) quando há renders em paralelo."""
    with LOCK:
        return _PLOCKS.setdefault(pid, threading.Lock())


def framing_shots(pid, c, meta, setc):
    """Analisa rostos/facecam e devolve os shots. Guarda em cache (prévia e render final usam o mesmo)."""
    d = pdir(pid)
    key = json.dumps([c["start"], c["end"], c.get("layout", "auto"), c.get("manual")])
    cache = d / "plans" / f"{c['id']}.json"
    if cache.exists():
        saved = json.loads(cache.read_text())
        if saved.get("key") == key:
            return saved["shots"]
    if c.get("manual"):
        m = c["manual"]
        shots = [reframe.manual_game_shot(m["cam"], m["screen"], c["end"] - c["start"], meta["width"], meta["height"])]
    else:
        stills = d / "stills.npy"
        fc = d / "facecam.json"
        known = json.loads(fc.read_text()) if fc.exists() else {}
        # com facecam conhecida, 5 quadros/s bastam para confirmar o layout (3x mais rápido)
        analysis = reframe.analyze(d / "source.mp4", c["start"], c["end"], meta["width"], meta["height"],
                                   fps=5 if known.get("face") else reframe.AN_FPS)
        with plock(pid):
            if not stills.exists():
                np.save(stills, np.stack(reframe.sample_stills(d / "source.mp4", meta["duration"],
                                                               meta["width"], meta["height"])))
            if not fc.exists():                      # uma vez por projeto
                setc(status="analisando", progress=0.5)
                face = reframe.find_facecam(d / "source.mp4", meta["duration"], meta["width"], meta["height"])
                box = reframe.facecam_box(list(np.load(stills)), face, meta["width"], meta["height"]) if face else None
                fc.write_text(json.dumps({"face": face, "box": box}))
        analysis["gray"] = analysis["gray"] + list(np.load(stills))
        facecam = json.loads(fc.read_text())
        if facecam.get("face"):
            # a facecam pode mudar de lugar durante a live: refina perto deste corte.
            # Guardado por trecho de 5 min: cortes vizinhos reaproveitam (economiza ~20 s cada).
            bucket = str(int(c["start"] // 300))
            lc = d / "facecam_local.json"
            with plock(pid):
                local_cache = json.loads(lc.read_text()) if lc.exists() else {}
            if bucket in local_cache:
                facecam = local_cache[bucket]
            else:
                a0, a1 = max(0.0, c["start"] - 90), min(meta["duration"], c["end"] + 90)
                face = reframe.find_facecam(d / "source.mp4", min(meta["duration"], c["end"] + 30), meta["width"],
                                            meta["height"], n=6, t0=max(0.0, c["start"] - 30)) or facecam["face"]
                local = reframe.sample_stills(d / "source.mp4", a1, meta["width"], meta["height"], n=24, t0=a0)
                box = reframe.facecam_box(local + analysis["gray"][:40], face, meta["width"], meta["height"])
                facecam = {"face": face, "box": reframe.reconcile_box(box, facecam.get("box"), facecam["face"], face,
                                                                       meta["width"], meta["height"])}
                with plock(pid):
                    local_cache = json.loads(lc.read_text()) if lc.exists() else {}
                    local_cache[bucket] = facecam
                    lc.write_text(json.dumps(local_cache))
        shots = reframe.plan(analysis, meta["width"], meta["height"], c.get("layout", "auto"), facecam)
    cache.parent.mkdir(exist_ok=True)
    cache.write_text(json.dumps({"key": key, "shots": shots}))
    return shots


def edit_plan(pid, c, words=None, game=None):
    """O que a edição automática vai fazer neste corte: gancho, pausas cortadas e zooms.
    Usado no render e para mostrar na linha do tempo antes de renderizar."""
    d = pdir(pid)
    if words is None:
        words = json.loads((d / "words.json").read_text())
    if game is None:                     # sem render ainda: usa o último layout ou a facecam do projeto
        fc = d / "facecam.json"
        game = "game" in (c.get("modes") or []) or (c.get("layout") == "game") or (
            not c.get("modes") and fc.exists() and bool(json.loads(fc.read_text()).get("face")))
    dur = c["end"] - c["start"]
    cwords = clip_words(words, c["start"], c["end"], c.get("fixes"))
    zooms = []
    if c.get("zoom", True):
        peaks = zoom.audio_peaks(d / "audio.wav", c["start"], c["end"], cwords) if (d / "audio.wav").exists() else []
        zooms = zoom.plan(dur, cwords, c.get("zoom_words", []), peaks)
    # gancho: a frase mais forte repetida no começo (se não for já o começo)
    hook = None
    if c.get("hook_on", True) and c.get("hook_words"):
        i0, i1 = c["hook_words"]
        hw = [w for w in cwords if i0 <= w["i"] <= i1]
        if hw and hw[0]["s"] > 3.0 and 0.8 <= hw[-1]["e"] - hw[0]["s"] <= 5.0:
            hook = (hw[0]["s"], hw[-1]["e"])
    # pausas: em gameplay a ação do jogo também é conteúdo, então só corta silêncios longos
    base_gap = 1.2 if game else 0.45
    for gap in (base_gap, 0.8, 1.5, 3.0, None):     # se ficar curto demais, corta menos pausas
        segs = edit.build(cwords, dur, cut_pauses=c.get("cut_pauses", True) and gap is not None,
                          gap=gap or base_gap, hook=hook)
        if edit.out_duration(segs, 30) >= config.MONET_MIN:
            break
    return cwords, zooms, hook, segs


def edit_summary(pid, cid):
    p = load(pid)
    c = next(x for x in p["clips"] if x["id"] == cid)
    _, zooms, hook, segs = edit_plan(pid, c)
    body = [(a, b) for a, b, k in segs if k == "main"]
    cut = [(round(c["start"] + x[1], 2), round(c["start"] + y[0], 2)) for x, y in zip(body, body[1:])]
    if body and body[0][0] > 0.05:
        cut.insert(0, (round(c["start"], 2), round(c["start"] + body[0][0], 2)))
    if body and c["end"] - c["start"] - body[-1][1] > 0.05:
        cut.append((round(c["start"] + body[-1][1], 2), round(c["end"], 2)))
    return {"hook": hook and [round(c["start"] + hook[0], 2), round(c["start"] + hook[1], 2)],
            "cuts": cut, "removed": round(sum(b - a for a, b in cut), 1),
            "zooms": [round(c["start"] + z, 2) for z in zooms],
            "final": round(edit.out_duration(segs, 30), 1), "original": round(c["end"] - c["start"], 1),
            "min": config.MONET_MIN, "max": config.MONET_HARD_MAX,
            "monetizable": config.MONET_MIN <= edit.out_duration(segs, 30) <= config.MONET_HARD_MAX}


def render_clip(pid, cid, on_progress=None, preview=False):
    p = load(pid)
    d = pdir(pid)
    c = next(x for x in p["clips"] if x["id"] == cid)
    meta = p["meta"]
    words = json.loads((d / "words.json").read_text())
    (d / "renders").mkdir(exist_ok=True)
    prev_status = "renderizado" if c.get("file") else "sugerido"

    def setc(**kw):
        with LOCK:
            q = load(pid)
            for x in q["clips"]:
                if x["id"] == cid:
                    x.update(kw)
            save(q)

    try:
        setc(status="analisando", progress=0, error=None)
        shots = framing_shots(pid, c, meta, setc)
        game = next((x for x in shots if x["mode"] == "game"), None)
        setc(status="renderizando", progress=0, modes=sorted({x["mode"] for x in shots}),
             framing={"cam": game["cam"], "screen": game["screen"]} if game else None)
        dur = c["end"] - c["start"]
        cwords, zooms, hook, segs = edit_plan(pid, c, words, game=bool(game))
        last = [0.0]

        def prog(x):
            if x - last[0] > 0.05 or x >= 1:
                last[0] = x
                setc(progress=round(x, 2))
                if on_progress:
                    on_progress(x)

        out = d / "renders" / (f"{cid}-prev-{int(time.time())}.mp4" if preview else f"{cid}-{int(time.time())}.mp4")
        out_dur = render.render(d / "source.mp4", meta["width"], meta["height"], c["start"], c["end"], shots, cwords,
                                out, style=c.get("style", "classico"),
                                title=c["title"] if c.get("show_title") else None, progress=prog, zooms=zooms,
                                segments=segs, sfx_on=c.get("sfx", True), preview=preview)
        info = {"monetizable": config.MONET_MIN <= edit.out_duration(segs, 30) <= config.MONET_HARD_MAX,
                "zooms": [round(c["start"] + z, 2) for z in zooms], "hook_range": hook and [c["start"] + hook[0], c["start"] + hook[1]],
                "out_duration": round(out_dur, 1), "segments": [[round(a, 2), round(b, 2), k] for a, b, k in segs]}
        if preview:
            old = load(pid)
            old = next(x for x in old["clips"] if x["id"] == cid).get("preview_file")
            setc(status=prev_status, progress=1, preview_file=out.name, preview_at=time.time(), preview_info=info)
        else:
            old = c.get("file")
            setc(status="renderizado", progress=1, file=out.name, rendered_at=time.time(),
                 rendered_range=[c["start"], c["end"]], stale=False, preview_file=None, **info)
        if old and (d / "renders" / old).exists():
            (d / "renders" / old).unlink()
    except Exception as ex:
        setc(status="erro", error=str(ex))
        raise


def _title_card(path, n, text):
    """Etiqueta com número e título do trecho (PNG transparente) para o compilado."""
    from PIL import Image, ImageDraw
    from .captions import _font
    import re as _re
    text = _re.sub(r"[\U00010000-\U0010FFFF\u2600-\u27BF\uFE0F\u200D]", "", text).strip()
    f_n, f_t = _font("Montserrat.ttf", "Black", 64), _font("Montserrat.ttf", "ExtraBold", 46)
    tw = min(1400, int(f_t.getlength(text)) + 40)
    img = Image.new("RGBA", (tw + 150, 120), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, img.width - 1, 119], radius=26, fill=(10, 11, 14, 225))
    d.rounded_rectangle([12, 12, 108, 107], radius=20, fill=(255, 214, 10, 255))
    d.text((60, 60), str(n), font=f_n, fill=(20, 17, 0, 255), anchor="mm")
    while f_t.getlength(text) > tw - 20 and len(text) > 4:
        text = text[:-2].rstrip() + "…"
    d.text((132, 60), text, font=f_t, fill=(255, 255, 255, 255), anchor="lm")
    img.save(path)


def compile_long(pid, ids=None, target=(8 * 60, 12 * 60)):
    """Compilado longo horizontal (1920×1080) com os melhores trechos, no formato original 16:9,
    cada um com número e título. Vídeo longo conta horas assistidas (caminho das 4.000 h) e paga mais que Shorts."""
    import subprocess
    d = pdir(pid)
    p = load(pid)
    clips = [c for c in sorted(p["clips"], key=lambda c: -c["score"]) if (not ids or c["id"] in ids)]
    chosen, total = [], 0.0
    for c in clips:
        if total >= target[1]:
            break
        chosen.append(c)
        total += c["end"] - c["start"]
    chosen.sort(key=lambda c: c["start"])                    # na ordem do vídeo original
    with LOCK:
        q = load(pid); q["compilation"] = {"status": "renderizando", "clips": [c["id"] for c in chosen],
                                          "duration": round(total), "started": time.time()}; save(q)
    out = d / "renders" / f"compilado-{int(time.time())}.mp4"
    tmp = d / "renders" / "_cards"; tmp.mkdir(exist_ok=True)
    try:
        # cada trecho vira um arquivo (rápido e leve); depois emenda sem recodificar
        pieces = []
        for i, c in enumerate(chosen):
            card, piece = tmp / f"{i}.png", tmp / f"{i}.mp4"
            _title_card(card, i + 1, c["title"])
            fc = ("[0:v]scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2,"
                  "fps=30,format=yuv420p,setsar=1[b];[1:v]format=rgba,fade=t=out:st=3.8:d=0.6:alpha=1[t];"
                  "[b][t]overlay=60:60:eof_action=pass,format=yuv420p[v];"
                  "[0:a]aresample=48000,aformat=channel_layouts=stereo,afade=t=in:d=0.15,loudnorm=I=-14:TP=-1.5:LRA=11[a]")
            r = subprocess.run([config.FFMPEG, "-v", "error", "-y", "-hwaccel", "videotoolbox",
                                "-ss", f"{c['start']:.2f}", "-t", f"{c['end'] - c['start']:.2f}", "-i", str(d / "source.mp4"),
                                "-loop", "1", "-t", "4.5", "-i", str(card), "-filter_complex", fc, "-map", "[v]", "-map", "[a]",
                                "-c:v", "h264_videotoolbox", "-b:v", "10M", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                                str(piece)], capture_output=True, text=True)
            if r.returncode != 0:
                raise RuntimeError(r.stderr[-400:])
            pieces.append(piece)
            with LOCK:
                q = load(pid); q["compilation"]["progress"] = round((i + 1) / len(chosen), 2); save(q)
        lst = tmp / "lista.txt"
        lst.write_text("".join(f"file '{x}'\n" for x in pieces))
        r = subprocess.run([config.FFMPEG, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst),
                            "-c", "copy", "-movflags", "+faststart", str(out)], capture_output=True, text=True)
        if r.returncode != 0:
            raise RuntimeError(r.stderr[-400:])
        with LOCK:
            q = load(pid)
            old = (q.get("compilation") or {}).get("file")
            q["compilation"].update(status="pronto", file=out.name, done=time.time(), long_enough=total >= target[0])
            save(q)
        if old and old != out.name and (d / "renders" / old).exists():
            (d / "renders" / old).unlink()
    except Exception as e:
        with LOCK:
            q = load(pid); q["compilation"].update(status="erro", error=str(e)[-300:]); save(q)
    finally:
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
