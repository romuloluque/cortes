"""Hub de redes: publicar, agendar, acompanhar e medir — direto nas APIs oficiais (app/social.py).

Agendamento:
- YouTube e Facebook agendam no próprio servidor deles (o vídeo sobe na hora; não precisa do Mac ligado).
- Instagram e TikTok não têm agendamento pela API: o Mac publica na hora marcada (precisa estar ligado).
"""
import json
import os
import threading
import time
import traceback
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo

from . import config, social

DIR = config.DATA.parent / "hub"
SETTINGS = DIR / "settings.json"
POSTS = DIR / "posts.json"
COVERS = DIR / "covers"
LOCK = threading.RLock()
NATIVE_SCHEDULE = {"youtube", "facebook"}


class HubError(Exception):
    pass


def settings() -> dict:
    try:
        return json.loads(SETTINGS.read_text())
    except Exception:
        return {"timezone": "America/Sao_Paulo"}


def save_settings(s: dict):
    DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(s, indent=1))
    os.chmod(SETTINGS, 0o600)


def to_utc(local_iso, tz=None):
    tz = ZoneInfo(tz or settings().get("timezone", "America/Sao_Paulo"))
    return datetime.fromisoformat(local_iso).replace(tzinfo=tz).timestamp()


# ---------------- registro local dos posts ----------------

def load_posts() -> list:
    try:
        return json.loads(POSTS.read_text())
    except Exception:
        return []


def save_posts(posts):
    DIR.mkdir(parents=True, exist_ok=True)
    tmp = POSTS.with_suffix(".tmp")
    tmp.write_text(json.dumps(posts, ensure_ascii=False, indent=1))
    tmp.replace(POSTS)


def get_post(pid):
    return next((p for p in load_posts() if p["id"] == pid), None)


def _overall(p):
    sts = [t["status"] for t in p["targets"]]
    if not sts:
        return "falhou"
    if all(s == "cancelado" for s in sts):
        return "cancelado"
    if any(s in ("enviando", "processando") for s in sts):
        return "publicando"
    live = [s for s in sts if s != "cancelado"]
    if all(s == "agendado" for s in live):
        return "agendado"
    if any(s == "agendado" for s in live):
        return "parcial"
    if all(s in ("publicado", "rascunho") for s in live):
        return "publicado"
    if any(s in ("publicado", "rascunho") for s in live):
        return "parcial"
    return "falhou"


def update_target(post_id, idx, **kw):
    with LOCK:
        posts = load_posts()
        for p in posts:
            if p["id"] == post_id:
                p["targets"][idx].update(kw)
                p["status"] = _overall(p)
                p["updated"] = time.time()
        save_posts(posts)


def update_post(post_id, **kw):
    with LOCK:
        posts = load_posts()
        for p in posts:
            if p["id"] == post_id:
                p.update(kw)
                p["status"] = _overall(p)
        save_posts(posts)


def credit_line(post, long=False):
    """Crédito ao conteúdo original (obrigatório no padrão monetizável quando é autorizado)."""
    o = post.get("origin") or {}
    ch, url = o.get("channel"), o.get("url")
    if o.get("rights") == "autorizado":
        if long:
            parts = [f"📺 Corte de: {ch}" if ch else "📺 Corte autorizado"]
            if url:
                parts.append(f"▶️ Vídeo completo: {url}")
            if o.get("channel_url"):
                parts.append(f"🔔 Canal original: {o['channel_url']}")
            return "\n".join(parts)
        return f"📺 Corte de: {ch}" if ch else ""
    if o.get("rights") == "proprio" and long and url:
        return f"▶️ Vídeo completo: {url}"
    return ""


def caption_text(post, platform=None):
    tags = [t if t.startswith("#") else "#" + t for t in post.get("hashtags", []) if t.strip("# ")]
    if platform == "youtube" and "#shorts" not in [t.lower() for t in tags]:
        tags.append("#shorts")
    per = (post.get("per_platform") or {}).get(platform or "", {})
    text = (per.get("caption") or post.get("caption", "")).strip()
    credit = credit_line(post, long=platform in ("youtube", "facebook"))
    parts = [x for x in (text, credit, " ".join(tags)) if x]
    return "\n\n".join(parts)


def new_post(d: dict) -> dict:
    accs = {a["id"]: a for a in social.load()["accounts"]}
    targets = []
    for t in d["targets"]:
        a = accs.get(t["account"])
        if not a:
            raise HubError("conta não encontrada (conecte de novo)")
        targets.append({"account": a["id"], "platform": a["platform"], "name": a.get("name"), "status": "aguardando",
                        "options": t.get("options") or {}, "remote_id": None, "url": None, "error": None})
    p = {"id": "cp_" + uuid.uuid4().hex[:12], "created": time.time(), "targets": targets,
         **{k: d.get(k) for k in ("title", "caption", "hashtags", "per_platform", "scheduled", "timezone",
                                   "video", "cover_file", "cover_ms", "source", "thumb", "origin", "checklist")}}
    if p.get("scheduled"):
        p["scheduled_utc"] = to_utc(p["scheduled"], p.get("timezone"))
        for t in targets:
            t["status"] = "agendado"
            t["native"] = t["platform"] in NATIVE_SCHEDULE
    p["status"] = _overall(p)
    with LOCK:
        posts = load_posts(); posts.insert(0, p); save_posts(posts)
    # envia já: sem agendamento, ou redes com agendamento nativo
    for i, t in enumerate(targets):
        if not p.get("scheduled") or t.get("native"):
            threading.Thread(target=submit_target, args=(p["id"], i), daemon=True).start()
    return p


