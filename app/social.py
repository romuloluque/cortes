"""Conexão direta com as APIs oficiais: YouTube, Instagram, Facebook (Páginas) e TikTok.

Sem intermediários. Cada rede precisa de um "app de desenvolvedor" criado uma vez pelo usuário
(as chaves ficam em data/hub/accounts.json, só neste Mac). O login usa OAuth com retorno para este app.
"""
import base64
import hashlib
import json
import os
import secrets
import time
import urllib.parse
from pathlib import Path

import requests

from . import config

DIR = config.DATA.parent / "hub"
STORE = DIR / "accounts.json"
APP = "http://localhost:8765"
META_V = "v27.0"
GRAPH = f"https://graph.facebook.com/{META_V}"
TT = "https://open.tiktokapis.com"

REDIRECT = {
    "google": "http://127.0.0.1:8765/",                       # app "Desktop": volta na raiz (loopback)
    "meta": f"{APP}/oauth/meta/callback",
    "tiktok": f"{APP}/oauth/tiktok/callback/",
}
GOOGLE_SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube"]
META_SCOPES = ["pages_show_list", "pages_read_engagement", "pages_manage_posts", "business_management",
               "instagram_basic", "instagram_content_publish", "instagram_manage_insights"]
TIKTOK_SCOPES = ["user.info.basic", "user.info.stats", "video.publish", "video.upload", "video.list"]


class SocialError(Exception):
    pass


# ---------------- armazenamento (chaves e contas) ----------------

def load() -> dict:
    try:
        d = json.loads(STORE.read_text())
    except Exception:
        d = {}
    d.setdefault("apps", {})
    d.setdefault("accounts", [])
    d.setdefault("pending", {})
    return d


def save(d):
    DIR.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1))
    os.chmod(tmp, 0o600)                                  # segredo: só o seu usuário lê
    tmp.replace(STORE)


def account(acc_id):
    return next((a for a in load()["accounts"] if a["id"] == acc_id), None)


def upsert_account(acc):
    d = load()
    d["accounts"] = [a for a in d["accounts"] if a["id"] != acc["id"]] + [acc]
    save(d)


def update_account(acc_id, **kw):
    d = load()
    for a in d["accounts"]:
        if a["id"] == acc_id:
            a.update(kw)
    save(d)


def public_accounts():
    """Contas sem os tokens (para a interface)."""
    return [{k: v for k, v in a.items() if k not in ("token", "refresh", "page_token")} for a in load()["accounts"]]


def _check(r, what):
    try:
        body = r.json()
    except ValueError:
        body = {"raw": r.text[:300]}
    if r.status_code >= 400:
        err = body.get("error") if isinstance(body, dict) else None
        if isinstance(err, dict):
            msg = err.get("message") or err.get("error_user_msg") or err.get("code") or str(err)
        else:
            msg = body.get("error_description") or body.get("message") or err or r.text[:300]
        raise SocialError(f"{what}: {msg} (HTTP {r.status_code})")
    return body


# ---------------- OAuth: início e retorno ----------------

def _pkce():
    verifier = secrets.token_urlsafe(64)[:96]
    digest = hashlib.sha256(verifier.encode()).digest()
    return verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode(), digest.hex()


def auth_url(provider):
    d = load()
    app = d["apps"].get(provider) or {}
    if not app.get("id") or not app.get("secret"):
        raise SocialError("Configure primeiro as chaves do app desta rede.")
    state = secrets.token_urlsafe(24)
    verifier, chal_b64, chal_hex = _pkce()
    d["pending"] = {k: v for k, v in d["pending"].items() if time.time() - v["t"] < 900}
    d["pending"][state] = {"provider": provider, "verifier": verifier, "t": time.time()}
    save(d)
    if provider == "google":
        q = {"client_id": app["id"], "redirect_uri": REDIRECT["google"], "response_type": "code",
             "scope": " ".join(GOOGLE_SCOPES), "access_type": "offline", "prompt": "select_account consent",
             "state": state, "code_challenge": chal_b64, "code_challenge_method": "S256"}
        return "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(q)
    if provider == "meta":
        q = {"client_id": app["id"], "redirect_uri": REDIRECT["meta"], "state": state, "response_type": "code",
             "scope": ",".join(META_SCOPES)}
        return f"https://www.facebook.com/{META_V}/dialog/oauth?" + urllib.parse.urlencode(q)
    if provider == "tiktok":
        q = {"client_key": app["id"], "scope": ",".join(TIKTOK_SCOPES), "response_type": "code",
             "redirect_uri": REDIRECT["tiktok"], "state": state, "code_challenge": chal_hex,
             "code_challenge_method": "S256"}
        return "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode(q)
    raise SocialError("rede desconhecida")


