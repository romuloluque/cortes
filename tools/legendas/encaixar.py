"""Encaixa a narração de um capítulo nas legendas gravadas no vídeo.

Para cada legenda: acha as palavras faladas dela (tempos do whisper), corta no ponto mais silencioso entre uma
legenda e a próxima, tira o silêncio das pontas e põe a fala no segundo em que a legenda aparece. Se não couber
até a próxima legenda, acelera só aquele pedaço (até MAX_TEMPO); se ainda não couber, empurra (e avisa).

uso: SRT=legendas.srt python encaixar.py <cap> <inicio_no_video> <alvo_s> <narracao.wav> <palavras.json> <saida.wav>
"""
import json
import subprocess
import sys
from difflib import SequenceMatcher

import numpy as np

sys.path.insert(0, "/Users/romulo/cortes")
from app.texto import words_for_check as W  # noqa: E402

sys.path.insert(0, __import__("os").path.dirname(__file__))
from sync import cues_of  # noqa: E402

SR = 48000
MAX_TEMPO = 1.2
MIN_TEMPO = 0.85
LEAD = 0.0            # a fala começa junto com a legenda
GAP_MIN = 0.10        # silêncio mínimo entre duas falas encaixadas
EARLY, LATE = 0.15, 0.30   # quanto a fala pode começar antes/depois da legenda mantendo o ritmo natural