def submit_target(post_id, idx):
    """Envia o vídeo para uma rede."""
    p = get_post(post_id)
    t = p["targets"][idx]
    acc = social.account(t["account"])
    native_sched = bool(p.get("scheduled") and t.get("native"))
    try:
        if not acc:
            raise HubError("conta desconectada")
        update_target(post_id, idx, status="enviando", error=None, started=time.time())
        pl = t["platform"]
        cap = caption_text(p, pl)
        if pl == "youtube":
            yt = (p.get("per_platform") or {}).get("youtube", {})
            desc = (yt.get("description") + "\n\n" + credit_line(p, True)).strip() if yt.get("description") else cap
            r = social.yt_upload(acc, p["video"], yt.get("title") or p.get("title") or "", desc,
                                 p.get("hashtags", []), privacy=yt.get("privacy") or "public",
                                 publish_at_utc=p.get("scheduled_utc") if native_sched else None,
                                 category="20" if (p.get("source") or {}).get("game") else "24")
            update_target(post_id, idx, status="agendado" if native_sched else "publicado", **r, done=time.time())
            if p.get("cover_file"):
                threading.Thread(target=_yt_cover_later, args=(acc, r["remote_id"], p["cover_file"], post_id, idx), daemon=True).start()
        elif pl == "facebook":
            r = social.fb_publish(acc, p["video"], cap, p.get("title") or "",
                                  schedule_utc=p.get("scheduled_utc") if native_sched else None)
            update_target(post_id, idx, status="agendado" if native_sched else "publicado", **r, done=time.time())
        elif pl == "instagram":
            update_target(post_id, idx, status="processando")
            r = social.ig_publish(acc, p["video"], cap, thumb_ms=p.get("cover_ms"))
            update_target(post_id, idx, status="publicado", **r, done=time.time())
        elif pl == "tiktok":
            o = t.get("options") or {}
            r = social.tt_send(acc, p["video"], mode=o.get("mode", "inbox"), title=cap, privacy=o.get("privacy"),
                               disable_comment=o.get("disable_comment"), disable_duet=o.get("disable_duet"),
                               disable_stitch=o.get("disable_stitch"), cover_ms=p.get("cover_ms"))
            update_target(post_id, idx, status="processando", **r)          # o monitor acompanha
    except Exception as e:
        traceback.print_exc()
        update_target(post_id, idx, status="falhou", error=str(e)[:400])


def _yt_cover_later(acc, video_id, cover, post_id, idx):
    """A capa do YouTube só pode ser trocada depois que o vídeo termina de processar."""
    for wait in (60, 120, 300):
        time.sleep(wait)
        try:
            social.yt_thumbnail(acc, video_id, cover)
            return
        except Exception as e:
            last = str(e)
    p = get_post(post_id)
    if p:
        w = (p["targets"][idx].get("warning") or "")
        update_target(post_id, idx, warning=(w + " Capa do YouTube não aplicada: " + last[:150]).strip())


def _tiktok_poll(p, idx):
    t = p["targets"][idx]
    acc = social.account(t["account"])
    d = social.tt_status(acc, t["remote_id"])
    st = d.get("status")
    if st == "PUBLISH_COMPLETE":
        ids = d.get("publicaly_available_post_id") or []
        upd = {"status": "publicado", "done": time.time()}
        if ids:
            upd["video_id"] = str(ids[0])
            upd["url"] = f"https://www.tiktok.com/@/video/{ids[0]}"
        else:
            upd["warning"] = "Publicado como privado (app do TikTok ainda não auditado)."
        update_target(p["id"], idx, **upd)
    elif st == "SEND_TO_USER_INBOX":
        update_target(p["id"], idx, status="rascunho", done=time.time(),
                      warning="Está nos rascunhos/notificações do TikTok: abra o app para finalizar e publicar.")
    elif st == "FAILED":
        update_target(p["id"], idx, status="falhou", error=f"TikTok recusou: {d.get('fail_reason')}")


def refresh_metrics(p):
    for i, t in enumerate(p["targets"]):
        if t["status"] != "publicado" or not t.get("remote_id"):
            continue
        acc = social.account(t["account"])
        if not acc:
            continue
        try:
            if t["platform"] == "youtube":
                m = social.yt_metrics(acc, t["remote_id"])
            elif t["platform"] == "instagram":
                m = social.ig_metrics(acc, t["remote_id"])
            elif t["platform"] == "facebook":
                m = social.fb_metrics(acc, t["remote_id"])
            elif t["platform"] == "tiktok" and t.get("video_id"):
                m = social.tt_metrics(acc, t["video_id"])
                link = m.pop("_url", None)
                if link and link != t.get("url"):
                    update_target(p["id"], i, url=link)
            else:
                continue
            update_target(p["id"], i, metrics=m, metrics_at=time.time())
        except Exception as e:
            print("métricas:", t["platform"], e)