def finish_auth(state, code):
    """Troca o código pelo token e cadastra as contas. Devolve a lista de contas conectadas."""
    d = load()
    pend = d["pending"].pop(state, None)
    save(d)
    if not pend:
        raise SocialError("Login expirado ou inválido. Tente conectar de novo.")
    prov, app = pend["provider"], d["apps"][pend["provider"]]
    if prov == "google":
        return _google_finish(app, code, pend["verifier"])
    if prov == "meta":
        return _meta_finish(app, code)
    if prov == "tiktok":
        return _tiktok_finish(app, code, pend["verifier"])


# ======================= YOUTUBE =======================

def _google_finish(app, code, verifier):
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": app["id"], "client_secret": app["secret"], "code": code, "code_verifier": verifier,
        "grant_type": "authorization_code", "redirect_uri": REDIRECT["google"]}, timeout=30)
    tok = _check(r, "Google")
    if not tok.get("refresh_token"):
        raise SocialError("O Google não devolveu acesso permanente. Remova o acesso em myaccount.google.com/permissions e conecte de novo.")
    acc = {"platform": "youtube", "token": tok["access_token"], "refresh": tok["refresh_token"],
           "expires": time.time() + tok.get("expires_in", 3600) - 60}
    ch = _check(requests.get("https://www.googleapis.com/youtube/v3/channels",
                             params={"part": "snippet,statistics", "mine": "true"},
                             headers={"Authorization": f"Bearer {acc['token']}"}, timeout=30), "YouTube")
    items = ch.get("items") or []
    if not items:
        raise SocialError("Essa conta Google não tem canal no YouTube.")
    c = items[0]
    acc.update(id="yt_" + c["id"], name=c["snippet"]["title"], handle=c["snippet"].get("customUrl", ""),
               avatar=(c["snippet"].get("thumbnails", {}).get("default") or {}).get("url"), channel_id=c["id"],
               connected=time.time())
    upsert_account(acc)
    return [acc["id"]]


def _yt_token(acc):
    if time.time() < acc.get("expires", 0):
        return acc["token"]
    app = load()["apps"]["google"]
    r = requests.post("https://oauth2.googleapis.com/token", data={
        "client_id": app["id"], "client_secret": app["secret"], "grant_type": "refresh_token",
        "refresh_token": acc["refresh"]}, timeout=30)
    try:
        tok = _check(r, "Google")
    except SocialError as e:
        update_account(acc["id"], reauth=True)
        raise SocialError("O acesso ao YouTube expirou: conecte a conta de novo. " + str(e))
    update_account(acc["id"], token=tok["access_token"], expires=time.time() + tok.get("expires_in", 3600) - 60, reauth=False)
    return tok["access_token"]


def yt_upload(acc, video, title, description, tags, privacy="public", publish_at_utc=None, progress=None, category="24"):
    tok = _yt_token(acc)
    status = {"privacyStatus": privacy, "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False}
    if publish_at_utc:                                    # agendamento nativo: o YouTube publica sozinho
        status.update(privacyStatus="private", publishAt=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(publish_at_utc)))
    body = {"snippet": {"title": title[:100] or "Corte", "description": description[:5000],
                        "tags": [t.lstrip("#") for t in tags][:30], "categoryId": category,   # 20 Jogos, 24 Entretenimento
                        "defaultLanguage": "pt-BR", "defaultAudioLanguage": "pt-BR"}, "status": status}
    size = Path(video).stat().st_size
    r = requests.post("https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                      headers={"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8",
                               "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/mp4"},
                      data=json.dumps(body), timeout=60)
    _check(r, "YouTube (início do envio)")
    loc = r.headers["Location"]
    with open(video, "rb") as f:
        r = requests.put(loc, data=f, headers={"Content-Length": str(size), "Content-Type": "video/mp4"}, timeout=3600)
    vid = _check(r, "YouTube (envio)")["id"]
    return {"remote_id": vid, "url": f"https://youtube.com/shorts/{vid}"}


