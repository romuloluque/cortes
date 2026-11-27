"""Narração por IA, 100% no Mac (Qwen3-TTS via MLX, licença Apache 2.0: pode monetizar).

- Vozes: criadas por descrição ("voz masculina, grave, calma…") ou clonadas de um áudio seu (com autorização).
- Cada voz guarda um áudio de referência + o texto dele; toda narração usa essa referência → a voz fica igual sempre.
- O modelo roda num processo separado (.venv-voz) que fica carregado entre pedidos e fecha sozinho quando parado.
- Depois de gerar, o whisper transcreve a narração: confere se falou tudo certo e dá o tempo de cada palavra (legenda).
"""
import json
import queue
import re
import shutil
import subprocess
import threading
import time
import traceback
import unicodedata
import uuid
from difflib import SequenceMatcher
from pathlib import Path

from . import config

DIR = config.ROOT / "data" / "voz"
VOICES = DIR / "voices"
OUT = DIR / "out"
PY = config.ROOT / ".venv-voz" / "bin" / "python"
WORKER = config.ROOT / "app" / "voz_worker.py"
LOCK = threading.RLock()
_q: "queue.Queue[tuple]" = queue.Queue()
for d in (VOICES, OUT):
    d.mkdir(parents=True, exist_ok=True)

PRESETS = [
    {"name": "Narrador curiosidades", "instruct": "Voz masculina brasileira, adulta, grave e envolvente, tom de narrador de documentário curioso, ritmo dinâmico, dicção perfeita."},
    {"name": "Apresentadora animada", "instruct": "Voz feminina brasileira, jovem, animada e carismática, sorriso na voz, ritmo rápido de vídeo curto para redes sociais."},
    {"name": "Suspense / true crime", "instruct": "Voz masculina brasileira, grave e baixa, misteriosa e séria, pausas dramáticas, clima de suspense."},
    {"name": "Professora calma", "instruct": "Voz feminina brasileira, adulta, calma, clara e acolhedora, ritmo pausado de explicação didática."},
    {"name": "Gamer empolgado", "instruct": "Voz masculina brasileira, jovem, muito empolgada e enérgica, fala rápido, tom de streamer de jogos."},
    {"name": "Locutor comercial", "instruct": "Voz masculina brasileira, potente e confiante, timbre de locutor de rádio e comercial de TV, articulação impecável."},
]
# amostra que vira a referência da voz: frases naturais com "ti/di/te/de" (onde o sotaque brasileiro aparece: "tchi/dji")
DESIGN_SAMPLE = ("Oi, tudo bem? Hoje eu vou te contar uma história que parece mentira, mas é verdade. "
                 "De dia, ninguém percebia nada de diferente... mas de noite, tudo mudava.")
# vozes brasileiras de base (Kokoro, Apache 2.0, pronúncia pt-BR garantida): o Qwen clona e deixa natural
BR_BASES = [
    {"key": "pm_alex", "name": "Brasileiro (masculina)", "gender": "masculina"},
    {"key": "pm_santa", "name": "Brasileiro grave (masculina)", "gender": "masculina"},
    {"key": "pf_dora", "name": "Brasileira (feminina)", "gender": "feminina"},
]
CANDIDATES = 3          # quantas opções a pessoa escuta antes de escolher
MAX_TRIES = 8           # tentativas para achar opções com o gênero pedido