def load(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def rms_frames(a, hop=0.01, win=0.03):
    h, w = int(SR * hop), int(SR * win)
    n = max(1, (len(a) - w) // h + 1)
    return np.array([np.sqrt((a[i * h:i * h + w] ** 2).mean() + 1e-12) for i in range(n)])


def quietest(a, lo, hi):
    """Instante (s) de menor energia entre lo e hi."""
    lo, hi = max(0.0, lo), min(len(a) / SR, hi)
    if hi - lo < 0.04:
        return (lo + hi) / 2
    seg = a[int(lo * SR):int(hi * SR)]
    r = rms_frames(seg)
    return lo + 0.01 * int(np.argmin(r)) + 0.015


def dtw_words(wav):
    """Palavras com o instante (DTW) de cada uma — bem mais preciso que os tempos normais do whisper.cpp."""
    import os
    import tempfile
    d = tempfile.mkdtemp()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", wav, "-ar", "16000", "-ac", "1", f"{d}/a.wav"], check=True)
    subprocess.run(["whisper-cli", "-m", "/Users/romulo/cortes/models/ggml-large-v3-turbo-q5_0.bin", "-f", f"{d}/a.wav",
                    "-l", "pt", "-ojf", "-of", f"{d}/w", "-t", "8", "-np", "-nfa", "-dtw", "large.v3.turbo"],
                   capture_output=True, check=True)
    raw = json.load(open(f"{d}/w.json"))
    words = []
    for seg in raw["transcription"]:
        for t in seg["tokens"]:
            x = t["text"]
            if x.startswith(("[_", "<|")):
                continue
            if x.startswith(" ") or not words:
                words.append({"w": x.strip(), "t": t["t_dtw"] / 100})
            else:
                words[-1]["w"] += x
    for f in os.listdir(d):
        os.unlink(f"{d}/{f}")
    os.rmdir(d)
    return [w for w in words if w["w"]]


def tempo(x, t):
    if abs(t - 1) < 0.01:
        return x
    p = subprocess.run(["ffmpeg", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        "-af", f"atempo={t:.4f}", "-f", "f32le", "-"], input=x.tobytes(), capture_output=True, check=True)
    return np.frombuffer(p.stdout, np.float32).copy()


def main(cap, start, target, wav, words_json, out):
    a = load(wav)
    words = dtw_words(wav)
    cues = cues_of(start, start + target)
    # palavras ouvidas × palavras de cada legenda
    hflat, hown = [], []
    for k, x in enumerate(words):
        for y in W(x["w"]):
            hflat.append(y); hown.append(k)
    cflat, cown = [], []
    for k, c in enumerate(cues):
        for y in W(c[2]):
            cflat.append(y); cown.append(k)
    first, last = {}, {}
    for op, i1, i2, j1, j2 in SequenceMatcher(None, cflat, hflat, autojunk=False).get_opcodes():
        if op in ("equal", "replace"):            # replace: nomes com grafia diferente ("Tony" × "Toñi")
            for i, j in zip(range(i1, i2), range(j1, j1 + min(i2 - i1, j2 - j1))):
                first.setdefault(cown[i], hown[j]); last[cown[i]] = hown[j]
    missing = [k for k in range(len(cues)) if k not in first]
    # cortes: ponto mais silencioso entre a última palavra de uma legenda e a primeira da seguinte
    known = [k for k in range(len(cues)) if k in first]
    peak = float(np.abs(a).max()) or 1
    thr = max(0.002, peak * 0.006)                     # ~ −44 dB do pico: silêncio de verdade
    groups, cuts = [[known[0]]] if known else [], [0.0]
    for k, k2 in zip(known, known[1:]):
        e, s = words[last[k]]["t"], words[first[k2]]["t"]     # instante da última palavra e da próxima
        lo, hi = (e, s) if s - e >= 0.1 else ((e + s) / 2 - 0.15, (e + s) / 2 + 0.15)
        # maior trecho de silêncio entre as duas palavras (o fechamento de um "t"/"p" dentro da palavra também é
        # silêncio, mas curto; a pausa entre palavras é a mais longa)
        lo2 = max(0.0, lo - 0.05)
        r = rms_frames(a[int(lo2 * SR):int((hi + 0.1) * SR)], hop=0.01, win=0.02)
        runs, i = [], 0
        while i < len(r):
            if r[i] < thr:
                j = i
                while j + 1 < len(r) and r[j + 1] < thr:
                    j += 1
                runs.append((j - i + 1, i, j)); i = j + 1
            else:
                i += 1
        best = max(runs, default=None)
        if best and best[0] >= 6:                       # ≥ 60 ms: dá para cortar sem pegar palavra
            c = lo2 + 0.01 * (best[1] + best[2] + 1) / 2
            cuts.append(c); groups.append([k2])
        else:                                           # fala corrida: não corta, a legenda vai junto
            groups[-1].append(k2)
    cuts.append(len(a) / SR)
    word_t = {k: words[first[k]]["t"] for k in known}
    # núcleo de fala de cada pedaço (sem silêncio nas pontas)
    pieces = []
    for n, g in enumerate(groups):
        k = g[0]
        seg = a[int(cuts[n] * SR):int(cuts[n + 1] * SR)]
        r = rms_frames(seg)
        act = np.nonzero(r > max(0.012, r.max() * 0.06))[0]
        if not len(act):
            continue
        s0 = max(0, int((0.01 * act[0] - 0.04) * SR)); e0 = min(len(seg), int((0.01 * act[-1] + 0.03 + 0.12) * SR))
        pieces.append((k, seg[s0:e0].copy(), cuts[n] + s0 / SR, cuts[n] + e0 / SR, g))
    # encaixe
    outbuf = np.zeros(int((target + 3) * SR), np.float32)
    cursor, report = 0.0, []
    prev_oe = None
    for n, (k, x, os_, oe, g) in enumerate(pieces):
        t0 = cues[k][0] - start + LEAD
        nxt = (cues[pieces[n + 1][0]][0] - start + LEAD) if n + 1 < len(pieces) else target
        # mantém a distância natural para a fala anterior (sem picotar a frase) se isso cair perto da legenda;
        # senão, puxa para o começo da legenda
        natural = cursor + (os_ - prev_oe) if prev_oe is not None else t0
        place = natural if t0 - EARLY <= natural <= t0 + LATE else t0
        place = max(place, cursor + (GAP_MIN if cursor and place != natural else 0))
        prev_oe = oe
        room = nxt - place - GAP_MIN
        dur = len(x) / SR
        tp = 1.0
        if len(g) > 1:                                  # legendas grudadas: andamento que melhor acompanha todas
            ts = np.array([word_t[j] - os_ for j in g]); cs = np.array([cues[j][0] - start for j in g]) - place
            if ts[-1] - ts[0] > 0.3:
                best = min(np.arange(MIN_TEMPO, MAX_TEMPO + 1e-9, 0.01), key=lambda t: float(np.abs(ts / t - cs).max()))
                tp = float(best)
        if dur / tp > room > 0:
            tp = min(MAX_TEMPO, dur / room)
        x = tempo(x, tp)
        f = int(0.005 * SR)
        x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
        i = int(place * SR)
        if i + len(x) > len(outbuf):
            outbuf = np.concatenate([outbuf, np.zeros(i + len(x) - len(outbuf), np.float32)])
        outbuf[i:i + len(x)] += x
        cursor = place + len(x) / SR
        report.append({"cue": k, "legenda": round(cues[k][0] - start, 2), "fala": round(place, 2),
                       "atraso": round(place - t0, 2), "tempo": round(tp, 3),
                       "texto": " / ".join(cues[j][2] for j in g), "fim": round(cursor, 2),
                       "legenda_fim": round(cues[g[-1]][1] - start, 2),
                       # legendas grudadas: quando a fala delas começa × quando a legenda aparece
                       "dentro": [{"texto": cues[j][2], "atraso": round(place + (word_t[j] - os_) / tp - (cues[j][0] - start), 2)}
                                  for j in g[1:]]})
    end = max(target, cursor + 0.2)
    outbuf = outbuf[:int(end * SR)]
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        "-c:a", "pcm_s16le", out], input=outbuf.tobytes(), capture_output=True)
    if p.returncode:
        raise SystemExit(p.stderr.decode())
    json.dump({"cap": cap, "missing": [cues[k][2] for k in missing], "pieces": report, "duracao": round(end, 2),
               "alvo": target}, open(out[:-4] + ".json", "w"), ensure_ascii=False, indent=1)
    late = [r for r in report if r["atraso"] > LATE + 0.05]
    inner = [d["atraso"] for r in report for d in r["dentro"]]
    fast = [r for r in report if r["tempo"] > 1.0]
    print(f"cap{cap:02d}: {len(report)} pedaços para {len(cues)} legendas, sem casar {len(missing)}, "
          f"aceleradas {len(fast)} (máx {max([r['tempo'] for r in report] or [1]):.2f}x), "
          f"atrasadas: {len(late)} (máx {max([r['atraso'] for r in report] or [0]):.2f} s), "
          f"grudadas {len(inner)} (desvio máx {max([abs(x) for x in inner] or [0]):.2f} s), duração {end:.2f}/{target}")


if __name__ == "__main__":
    c, st, tg, wv, wj, o = sys.argv[1:7]
    main(int(c), float(st), float(tg), wv, wj, o)
