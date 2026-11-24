"""Hub de redes sociais: contas, postagens, agenda e métricas, via Upload-Post (um login só).

A chave da API fica em data/hub/settings.json (fora do git). As postagens ficam em data/hub/posts.json.
"""
import json
import os
import threading
import time
import traceback
import uuid
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

from . import config

BASE = "https://api.upload-post.com"
DIR = config.DATA.parent / "hub"
SETTINGS = DIR / "settings.json"
POSTS = DIR / "posts.json"
COVERS = DIR / "covers"
LOCK = threading.RLock()
PLATFORMS = ["tiktok", "instagram", "youtube", "facebook", "x", "threads", "linkedin", "pinterest", "bluesky"]
VIDEO_PLATFORMS = ["tiktok", "instagram", "youtube", "facebook", "x", "threads", "linkedin", "pinterest", "bluesky"]


class HubError(Exception):
    pass


# ---------------- configurações ----------------

def settings() -> dict:
    try:
        return json.loads(SETTINGS.read_text())
    except Exception:
        return {"timezone": "America/Sao_Paulo"}


def save_settings(s: dict):
    DIR.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(s, indent=1))
    os.chmod(SETTINGS, 0o600)              # a chave é segredo: só o seu usuário lê


def key() -> str:
    k = settings().get("api_key")
    if not k:
        raise HubError("Conecte sua conta do Upload-Post no Hub (falta a chave da API).")
    return k


# ---------------- cliente HTTP ----------------

def call(method, path, *, params=None, data=None, files=None, js=None, headers=None, timeout=60, api_key=None):
    h = {"Authorization": f"Apikey {api_key or key()}"}
    h.update(headers or {})
    for attempt in range(3):
        try:
            r = requests.request(method, BASE + path, params=params, data=data, files=files, json=js,
                                 headers=h, timeout=timeout)
        except requests.RequestException as e:
            if attempt == 2:
                raise HubError(f"Sem conexão com o Upload-Post: {e}")
            time.sleep(2 * (attempt + 1))
            continue
        if r.status_code == 429 and attempt < 2:             # limite de requisições: espera e tenta de novo
            time.sleep(min(30, int(r.headers.get("Retry-After", 5))))
            continue
        try:
            body = r.json()
        except ValueError:
            body = {"message": r.text[:300]}
        if r.status_code >= 400:
            msg = body.get("message") or body.get("error") or r.reason
            if r.status_code == 401:
                msg = "Chave da API inválida ou expirada."
            raise HubError(f"{msg} (HTTP {r.status_code})")
        return body
    raise HubError("Upload-Post não respondeu.")


_cache: dict = {}


def cached(name, ttl, fn):
    hit = _cache.get(name)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    val = fn()
    _cache[name] = (time.time(), val)
    return val


def clear_cache(prefix=""):
    for k in list(_cache):
        if k.startswith(prefix):
            _cache.pop(k, None)


# ---------------- contas ----------------

def profiles(force=False):
    if force:
        clear_cache("profiles")
    return cached("profiles", 30, lambda: call("GET", "/api/uploadposts/users").get("profiles", []))


def create_profile(username, display_name=""):
    body = {"username": username}
    if display_name:
        body["display_name"] = display_name
    r = call("POST", "/api/uploadposts/users", js=body)
    clear_cache("profiles")
    return r.get("profile")


def connect_url(username, platforms=None):
    """Link de uso único (48 h) onde a pessoa conecta TikTok, Instagram, YouTube… a este perfil."""
    body = {"username": username, "language": "pt", "preserve_settings": True,
            "redirect_url": "http://localhost:8765/#hub", "redirect_button_text": "Voltar para o Cortes"}
    if platforms:
        body["platforms"] = platforms
    clear_cache("profiles")
    return call("POST", "/api/uploadposts/users/generate-jwt", js=body)["access_url"]