def pitch(path):
    """Tom médio da voz (Hz). Masculina ~85–155, feminina ~165–260."""
    raw = subprocess.run([config.FFMPEG, "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True).stdout
    import numpy as np
    a = np.frombuffer(raw, np.float32)
    sr, hop, win, out = 16000, 160, 640, []
    for i in range(0, len(a) - win, hop):
        x = a[i:i + win]
        if np.sqrt((x ** 2).mean()) < 0.02:
            continue
        x = x - x.mean()
        c = np.correlate(x, x, "full")[win - 1:]
        lo, hi = sr // 400, sr // 60
        k = lo + int(np.argmax(c[lo:hi]))
        if c[k] > 0.45 * c[0]:
            out.append(sr / k)
    return float(np.median(out)) if out else 0.0


def gender_of(hz):
    return "masculina" if 0 < hz < 160 else "feminina" if hz >= 165 else "?"


def structure(desc):
    """Transforma a descrição (em português) numa descrição em inglês estruturada, como o modelo de voz entende.
    Devolve (instrução em inglês, gênero pedido ou None)."""
    low = desc.lower()
    g = ("masculina" if re.search(r"\b(mascul\w*|homem|rapaz|garoto|senhor|menino|narrador|locutor|apresentador)\b", low)
         and not re.search(r"\b(femin\w*|mulher|moça|garota|senhora|menina|narradora|locutora|apresentadora)\b", low)
         else "feminina" if re.search(r"\b(femin\w*|mulher|moça|garota|senhora|menina|narradora|locutora|apresentadora)\b", low)
         else None)
    try:
        from . import ai
        out = ai.parse_json(ai.ask_claude(
            "Converta a descrição de voz abaixo (em português) para uma descrição em INGLÊS para um modelo de "
            "voice design (Qwen3-TTS). Formato obrigatório, uma linha por item: 'Gender: ... Age: ... Pitch: ... "
            "Language and accent: Brazilian Portuguese (pt-BR) from <cidade/região do Brasil citada, ou São Paulo> ... "
            "Timbre: ... Tone and emotion: ... Pace: ... Style: ...'. Nunca use sotaque de Portugal. "
            "Responda JSON: {\"gender\": \"male\"|\"female\"|null, \"instruct\": \"...\"}\n\nDESCRIÇÃO: " + desc,
            "sonnet", timeout=120))
        ins = (out.get("instruct") or "").strip()
        g = {"male": "masculina", "female": "feminina"}.get(out.get("gender"), g)
        if len(ins) > 20:
            return ins, g
    except Exception:
        traceback.print_exc()
    gen = {"masculina": "Gender: male. Pitch: low, masculine. ", "feminina": "Gender: female. "}.get(g, "")
    return (gen + "Language and accent: Brazilian Portuguese (pt-BR) from São Paulo, Brazil (never European Portuguese). "
            "Description (in Portuguese): " + desc), g


# ---------- processo do modelo ----------
class _Worker:
    def __init__(self):
        self.p = None
        self.lock = threading.Lock()

    def _start(self):
        if not PY.exists():
            raise RuntimeError("a voz por IA não está instalada: rode ./setup.sh")
        self.p = subprocess.Popen([str(PY), str(WORKER)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, bufsize=1)
        line = self.p.stdout.readline()
        if not line or not json.loads(line).get("ready"):
            raise RuntimeError("o motor de voz não abriu")

    def call(self, req, on_progress=None):
        with self.lock:
            if self.p is None or self.p.poll() is not None:
                self._start()
            req = dict(req, id=uuid.uuid4().hex[:8])
            self.p.stdin.write(json.dumps(req, ensure_ascii=False) + "\n")
            self.p.stdin.flush()
            while True:
                line = self.p.stdout.readline()
                if not line:
                    self.p = None
                    raise RuntimeError("o motor de voz fechou no meio (memória cheia?)")
                msg = json.loads(line)
                if msg.get("id") != req["id"]:
                    continue
                if "progress" in msg:
                    on_progress and on_progress(msg["progress"])
                    continue
                if not msg.get("ok"):
                    raise RuntimeError(msg.get("error") or "erro na voz")
                return msg


W = _Worker()


# ---------- arquivos ----------
def _read(p, default):
    try:
        return json.loads(p.read_text())
    except Exception:
        return default


def voices():
    out = []
    for m in sorted(VOICES.glob("*/meta.json"), key=lambda x: x.stat().st_mtime):
        v = _read(m, None)
        if v:
            out.append(v)
    return out


def voice(vid):
    if not re.fullmatch(r"v_[0-9a-f]+", vid or ""):
        raise KeyError(vid)
    v = _read(VOICES / vid / "meta.json", None)
    if not v:
        raise KeyError(vid)
    return v


def _save_voice(v):
    (VOICES / v["id"]).mkdir(parents=True, exist_ok=True)
    (VOICES / v["id"] / "meta.json").write_text(json.dumps(v, ensure_ascii=False, indent=1))


def update_voice(vid, body):
    with LOCK:
        v = voice(vid)
        for k in ("name", "tags"):
            if k in body:
                v[k] = body[k]
        _save_voice(v)
        return v


def delete_voice(vid):
    voice(vid)
    shutil.rmtree(VOICES / vid, ignore_errors=True)


JOBS = DIR / "jobs.json"


def jobs():
    return _read(JOBS, [])


def _save_jobs(js):
    JOBS.write_text(json.dumps(js[-300:], ensure_ascii=False))


def job_update(jid, **kw):
    with LOCK:
        js = jobs()
        for j in js:
            if j["id"] == jid:
                j.update(kw)
        _save_jobs(js)


def job(jid):
    return next((j for j in jobs() if j["id"] == jid), None)


def delete_job(jid):
    with LOCK:
        js = jobs()
        j = next((x for x in js if x["id"] == jid), None)
        _save_jobs([x for x in js if x["id"] != jid])
    if j and j.get("file"):
        (OUT / j["file"]).unlink(missing_ok=True)
        (OUT / (Path(j["file"]).stem + ".json")).unlink(missing_ok=True)


# ---------- áudio ----------
def _ff(*args):
    r = subprocess.run([config.FFMPEG, "-v", "error", "-y", *args], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("ffmpeg: " + r.stderr[-300:])


def duration(path):
    r = subprocess.run([config.FFPROBE, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return 0.0


def transcribe(path, lang="pt"):
    """Palavras [{w,s,e}] de um áudio qualquer (usa o whisper do app)."""
    from . import ingest
    tmp = Path(str(path) + ".tx")
    tmp.mkdir(exist_ok=True)
    try:
        _ff("-i", str(path), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(tmp / "audio.wav"))
        subprocess.run([config.WHISPER_BIN, "-m", str(config.WHISPER_MODEL), "-f", str(tmp / "audio.wav"), "-l", lang,
                        "-ojf", "-of", str(tmp / "whisper"), "-t", "8", "-np", "-bs", "1", "-bo", "1"],
                       capture_output=True, check=True)
        words, _ = ingest.parse_whisper(tmp)
        return words
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _norm(s):
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]+", " ", s).split()


PRON = DIR / "pronuncias.json"


def pronunciations():
    """Dicionário do usuário: {"como está escrito": "como deve ser falado"}."""
    return _read(PRON, {})


def save_pronunciations(d):
    clean = {str(k).strip(): str(v).strip() for k, v in (d or {}).items() if str(k).strip() and str(v).strip()}
    PRON.write_text(json.dumps(clean, ensure_ascii=False, indent=1))
    return clean


def accuracy(text, words):
    """0..1: quanto do texto pedido apareceu na fala. Os dois lados passam pelo mesmo conversor (números,
    siglas, símbolos), então "R$ 79,90" lido certo não conta como erro."""
    from . import texto
    a, b = texto.words_for_check(text), texto.words_for_check(" ".join(w["w"] for w in words))
    if not a:
        return 1.0
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def differences(text, words):
    """Onde a fala saiu diferente do texto: [{"want": "pia", "got": "arpia"}] (vazio = 100% igual)."""
    from . import texto
    a, b = texto.words_for_check(text), texto.words_for_check(" ".join(w["w"] for w in words))
    return [{"want": " ".join(a[i1:i2]), "got": " ".join(b[j1:j2])}
            for op, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if op != "equal"]


# ---------- vozes novas ----------
def create_designed(name, instruct, sample=None):
    """Cria uma voz a partir de uma descrição (vai para a fila: leva 1–3 min). A amostra vira a referência."""
    instruct = (instruct or "").strip()
    if len(instruct) < 8:
        raise ValueError("descreva a voz (ex.: voz feminina, jovem, animada)")
    v = {"id": "v_" + uuid.uuid4().hex[:10], "name": (name or "Voz nova").strip()[:60], "kind": "criada",
         "instruct": instruct, "sample": (sample or DESIGN_SAMPLE).strip()[:400], "status": "criando",
         "progress": 0, "created": time.time(), "candidates": []}
    _save_voice(v)
    _q.put(("design", v["id"]))
    return v


def more_candidates(vid):
    """Gera outras opções para a mesma descrição."""
    with LOCK:
        v = voice(vid)
        if v.get("status") == "criando":
            raise ValueError("já está gerando")
        v.update(status="criando", progress=0)
        _save_voice(v)
    _q.put(("design", vid))


def _design(vid):
    """Gera tentativas até ter CANDIDATES opções com o gênero pedido; a pessoa escuta e escolhe."""
    v = voice(vid)
    d = VOICES / vid
    try:
        if not v.get("instruct_en"):
            v["instruct_en"], v["want"] = structure(v["instruct"])
            _save_voice(v)
        ok, tries, old = [], 0, len(v.get("candidates") or [])
        while len(ok) < CANDIDATES and tries < MAX_TRIES:
            tries += 1
            f = d / f"cand{old + tries}.wav"
            W.call({"op": "design", "instruct": v["instruct_en"], "text": v["sample"], "out": str(f)})
            hz = pitch(f)
            c = {"file": f.name, "hz": round(hz), "gender": gender_of(hz)}
            if v.get("want") and c["gender"] != v["want"]:
                f.unlink(missing_ok=True)                 # gênero errado: descarta
            else:
                ok.append(c)
            v["progress"] = min(0.99, max(len(ok) / CANDIDATES, tries / MAX_TRIES))
            v["candidates"] = (v.get("candidates") or [])[:old] + ok
            _save_voice(v)
        if not v["candidates"]:
            raise RuntimeError("o modelo não acertou o gênero pedido em %d tentativas: tente descrever de outro jeito "
                               "ou use uma das vozes brasileiras prontas" % MAX_TRIES)
        v.update(status="escolher", progress=1)
    except Exception as e:
        traceback.print_exc()
        v.update(status="erro", error=str(e)[:300])
    _save_voice(v)


def pick_candidate(vid, file):
    """A opção escolhida vira a referência da voz."""
    with LOCK:
        v = voice(vid)
        c = next((c for c in v.get("candidates") or [] if c["file"] == Path(file).name), None)
        if not c:
            raise ValueError("opção não encontrada")
        d = VOICES / vid
        shutil.copy2(d / c["file"], d / "ref.wav")
        words = transcribe(d / "ref.wav")
        for x in v["candidates"]:
            (d / x["file"]).unlink(missing_ok=True)
        v.update(ref_text=" ".join(w["w"] for w in words) or v["sample"], duration=round(duration(d / "ref.wav"), 1),
                 status="pronta", candidates=[], hz=c["hz"], gender=c["gender"])
        _save_voice(v)
        return v


def create_brazilian(key, name=None):
    """Voz com sotaque brasileiro garantido: o Kokoro (pt-BR) fala a amostra e ela vira a referência do Qwen."""
    base = next((b for b in BR_BASES if b["key"] == key), None)
    if not base:
        raise ValueError("voz base desconhecida")
    vid = "v_" + uuid.uuid4().hex[:10]
    d = VOICES / vid
    d.mkdir(parents=True)
    try:
        W.call({"op": "kokoro", "voice": key, "text": DESIGN_SAMPLE, "out": str(d / "ref.wav")})
    except Exception:
        shutil.rmtree(d, ignore_errors=True)
        raise
    hz = pitch(d / "ref.wav")
    v = {"id": vid, "name": (name or base["name"]).strip()[:60], "kind": "brasileira", "status": "pronta",
         "ref_text": DESIGN_SAMPLE, "created": time.time(), "duration": round(duration(d / "ref.wav"), 1),
         "hz": round(hz), "gender": base["gender"], "instruct": "Sotaque brasileiro garantido (base " + key + ")"}
    _save_voice(v)
    return v


def pick_ref(words, lo=6.0, hi=15.0, gap=1.2):
    """Trecho de referência para clonar: frases INTEIRAS (começa depois de um ponto e termina num ponto).
    Se a referência termina no meio da frase ("…e o mar"), o modelo continua a partir dela e o fim vaza
    para o começo da fala ("Pia" saía "arpia"). Prefere 8–13 s, sem pausa longa no meio."""
    end_s = lambda w: w["w"].rstrip().endswith((".", "!", "?", "…"))
    end_c = lambda w: w["w"].rstrip().endswith((".", "!", "?", "…", ",", ";", ":"))
    starts = [0] + [i + 1 for i, w in enumerate(words[:-1]) if end_s(w)]
    for ok_end in (end_s, end_c):
        best = None
        for i in starts:
            for k in range(i, len(words)):
                if k > i and words[k]["s"] - words[k - 1]["e"] > gap:
                    break
                d = words[k]["e"] - words[i]["s"]
                if d > hi:
                    break
                if d >= lo and ok_end(words[k]):
                    score = abs(d - 10.5)
                    if best is None or score < best[0]:
                        best = (score, i, k)
        if best:
            return words[best[1]:best[2] + 1]
    # sem pontuação nenhuma: o pedaço contínuo mais longo até 15 s (comportamento antigo)
    start, end, picked = words[0]["s"], words[0]["e"], [words[0]]
    for w in words[1:]:
        if w["e"] - start > 14 or w["s"] - end > gap:
            if end - start >= lo:
                break
            start, picked = w["s"], []
        picked.append(w)
        end = w["e"]
    return picked


def create_cloned(name, src: Path, consent: bool):
    """Clona a voz de um áudio/vídeo. Usa até 15 s de fala limpa como referência."""
    if not consent:
        raise ValueError("confirme que a voz é sua ou que você tem autorização da pessoa")
    vid = "v_" + uuid.uuid4().hex[:10]
    d = VOICES / vid
    d.mkdir(parents=True)
    try:
        full = d / "full.wav"
        _ff("-i", str(src), "-vn", "-ac", "1", "-ar", "24000",
            "-af", "highpass=f=70,afftdn=nf=-25,loudnorm=I=-16:TP=-1.5", str(full))
        words = transcribe(full)
        if len(words) < 4:
            raise ValueError("não achei fala nesse áudio (precisa de pelo menos 5 segundos de alguém falando)")
        picked = pick_ref(words)
        start, end = picked[0]["s"], picked[-1]["e"]
        k = words.index(picked[-1])                      # não deixa entrar o começo da palavra seguinte
        nxt = words[k + 1]["s"] - 0.03 if k + 1 < len(words) else end + 0.35
        start, end = max(0, start - 0.1), max(end + 0.05, min(end + 0.35, nxt))
        _ff("-ss", f"{start:.2f}", "-to", f"{end:.2f}", "-i", str(full), "-c:a", "pcm_s16le", str(d / "ref.wav"))
        full.unlink(missing_ok=True)
    except Exception:
        shutil.rmtree(d, ignore_errors=True)
        raise
    v = {"id": vid, "name": (name or "Minha voz").strip()[:60], "kind": "clonada", "status": "pronta",
         "ref_text": " ".join(w["w"] for w in picked), "created": time.time(), "duration": round(end - start, 1)}
    hz = pitch(d / "ref.wav")
    v.update(hz=round(hz), gender=gender_of(hz))
    _save_voice(v)
    return v


# ---------- narração ----------
def speak(text, voice_id, speed=1.0, title=None, project=None):
    """Põe uma narração na fila. Devolve o pedido (o arquivo sai em OUT quando ficar pronto)."""
    if voice(voice_id).get("status", "pronta") != "pronta":
        raise ValueError("essa voz ainda não está pronta")
    text = re.sub(r"[ \t]+", " ", text or "").strip()
    if not text:
        raise ValueError("escreva o texto da narração")
    if len(text) > 20000:
        raise ValueError("texto grande demais (máximo 20 mil letras por narração)")
    jid = "n_" + uuid.uuid4().hex[:10]
    j = {"id": jid, "text": text, "voice": voice_id, "speed": float(speed or 1), "status": "na fila", "progress": 0,
         "title": title or text[:60], "created": time.time(), "project": project}
    with LOCK:
        js = jobs()
        js.append(j)
        _save_jobs(js)
    _q.put(("speak", jid))
    return j


def _run(jid):
    j = job(jid)
    if not j:
        return
    v = voice(j["voice"])
    job_update(jid, status="gerando", progress=0.02)
    raw = OUT / f"{jid}.raw.wav"
    from . import texto
    spoken = texto.normalize(j["text"], pronunciations())        # números, datas, siglas → palavras faladas
    res = W.call({"op": "speak", "text": spoken, "ref_audio": str(VOICES / v["id"] / "ref.wav"), "ref_text": v["ref_text"],
                  "out": str(raw), "check": {"whisper": config.WHISPER_BIN, "model": str(config.WHISPER_MODEL)},
                  "temperature": v.get("temperature") or 0.7},   # 0,7: mais estável (teste: 99,8% de precisão)
                 lambda x: job_update(jid, progress=0.02 + 0.8 * x))
    job_update(jid, retries=res.get("retries", 0), issues=res.get("issues", []))
    job_update(jid, status="finalizando", progress=0.85)
    out = OUT / f"{jid}.wav"
    sp = max(0.5, min(2.0, j.get("speed") or 1))
    af = (f"atempo={sp:.3f}," if abs(sp - 1) > 0.01 else "") + "loudnorm=I=-16:TP=-1.5:LRA=11"
    _ff("-i", str(raw), "-af", af, "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(out))
    raw.unlink(missing_ok=True)
    words = transcribe(out)
    (OUT / f"{jid}.json").write_text(json.dumps(words, ensure_ascii=False))
    job_update(jid, status="pronto", progress=1, file=out.name, duration=duration(out),
               accuracy=round(accuracy(j["text"], words), 3), diff=differences(j["text"], words), done=time.time())


def words_of(jid):
    return _read(OUT / f"{jid}.json", [])


def _loop():
    while True:
        kind, xid = _q.get()
        try:
            _design(xid) if kind == "design" else _run(xid)
        except Exception as e:
            traceback.print_exc()
            if kind == "speak":
                job_update(xid, status="erro", error=str(e)[:300])


def start():
    threading.Thread(target=_loop, daemon=True).start()
    for v in voices():
        if v.get("status") == "criando":
            _q.put(("design", v["id"]))
    for j in jobs():
        if j["status"] in ("na fila", "gerando", "finalizando"):
            _q.put(("speak", j["id"]))