def yt_thumbnail(acc, video_id, jpeg_path):
    tok = _yt_token(acc)
    with open(jpeg_path, "rb") as f:
        r = requests.post(f"https://www.googleapis.com/upload/youtube/v3/thumbnails/set?videoId={video_id}",
                          headers={"Authorization": f"Bearer {tok}", "Content-Type": "image/jpeg"}, data=f, timeout=120)
    _check(r, "YouTube (capa)")


def yt_delete(acc, video_id):
    r = requests.delete("https://www.googleapis.com/youtube/v3/videos", params={"id": video_id},
                        headers={"Authorization": f"Bearer {_yt_token(acc)}"}, timeout=30)
    if r.status_code not in (204, 404):
        _check(r, "YouTube (apagar)")


def yt_metrics(acc, video_id):
    r = requests.get("https://www.googleapis.com/youtube/v3/videos", params={"part": "statistics", "id": video_id},
                     headers={"Authorization": f"Bearer {_yt_token(acc)}"}, timeout=30)
    items = _check(r, "YouTube").get("items") or []
    s = items[0]["statistics"] if items else {}
    return {"views": int(s.get("viewCount", 0)), "likes": int(s.get("likeCount", 0)), "comments": int(s.get("commentCount", 0))}


def yt_account_metrics(acc):
    r = requests.get("https://www.googleapis.com/youtube/v3/channels", params={"part": "statistics", "mine": "true"},
                     headers={"Authorization": f"Bearer {_yt_token(acc)}"}, timeout=30)
    s = (_check(r, "YouTube").get("items") or [{}])[0].get("statistics", {})
    return {"followers": int(s.get("subscriberCount", 0)), "views": int(s.get("viewCount", 0)), "videos": int(s.get("videoCount", 0))}


# ======================= META (Instagram + Facebook) =======================

def _meta_finish(app, code):
    r = requests.get(f"{GRAPH}/oauth/access_token", params={
        "client_id": app["id"], "client_secret": app["secret"], "redirect_uri": REDIRECT["meta"], "code": code}, timeout=30)
    short = _check(r, "Facebook")["access_token"]
    # token de longa duração (~60 dias); os tokens de Página tirados dele não expiram
    r = requests.get(f"{GRAPH}/oauth/access_token", params={
        "grant_type": "fb_exchange_token", "client_id": app["id"], "client_secret": app["secret"],
        "fb_exchange_token": short}, timeout=30)
    long_tok = _check(r, "Facebook (token longo)")["access_token"]
    r = requests.get(f"{GRAPH}/me/accounts", params={
        "access_token": long_tok, "limit": 100,
        "fields": "id,name,access_token,picture{url},instagram_business_account{id,username,profile_picture_url}"}, timeout=30)
    pages = _check(r, "Facebook (páginas)").get("data", [])
    if not pages:
        raise SocialError("Nenhuma Página do Facebook encontrada. O Instagram precisa ser conta Profissional ligada a uma Página.")
    ids = []
    for pg in pages:
        fb = {"id": "fb_" + pg["id"], "platform": "facebook", "name": pg["name"], "handle": pg["name"],
              "avatar": ((pg.get("picture") or {}).get("data") or {}).get("url"), "page_id": pg["id"],
              "page_token": pg["access_token"], "connected": time.time()}
        upsert_account(fb); ids.append(fb["id"])
        ig = pg.get("instagram_business_account")
        if ig:
            acc = {"id": "ig_" + ig["id"], "platform": "instagram", "name": ig.get("username"), "handle": ig.get("username"),
                   "avatar": ig.get("profile_picture_url"), "ig_id": ig["id"], "page_id": pg["id"],
                   "page_token": pg["access_token"], "connected": time.time()}
            upsert_account(acc); ids.append(acc["id"])
    return ids


