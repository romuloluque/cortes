"""Sinais de viralização para escolher os cortes com dados, não só com a IA lendo a transcrição.

1. "Mais repetidos" do YouTube (heatmap): onde as pessoas voltaram para rever.
2. Comentários com tempo ("7:22 aqui eu morri"), pesados pelas curtidas.
3. Energia do áudio: risadas, gritos, reação (picos acima do normal do próprio vídeo).
4. Cortes que JÁ viralizaram: Shorts de outros canais feitos deste vídeo. O app baixa o áudio dos mais vistos,
   transcreve e acha a fala no original → sabe o trecho exato e quantas visualizações ele teve.
"""
import json
import re
import shutil
import subprocess
import threading
import traceback
import unicodedata
import urllib.parse
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from . import config

TS = re.compile(r"(?<![\d:])(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?![\d:])")


def _yt(args, timeout=120):
    r = subprocess.run([config.YTDLP, "--no-warnings", *args], capture_output=True, text=True, timeout=timeout)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return r.stdout


def is_youtube(url):
    return bool(re.search(r"(youtube\.com|youtu\.be)/", url or ""))


def video_id(url):
    m = re.search(r"(?:v=|youtu\.be/|shorts/|live/)([\w-]{11})", url or "")
    return m.group(1) if m else None


# ---------------- 1 e 2: heatmap e comentários ----------------
def fetch_signals(url, pdir: Path, offset=0.0, dur=None):
    """Salva signals.json: heatmap, comentários com tempo e números do vídeo. Tempos já relativos ao trecho baixado."""
    f = pdir / "signals.json"
    if f.exists():
        return json.loads(f.read_text())
    d = json.loads(_yt(["--skip-download", "--write-comments", "--extractor-args",
                        "youtube:max_comments=500,all,0;comment_sort=top", "-J", url], timeout=240))
    end = dur if dur else 1e12
    heat = [{"s": h["start_time"] - offset, "e": h["end_time"] - offset, "v": round(h["value"], 3)}
            for h in d.get("heatmap") or [] if h["end_time"] > offset and h["start_time"] - offset < end]
    comments = []
    for c in d.get("comments") or []:
        txt = c.get("text") or ""
        for m in TS.finditer(txt):
            t = int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + int(m.group(3)) - offset
            if 0 <= t <= end and not (m.group(1) is None and int(m.group(2)) > 59):
                comments.append({"t": t, "likes": int(c.get("like_count") or 0), "text": txt.strip()[:200]})
    s = {"heatmap": heat, "comments": comments,
         "stats": {k: d.get(k) for k in ("view_count", "like_count", "comment_count", "channel", "title", "upload_date")},
         "id": d.get("id")}
    f.write_text(json.dumps(s, ensure_ascii=False))
    return s


