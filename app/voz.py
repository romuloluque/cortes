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


def accuracy(text, words, wild=()):
    """0..1: quanto do texto pedido apareceu na fala. Os dois lados passam pelo mesmo conversor (números,
    siglas, símbolos), então "R$ 79,90" lido certo não conta como erro."""
    from . import texto
    a, b = texto.words_for_check(text), texto.words_for_check(" ".join(w["w"] for w in words))
    if not a:
        return 1.0
    return sum(len(idx) for op, idx, _, _ in texto.compare_ops(a, b, wild) if op in ("equal", "wild")) / len(a)


def differences(text, words, wild=()):
    """Onde a fala saiu diferente do texto: [{"want": "pia", "got": "arpia"}] (vazio = 100% igual).
    Nomes com pronúncia própria (wild) aceitam qualquer grafia do whisper."""
    from . import texto
    a, b = texto.words_for_check(text), texto.words_for_check(" ".join(w["w"] for w in words))
    return [{"want": " ".join(a[i] for i in idx), "got": " ".join(b[j1:j2])}
            for op, idx, j1, j2 in texto.compare_ops(a, b, wild) if op not in ("equal", "wild")]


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


NOTA_PY = config.ROOT / ".venv-nota" / "bin" / "python"
NOTA = config.ROOT / "app" / "nota.py"
CLONE_TEST = ("Hoje eu vou te contar uma história curiosa. Ninguém esperava o que aconteceu naquela noite, "
              "mas depois disso tudo mudou.")
CLONE_CANDS = 4                                           # trechos testados de verdade (cada um ~15–25 s)


