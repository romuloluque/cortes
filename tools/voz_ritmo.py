# Reajusta as pausas da narração para o padrão de um narrador de referência, por pontuação.
# Acha cada pausa pelo texto (whisper + alinhamento) e encurta/alonga o silêncio no meio dela.
# uso: .venv/bin/python tools/voz_ritmo.py entrada.wav texto.txt saida.wav [--perfil perfil.json] [--seed 1]
# perfil: {"ponto": 0.33, ...} em segundos; padrão = medido no ElevenLabs (história do farol, 2026-12-02).
import argparse, json, re, sys, unicodedata
from difflib import SequenceMatcher
import numpy as np, parselmouth
sys.path.insert(0, "/Users/romulo/cortes")
from app import voz
PADRAO = {"ponto": 0.36, "vírgula": 0.16, "reticências": 0.42, "parágrafo": 0.75, "pergunta": 0.40,
          "exclamação": 0.50, "dois-pontos": 0.45, "aspas": 0.30}
ap = argparse.ArgumentParser(); ap.add_argument("inp"); ap.add_argument("txt"); ap.add_argument("out")
ap.add_argument("--perfil"); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--var", type=float, default=0.18)
o = ap.parse_args(); rng = np.random.default_rng(o.seed)
alvo = dict(PADRAO, **(json.load(open(o.perfil)) if o.perfil else {}))

txt = open(o.txt).read()
txt = re.sub(r"\[\s*short pause\s*\]", "…", txt)
txt = re.sub(r"\[(?:long pause|pausa[^\]]*)\]", " ¶ ", txt)
txt = re.sub(r"\[[^\]]*\]", " ", txt).replace("...", "…")
txt = re.sub(r"\n\s*\n", " ¶ ", txt)
def norm(w):
    w = unicodedata.normalize("NFKD", w.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in w if not unicodedata.combining(c)))
toks = []
for m in re.finditer(r"[\wÀ-ÿ'-]+|¶|[^\w\s]", txt):
    t = m.group(0)
    if re.match(r"[\wÀ-ÿ]", t): toks.append({"w": t, "p": ""})
    elif toks: toks[-1]["p"] += t
def cls(p):
    if "¶" in p: return "parágrafo"
    if "?" in p: return "pergunta"
    if "!" in p: return "exclamação"
    if "…" in p: return "reticências"
    if "." in p: return "ponto"
    if ":" in p: return "dois-pontos"
    if "," in p or ";" in p: return "vírgula"
    if '"' in p or "”" in p: return "aspas"
    return None
words = voz.transcribe(o.inp)
for op, i1, i2, j1, j2 in SequenceMatcher(None, [norm(t["w"]) for t in toks], [norm(w["w"]) for w in words], autojunk=False).get_opcodes():
    if op in ("equal", "replace"):
        for i, j in zip(range(i1, i2), range(j1, j2)):
            toks[i]["s"], toks[i]["e"] = words[j]["s"], words[j]["e"]

snd = parselmouth.Sound(o.inp); sr = int(snd.sampling_frequency); a = snd.values[0].astype(np.float64)
fr = int(0.01 * sr); n = len(a) // fr
env = 20 * np.log10(np.sqrt((a[:n * fr].reshape(-1, fr) ** 2).mean(1)) + 1e-12)
peak = np.percentile(env, 95); quiet = env < peak - 42
edits = []                                    # (posição_amostra, delta_amostras): +insere silêncio, −remove
for k in range(len(toks) - 1):
    c = cls(toks[k]["p"]); A, B = toks[k], toks[k + 1]
    if not c or "e" not in A or "s" not in B: continue
    lo, hi = int(max(0, A["e"] - 0.3) * 100), int(min(n - 1, B["s"] + 0.3) * 100)
    # maior trecho de silêncio na janela
    best, bs, cur, cs = 0, 0, 0, 0
    for f in range(lo, hi):
        if quiet[f]:
            if cur == 0: cs = f
            cur += 1
            if cur > best: best, bs = cur, cs
        else: cur = 0
    if best < 6: continue                     # sem silêncio de verdade: não mexe (não corta fala)
    g = best / 100; t = alvo[c] * float(np.exp(rng.normal(0, o.var)))
    mid = (bs + best // 2) * fr
    edits.append((mid, int((t - g) * sr) if t > g else -int(min(g - t, g - 0.08) * sr)))
out, last = [], 0
for pos, d in sorted(edits):
    if d >= 0:
        out += [a[last:pos], np.zeros(d)]; last = pos
    else:
        r = -d; out.append(a[last:pos - r // 2]); last = pos + (r - r // 2)
out.append(a[last:])
y = np.concatenate(out)
parselmouth.Sound(y, sr).save(o.out, "WAV")
print(f"pausas ajustadas: {len(edits)}  duração {len(a)/sr:.1f}s → {len(y)/sr:.1f}s")
