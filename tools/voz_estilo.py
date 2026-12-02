# Perfil de estilo de uma narração: pausa depois de cada pontuação, respirações, ritmo por frase.
# uso: .venv/bin/python tools/voz_estilo.py audio.wav texto.txt [--json saida.json]
# O texto pode ter comandos ([pausa 1], [serious]…): são ignorados; "[short pause]" conta como reticências.
import json, re, sys, unicodedata
from difflib import SequenceMatcher
import numpy as np, parselmouth
sys.path.insert(0, "/Users/romulo/cortes")
from app import voz

wav, txt = sys.argv[1], open(sys.argv[2]).read()
txt = re.sub(r"\[\s*short pause\s*\]", "…", txt)
txt = re.sub(r"\[(?:long pause|pausa[^\]]*)\]", " ¶ ", txt)
txt = re.sub(r"\[[^\]]*\]", " ", txt).replace("...", "…")
txt = re.sub(r"\n\s*\n", " ¶ ", txt)


def norm(w):
    w = unicodedata.normalize("NFKD", w.lower())
    return re.sub(r"[^a-z0-9]", "", "".join(c for c in w if not unicodedata.combining(c)))


# palavras do texto com a pontuação que vem depois
toks = []
for m in re.finditer(r"[\wÀ-ÿ'-]+|¶|[^\w\s]", txt):
    t = m.group(0)
    if re.match(r"[\wÀ-ÿ]", t):
        toks.append({"w": t, "p": ""})
    elif toks:
        toks[-1]["p"] += t


def cls(p):
    if "¶" in p: return "parágrafo"
    if "?" in p: return "pergunta"
    if "!" in p: return "exclamação"
    if "…" in p: return "reticências"
    if "." in p: return "ponto"
    if ":" in p: return "dois-pontos"
    if "," in p or ";" in p: return "vírgula"
    if '"' in p or "”" in p or "“" in p: return "aspas"
    return "nada"


words = voz.transcribe(wav)
heard = [norm(w["w"]) for w in words]
want = [norm(t["w"]) for t in toks]
for op, i1, i2, j1, j2 in SequenceMatcher(None, want, heard, autojunk=False).get_opcodes():
    if op in ("equal", "replace"):
        for i, j in zip(range(i1, i2), range(j1, j2)):
            toks[i]["s"], toks[i]["e"] = words[j]["s"], words[j]["e"]

s = parselmouth.Sound(wav)
it = s.to_intensity(time_step=0.01, minimum_pitch=75).values[0]
t0 = s.to_intensity(time_step=0.01, minimum_pitch=75).xs()[0]
peak = np.percentile(it, 95)
floor = np.percentile(it, 3)
def frames(a, b): return int(max(0, (a - t0) * 100)), int(max(0, (b - t0) * 100))

res, breaths = {}, []
for k in range(len(toks) - 1):
    a, b = toks[k], toks[k + 1]
    if "e" not in a or "s" not in b:
        continue
    # silêncio real: maior trecho abaixo de pico−28 dB entre o fim aproximado de uma e o começo da outra
    i0, i1 = frames(a["e"] - 0.25, b["s"] + 0.25)
    seg = it[i0:i1]
    quiet = seg < peak - 28
    best, cur = 0, 0
    for q in quiet:
        cur = cur + 1 if q else 0; best = max(best, cur)
    gap = best / 100
    # respiração: dentro do silêncio, trecho ≥0,12 s claramente acima do chão de ruído (sopro)
    br = False
    if gap >= 0.2:
        mid = seg[quiet] if quiet.any() else seg
        br = ((mid > peak - 48) & (mid < peak - 28)).sum() >= 12   # sopro: audível, mas bem abaixo da fala
    c = cls(a["p"])
    res.setdefault(c, []).append(gap)
    if br: breaths.append((round(a["e"], 2), c))

out = {c: {"n": len(v), "media": round(float(np.mean(v)), 2), "mediana": round(float(np.median(v)), 2),
           "p90": round(float(np.percentile(v, 90)), 2)} for c, v in sorted(res.items())}
fala = sum(1 for t in toks if "s" in t)
dur = s.duration
out["_resumo"] = {"duracao": round(dur, 1), "palavras_alinhadas": f"{fala}/{len(toks)}", "respiracoes": len(breaths),
                  "resp_por_min": round(len(breaths) / dur * 60, 1),
                  "respira_depois_de": {c: sum(1 for _, x in breaths if x == c) for c in set(x for _, x in breaths)}}
print(json.dumps(out, ensure_ascii=False, indent=1))
if "--json" in sys.argv:
    json.dump(out, open(sys.argv[sys.argv.index("--json") + 1], "w"), ensure_ascii=False, indent=1)