def windows(words, lo=6.0, hi=15.0, gap=1.2):
    """Todos os trechos possíveis de referência: frases inteiras, 6–15 s, sem pausa longa no meio."""
    end_s = lambda w: w["w"].rstrip().endswith((".", "!", "?", "…"))
    starts = [0] + [i + 1 for i, w in enumerate(words[:-1]) if end_s(w)]
    out = []
    for i in starts:                                      # de cada começo de frase, o fim mais perto de ~10,5 s
        best = None
        for k in range(i, len(words)):
            if k > i and words[k]["s"] - words[k - 1]["e"] > gap:
                break
            d = words[k]["e"] - words[i]["s"]
            if d > hi:
                break
            if d >= lo and end_s(words[k]) and (best is None or abs(d - 10.5) < best[0]):
                best = (abs(d - 10.5), k)
        if best:
            out.append((i, best[1]))
    if len(out) > 240:                                    # áudio muito longo: amostra espalhada
        out = out[::len(out) // 240 + 1]
    return out


def _pcm(path, sr=24000):
    import numpy as np
    raw = subprocess.run([config.FFMPEG, "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.float32)


def _pitch_arr(a, sr=24000):
    import numpy as np
    hop, win, out = int(sr * 0.01), int(sr * 0.04), []
    lo, hi = sr // 400, sr // 60
    for i in range(0, len(a) - win, hop * 2):
        x = a[i:i + win]
        if np.sqrt((x ** 2).mean()) < 0.02:
            continue
        x = x - x.mean()
        c = np.correlate(x, x, "full")[win - 1:]
        k = lo + int(np.argmax(c[lo:hi]))
        if c[k] > 0.45 * c[0]:
            out.append(sr / k)
    return np.array(out)


def audio_check(a, sr, s, e):
    """Medidas rápidas do som de um trecho (sem IA): ruído de fundo, estouro e tom médio."""
    import numpy as np
    x = a[int(s * sr):int(e * sr)]
    fr = int(sr * 0.02)
    rms = np.sqrt((x[:len(x) // fr * fr].reshape(-1, fr) ** 2).mean(1) + 1e-12)
    snr = 20 * np.log10(np.percentile(rms, 90) / max(np.percentile(rms, 10), 1e-5))
    f0 = _pitch_arr(x, sr)
    return {"snr": round(float(snr), 1), "clip": round(float((np.abs(x) > 0.985).mean()), 5),
            "f0": float(np.median(f0)) if len(f0) else 0.0}


def rank_quick(cands):
    """Nota rápida: som limpo, sem estouro e no tom da voz principal (tom muito diferente da mediana dos trechos
    = provavelmente outra pessoa falando)."""
    import numpy as np
    f0s = [c["f0"] for c in cands if c["f0"]]
    f0_main = float(np.median(f0s)) if f0s else 0.0
    for c in cands:
        dev = abs(12 * np.log2(c["f0"] / f0_main)) if c["f0"] and f0_main else 6.0
        c["semitons"] = round(float(dev), 2)
        c["score"] = round(min(c["snr"], 45) - 4 * dev - 2000 * c["clip"], 2)
    cands.sort(key=lambda c: -c["score"])


def create_cloned(name, src: Path, consent: bool):
    """Clona a voz de um áudio/vídeo. Vai para a fila (1–2 min): o app testa os melhores trechos do áudio e fica
    com o que gera a voz mais natural e mais parecida com a do arquivo inteiro."""
    if not consent:
        raise ValueError("confirme que a voz é sua ou que você tem autorização da pessoa")
    vid = "v_" + uuid.uuid4().hex[:10]
    d = VOICES / vid
    d.mkdir(parents=True)
    shutil.copy2(src, d / ("src" + (src.suffix[:6] or ".bin")))
    v = {"id": vid, "name": (name or "Minha voz").strip()[:60], "kind": "clonada", "status": "criando",
         "progress": 0.02, "step": "preparando o áudio", "created": time.time()}
    _save_voice(v)
    _q.put(("clone", vid))
    return v


def _clone(vid):
    import numpy as np
    v = voice(vid)
    d = VOICES / vid

    def step(txt, prog):
        v.update(step=txt, progress=prog)
        _save_voice(v)
    try:
        src = next(d.glob("src.*"))
        full = d / "full.wav"
        _ff("-i", str(src), "-vn", "-ac", "1", "-ar", "24000",
            "-af", "highpass=f=70,afftdn=nf=-25,loudnorm=I=-16:TP=-1.5", str(full))
        step("ouvindo o áudio inteiro", 0.06)
        words = transcribe(full)
        if len(words) < 4:
            raise ValueError("não achei fala nesse áudio (precisa de pelo menos 5 segundos de alguém falando)")
        a, sr = _pcm(full), 24000

        def bounds(i, k):
            s0, e0 = words[i]["s"], words[k]["e"]
            nxt = words[k + 1]["s"] - 0.03 if k + 1 < len(words) else e0 + 0.35
            return max(0, s0 - 0.1), max(e0 + 0.05, min(e0 + 0.35, nxt))

        # 1) nota rápida do som de todos os trechos possíveis; fica com os melhores que não se sobrepõem
        cands = []
        for i, k in windows(words):
            s0, e0 = bounds(i, k)
            c = audio_check(a, sr, s0, e0)
            c.update(i=i, k=k, s=round(s0, 2), e=round(e0, 2))
            cands.append(c)
        if not cands:                                     # áudio sem pontuação/curto: comportamento antigo
            picked = pick_ref(words)
            i, k = words.index(picked[0]), words.index(picked[-1])
            s0, e0 = bounds(i, k)
            cands = [dict(audio_check(a, sr, s0, e0), i=i, k=k, s=round(s0, 2), e=round(e0, 2))]
        rank_quick(cands)
        top = []
        for c in cands:
            if all(c["e"] <= t["s"] or c["s"] >= t["e"] for t in top):
                top.append(c)
            if len(top) == CLONE_CANDS:
                break
        for n, c in enumerate(top):
            c["file"] = f"try{n + 1}.wav"
            c["text"] = " ".join(w["w"] for w in words[c["i"]:c["k"] + 1])
            _ff("-ss", f"{c['s']:.2f}", "-to", f"{c['e']:.2f}", "-i", str(full), "-c:a", "pcm_s16le", str(d / c["file"]))

        # 2) voz do arquivo inteiro: pedaços de ~8 s espalhados (até 10) para comparar a semelhança
        target, t0 = [], None
        segs = []
        for w in words:
            t0 = w["s"] if t0 is None else t0
            if w["e"] - t0 >= 8:
                segs.append((t0, w["e"])); t0 = None
        segs = segs or [(words[0]["s"], words[-1]["e"])]
        for n, (s0, e0) in enumerate(segs[::max(1, len(segs) // 10)][:10]):
            f = d / f"tgt{n}.wav"
            _ff("-ss", f"{s0:.2f}", "-to", f"{e0:.2f}", "-i", str(full), "-c:a", "pcm_s16le", str(f))
            target.append(str(f))

        # 3) testa de verdade: gera a mesma frase com cada trecho e mede acerto, semelhança e naturalidade
        if len(top) > 1:
            step(f"testando {len(top)} trechos do áudio", 0.15)
            res = W.call({"op": "clone_test", "text": CLONE_TEST, "target": target,
                          "check": {"whisper": config.WHISPER_BIN, "model": str(config.WHISPER_MODEL)},
                          "refs": [{"audio": str(d / c["file"]), "text": c["text"], "out": str(d / ("test-" + c["file"]))}
                                   for c in top]},
                         lambda x: step(f"testando {len(top)} trechos do áudio", 0.15 + 0.7 * x))["results"]
            for c, r in zip(top, res):
                c.update(r)
            step("dando nota de naturalidade", 0.88)
            mos = naturalness([str(d / ("test-" + c["file"])) for c in top])
            for c in top:
                c["mos"] = mos.get(str(d / ("test-" + c["file"])))
            top_sim = max(c["sim"] for c in top)
            for c in top:
                # naturalidade (1..5 → 0..1) menos o quanto a voz se afasta da mais parecida, em escala ABSOLUTA
                # (0,01 de semelhança a menos ≈ 0,2 ponto de naturalidade). Normalizar pela faixa entre os candidatos
                # transformava diferenças de 0,001 (ruído) em 0..1 e decidia sozinho. Fala errada pesa muito.
                nat = ((c["mos"] if c["mos"] is not None else 3) - 1) / 4
                noise = max(0.0, 30 - c["snr"]) * 0.01           # referência com ruído de fundo: risco de clonar o ruído
                c["final"] = round((nat - 5 * (top_sim - c["sim"]) - noise) * min(1, c["acc"]) ** 3, 4)
            best = max(top, key=lambda c: c["final"])
        else:
            best = top[0]
        shutil.copy2(d / best["file"], d / "ref.wav")
        v.update(status="pronta", progress=1, step=None, ref_text=best["text"], duration=round(best["e"] - best["s"], 1),
                 ref_pick={"tested": len(top), "chosen": best["file"],
                           "trechos": [{k: c.get(k) for k in ("s", "e", "text", "snr", "semitons", "acc", "heard", "sim",
                                                              "mos", "final", "file")} for c in top]})
        hz = pitch(d / "ref.wav")
        v.update(hz=round(hz), gender=gender_of(hz))
    except Exception as e:
        traceback.print_exc()
        v.update(status="erro", error=str(e)[:300])
    finally:
        for f in list(d.glob("tgt*.wav")) + list(d.glob("src.*")) + [d / "full.wav"]:
            f.unlink(missing_ok=True)
    _save_voice(v)


def naturalness(files):
    """Nota UTMOS (1–5) de cada arquivo; {} se o ambiente .venv-nota não estiver instalado."""
    if not NOTA_PY.exists() or not files:
        return {}
    try:
        r = subprocess.run([str(NOTA_PY), str(NOTA), *files], capture_output=True, text=True, timeout=600)
        return json.loads(r.stdout.strip().splitlines()[-1])
    except Exception:
        traceback.print_exc()
        return {}


# ---------- narração ----------
def speak(text, voice_id, speed=1.0, title=None, project=None, opts=None):
    """Põe uma narração na fila. Devolve o pedido (o arquivo sai em OUT quando ficar pronto)."""
    if voice(voice_id).get("status", "pronta") != "pronta":
        raise ValueError("essa voz ainda não está pronta")
    text = re.sub(r"[ \t]+", " ", text or "").strip()
    if not text:
        raise ValueError("escreva o texto da narração")
    if len(text) > 20000:
        raise ValueError("texto grande demais (máximo 20 mil letras por narração)")
    from . import comandos
    if not comandos.parse(text)["written"].strip():            # erro de comando aparece na hora, não na fila
        raise ValueError("só há comandos no texto: escreva o que a voz vai falar")
    jid = "n_" + uuid.uuid4().hex[:10]
    j = {"id": jid, "text": text, "voice": voice_id, "speed": float(speed or 1), "status": "na fila", "progress": 0,
         "title": title or comandos.plain(text)[:60], "created": time.time(), "project": project}
    opts = {k: v for k, v in (opts or {}).items() if k in ("limit", "tones", "temperature", "tonica", "natural", "takes")}   # testes A/B
    if opts:
        j["opts"] = opts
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
    from . import comandos, texto
    o = j.get("opts") or {}
    src = j["text"] if o.get("natural") is False else comandos.natural(j["text"])   # pausa curta → "…"
    cmd = comandos.parse(src)                                     # [pausa 2], [devagar]…, palavra{pronúncia}
    P = pronunciations()
    segs = [sg if "pause" in sg else dict(sg, text=texto.normalize(sg["text"], P if o.get("tonica", True) else None, o.get("tonica", True)))
            for sg in cmd["segments"]]
    if o.get("tones") is not True:                    # teste A/B 2026-12-01: o usuário escolheu SEM mexer na melodia
        segs = [{k: v for k, v in sg.items() if k != "tone"} for sg in segs]   # ([question] continua pondo "?")                            # números, datas, siglas → palavras faladas
    # nomes com pronúncia própria: o whisper escreve do jeito dele ("Tônhi" → "Tony"), então a conferência aceita
    prons = [p for sg in cmd["segments"] for p in sg.get("prons", [])]
    prons += [(v, k) for k, v in P.items() if k.strip() and re.search(r"(?<!\w)" + re.escape(k.strip()) + r"(?!\w)",
                                                                      cmd["written"], re.I)]
    wild_said = [texto.normalize(s, P) for s, _ in prons]
    wild_written = [w for _, w in prons]
    res = W.call({"op": "speak", "segments": [{"pause": sg["pause"]} if "pause" in sg else {"text": sg["text"]}
                                               for sg in segs], "wild": wild_said, "ref_audio": str(VOICES / v["id"] / "ref.wav"), "ref_text": v["ref_text"],
                  "out": str(raw), "check": {"whisper": config.WHISPER_BIN, "model": str(config.WHISPER_MODEL)},
                  # padrão escolhido no teste A/B (2026-12-01, versão D): trechos de até 250 letras (menos emendas,
                  # entonação mais ligada) e temperatura 0,5 (fala estável, para documentário sério)
                  "temperature": o.get("temperature") or v.get("temperature") or 0.6,
                  "limit": int(o.get("limit") or 250),
                  # 2026-12-02: 4 versões de cada trecho, fica a de melodia de narrador (começa alta e desce, sem
                  # saltos) entre as que acertaram o texto — o usuário aprovou ("melhorou") contra o ElevenLabs
                  "takes": int(o.get("takes") or 4)},
                 lambda x: job_update(jid, progress=0.02 + 0.8 * x))
    job_update(jid, retries=res.get("retries", 0), issues=res.get("issues", []))
    job_update(jid, status="finalizando", progress=0.85)
    out = OUT / f"{jid}.wav"
    finish_audio(raw, out, segs, res.get("regions") or [], max(0.5, min(2.0, j.get("speed") or 1)))
    raw.unlink(missing_ok=True)
    words = transcribe(out)
    (OUT / f"{jid}.json").write_text(json.dumps(words, ensure_ascii=False))
    job_update(jid, status="pronto", progress=1, file=out.name, duration=duration(out),
               accuracy=round(accuracy(cmd["written"], words, wild_written + wild_said), 3),
               diff=differences(cmd["written"], words, wild_written + wild_said), done=time.time())


def _tempo(x):
    """atempo aceita 0,5–2 por filtro: encadeia quando passa disso."""
    out = []
    while x > 2.0:
        out.append("atempo=2"); x /= 2
    while x < 0.5:
        out.append("atempo=0.5"); x /= 0.5
    if abs(x - 1) > 0.005:
        out.append(f"atempo={x:.4f}")
    return out


# Entonação dos comandos [serious] [calm] [curious] [question]. O Qwen3 Base não aceita instrução de emoção, então a
# melodia é mexida depois, só no trecho marcado: altura (semitons), quanto a voz sobe e desce em volta da média
# (faixa), o movimento do fim da frase (sobe na pergunta, cai no sério) e um pouco de andamento/volume.
TONES = {
    # sério/calmo NÃO achatam a melodia (range ~1): com 0,6–0,7 uma narração inteira em [serious] ficou robótica
    # (variação 3,5 semitons contra 4,4–5 das naturais, 2026-11-30)
    # Cada passada do praat tira naturalidade (UTMOS −0,1 só de reprocessar, −0,3 com mudança; 2026-12-01), então
    # a melodia SÓ é mexida no fim da última frase do trecho (janela END_S); o resto do áudio fica intocado.
    # Sério/calmo não mudam altura nem faixa (shift 0, range 1): ficaram robóticos numa narração inteira.
    "serio":    {"shift": 0.0, "range": 1.0, "end": -1.0, "flat": 0.0, "tempo": 0.98, "gain": 0.0},
    "calmo":    {"shift": 0.0, "range": 1.0, "end": 0.0, "flat": 0.0, "tempo": 0.95, "gain": -1.5},
    "curioso":  {"shift": 0.0, "range": 1.0, "end": 2.5, "flat": 0.6, "tempo": 1.02, "gain": 0.0},
    "pergunta": {"shift": 0.0, "range": 1.0, "end": 4.0, "flat": 0.95, "tempo": 1.0, "gain": 0.0},
}
END_S = 0.45      # duração do movimento no fim da frase; "flat" desfaz a queda de frase afirmativa antes de subir


def apply_tones(path, segs, regions):
    """Muda a melodia (praat, overlap-add) só nos trechos com entonação e cola de volta com 15 ms de transição."""
    todo = [(r["s"], r["e"], TONES[segs[r["seg"]]["tone"]]) for r in regions
            if r["kind"] == "speech" and r["seg"] < len(segs) and segs[r["seg"]].get("tone") in TONES]
    todo = [x for x in todo if x[2]["end"] or x[2]["flat"] or x[2]["shift"] or x[2]["range"] != 1]
    if not todo:
        return
    import numpy as np
    import parselmouth
    from parselmouth.praat import call
    snd = parselmouth.Sound(str(path))
    sr, x = snd.sampling_frequency, snd.values[0].copy()
    manip = call(snd, "To Manipulation", 0.01, 60, 400)
    tier = call(manip, "Extract pitch tier")
    pts = [(call(tier, "Get time from index", i), call(tier, "Get value at index", i))
           for i in range(1, int(call(tier, "Get number of points")) + 1)]
    st = lambda f: 12 * np.log2(f / 100.0)
    hz = lambda v: 100.0 * 2 ** (v / 12)
    new, win = dict(pts), []
    for s0, e0, T in todo:
        inside = [(t, f) for t, f in pts if s0 <= t <= e0]
        if not inside:
            continue
        med = float(np.median([st(f) for _, f in inside]))
        runs, cur = [], [inside[0][0]]                            # trechos seguidos com voz (buraco < 40 ms)
        for (t0, _), (t1, _) in zip(inside, inside[1:]):
            if t1 - t0 > 0.04:
                runs.append((cur[0], t0)); cur = [t1]
        runs.append((cur[0], inside[-1][0]))
        voiced = [r for r in runs if r[1] - r[0] >= 0.1]          # ignora respiração/ruído com "voz" de 1–9 quadros
        if not voiced:
            continue
        t_last = voiced[-1][1]                                    # fim da última sílaba de verdade
        win.append((t_last - END_S - 0.08, t_last + 0.12))       # só esse pedaço é trocado pelo reprocessado
        mv = lambda f: med + (st(f) - med) * T["range"] + T["shift"]
        before = [f for t, f in inside if t <= t_last - END_S] or [inside[0][1]]
        v0 = mv(before[-1])                                       # altura onde começa o fim da frase
        for t, f in inside:
            if t > t_last:
                continue
            v = mv(f)
            k = min(1.0, (t - (t_last - END_S)) / END_S)
            if k > 0:
                v = v0 + (v - v0) * (1 - T["flat"] * min(1.0, 3 * k)) + T["end"] * k ** 1.2
            new[t] = hz(v)
    nt = call("Create PitchTier", "tom", snd.xmin, snd.xmax)
    for t, f in sorted(new.items()):
        call(nt, "Add point", t, f)
    call([nt, manip], "Replace pitch tier")
    y = call(manip, "Get resynthesis (overlap-add)").values[0]
    y = np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)]
    fade = int(0.015 * sr)
    for s0, e0 in win:
        a, b = max(0, int(s0 * sr)), min(len(x), int(e0 * sr))
        if b - a < 2 * fade:
            continue
        w = np.ones(b - a)
        w[:fade], w[-fade:] = np.linspace(0, 1, fade), np.linspace(1, 0, fade)
        x[a:b] = x[a:b] * (1 - w) + y[a:b] * w
    parselmouth.Sound(np.clip(x, -1, 1), sr).save(str(path), "WAV")


def finish_audio(raw, out, segs, regions, speed):
    """Volume por igual (loudnorm) e depois velocidade/volume de cada trecho marcado nos comandos.
    Pausas de [pausa N] ficam com a duração exata (a velocidade geral não encolhe o silêncio pedido)."""
    plan = []
    for r in regions:
        sg = segs[r["seg"]] if r["seg"] < len(segs) else {}
        T = TONES.get(sg.get("tone"), {})
        tempo = 1.0 if r["kind"] == "pause" else speed * sg.get("speed", 1.0) * T.get("tempo", 1.0)
        gain = 0.0 if r["kind"] == "pause" else sg.get("gain", 0.0) + T.get("gain", 0.0)
        if plan and abs(plan[-1][2] - tempo) < 1e-3 and plan[-1][3] == gain:
            plan[-1][1] = r["e"]
        else:
            plan.append([r["s"], r["e"], tempo, gain])
    norm = Path(str(out) + ".norm.wav")
    _ff("-i", str(raw), "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", str(norm))
    try:
        apply_tones(norm, segs, regions)
        if len(plan) <= 1:
            af = ",".join(_tempo(plan[0][2] if plan else speed) + ([f"volume={plan[0][3]}dB"] if plan and plan[0][3] else []))
            _ff("-i", str(norm), *(["-af", af] if af else []), "-c:a", "pcm_s16le", str(out))
            return
        plan[-1][1] = 1e9                                        # o último vai até o fim do arquivo
        fc = [f"[0:a]asplit={len(plan)}" + "".join(f"[i{n}]" for n in range(len(plan)))]
        for n, (s0, e0, tempo, gain) in enumerate(plan):
            f = [f"atrim=start={s0:.4f}" + (f":end={e0:.4f}" if e0 < 1e8 else ""), "asetpts=PTS-STARTPTS"] + _tempo(tempo)
            if gain:
                f.append(f"volume={gain}dB")
            fc.append(f"[i{n}]" + ",".join(f) + f"[o{n}]")
        fc.append("".join(f"[o{n}]" for n in range(len(plan))) + f"concat=n={len(plan)}:v=0:a=1,alimiter=limit=0.95[a]")
        _ff("-i", str(norm), "-filter_complex", ";".join(fc), "-map", "[a]", "-c:a", "pcm_s16le", str(out))
    finally:
        norm.unlink(missing_ok=True)


def words_of(jid):
    return _read(OUT / f"{jid}.json", [])


def _loop():
    while True:
        kind, xid = _q.get()
        try:
            {"design": _design, "clone": _clone}.get(kind, _run)(xid)
        except Exception as e:
            traceback.print_exc()
            if kind == "speak":
                job_update(xid, status="erro", error=str(e)[:300])


def start():
    threading.Thread(target=_loop, daemon=True).start()
    for v in voices():
        if v.get("status") == "criando":
            _q.put(("clone" if v.get("kind") == "clonada" else "design", v["id"]))
    for j in jobs():
        if j["status"] in ("na fila", "gerando", "finalizando"):
            _q.put(("speak", j["id"]))