def account_analytics(profile, platforms):
    plats = ",".join(p for p in platforms if p in ("instagram", "youtube", "tiktok", "facebook", "x", "threads", "linkedin", "pinterest", "bluesky"))
    if not plats:
        return {}
    return cached(f"analytics:{profile}:{plats}", 300,
                  lambda: call("GET", f"/api/analytics/{profile}", params={"platforms": plats}, timeout=90))


# ---------------- postagens (registro local) ----------------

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


def update_post(pid, **kw):
    with LOCK:
        posts = load_posts()
        for p in posts:
            if p["id"] == pid:
                p.update(kw)
                p["updated"] = time.time()
        save_posts(posts)


def get_post(pid):
    return next((p for p in load_posts() if p["id"] == pid), None)


def _caption(text, tags):
    tags = " ".join(t if t.startswith("#") else "#" + t for t in tags if t.strip("# "))
    return (text.strip() + ("\n\n" + tags if tags else "")).strip()


def build_fields(post, account_caps):
    """Monta os campos do Upload-Post a partir do que foi escrito no app."""
    tags = post.get("hashtags", [])
    caption = _caption(post.get("caption", ""), tags)
    title = (post.get("title") or post.get("caption", "")[:90] or "Corte").strip()
    per = post.get("per_platform", {})
    f = [("user", post["profile"]), ("title", title), ("description", caption),
         ("async_upload", "true"), ("external_id", post["id"]), ("request_id", post["id"])]
    for pl in post["platforms"]:
        f.append(("platform[]", pl))
    if "tiktok" in post["platforms"]:
        f.append(("tiktok_title", per.get("tiktok", {}).get("caption") or caption[:2200]))
        if post.get("tiktok_privacy"):
            f.append(("privacy_level", post["tiktok_privacy"]))
        if post.get("cover_ms") is not None and "cover_image" not in account_caps.get("tiktok", []):
            f.append(("cover_timestamp", str(int(post["cover_ms"]))))
    if "instagram" in post["platforms"]:
        f.append(("instagram_title", per.get("instagram", {}).get("caption") or caption[:2200]))
        f.append(("media_type", "REELS"))
        if post.get("cover_ms") is not None and not post.get("cover_file"):
            f.append(("thumb_offset", str(int(post["cover_ms"]))))
    if "youtube" in post["platforms"]:
        yt = per.get("youtube", {})
        f.append(("youtube_title", (yt.get("title") or title)[:100]))
        f.append(("youtube_description", yt.get("description") or caption))
        f.append(("privacyStatus", yt.get("privacy") or "public"))
        for t in tags[:15]:
            f.append(("tags[]", t.lstrip("#")))
    for pl in ("facebook", "x", "threads", "linkedin", "bluesky", "pinterest"):
        if pl in post["platforms"] and per.get(pl, {}).get("caption"):
            f.append((f"{pl}_title", per[pl]["caption"]))
    if post.get("scheduled"):
        f.append(("scheduled_date", post["scheduled"]))
        f.append(("timezone", post.get("timezone") or settings().get("timezone", "America/Sao_Paulo")))
    return f


