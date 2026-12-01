# Régua de naturalidade: compara narrações (UTMOS no .venv-nota + melodia/ritmo/pausas pelo praat no .venv).
# uso: .venv/bin/python tools/voz_medir.py a.wav b.wav …
# Colunas: UTMOS (1–5, naturalidade) | F0 dp = variação da melodia em semitons (robô ≈ baixo) | F0 faixa (p5–p95)
# | sílabas/s (ritmo) | pausas ≥0,25 s por minuto | pausa média | variação de volume entre frases (dB)
import json, subprocess, sys
import numpy as np, parselmouth
files = sys.argv[1:]
mos = json.loads(subprocess.run(["/Users/romulo/cortes/.venv-nota/bin/python", "/Users/romulo/cortes/app/nota.py", *files],
                                capture_output=True, text=True).stdout.strip().splitlines()[-1])
print(f"{'arquivo':38s} {'UTMOS':>5} {'F0dp':>5} {'faixa':>5} {'síl/s':>5} {'pausa/min':>9} {'p.média':>7} {'dur':>5}")
for f in files:
    s = parselmouth.Sound(f)
    p = s.to_pitch(time_step=0.01, pitch_floor=60, pitch_ceiling=400)
    f0 = p.selected_array["frequency"]; f0 = f0[f0 > 0]
    st = 12 * np.log2(f0 / np.median(f0))
    it = s.to_intensity(time_step=0.01).values[0]
    sil = it < (np.percentile(it, 95) - 25)
    runs, k = [], 0
    while k < len(sil):
        if sil[k]:
            j = k
            while j + 1 < len(sil) and sil[j + 1]: j += 1
            if (j - k + 1) * 0.01 >= 0.25: runs.append((j - k + 1) * 0.01)
            k = j + 1
        else: k += 1
    # núcleos silábicos ≈ picos de intensidade nas partes faladas
    x = np.where(sil, 0, it)                         # picos locais (≥2 dB acima dos vales vizinhos, ≥80 ms entre si)
    pk, last = [], -99
    for i in range(4, len(x) - 4):
        if x[i] == x[i-4:i+5].max() and x[i] - min(x[i-4:i].min(), x[i+1:i+5].min()) >= 2 and i - last >= 8:
            pk.append(i); last = i
    dur = s.duration; talk = dur - sum(runs)
    print(f"{f.split('/')[-1][:38]:38s} {mos.get(f, 0):5.2f} {np.std(st):5.2f} {np.percentile(st,95)-np.percentile(st,5):5.1f} "
          f"{len(pk)/max(talk,1):5.2f} {len(runs)/dur*60:9.1f} {np.mean(runs) if runs else 0:7.2f} {dur:5.1f}")
