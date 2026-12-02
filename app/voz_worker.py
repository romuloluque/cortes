"""Processo de voz (roda no .venv-voz com MLX). Mantém o modelo carregado entre pedidos.

Protocolo: uma linha JSON por pedido no stdin; respostas JSON por linha no stdout.
  {"id": "...", "op": "design", "instruct": "...", "text": "...", "out": "x.wav"}
  {"id": "...", "op": "speak", "text": "...", "ref_audio": "r.wav", "ref_text": "...", "out": "x.wav", "speed": 1.0}
Respostas: {"id", "progress": 0..1} durante; {"id", "ok": true, "duration": s} ou {"id", "ok": false, "error": "..."} no fim.
Fecha sozinho depois de IDLE segundos sem pedidos (libera a memória do Mac).
"""
import json
import os
import re
import select
import sys
import time
import traceback

import numpy as np
import soundfile as sf

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))   # para importar app.texto

IDLE = int(os.environ.get("VOZ_IDLE", "600"))
MODELS = {
    "base": os.environ.get("VOZ_MODEL_BASE", "mlx-community/Qwen3-TTS-12Hz-1.7B-Base-8bit"),
    "design": os.environ.get("VOZ_MODEL_DESIGN", "mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-bf16"),
    "kokoro": "mlx-community/Kokoro-82M-bf16",     # vozes brasileiras (pronúncia pt-BR pelo espeak): viram referência
}
_loaded = {"kind": None, "model": None}
_real_stdout = sys.stdout
sys.stdout = sys.stderr            # bibliotecas que imprimem não quebram o protocolo


def send(obj):
    _real_stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    _real_stdout.flush()


def model(kind):
    if _loaded["kind"] != kind:
        _loaded["model"] = None                        # um modelo por vez: o Mac tem pouca memória
        import gc
        gc.collect()
        from mlx_audio.tts.utils import load_model
        import mlx.core as mx
        mx.clear_cache()
        mx.set_cache_limit(1 << 30)                    # o cache do MLX crescia a cada geração até encher a memória (swap)
        _loaded["model"] = load_model(MODELS[kind])
        _loaded["kind"] = kind
    return _loaded["model"]


def _pause(chunk):
    """Silêncio ACRESCENTADO depois do trecho (a cauda de 0,15 s do trim já fica). Medido no narrador do ElevenLabs
    (2026-12-02): depois de ponto ~0,27–0,33 s no total, reticências ~0,35, pergunta ~0,3, parágrafo ~0,66. Antes
    somava ~0,5 s em todo ponto e a narração saía picada (34 blocos contra 22 do ElevenLabs na mesma história)."""
    c = chunk.rstrip("\"'”) ")
    if c.endswith(("...", "…")):
        return 0.22
    if c[-1:] in "?!":
        return 0.16
    if c[-1:] == ".":
        return 0.12
    if c[-1:] in ";:":
        return 0.10
    if c[-1:] == ",":
        return 0.04
    return 0.03


def split_text(text, limit=120):
    """Divide em frases (e frases longas em vírgulas). Testado: trechos de até ~120 letras soam mais naturais e
    mantêm o timbre (nota 4,07 e semelhança 0,956) que trechos grandes (texto inteiro de uma vez: 3,59 e 0,859).
    Devolve [(trecho, pausa_depois_em_s)]."""
    out = []
    for para in [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]:
        sents = re.findall(r"[^.!?…]+[.!?…]+[\"'”)]*|[^.!?…]+$", para.replace("\n", " "))
        sents = [s.strip() for s in sents if s.strip()]
        buf = ""
        for s in sents:
            parts = [s] if len(s) <= limit else re.split(r"(?<=[,;:])\s+", s)
            for p in parts:
                if buf and len(buf) + 1 + len(p) > limit:
                    out.append([buf, _pause(buf)]); buf = p
                else:
                    buf = (buf + " " + p).strip()
        if buf:
            out.append([buf, _pause(buf)])
        if out:
            out[-1][1] = max(out[-1][1], 0.45)         # entre parágrafos (~0,66 s com a cauda, como o narrador de referência)
    if out:
        out[-1][1] = 0.0
    return out


