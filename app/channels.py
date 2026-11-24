"""Acompanha canais (YouTube, Twitch, Kick…): cada vídeo/live nova vira um projeto de cortes sozinho."""
import json
import subprocess
import threading
import time
import traceback
import uuid

from . import config, pipeline

FILE = config.DATA.parent / "channels.json"
LOCK = threading.RLock()
CHECK_EVERY = 20 * 60


def load() -> list:
    try:
        return json.loads(FILE.read_text())
    except Exception:
        return []


def save(chs):
    tmp = FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(chs, ensure_ascii=False, indent=1))
    tmp.replace(FILE)


def latest(url, n=5):
    """Últimos vídeos do canal: [{id, title, duration, live_status, url}]."""
    # canal do YouTube: olha vídeos e lives encerradas
    targets = [url]
    if "youtube.com" in url and not any(x in url for x in ("/videos", "/streams", "/shorts", "watch?", "playlist")):
        targets = [url.rstrip("/") + "/videos", url.rstrip("/") + "/streams"]
    out = {}
    for t in targets:
        r = subprocess.run([config.YTDLP, "--no-warnings", "--flat-playlist", "-I", f"1:{n}",
                            "--print", "%(id)s\t%(title)s\t%(duration)s\t%(live_status)s\t%(webpage_url)s\t%(url)s", t],
                           capture_output=True, text=True, timeout=120)
        for line in r.stdout.splitlines():
            parts = line.split("\t")
            if len(parts) < 6 or parts[0] in out:
                continue
            vid, title, durs, live, page, raw = parts
            link = page if page.startswith("http") else raw
            out[vid] = {"id": vid, "title": title, "duration": float(durs) if durs not in ("NA", "None", "") else None,
                        "live_status": live, "url": link}
    if not out and r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[-300:] or "não consegui ler o canal")
    return list(out.values())


def channel_name(url):
    """Nome do canal (YouTube); em outros sites, o nome que aparece no link."""
    t = url.rstrip("/") + ("/videos" if "youtube.com" in url and "/@" in url and url.count("/") <= 3 else "")
    r = subprocess.run([config.YTDLP, "--no-warnings", "--flat-playlist", "-I", "1:1", "--print",
                        "playlist:%(channel)s", t], capture_output=True, text=True, timeout=60)
    n = (r.stdout.strip().splitlines() or [""])[0]
    if n and n != "NA":
        return n
    import re
    m = re.search(r"(?:@|twitch\.tv/|kick\.com/)([\w.-]+)", url)
    return m.group(1) if m else url


def add(url, opts, name=""):
    vids = latest(url)                                   # valida o link e marca o que já existe como visto
    name = name or channel_name(url)
    ch = {"id": uuid.uuid4().hex[:8], "url": url, "name": name,
          "opts": opts, "enabled": True, "seen": [v["id"] for v in vids], "created": time.time(),
          "last_check": time.time(), "last_error": None, "projects": []}
    with LOCK:
        chs = load(); chs.append(ch); save(chs)
    return ch


def check(ch, enqueue):
    """Procura vídeos novos no canal e cria projetos para eles."""
    created = []
    vids = latest(ch["url"])
    for v in reversed(vids):                             # do mais antigo para o mais novo
        if v["id"] in ch["seen"]:
            continue
        if v["live_status"] in ("is_live", "is_upcoming", "post_live"):
            continue                                     # espera a live acabar e o VOD ficar pronto
        max_h = ch["opts"].get("max_hours")
        o = dict(ch["opts"])
        if max_h and v.get("duration") and v["duration"] > max_h * 3600:
            o["cut_to"] = max_h * 3600                   # live muito longa: só as primeiras horas
        p = pipeline.create(v["url"], o)
        p["title"], p["channel"] = v["title"], ch["id"]
        pipeline.save(p)
        enqueue(p["id"])
        created.append(p["id"])
        ch["seen"].append(v["id"])
    ch["seen"] = ch["seen"][-200:]
    ch["projects"] = (ch.get("projects", []) + created)[-50:]
    return created


def run(enqueue):
    while True:
        try:
            with LOCK:
                chs = load()
            changed = False
            for ch in chs:
                if not ch.get("enabled") or time.time() - ch.get("last_check", 0) < CHECK_EVERY:
                    continue
                try:
                    check(ch, enqueue)
                    ch["last_error"] = None
                except Exception as e:
                    ch["last_error"] = str(e)[:300]
                ch["last_check"] = time.time()
                changed = True
            if changed:
                with LOCK:
                    cur = {c["id"]: c for c in load()}
                    for ch in chs:
                        if ch["id"] in cur:                 # preserva edições feitas enquanto checava
                            cur[ch["id"]].update({k: ch[k] for k in ("seen", "last_check", "last_error", "projects")})
                    save(list(cur.values()))
        except Exception:
            traceback.print_exc()
        time.sleep(60)


def start(enqueue):
    threading.Thread(target=run, args=(enqueue,), daemon=True).start()