def submit(post_id):
    """Envia (ou agenda) no Upload-Post. Roda em segundo plano."""
    post = get_post(post_id)
    try:
        update_post(post_id, status="enviando", error=None)
        caps = {}
        for prof in profiles():
            if prof.get("username") == post["profile"]:
                for pl, acc in (prof.get("social_accounts") or {}).items():
                    if isinstance(acc, dict):
                        caps[pl] = acc.get("capabilities") or []
        fields = build_fields(post, caps)
        files = [("video", (Path(post["video"]).name, open(post["video"], "rb"), "video/mp4"))]
        if post.get("cover_file") and Path(post["cover_file"]).exists():
            cov = Path(post["cover_file"]).read_bytes()
            if "instagram" in post["platforms"]:
                files.append(("cover_image", ("capa.jpg", cov, "image/jpeg")))
            if "youtube" in post["platforms"]:
                files.append(("thumbnail", ("capa.jpg", cov, "image/jpeg")))
            if "tiktok" in post["platforms"] and "cover_image" in caps.get("tiktok", []):
                files.append(("tiktok_cover_image", ("capa.jpg", cov, "image/jpeg")))
        try:
            r = call("POST", "/api/upload", data=fields, files=files, timeout=600,
                     headers={"Idempotency-Key": post_id})
        finally:
            files[0][1][1].close()
        upd = {"warnings": r.get("warnings") or []}
        if r.get("job_id"):
            upd.update(status="agendado", job_id=r["job_id"])
        else:
            upd.update(status="publicando", request_id=r.get("request_id") or post_id)
            if r.get("results"):
                upd["results"] = _results_from_sync(r["results"])
                upd["status"] = _overall(upd["results"])
        update_post(post_id, **upd)
    except Exception as e:
        traceback.print_exc()
        update_post(post_id, status="falhou", error=str(e))


def _results_from_sync(results):
    out = {}
    for pl, v in results.items():
        if not isinstance(v, dict):
            continue
        st = "pulado" if v.get("skipped") else ("publicado" if v.get("success") else "falhou")
        out[pl] = {"status": st, "url": v.get("url") or v.get("post_url"), "error": v.get("error") or v.get("skip_reason")}
    return out


def _overall(results):
    sts = [r["status"] for r in results.values()]
    if not sts:
        return "publicando"
    if any(s in ("processando", "na fila") for s in sts):
        return "publicando"
    if all(s in ("publicado", "pulado") for s in sts):
        return "publicado"
    if any(s == "publicado" for s in sts):
        return "parcial"
    return "falhou"


PL_STATUS = {"queued": "na fila", "pending": "na fila", "processing": "processando", "in_progress": "processando",
             "completed": "publicado", "failed": "falhou", "retryable": "processando", "skipped": "pulado"}


def refresh_status(post):
    """Atualiza o andamento de um post enviado (ou agendado que já saiu)."""
    if post.get("status") == "agendado":
        when = post.get("scheduled_utc") or 0
        if time.time() < when - 30:
            return
        h = call("GET", "/api/uploadposts/history", params={"job_id": post["job_id"], "limit": 20})
        rows = h.get("history", [])
        if not rows and not h.get("in_progress"):
            return
        if rows:
            update_post(post["id"], request_id=rows[0].get("request_id"), status="publicando")
            post = get_post(post["id"])
    if not post.get("request_id"):
        return
    try:
        s = call("GET", "/api/uploadposts/status", params={"request_id": post["request_id"]})
    except HubError as e:
        if "404" in str(e):
            return
        raise
    results = dict(post.get("results") or {})
    for r in s.get("results", []):
        pl = r.get("platform")
        if not pl:
            continue
        st = PL_STATUS.get(r.get("status"), "publicado" if r.get("success") else "processando")
        cur = results.get(pl, {})
        cur.update(status=st, error=None if st != "falhou" else r.get("message"),
                   url=r.get("post_url") if str(r.get("post_url") or "").startswith("http") else cur.get("url"),
                   inbox=bool(r.get("fallback_to_inbox")))
        results[pl] = cur
    upd = {"results": results}
    if s.get("status") in ("completed", "failed") or results:
        upd["status"] = _overall(results) if results else post["status"]
    update_post(post["id"], **upd)


def refresh_metrics(post):
    if not post.get("request_id"):
        return
    r = call("GET", f"/api/uploadposts/post-analytics/{post['request_id']}", timeout=60)
    results = dict(post.get("results") or {})
    for pl, v in (r.get("platforms") or {}).items():
        cur = results.get(pl, {})
        m = v.get("post_metrics") or {}
        if m:
            cur["metrics"] = {k: m.get(k) for k in ("views", "likes", "comments", "shares", "saves", "reach",
                                                     "average_time_watched", "full_video_watched_rate") if m.get(k) is not None}
        if v.get("post_url"):
            cur["url"] = v["post_url"]
        results[pl] = cur
    update_post(post["id"], results=results, metrics_at=time.time())