def cancel(post_id):
    p = get_post(post_id)
    for i, t in enumerate(p["targets"]):
        if t["status"] != "agendado":
            continue
        try:
            if t.get("native") and t.get("remote_id"):
                acc = social.account(t["account"])
                (social.yt_delete if t["platform"] == "youtube" else social.fb_delete)(acc, t["remote_id"])
            update_target(post_id, i, status="cancelado")
        except Exception as e:
            raise HubError(f"Não consegui cancelar no {t['platform']}: {e}")


def edit_scheduled(post_id, changes):
    p = get_post(post_id)
    if p.get("status") != "agendado":
        raise HubError("Só dá para editar posts agendados que ainda não saíram.")
    if any(t.get("native") and t["status"] == "agendado" for t in p["targets"]):
        raise HubError("YouTube e Facebook já receberam o vídeo agendado. Para mudar, cancele e agende de novo.")
    upd = {k: v for k, v in changes.items() if k in ("caption", "hashtags", "title", "scheduled")}
    if "scheduled" in upd:
        upd["scheduled_utc"] = to_utc(upd["scheduled"], p.get("timezone"))
        if upd["scheduled_utc"] < time.time() + 60:
            raise HubError("o horário precisa ser no futuro")
    update_post(post_id, **upd)


def retry(post_id):
    p = get_post(post_id)
    for i, t in enumerate(p["targets"]):
        if t["status"] == "falhou":
            threading.Thread(target=submit_target, args=(post_id, i), daemon=True).start()


# ---------------- segundo plano ----------------

def monitor():
    last_metrics = 0.0
    while True:
        try:
            now = time.time()
            for p in load_posts():
                for i, t in enumerate(p.get("targets", [])):
                    # Instagram/TikTok agendados: o Mac publica na hora
                    if t["status"] == "agendado" and not t.get("native") and p.get("scheduled_utc", 0) <= now:
                        threading.Thread(target=submit_target, args=(p["id"], i), daemon=True).start()
                        update_target(p["id"], i, status="enviando")
                    # YouTube/Facebook agendados: passou da hora → publicado
                    elif t["status"] == "agendado" and t.get("native") and p.get("scheduled_utc", 0) + 120 <= now:
                        update_target(p["id"], i, status="publicado", done=now)
                    elif t["status"] == "processando" and t["platform"] == "tiktok" and t.get("remote_id"):
                        try:
                            _tiktok_poll(p, i)
                        except Exception as e:
                            print("tiktok status:", e)
                    elif t["status"] == "enviando" and now - t.get("started", now) > 3 * 3600:
                        update_target(p["id"], i, status="falhou", error="o envio foi interrompido (app fechado?)")
            if now - last_metrics > 180:
                last_metrics = now
                for p in load_posts():
                    if p["status"] in ("publicado", "parcial") and now - p.get("created", 0) < 45 * 86400:
                        refresh_metrics(p)
        except Exception:
            traceback.print_exc()
        time.sleep(20)


def start_monitor():
    # envios interrompidos quando o app fechou: tenta de novo
    for p in load_posts():
        for i, t in enumerate(p.get("targets", [])):
            if t["status"] == "enviando":
                threading.Thread(target=submit_target, args=(p["id"], i), daemon=True).start()
    threading.Thread(target=monitor, daemon=True).start()


_acache: dict = {}


def account_metrics(acc_id):
    hit = _acache.get(acc_id)
    if hit and time.time() - hit[0] < 300:
        return hit[1]
    acc = social.account(acc_id)
    if not acc:
        raise HubError("conta não encontrada")
    try:
        m = social.ACCOUNT_METRICS[acc["platform"]](acc)
    except Exception as e:
        raise HubError(str(e))
    _acache[acc_id] = (time.time(), m)
    return m


# ---------------- aprendizado para a escolha dos cortes ----------------

def performance_examples(limit=6) -> str:
    rows = []
    for p in load_posts():
        views = sum((t.get("metrics") or {}).get("views") or 0 for t in p.get("targets", []))
        likes = sum((t.get("metrics") or {}).get("likes") or 0 for t in p.get("targets", []))
        src = p.get("source") or {}
        if views and src.get("hook") is not None:
            rows.append((views, likes, p.get("title") or "", src.get("hook") or "", src.get("score")))
    if len(rows) < 4:
        return ""
    rows.sort(key=lambda r: -r[0])
    best, worst = rows[:limit // 2], rows[-(limit // 2):]
    fmt = lambda r: f'- {r[0]:,} views, {r[1]:,} curtidas | título: "{r[2]}" | gancho: "{r[3]}" | nota dada pela IA: {r[4]}'.replace(",", ".")
    return ("Desempenho real dos cortes já postados por este usuário (use para calibrar o que o público dele gosta):\n"
            "MELHORES:\n" + "\n".join(map(fmt, best)) + "\nPIORES:\n" + "\n".join(map(fmt, worst)))
