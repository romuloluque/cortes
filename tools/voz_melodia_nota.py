# Distância de melodia entre um trecho-alvo e versões do mesmo texto: contorno de F0 (semitons em torno da mediana,
# só partes vozeadas, interpolado), alinhado por DTW. Menor = mais parecido. Também: saltos bruscos e queda final.
# uso: .venv/bin/python tools/voz_melodia_nota.py alvo.wav t0 t1 a.wav b.wav …
import sys
import numpy as np, parselmouth


def contour(path, t0=None, t1=None):
    s = parselmouth.Sound(path)
    if t0 is not None: s = s.extract_part(t0, t1)
    p = s.to_pitch(time_step=0.01, pitch_floor=60, pitch_ceiling=300)
    f = p.selected_array["frequency"]; v = f > 0
    st = np.full(len(f), np.nan); st[v] = 12 * np.log2(f[v] / np.median(f[v]))
    # remove estalos (salto >5 st em 10 ms isolado) e interpola os buracos curtos
    idx = np.arange(len(st)); ok = ~np.isnan(st)
    y = np.interp(idx, idx[ok], st[ok])
    y = np.convolve(y, np.ones(5) / 5, mode="same")
    first, last = idx[ok][0], idx[ok][-1]
    y = y[first:last + 1]
    jumps = np.abs(np.diff(st[ok])); jumps = float((jumps > 4).mean())
    return y[::2], jumps, s.duration


def dtw(a, b):
    n, m = len(a), len(b); D = np.full((n + 1, m + 1), np.inf); D[0, 0] = 0
    w = max(abs(n - m), int(0.15 * max(n, m)))
    for i in range(1, n + 1):
        for j in range(max(1, i - w), min(m, i + w) + 1):
            D[i, j] = abs(a[i - 1] - b[j - 1]) + min(D[i - 1, j], D[i, j - 1], D[i - 1, j - 1])
    return D[n, m] / (n + m)


A, ja, da = contour(sys.argv[1], float(sys.argv[2]), float(sys.argv[3]))
q = lambda y: (y[:len(y) // 3].mean() - y[-len(y) // 3:].mean())
print(f"alvo: declínio {q(A):+.1f} st, saltos {ja:.3f}, {da:.1f}s")
res = []
for f in sys.argv[4:]:
    B, jb, db = contour(f)
    res.append((dtw(A, B) + 3 * jb + 0.5 * abs(db - da) / da * 10, f, dtw(A, B), q(B), jb, db))
for sc, f, d, dec, j, du in sorted(res):
    print(f"{f.split('/')[-1]:14s} nota {sc:5.2f}  melodia(DTW) {d:4.2f}  declínio {dec:+5.1f}  saltos {j:.3f}  {du:4.1f}s")
