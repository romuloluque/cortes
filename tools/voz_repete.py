# Quanto as frases repetem o mesmo desenho de melodia (sinal de voz robótica) e quanto o ritmo varia entre frases.
# Frase = trecho falado entre pausas ≥0,2 s com ≥0,8 s. Contorno F0 normalizado em 20 pontos, semitons em torno da média.
# rep = correlação média entre contornos de frases (alto = mesma "musiquinha" toda frase);
# varR = desvio do ritmo (sílabas/s) entre frases; queda = quanto cai o fim da frase (semitons) e sua variação.
import sys, numpy as np, parselmouth
for f in sys.argv[1:]:
    s = parselmouth.Sound(f)
    p = s.to_pitch(time_step=0.01, pitch_floor=60, pitch_ceiling=400).selected_array["frequency"]
    it = s.to_intensity(time_step=0.01).values[0]; n = min(len(p), len(it)); p, it = p[:n], it[:n]
    sil = it < np.percentile(it, 95) - 25
    ph, k = [], 0
    while k < n:
        if not sil[k]:
            j = k
            while j + 1 < n and (not sil[j + 1] or (j + 20 < n and not sil[j + 1:j + 21].all())): j += 1
            if (j - k) >= 80: ph.append((k, j))
            k = j + 1
        else: k += 1
    C, Q = [], []
    for a, b in ph:
        x = p[a:b]; v = x > 0
        if v.sum() < 30: continue
        st = 12 * np.log2(x[v] / np.median(x[v])); t = np.nonzero(v)[0]
        c = np.interp(np.linspace(t[0], t[-1], 20), t, st); C.append(c - c.mean())
        Q.append(st[-15:].mean() - st[:len(st)//2].mean())
    C = np.array(C); r = np.corrcoef(C); iu = np.triu_indices(len(C), 1)
    print(f"{f.split('/')[-1][:34]:34s} frases {len(C):3d}  rep {r[iu].mean():.3f}  queda {np.mean(Q):5.2f}±{np.std(Q):4.2f}")