def gen(m, chunk, **kw):
    import mlx.core as mx
    r = list(m.generate(text=chunk, **kw)) if "instruct" not in kw else list(m.generate_voice_design(text=chunk, **kw))
    out = np.concatenate([np.array(x.audio, dtype=np.float32) for x in r])
    del r
    mx.clear_cache()                                   # devolve a memória de cada geração (senão vai para o swap)
    return out


GOOD = 1.0                                        # só aceita de primeira se o whisper ouviu o texto INTEIRO, palavra por palavra


def trim(a, sr):
    """Tira silêncio sobrando no começo/fim, mantendo a respiração natural."""
    nz = np.nonzero(np.abs(a) > 0.01)[0]
    if not len(nz):
        return a
    a = a[max(0, nz[0] - int(0.03 * sr)): nz[-1] + int(0.15 * sr)].copy()   # 0,15 s: o fim da palavra decai sem cortar
    fade_out(a, sr, 30)
    return a


def fade_out(a, sr, ms=25):
    n = min(len(a), int(sr * ms / 1000))
    if n:
        a[-n:] *= np.linspace(1, 0, n, dtype=np.float32)


def fade(a, sr, ms=8):
    n = min(len(a), int(sr * ms / 1000))
    a[:n] *= np.linspace(0, 1, n, dtype=np.float32)


def quality(a, sr, text, chk):
    """0..1: quanto o whisper ouviu do texto, com penalidade se a duração for absurda
    (fala arrastada, trecho repetido ou palavras engolidas)."""
    import subprocess
    import tempfile
    from difflib import SequenceMatcher
    from app.texto import words_for_check
    with tempfile.NamedTemporaryFile(suffix=".wav") as f:
        sf.write(f.name, a, sr)
        r = subprocess.run([chk["whisper"], "-m", chk["model"], "-f", f.name, "-l", "pt", "-nt", "-np", "-t", "8"],
                           capture_output=True, text=True)
    want, got = words_for_check(text), words_for_check(r.stdout)
    sc = SequenceMatcher(None, want, got, autojunk=False).ratio() if want else 1.0
    per = (len(a) / sr) / max(1, len(want))         # segundos por palavra (normal: ~0,25–0,55)
    if per > 0.85 or per < 0.14:
        sc *= 0.8
    return sc, " ".join(r.stdout.split())


BATCH_S = 27.0                                     # o whisper ouve 30 s de uma vez: junta trechos até ~27 s
GAP_S = 0.7                                       # silêncio entre os trechos juntados


def _f0(a, sr, hop=0.01):
    """Altura da voz por quadro (autocorrelação normalizada, 60–300 Hz); 0 = sem voz."""
    import scipy.signal as sg
    x = sg.resample_poly(a.astype(np.float64), 8000, sr); fs = 8000
    w, h = int(0.04 * fs), int(hop * fs); lo, hi = int(fs / 300), int(fs / 60)
    out = []
    for k in range(0, len(x) - w, h):
        f = x[k:k + w] - x[k:k + w].mean(); e = (f ** 2).sum()
        if e < 1e-6:
            out.append(0.0); continue
        c = np.correlate(f, f, "full")[w - 1:] / e
        j = lo + int(np.argmax(c[lo:hi]))
        out.append(fs / j if c[j] > 0.45 else 0.0)
    return np.array(out)


