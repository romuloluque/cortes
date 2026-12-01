# Fala cortada nas pausas de comando: as pausas inseridas são zeros digitais. Mede o volume entre 30 e 70 ms antes
# de cada uma (antes do fade de 25 ms). Fim natural de palavra já está baixo (< −30 dB); corte seco fica alto.
import sys, numpy as np, soundfile as sf
OUT = "/Users/romulo/cortes/data/voz/out"
def db(x): return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-9)
for jid in sys.argv[1:]:
    a, sr = sf.read(f"{OUT}/{jid}.wav", dtype="float32")
    if a.ndim > 1: a = a.mean(1)
    z = np.abs(a) < 1e-6
    runs, k = [], 0
    while k < len(a):
        if z[k]:
            j = k
            while j + 1 < len(a) and z[j + 1]: j += 1
            if (j - k) / sr >= 0.2: runs.append((k, j))
            k = j + 1
        else: k += 1
    res = []
    for k, j in runs:
        if k < sr * 0.1: continue
        pre = db(a[k - int(.07 * sr):k - int(.03 * sr)])
        post = db(a[j + 1 + int(.0 * sr): j + 1 + int(.03 * sr)]) if j + 1 < len(a) else -99
        res.append((k / sr, (j - k) / sr, pre, post))
    bad = [f"{t:.2f}s pausa {d:.2f}s antes {p:.0f}dB" for t, d, p, q in res if p > -24]
    print(f"{jid}: {len(res)} pausas de comando", "OK" if not bad else "CORTE? " + "; ".join(bad))