# ---------------- 3: energia do áudio ----------------
def energy(pdir: Path):
    """z-score do volume por segundo (relativo ao próprio vídeo). >2 = pico (risada, grito, reação)."""
    f = pdir / "audio.wav"
    if not f.exists():
        return []
    raw = subprocess.run([config.FFMPEG, "-v", "error", "-i", str(f), "-ac", "1", "-ar", "8000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    n = len(a) // 8000
    if n < 5:
        return []
    rms = np.sqrt((a[:n * 8000].reshape(n, 8000) ** 2).mean(1) + 1e-9)
    db = 20 * np.log10(rms)
    voiced = db[db > np.percentile(db, 20)]
    mu, sd = float(np.median(voiced)), float(voiced.std() or 1)
    return [round(float((x - mu) / sd), 2) for x in db]


# ---------------- 4: cortes que já viralizaram ----------------
def _norm_words(ws):
    out = []
    for w in ws:
        t = unicodedata.normalize("NFKD", w.lower())
        t = re.sub(r"[^a-z0-9]", "", "".join(c for c in t if not unicodedata.combining(c)))
        if t:
            out.append(t)
    return out


def match(ref_words, src_words, n=3):
    """Acha a fala do Short no vídeo original por votação de trigramas. → (i0, i1, cobertura) ou None."""
    src = []                                       # (token, índice da palavra original)
    for i, w in enumerate(src_words):
        for t in _norm_words([w["w"]]):
            src.append((t, i))
    ref = _norm_words([w["w"] for w in ref_words])
    if len(ref) < 8 or len(src) < n:
        return None
    index = defaultdict(list)
    for k in range(len(src) - n + 1):
        index[tuple(x[0] for x in src[k:k + n])].append(k)
    votes, hits = Counter(), []
    for i in range(len(ref) - n + 1):
        for k in index.get(tuple(ref[i:i + n]), [])[:50]:
            votes[(k - i) // 25] += 1                # corte editado: aceita pequenos saltos
            hits.append((i, k))
    if not votes:
        return None
    best = votes.most_common(1)[0][0]
    near = [(i, k) for i, k in hits if abs((k - i) // 25 - best) <= 8]   # até ~200 palavras de salto
    cov = len({i for i, _ in near}) / max(1, len(ref) - n + 1)
    if cov < 0.3 or len(near) < 6:
        return None
    k0, k1 = min(k for _, k in near), max(k for _, k in near) + n - 1
    return src[k0][1], src[min(k1, len(src) - 1)][1], round(cov, 2)


def search_shorts(sig, limit=8):
    """Shorts/vídeos curtos de outros canais sobre este vídeo, mais vistos primeiro."""
    st = sig.get("stats") or {}
    q = f"{st.get('channel') or ''} {st.get('title') or ''}".strip()[:90]
    if not q:
        return []
    url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote(q) + "&sp=EgIYAQ%253D%253D"  # até 4 min
    d = json.loads(_yt(["--flat-playlist", "--playlist-end", "60", "-J", url], timeout=90))
    out = [e for e in d.get("entries") or [] if e.get("id") and e.get("id") != sig.get("id")
           and (e.get("duration") or 999) <= 185 and (e.get("view_count") or 0) >= 1000]
    out.sort(key=lambda e: -(e.get("view_count") or 0))
    return out[:limit]


def find_refs(pdir: Path, words, sig, on_progress=None):
    """Baixa o áudio dos Shorts candidatos, transcreve e localiza no original. Salva refs.json."""
    f = pdir / "refs.json"
    if f.exists():
        return json.loads(f.read_text())
    from . import voz
    tmp = pdir / "refs"
    tmp.mkdir(exist_ok=True)
    refs = []
    try:
        cands = search_shorts(sig)

        def dl(e):                                     # baixa só o áudio; vários ao mesmo tempo (rede, não CPU)
            try:
                _yt(["-f", "ba[ext=m4a]/ba", "-o", str(tmp / f"{e['id']}.%(ext)s"), e.get("url") or e["id"]], timeout=120)
            except Exception as ex:
                print("short não baixou:", e["id"], str(ex)[:120])
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(4) as ex:
            list(ex.map(dl, cands))
        for n, e in enumerate(cands):
            on_progress and on_progress(n / max(1, len(cands)))
            try:
                a = next(tmp.glob(e["id"] + ".*"), None)
                if not a:
                    continue
                m = match(voz.transcribe(a), words)
                a.unlink(missing_ok=True)
            except Exception:
                traceback.print_exc()
                continue
            if not m:
                continue
            i0, i1, cov = m
            refs.append({"id": e["id"], "title": e.get("title") or "", "views": e.get("view_count") or 0,
                         "duration": e.get("duration"), "channel": e.get("channel") or e.get("uploader") or "",
                         "url": f"https://www.youtube.com/shorts/{e['id']}", "thumb": f"https://i.ytimg.com/vi/{e['id']}/hqdefault.jpg",
                         "start": round(words[i0]["s"], 2), "end": round(words[i1]["e"], 2), "coverage": cov})
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    refs.sort(key=lambda r: -r["views"])
    f.write_text(json.dumps(refs, ensure_ascii=False))
    return refs


# ---------------- juntando tudo ----------------
def load(pdir: Path):
    sig = json.loads((pdir / "signals.json").read_text()) if (pdir / "signals.json").exists() else {}
    refs = json.loads((pdir / "refs.json").read_text()) if (pdir / "refs.json").exists() else []
    return sig, refs


def window(sig, refs, en, s, e):
    """Sinais dentro de [s, e]."""
    heat = [h["v"] for h in sig.get("heatmap") or [] if h["e"] > s and h["s"] < e]
    com = [c for c in sig.get("comments") or [] if s - 3 <= c["t"] <= e + 3]
    ez = en[int(max(0, s)):int(e) + 1] if en else []
    rf = [r for r in refs if r["start"] < e and r["end"] > s]
    return {"heat": max(heat) if heat else None, "heat_avg": float(np.mean(heat)) if heat else None,
            "comments": len(com), "likes": sum(c["likes"] for c in com),
            "top_comment": max(com, key=lambda c: c["likes"])["text"] if com else None,
            "energy": max(ez) if len(ez) else None, "refs": rf}


def annotate(segments, sig, refs, en):
    """Linhas da transcrição com marcadores de sinais para a IA."""
    heats = sorted(h["v"] for h in sig.get("heatmap") or [])
    hi = heats[int(len(heats) * 0.8)] if heats else 2
    lines = []
    for sg in segments:
        w = window(sig, refs, en, sg["s"], max(sg["e"], sg["s"] + 1))
        tags = []
        if w["heat"] is not None and w["heat"] >= hi:
            tags.append(f"🔥{int(w['heat'] * 100)}")
        if w["comments"]:
            tags.append(f"💬{w['comments']}({w['likes']}♥)")
        if w["energy"] is not None and w["energy"] >= 2:
            tags.append("⚡")
        if w["refs"]:
            tags.append(f"🏆{w['refs'][0]['views']}")
        lines.append(f"[{sg['s']:.1f}] {sg['text']}" + (f"  {{{' '.join(tags)}}}" if tags else ""))
    return "\n".join(lines)


def data_score(sig, refs, en, s, e):
    """0–100 só com dados (sem IA). None se não há dados do YouTube."""
    if not sig.get("heatmap") and not refs and not sig.get("comments"):
        return None, {}
    w = window(sig, refs, en, s, e)
    heats = sorted(h["v"] for h in sig.get("heatmap") or [])
    pct = (sum(1 for v in heats if v <= (w["heat"] or 0)) / len(heats)) if heats else 0
    sc = 55 * pct
    sc += min(25, 6 * w["comments"] + w["likes"] / 40)
    if w["refs"]:
        sc += min(30, 8 + 4 * np.log10(max(10, w["refs"][0]["views"])))
    if (w["energy"] or 0) >= 2:
        sc += 5
    return int(min(100, sc)), w


def blend(ai_score, sig, dsc, w):
    """Nota final. Com 'mais repetidos': 65% IA + 35% dados. Sem esse gráfico (vídeo com poucas views),
    os dados só somam bônus (comentários, Short viral, reação) e nunca tiram nota."""
    if dsc is None:
        return ai_score
    if sig.get("heatmap"):
        return round(0.65 * ai_score + 0.35 * dsc)
    bonus = min(6, 2 * (w.get("comments") or 0) + (w.get("likes") or 0) / 50)
    if w.get("refs"):
        bonus += 6
    if (w.get("energy") or 0) >= 2:
        bonus += 2
    return int(min(100, round(ai_score + bonus)))


def collect(p, pdir: Path, step=None):
    """Busca os sinais do YouTube em segundo plano (não atrasa o download). Devolve a thread."""
    url = p.get("source", "")
    if not is_youtube(url):
        return None
    o = p.get("opts") or {}

    def run():
        try:
            fetch_signals(url, pdir, float(o.get("cut_from") or 0), None if not o.get("cut_to") else float(o["cut_to"]) - float(o.get("cut_from") or 0))
        except Exception:
            traceback.print_exc()
    t = threading.Thread(target=run, daemon=True)
    t.start()
    return t