def prosody_score(a, sr):
    """Quanto a melodia do trecho parece de narrador (maior = melhor). Medido no narrador do ElevenLabs
    (2026-12-02): frase começa mais alta e desce (~+2,5 st do início ao fim), faixa ~10 st, poucos saltos.
    Penaliza: começo baixo, frase sem queda ou com queda exagerada, faixa estreita/larga demais, saltos e estalos.
    (Erros de oitava do medidor são corrigidos antes; saltos só contam entre quadros vozeados vizinhos.)"""
    f = _f0(a, sr); v = f > 0
    if v.sum() < 30:
        return -9.0
    med = np.median(f[v]); st = np.where(v, 12 * np.log2(np.maximum(f, 1) / med), np.nan)
    for k in np.nonzero(v)[0]:                         # dobra de oitava: >9 st da mediana local → corrige
        loc = np.nanmedian(st[max(0, k - 15):k + 16])
        while st[k] - loc > 9: st[k] -= 12
        while loc - st[k] > 9: st[k] += 12
    sm = st.copy()
    for k in np.nonzero(v)[0]:
        sm[k] = np.nanmedian(st[max(0, k - 2):k + 3])
    # avalia FRASE por frase (trechos vozeados separados por ≥0,25 s sem voz) e tira a média; o 1º começo pesa mais
    frs, cur, gap = [], [], 0
    for k in range(len(f)):
        if v[k]:
            if gap >= 25 and len(cur) > 30: frs.append(np.array(cur)); cur = []
            cur.append(sm[k]); gap = 0
        else:
            gap += 1
    if len(cur) > 30: frs.append(np.array(cur))
    if not frs:
        return -9.0
    tot = 0.0
    for n, y in enumerate(frs):
        L = len(y); ini, fim = y[:L // 4].mean(), y[-L // 4:].mean()
        faixa = np.percentile(y, 90) - np.percentile(y, 10)
        d = np.abs(np.diff(y)); saltos = (d > 2.5).mean(); estalos = int((d > 6).sum())
        sc = -abs((ini - fim) - 3.0) / 2 - abs(faixa - 9) / 3 - 15 * saltos - 0.7 * estalos + 0.5 * min(ini, 4)
        tot += sc * (1.5 if n == 0 else 1.0)
    return float(tot / (len(frs) + 0.5))


def check_batch(items, sr, chk, wild=()):
    """Confere vários trechos numa chamada só do whisper. items = [(chave, áudio, texto)] → {chave: (nota, ouvido)}.
    O whisper sempre processa uma janela de 30 s (3 s de fala custam o mesmo que 27 s), então juntar trechos corta
    o tempo da conferência. O que foi ouvido é alinhado palavra por palavra com o texto de cada trecho; um erro na
    emenda entre dois trechos reprova os dois (mais seguro)."""
    import subprocess
    import tempfile
    from app.texto import compare_ops, words_for_check
    groups, cur, dur = [], [], 0.0
    for it in items:
        d = len(it[1]) / sr
        if cur and dur + GAP_S + d > BATCH_S:
            groups.append(cur); cur, dur = [], 0.0
        cur.append(it); dur += d + (GAP_S if dur else 0)
    if cur:
        groups.append(cur)
    out = {}
    gap = np.zeros(int(GAP_S * sr), np.float32)
    for g in groups:
        a = np.concatenate([y for it in g for y in (it[1], gap)][:-1])
        with tempfile.NamedTemporaryFile(suffix=".wav") as f:
            sf.write(f.name, a / (float(np.abs(a).max()) or 1) * 0.89, sr)
            r = subprocess.run([chk["whisper"], "-m", chk["model"], "-f", f.name, "-l", "pt", "-nt", "-np", "-t", "8"],
                               capture_output=True, text=True)
        got = words_for_check(r.stdout)
        want, owner = [], []
        for n, it in enumerate(g):
            w = words_for_check(it[2])
            want += w; owner += [n] * len(w)
        ok = [0] * len(g)
        heard = [[] for _ in g]
        bad = set()
        last = 0
        for op, idx, j1, j2 in compare_ops(want, got, wild):
            if op in ("equal", "wild"):                   # "wild": nome com pronúncia própria, grafia livre
                for i in idx:
                    ok[owner[i]] += 1
                heard[owner[idx[0]]].extend(got[j1:j2])
                last = idx[-1]
                continue
            who = {owner[i] for i in idx} or {owner[min(last + 1, len(owner) - 1)], owner[last]}   # palavra a mais: vizinhos
            bad |= who
            heard[min(who)].extend(got[j1:j2])
            last = idx[-1] if idx else last
        for n, it in enumerate(g):
            nw = max(1, sum(1 for o in owner if o == n))
            sc = ok[n] / nw
            if n in bad:
                sc = min(sc, 0.999)
            per = (len(it[1]) / sr) / nw                  # segundos por palavra (normal: ~0,25–0,55)
            if per > 0.85 or per < 0.14:
                sc *= 0.8
            out[it[0]] = (sc, " ".join(heard[n]))
    return out


def dtw_times(a, sr, chk):
    """Instante de cada palavra falada (whisper com DTW, bem mais preciso que os tempos normais). → [(palavra, s)]"""
    import subprocess
    import tempfile
    model = chk["model"]
    dtw = "large.v3.turbo" if "turbo" in model else "large.v3"
    with tempfile.TemporaryDirectory() as d:
        sf.write(f"{d}/a.wav", a, sr)
        r = subprocess.run([chk["whisper"], "-m", model, "-f", f"{d}/a.wav", "-l", "pt", "-ojf", "-of", f"{d}/w",
                            "-t", "8", "-np", "-nfa", "-dtw", dtw], capture_output=True)
        if r.returncode:
            return []
        raw = json.load(open(f"{d}/w.json"))
    out = []
    for seg in raw.get("transcription", []):
        for t in seg.get("tokens", []):
            x = t["text"]
            if x.startswith(("[_", "<|")):
                continue
            if x.startswith(" ") or not out:
                out.append([x.strip(), t.get("t_dtw", -1) / 100])
            else:
                out[-1][0] += x
    return [(w, t) for w, t in out if w and t >= 0]


def _rms10(a, sr):
    fr = int(0.01 * sr)
    n = len(a) // fr
    return np.sqrt((a[:n * fr].reshape(-1, fr) ** 2).mean(1) + 1e-12)


def cut_point(a, sr, t1, t2):
    """Onde abrir um corte entre duas palavras (instantes t1 < t2, do DTW, que erra ~0,2 s): no MAIOR silêncio
    perto da fronteira. A janela vai além de t2 porque o tempo do DTW às vezes cai antes do fim real da palavra,
    e o corte entrava nela ("O no|me"). → (corte_s, silêncio_que_já_existe_s)"""
    r = _rms10(a, sr)
    thr = max(0.002, float(np.abs(a).max()) * 0.006)    # ~ −44 dB do pico: o que soa como silêncio
    t1, t2 = min(t1, t2), max(t1, t2)
    lo, hi = int(max(0, t1) * 100), int((t2 + 0.45) * 100) + 1
    lo, hi = max(0, min(lo, len(r) - 1)), max(1, min(hi, len(r)))
    if hi <= lo:
        return lo / 100, 0.0
    w = r[lo:hi]
    for th in (thr, thr * 2.5, thr * 6):               # silêncio de verdade; senão respiração/ponto mais baixo
        quiet = w < th
        runs, k = [], 0
        while k < len(w):
            if quiet[k]:
                j = k
                while j + 1 < len(w) and quiet[j + 1]:
                    j += 1
                runs.append((j - k + 1, k, j)); k = j + 1
            else:
                k += 1
        runs = [x for x in runs if x[0] >= 4 or th == thr * 6]   # ≥40 ms, menos no último recurso
        if runs:
            n, q0, q1 = max(runs, key=lambda x: (x[0], -abs((lo + x[1]) / 100 - t2)))
            q0 += lo; q1 += lo
            while q0 > 0 and r[q0 - 1] < th:            # estende o silêncio inteiro, mesmo fora da janela
                q0 -= 1
            while q1 < len(r) - 1 and r[q1 + 1] < th:
                q1 += 1
            return (q0 + q1 + 1) / 200, ((q1 + 1 - q0) / 100 if th == thr else 0.0)
    k = lo + int(np.argmin(w))
    return k / 100 + 0.005, 0.0


def handle(req):
    rid, op = req["id"], req["op"]
    if op == "ping":
        return {"id": rid, "ok": True}
    if op == "design":
        m = model("design")
        a = gen(m, req["text"], language=req.get("language", "Portuguese"), instruct=req["instruct"])
        sr = m.sample_rate
    elif op == "kokoro":
        m = model("kokoro")
        a = np.concatenate([np.array(x.audio, dtype=np.float32) for x in
                            m.generate(text=req["text"], voice=req["voice"], lang_code="p", speed=float(req.get("speed", 1)))])
        sr = 24000
    elif op == "speak":
        m = model("base")
        # segmentos vêm dos comandos do texto ([pausa 2], [devagar]…): pausas viram silêncio exato e cada trecho
        # falado devolve onde começa/termina, para o app aplicar velocidade e volume só nele
        segs = req.get("segments") or [{"text": req["text"]}]
        # FALA CONTÍNUA: os comandos ([pausa 2], [devagar]…) não quebram a geração. O texto é falado de uma vez, com a
        # entonação ligada entre as frases, e depois os comandos viram cortes no silêncio entre as palavras certas.
        # (Gerar cada pedaço separado soava robótico: cada frase saía com entonação de frase solta.)
        from app.texto import words_for_check
        seg_text = {si: sg["text"].strip() for si, sg in enumerate(segs) if "pause" not in sg and sg["text"].strip()}
        for si in list(seg_text):                       # pausa no meio da frase: vírgula para a voz fechar a frase ali
            if si + 1 < len(segs) and "pause" in segs[si + 1] and not re.search(r"[.,;:!?…]$", seg_text[si]):
                seg_text[si] += ","                     # (sem ela o corte caía dentro da palavra: "confirma|m")
        if not seg_text:
            raise ValueError("texto vazio")
        full = " ".join(seg_text[si] for si in sorted(seg_text))
        events, nw = [], 0                              # (palavra onde acontece, "pause"/"text", seg, duração)
        for si, sg in enumerate(segs):
            if "pause" in sg:
                events.append((nw, "pause", si, float(sg["pause"])))
            elif si in seg_text:
                events.append((nw, "text", si, 0.0))
                nw += len(words_for_check(seg_text[si]))
        plan = [(0, c, pz) for c, pz in split_text(full, int(req.get("limit") or 120))]
        sr, pieces, retries, issues = m.sample_rate, [], 0, []
        chk = req.get("check")                          # conferência: whisper ouve cada trecho
        tries = int(req.get("tries", 5)) if chk else 1
        kw = dict(ref_audio=req["ref_audio"], ref_text=req["ref_text"], lang_code=req.get("lang", "portuguese"))
        if req.get("temperature"):
            kw["temperature"] = float(req["temperature"])

        takes = max(1, int(req.get("takes") or 1))      # versões por trecho: fica a de melodia mais "de narrador"

        def solve(texts, rounds, prog=None):
            """Gera todos, confere em lote e refaz só os reprovados (até `rounds` vezes). → [(nota, áudio, ouvido)]
            Com takes>1, a 1ª rodada gera várias versões de cada trecho; entre as que acertaram o texto, ganha a de
            melhor melodia (prosody_score)."""
            nonlocal retries
            best, pending = [None] * len(texts), list(range(len(texts)))
            for r in range(rounds):
                made = []
                for i in pending:
                    for t in range(takes if r == 0 else 1):
                        made.append(((i, t), trim(gen(m, texts[i], **kw), sr), texts[i]))
                    prog and prog(r, len(made) // (takes if r == 0 else 1), len(pending))
                res = check_batch(made, sr, chk, req.get("wild") or ()) if chk else {k: (1.0, t) for k, _, t in made}
                for (i, t), a, _ in made:
                    sc, heard = res[(i, t)]
                    pr = prosody_score(a, sr) if takes > 1 else 0.0
                    if best[i] is None or (sc, pr) > (best[i][0], best[i][3]):
                        best[i] = (sc, a, heard, pr)
                pending = [i for i in pending if best[i][0] < GOOD]
                if not pending:
                    break
                retries += len(pending) if r < rounds - 1 else 0
            return [b[:3] for b in best]

        idx = [n for n, (_, c, _) in enumerate(plan) if c is not None]
        texts = [plan[n][1] for n in idx]
        prog = lambda r, k, tot: send({"id": rid, "progress": min(0.97, (k / len(texts)) * 0.85 if r == 0
                                                                     else 0.85 + 0.1 * r / tries)})
        res = solve(texts, tries, prog)
        made = {}
        for n, c, best in zip(idx, texts, res):
            parts = re.split(r"(?<=[,;:])\s+", c)
            if best[0] < GOOD and len(parts) > 1:
                # ainda errado: gera por partes menores (entre vírgulas), que o modelo erra menos
                subs = solve(parts, 3)
                gap = np.zeros(int(0.12 * sr), np.float32)
                joined = np.concatenate([y for b2 in subs for y in (b2[1], gap)][:-1])
                sc = sum(b2[0] * len(x) for b2, x in zip(subs, parts)) / sum(len(x) for x in parts)
                if sc > best[0]:
                    best = (sc, joined, " ".join(b2[2] for b2 in subs))
            if best[0] < GOOD:
                issues.append({"text": c, "heard": best[2], "score": round(best[0], 3)})
            made[n] = best[1]

        pieces = []
        for n, (_, c, pz) in enumerate(plan):
            x = made[n]
            if pieces:                                  # emenda suave (sem estalo entre trechos)
                fade(x, sr)
            pieces += [x, np.zeros(int(pz * sr), np.float32)]
        a = np.concatenate(pieces)
        # onde cada palavra pedida foi falada (só precisa se algum comando cai no meio do texto)
        inner = [e for e in events if 0 < e[0] < nw]
        pos = {}
        if inner:
            from difflib import SequenceMatcher
            want = words_for_check(full)
            got, own = [], []
            dt = dtw_times(a, sr, chk) if chk else []
            for k, (w, _) in enumerate(dt):
                for y in words_for_check(w):
                    got.append(y); own.append(k)
            for op, i1, i2, j1, j2 in SequenceMatcher(None, want, got, autojunk=False).get_opcodes():
                if op in ("equal", "replace"):
                    for i, j in zip(range(i1, i2), range(j1, j1 + min(i2 - i1, j2 - j1))):
                        pos.setdefault(i, dt[own[j]][1])
            known = sorted(pos)                         # palavra sem tempo: interpola pelas vizinhas
            total = len(a) / sr
            for i in range(nw):
                if i not in pos:
                    lo = max([k for k in known if k < i], default=None)
                    hi = min([k for k in known if k > i], default=None)
                    t_lo, i_lo = (pos[lo], lo) if lo is not None else (0.0, -1)
                    t_hi, i_hi = (pos[hi], hi) if hi is not None else (total, nw)
                    pos[i] = t_lo + (t_hi - t_lo) * (i - i_lo) / max(1, i_hi - i_lo)

        def cut_at(b):
            if b <= 0:
                return 0.0, 0.0
            if b >= nw:
                return len(a) / sr, 0.0
            return cut_point(a, sr, pos[b - 1], pos[b])

        out, regions, opos, last, cur = [], [], 0, 0, None
        for b, kind, si, dur in events:
            t, have = cut_at(b)
            i = max(last, int(t * sr))
            if i > last:                                # fala até o corte (pertence ao segmento atual)
                piece = a[last:i].copy()
                if kind == "pause":                     # corte para pausa: esmaece em vez de parar seco
                    fade_out(piece, sr, 25)
                if last > 0:
                    fade(piece, sr, 10)
                out.append(piece)
                regions.append({"seg": cur if cur is not None else si, "kind": "speech", "s": opos, "e": opos + i - last})
                opos += i - last; last = i
            if kind == "pause":                         # completa o silêncio que já existe até a duração pedida
                z = int(max(0.0, dur - have) * sr)
                out.append(np.zeros(z, np.float32))
                regions.append({"seg": si, "kind": "pause", "s": opos, "e": opos + z})
                opos += z
            else:
                cur = si
        if last < len(a):
            piece = a[last:].copy()
            if last > 0:
                fade(piece, sr, 10)
            out.append(piece)
            regions.append({"seg": cur if cur is not None else 0, "kind": "speech", "s": opos, "e": opos + len(a) - last})
        a = np.concatenate(out)
        req["_retries"], req["_issues"] = retries, issues
        req["_regions"] = [{"seg": r["seg"], "kind": r["kind"], "s": r["s"] / sr, "e": r["e"] / sr} for r in regions]
    elif op == "clone_test":
        # testa cada trecho candidato como referência: gera a mesma frase, confere o que foi falado (whisper) e mede
        # a semelhança da voz gerada com a voz do arquivo inteiro (codificador de voz do próprio Qwen3)
        import mlx.core as mx
        m = model("base")

        def emb(path):
            a, r = sf.read(path, dtype="float32")
            e = np.array(m.extract_speaker_embedding(mx.array(a if a.ndim == 1 else a.mean(1)), r)).reshape(-1)
            return e / (np.linalg.norm(e) or 1)
        target = np.mean([emb(f) for f in req["target"]], axis=0)
        target /= np.linalg.norm(target) or 1
        out, chk, n = [], req.get("check"), len(req["refs"])
        for i, ref in enumerate(req["refs"]):
            kw = dict(ref_audio=ref["audio"], ref_text=ref["text"], lang_code="portuguese", temperature=0.7)
            a = trim(gen(m, req["text"], **kw), m.sample_rate)
            sf.write(ref["out"], a / (float(np.abs(a).max()) or 1) * 0.89, m.sample_rate)
            acc, heard = quality(a, m.sample_rate, req["text"], chk) if chk else (1.0, "")
            out.append({"acc": round(acc, 3), "heard": heard, "sim": round(float(emb(ref["out"]) @ target), 4),
                        "ref_sim": round(float(emb(ref["audio"]) @ target), 4)})
            send({"id": rid, "progress": (i + 1) / n})
        return {"id": rid, "ok": True, "results": out}
    else:
        raise ValueError("operação desconhecida: " + op)
    peak = float(np.abs(a).max() or 1)
    a = a / peak * 0.89                                # pico em -1 dB
    sf.write(req["out"], a, sr)
    return {"id": rid, "ok": True, "duration": len(a) / sr, "retries": req.get("_retries", 0), "issues": req.get("_issues", []),
            "regions": req.get("_regions", [])}


def main():
    send({"ready": True})
    last = time.time()
    while True:
        r, _, _ = select.select([sys.stdin], [], [], 5)
        if not r:
            if time.time() - last > IDLE:
                return
            continue
        line = sys.stdin.readline()
        if not line:
            return
        last = time.time()
        try:
            req = json.loads(line)
        except Exception:
            continue
        try:
            send(handle(req))
        except Exception as e:
            traceback.print_exc()
            send({"id": req.get("id"), "ok": False, "error": str(e)[:400]})
        last = time.time()


if __name__ == "__main__":
    main()