def _rupload(url, token, video):
    size = Path(video).stat().st_size
    with open(video, "rb") as f:
        r = requests.post(url, headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)},
                          data=f, timeout=3600)
    return _check(r, "envio do vídeo")


def ig_publish(acc, video, caption, thumb_ms=None, wait=600):
    tok = acc["page_token"]
    data = {"media_type": "REELS", "upload_type": "resumable", "caption": caption[:2200], "share_to_feed": "true",
            "access_token": tok}
    if thumb_ms is not None:
        data["thumb_offset"] = str(int(thumb_ms))
    c = _check(requests.post(f"{GRAPH}/{acc['ig_id']}/media", data=data, timeout=60), "Instagram (criar Reel)")
    _rupload(c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{META_V}/{c['id']}", tok, video)
    t0 = time.time()
    while True:                                            # o Instagram processa o vídeo antes de publicar
        st = _check(requests.get(f"{GRAPH}/{c['id']}", params={"fields": "status_code,status", "access_token": tok}, timeout=30),
                    "Instagram (status)")
        code = st.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise SocialError(f"Instagram recusou o vídeo: {st.get('status') or code}")
        if time.time() - t0 > wait:
            raise SocialError("Instagram demorou demais para processar o vídeo.")
        time.sleep(8)
    pub = _check(requests.post(f"{GRAPH}/{acc['ig_id']}/media_publish", data={"creation_id": c["id"], "access_token": tok},
                               timeout=60), "Instagram (publicar)")
    mid = pub["id"]
    link = None
    try:
        link = requests.get(f"{GRAPH}/{mid}", params={"fields": "permalink", "access_token": tok}, timeout=30).json().get("permalink")
    except Exception:
        pass
    return {"remote_id": mid, "url": link}


def ig_metrics(acc, media_id):
    tok = acc["page_token"]
    out = {}
    try:
        b = requests.get(f"{GRAPH}/{media_id}", params={"fields": "like_count,comments_count,permalink", "access_token": tok}, timeout=30).json()
        out.update(likes=b.get("like_count"), comments=b.get("comments_count"))
    except Exception:
        pass
    for metrics in ("views,reach,shares,saved", "reach,shares,saved"):    # "views" ainda está em desenvolvimento
        r = requests.get(f"{GRAPH}/{media_id}/insights", params={"metric": metrics, "access_token": tok}, timeout=30)
        if r.status_code < 400:
            for m in r.json().get("data", []):
                v = (m.get("values") or [{}])[0].get("value")
                out[{"saved": "saves"}.get(m["name"], m["name"])] = v
            break
    return {k: v for k, v in out.items() if v is not None}


def ig_account_metrics(acc):
    b = _check(requests.get(f"{GRAPH}/{acc['ig_id']}", params={
        "fields": "followers_count,media_count,username,profile_picture_url", "access_token": acc["page_token"]}, timeout=30), "Instagram")
    return {"followers": b.get("followers_count"), "videos": b.get("media_count")}


def ig_quota(acc):
    try:
        b = requests.get(f"{GRAPH}/{acc['ig_id']}/content_publishing_limit", params={
            "fields": "quota_usage,config", "access_token": acc["page_token"]}, timeout=30).json()
        d = (b.get("data") or [{}])[0]
        return d.get("quota_usage"), (d.get("config") or {}).get("quota_total")
    except Exception:
        return None, None


def fb_publish(acc, video, description, title="", schedule_utc=None):
    tok, page = acc["page_token"], acc["page_id"]
    st = _check(requests.post(f"{GRAPH}/{page}/video_reels", data={"upload_phase": "start", "access_token": tok}, timeout=60),
                "Facebook (iniciar Reel)")
    vid = st["video_id"]
    _rupload(st.get("upload_url") or f"https://rupload.facebook.com/video-upload/{META_V}/{vid}", tok, video)
    data = {"video_id": vid, "upload_phase": "finish", "access_token": tok, "description": description[:5000],
            "video_state": "SCHEDULED" if schedule_utc else "PUBLISHED"}
    if title:
        data["title"] = title[:250]
    if schedule_utc:                                       # agendamento nativo do Facebook
        data["scheduled_publish_time"] = str(int(schedule_utc))
    _check(requests.post(f"{GRAPH}/{page}/video_reels", data=data, timeout=60), "Facebook (publicar)")
    link = None
    try:
        p = requests.get(f"{GRAPH}/{vid}", params={"fields": "permalink_url", "access_token": tok}, timeout=30).json().get("permalink_url")
        link = ("https://www.facebook.com" + p) if p and p.startswith("/") else p
    except Exception:
        pass
    return {"remote_id": vid, "url": link}


def fb_delete(acc, video_id):
    r = requests.delete(f"{GRAPH}/{video_id}", params={"access_token": acc["page_token"]}, timeout=30)
    if r.status_code >= 400 and r.status_code != 404:
        _check(r, "Facebook (apagar)")


def fb_metrics(acc, video_id):
    tok = acc["page_token"]
    out = {}
    try:
        b = requests.get(f"{GRAPH}/{video_id}", params={"fields": "likes.summary(true).limit(0),comments.summary(true).limit(0)",
                                                        "access_token": tok}, timeout=30).json()
        out["likes"] = ((b.get("likes") or {}).get("summary") or {}).get("total_count")
        out["comments"] = ((b.get("comments") or {}).get("summary") or {}).get("total_count")
        r = requests.get(f"{GRAPH}/{video_id}/video_insights", params={"metric": "fb_reels_total_plays", "access_token": tok}, timeout=30)
        if r.status_code < 400:
            for m in r.json().get("data", []):
                out["views"] = (m.get("values") or [{}])[0].get("value")
    except Exception:
        pass
    return {k: v for k, v in out.items() if v is not None}


def fb_account_metrics(acc):
    b = _check(requests.get(f"{GRAPH}/{acc['page_id']}", params={"fields": "followers_count,fan_count",
                                                                   "access_token": acc["page_token"]}, timeout=30), "Facebook")
    return {"followers": b.get("followers_count") or b.get("fan_count")}


# ======================= TIKTOK =======================

def _tt_api(method, path, tok, **kw):
    r = requests.request(method, TT + path, headers={"Authorization": f"Bearer {tok}",
                                                     "Content-Type": "application/json; charset=UTF-8"}, timeout=60, **kw)
    try:
        b = r.json()
    except ValueError:
        raise SocialError(f"TikTok: resposta inválida (HTTP {r.status_code})")
    err = b.get("error") or {}
    if r.status_code >= 400 or (err.get("code") not in (None, "ok")):
        msgs = {"unaudited_client_can_only_post_to_private_accounts":
                    "App do TikTok ainda não auditado: a conta precisa estar privada para postar direto. Use 'Enviar para rascunhos'.",
                "spam_risk_too_many_posts": "O TikTok limitou: muitos posts hoje. Tente amanhã.",
                "spam_risk_too_many_pending_share": "Já existem 5 vídeos esperando nos rascunhos do TikTok. Finalize-os no app.",
                "scope_not_authorized": "Falta permissão no app do TikTok (escopos). Confira a configuração e conecte de novo.",
                "access_token_invalid": "O acesso ao TikTok expirou: conecte de novo."}
        raise SocialError(msgs.get(err.get("code"), f"TikTok: {err.get('message') or err.get('code')} (HTTP {r.status_code})"))
    return b.get("data") or {}


def _tiktok_finish(app, code, verifier):
    r = requests.post(f"{TT}/v2/oauth/token/", data={
        "client_key": app["id"], "client_secret": app["secret"], "code": code, "grant_type": "authorization_code",
        "redirect_uri": REDIRECT["tiktok"], "code_verifier": verifier}, timeout=30)
    tok = _check(r, "TikTok")
    if tok.get("error"):
        raise SocialError(f"TikTok: {tok.get('error_description') or tok['error']}")
    acc = {"platform": "tiktok", "token": tok["access_token"], "refresh": tok["refresh_token"],
           "expires": time.time() + tok.get("expires_in", 7200) - 60, "open_id": tok["open_id"],
           "scopes": tok.get("scope", "")}
    u = _tt_api("GET", "/v2/user/info/?fields=open_id,display_name,avatar_url", acc["token"]).get("user", {})
    acc.update(id="tt_" + tok["open_id"][:24], name=u.get("display_name"), handle=u.get("display_name"),
               avatar=u.get("avatar_url"), connected=time.time())
    upsert_account(acc)
    return [acc["id"]]


def _tt_token(acc):
    if time.time() < acc.get("expires", 0):
        return acc["token"]
    app = load()["apps"]["tiktok"]
    r = requests.post(f"{TT}/v2/oauth/token/", data={"client_key": app["id"], "client_secret": app["secret"],
                                                       "grant_type": "refresh_token", "refresh_token": acc["refresh"]}, timeout=30)
    tok = r.json() if r.content else {}
    if r.status_code >= 400 or tok.get("error") or not tok.get("access_token"):
        update_account(acc["id"], reauth=True)
        raise SocialError("O acesso ao TikTok expirou: conecte a conta de novo.")
    update_account(acc["id"], token=tok["access_token"], refresh=tok["refresh_token"],      # o refresh muda a cada uso
                   expires=time.time() + tok.get("expires_in", 7200) - 60, reauth=False)
    return tok["access_token"]


def tt_creator_info(acc):
    return _tt_api("POST", "/v2/post/publish/creator_info/query/", _tt_token(acc), data="{}")


def _tt_chunks(size):
    """Regras do TikTok: pedaços de 5–64 MB (o último absorve o resto); abaixo de 64 MB vai inteiro."""
    if size <= 64 * 1024 * 1024:
        return size, 1
    chunk = 10 * 1024 * 1024
    return chunk, size // chunk


def tt_send(acc, video, mode="inbox", title="", privacy=None, disable_comment=False, disable_duet=False,
            disable_stitch=False, cover_ms=None):
    tok = _tt_token(acc)
    size = Path(video).stat().st_size
    chunk, count = _tt_chunks(size)
    source = {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk, "total_chunk_count": count}
    if mode == "direct":
        if not privacy:
            raise SocialError("Escolha quem pode ver o vídeo no TikTok.")
        post = {"title": title[:2200], "privacy_level": privacy, "disable_comment": bool(disable_comment),
                "disable_duet": bool(disable_duet), "disable_stitch": bool(disable_stitch)}
        if cover_ms is not None:
            post["video_cover_timestamp_ms"] = int(cover_ms)
        init = _tt_api("POST", "/v2/post/publish/video/init/", tok, data=json.dumps({"post_info": post, "source_info": source}))
    else:
        init = _tt_api("POST", "/v2/post/publish/inbox/video/init/", tok, data=json.dumps({"source_info": source}))
    with open(video, "rb") as f:
        for i in range(count):
            start = i * chunk
            end = size - 1 if i == count - 1 else start + chunk - 1
            f.seek(start)
            data = f.read(end - start + 1)
            r = requests.put(init["upload_url"], data=data, timeout=1800, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(data)),
                "Content-Range": f"bytes {start}-{end}/{size}"})
            if r.status_code not in (200, 201, 206):
                raise SocialError(f"TikTok: falha no envio do vídeo (HTTP {r.status_code})")
    return {"remote_id": init["publish_id"], "url": None}


def tt_status(acc, publish_id):
    d = _tt_api("POST", "/v2/post/publish/status/fetch/", _tt_token(acc), data=json.dumps({"publish_id": publish_id}))
    return d


def tt_metrics(acc, video_id):
    d = _tt_api("POST", "/v2/video/query/?fields=id,share_url,view_count,like_count,comment_count,share_count",
                _tt_token(acc), data=json.dumps({"filters": {"video_ids": [str(video_id)]}}))
    v = (d.get("videos") or [{}])[0]
    return {"views": v.get("view_count"), "likes": v.get("like_count"), "comments": v.get("comment_count"),
            "shares": v.get("share_count"), "_url": v.get("share_url")}


def tt_account_metrics(acc):
    u = _tt_api("GET", "/v2/user/info/?fields=follower_count,likes_count,video_count", _tt_token(acc)).get("user", {})
    return {"followers": u.get("follower_count"), "likes": u.get("likes_count"), "videos": u.get("video_count")}


# ---------------- por plataforma ----------------

ACCOUNT_METRICS = {"youtube": yt_account_metrics, "instagram": ig_account_metrics,
                   "facebook": fb_account_metrics, "tiktok": tt_account_metrics}
