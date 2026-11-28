"""Compara o tempo de cada legenda (SRT) com o tempo em que a voz fala a primeira palavra dela."""
import json, re, sys
sys.path.insert(0, "/Users/romulo/cortes")
from app.texto import words_for_check as W
from difflib import SequenceMatcher
import os
SRT = os.environ.get("SRT", "legendas.srt")   # caminho do .srt das legendas gravadas no vídeo
def ts(x): h, m, s = x.replace(",", ".").split(":"); return int(h) * 3600 + int(m) * 60 + float(s)
cues = [(ts(a), ts(b), t.replace("\n", " ")) for a, b, t in re.findall(r"(\d\d:\d\d:\d\d,\d+) --> (\d\d:\d\d:\d\d,\d+)\n(.*?)(?:\n\n|\Z)", open(SRT).read(), re.S)]
def cues_of(start, end):
    return [c for c in cues if start - 0.01 <= c[0] < end - 0.01]
def drift(words_json, start, end):
    """→ [(legenda_ini, legenda_fim, fala_ini, fala_fim, texto)] com tempos absolutos no vídeo."""
    w = json.load(open(words_json))
    hw = [(W(x["w"]), x) for x in w]; hflat, hown = [], []
    for k, (ws, x) in enumerate(hw):
        for y in ws: hflat.append(y); hown.append(k)
    cs = cues_of(start, end); cflat, cown = [], []
    for k, c in enumerate(cs):
        for y in W(c[2]): cflat.append(y); cown.append(k)
    first, last = {}, {}
    for op, i1, i2, j1, j2 in SequenceMatcher(None, cflat, hflat, autojunk=False).get_opcodes():
        if op == "equal":
            for i, j in zip(range(i1, i2), range(j1, j2)):
                x = w[hown[j]]; first.setdefault(cown[i], x["s"]); last[cown[i]] = x["e"]
    return [(c[0], c[1], start + first[k] if k in first else None, start + last[k] if k in last else None, c[2]) for k, c in enumerate(cs)]
if __name__ == "__main__":
    j, start, end = sys.argv[1], float(sys.argv[2]), float(sys.argv[3])
    rows = drift(j, start, end); ds = []
    for a, b, s, e, t in rows:
        d = None if s is None else s - a; ds.append(d)
        print(f"{a:7.2f}-{b:7.2f} | fala {s if s is None else round(s,2):>7} ({'—' if d is None else f'{d:+.2f}'}) | {t[:50]}")
    v = [abs(d) for d in ds if d is not None]
    print(f"atraso médio {sum(v)/len(v):.2f}s, maior {max(v):.2f}s, sem casar {sum(d is None for d in ds)}")
