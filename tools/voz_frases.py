# Desenho de melodia por frase: início, fim, faixa, posição do pico, saltos. Frases = trechos entre pausas ≥0,25 s.
# uso: .venv/bin/python tools/voz_frases.py a.wav [b.wav …]  → médias por arquivo
import sys, numpy as np, parselmouth
def frases(path):
    s = parselmouth.Sound(path); it = s.to_intensity(time_step=0.01, minimum_pitch=75); I = it.values[0]
    p = s.to_pitch(time_step=0.01, pitch_floor=60, pitch_ceiling=300).selected_array["frequency"]
    n = min(len(I), len(p)); I, p = I[:n], p[:n]; pk = np.percentile(I, 95); q = I < pk - 30
    v = p > 0; med = np.median(p[v]); out = []; k = 0
    while k < n:
        if not q[k]:
            j = k; gap = 0
            while j + 1 < n and (not q[j + 1] or gap < 25):
                gap = gap + 1 if q[j + 1] else 0; j += 1
            seg = p[k:j + 1]; vv = seg > 0
            if vv.sum() > 60:
                st = 12 * np.log2(seg[vv] / med); L = len(st)
                d = np.abs(np.diff(st)); jumps = (d > 3).mean()
                out.append({"ini": st[:L // 4].mean(), "fim": st[-L // 4:].mean(), "faixa": np.percentile(st, 90) - np.percentile(st, 10),
                            "pico": np.argmax(np.convolve(st, np.ones(15) / 15, "same")) / L, "saltos": jumps, "dur": (j - k) / 100})
            k = j + 1
        else: k += 1
    return out
print(f"{'arquivo':28s} frases  início  fim   queda  faixa  pico(pos)  saltos")
for f in sys.argv[1:]:
    F = frases(f); g = lambda k: np.mean([x[k] for x in F])
    print(f"{f.split('/')[-1][:28]:28s} {len(F):5d}  {g('ini'):+5.1f}  {g('fim'):+5.1f}  {g('ini')-g('fim'):+5.1f}  {g('faixa'):5.1f}  {g('pico'):6.2f}    {g('saltos'):.3f}")