def cancel(post_id):
    post = get_post(post_id)
    if post.get("job_id") and post.get("status") == "agendado":
        call("DELETE", f"/api/uploadposts/schedule/{post['job_id']}")
    update_post(post_id, status="cancelado")


def edit_scheduled(post_id, changes):
    post = get_post(post_id)
    if post.get("status") != "agendado" or not post.get("job_id"):
        raise HubError("Só dá para editar posts agendados que ainda não saíram.")
    body = {}
    if changes.get("scheduled"):
        body["scheduled_date"] = changes["scheduled"]
        body["timezone"] = post.get("timezone") or settings().get("timezone", "America/Sao_Paulo")
    merged = dict(post, **{k: v for k, v in changes.items() if k in ("caption", "hashtags", "title")})
    if any(k in changes for k in ("caption", "hashtags")):
        body["caption"] = _caption(merged.get("caption", ""), merged.get("hashtags", []))
    if "title" in changes:
        body["title"] = changes["title"]
    call("PATCH", f"/api/uploadposts/schedule/{post['job_id']}", js=body)
    upd = {k: v for k, v in changes.items() if k in ("caption", "hashtags", "title", "scheduled")}
    if "scheduled" in upd:
        upd["scheduled_utc"] = to_utc(upd["scheduled"], post.get("timezone"))
    update_post(post_id, **upd)


def to_utc(local_iso, tz=None):
    tz = ZoneInfo(tz or settings().get("timezone", "America/Sao_Paulo"))
    return datetime.fromisoformat(local_iso).replace(tzinfo=tz).timestamp()


def new_post(data: dict) -> dict:
    p = {"id": "cp_" + uuid.uuid4().hex[:12], "created": time.time(), "status": "na fila", "results": {},
         **{k: data.get(k) for k in ("profile", "platforms", "title", "caption", "hashtags", "per_platform",
                                       "scheduled", "timezone", "video", "cover_file", "cover_ms", "source",
                                       "tiktok_privacy", "thumb")}}
    if p.get("scheduled"):
        p["scheduled_utc"] = to_utc(p["scheduled"], p.get("timezone"))
    with LOCK:
        posts = load_posts()
        posts.insert(0, p)
        save_posts(posts)
    return p


# ---------------- segundo plano: andamento + métricas ----------------

def monitor():
    last_metrics = 0.0
    while True:
        try:
            if settings().get("api_key"):
                posts = load_posts()
                for p in posts:
                    if p.get("status") in ("publicando", "agendado"):
                        try:
                            refresh_status(p)
                        except Exception as e:
                            print("hub status:", e)
                if time.time() - last_metrics > 180:              # métricas a cada 3 min (limite: 100/5 min)
                    last_metrics = time.time()
                    recent = [p for p in posts if p.get("status") in ("publicado", "parcial")
                              and time.time() - p.get("created", 0) < 45 * 86400][:40]
                    for p in recent:
                        try:
                            refresh_metrics(p)
                        except Exception as e:
                            print("hub métricas:", e)
        except Exception:
            traceback.print_exc()
        time.sleep(20)


def start_monitor():
    threading.Thread(target=monitor, daemon=True).start()


# ---------------- aprendizado para a escolha dos cortes ----------------

def performance_examples(limit=6) -> str:
    """Resumo dos cortes já postados e de como foram, para a IA calibrar o que funciona com este público."""
    rows = []
    for p in load_posts():
        views = sum((r.get("metrics") or {}).get("views") or 0 for r in (p.get("results") or {}).values())
        likes = sum((r.get("metrics") or {}).get("likes") or 0 for r in (p.get("results") or {}).values())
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
