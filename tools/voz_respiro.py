# Respiração e ar de ambiente na narração (o que faltava para não soar "vácuo de máquina").
# Medido no ElevenLabs (2026-12-01): as pausas ficam 28–45 dB abaixo da voz (ar, sopro, respiração); as nossas
# ficavam >70 dB abaixo (silêncio digital). Aqui: (1) ar de ambiente rosa bem baixo por baixo de tudo;
# (2) uma inspiração sintética (sopro filtrado com envelope de inspiração) no fim das pausas, antes da frase.
# uso: .venv/bin/python tools/voz_respiro.py entrada.wav saida.wav [--ar -58] [--resp -32] [--prob 0.8] [--seed 1]
import argparse, numpy as np, parselmouth
ap = argparse.ArgumentParser(); ap.add_argument("inp"); ap.add_argument("out")
ap.add_argument("--ar", type=float, default=-58.0, help="ar de ambiente, dB abaixo do pico da voz")
ap.add_argument("--resp", type=float, default=-32.0, help="respiração, dB abaixo do pico da voz")
ap.add_argument("--prob", type=float, default=0.8); ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--min_pausa", type=float, default=0.30)
ap.add_argument("--queda", type=float, default=0.0, help="dB a cair nos últimos 300 ms de cada frase (fechamento natural)")
o = ap.parse_args(); rng = np.random.default_rng(o.seed)
snd = parselmouth.Sound(o.inp); sr = int(snd.sampling_frequency); a = snd.values[0].astype(np.float64)


def rms_db(x): return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)


fr = int(0.01 * sr); n = len(a) // fr
env = 20 * np.log10(np.sqrt((a[:n * fr].reshape(-1, fr) ** 2).mean(1)) + 1e-12)
peak = np.percentile(env, 95)                                   # nível típico da fala (dB por quadro de 10 ms)


def pink(N):
    """Ruído rosa (1/f) pelo espectro."""
    X = np.fft.rfft(rng.standard_normal(N)); f = np.arange(len(X)); f[0] = 1
    y = np.fft.irfft(X / np.sqrt(f), N); return y / (np.sqrt(np.mean(y ** 2)) + 1e-12)


def bandpass(x, lo, hi):
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / sr)
    g = np.exp(-0.5 * ((np.log(np.maximum(f, 1)) - np.log(np.sqrt(lo * hi))) / (np.log(hi / lo) / 2)) ** 2)
    return np.fft.irfft(X * g, len(x))


def breath(dur):
    """Inspiração: sopro com 2 ressonâncias (boca/nariz), sobe devagar e cai rápido no início da fala."""
    N = int(dur * sr); w = rng.standard_normal(N)
    x = bandpass(w, 400, 2600) + 0.5 * bandpass(w, 1800, 5200) + 0.25 * bandpass(w, 150, 600)
    t = np.linspace(0, 1, N); att = rng.uniform(0.45, 0.65)
    e = np.where(t < att, (t / att) ** 1.6, ((1 - t) / (1 - att)) ** 0.8)
    x *= e * (1 + 0.15 * np.sin(2 * np.pi * rng.uniform(3, 6) * t))   # leve irregularidade
    return x / (np.sqrt(np.mean(x ** 2)) + 1e-12)


# pausas: quadros >45 dB abaixo da fala, por ≥ min_pausa
quiet = env < peak - 45
if o.queda:                      # fecha cada frase: rampa de volume nos últimos ~300 ms antes de uma pausa ≥0,25 s
    k = 0
    while k < n:
        if not quiet[k]:
            j = k
            while j + 1 < n and not quiet[j + 1]: j += 1
            after = 0
            while j + 1 + after < n and quiet[j + 1 + after]: after += 1
            if j - k > 40 and after >= 25:
                e1 = (j + 1) * fr; L = min(int(0.30 * sr), e1 - k * fr)
                ramp = 10 ** (-o.queda * np.linspace(0, 1, L) ** 1.5 / 20)
                a[e1 - L:e1] *= ramp
            k = j + 1
        else:
            k += 1
out = a.copy(); k = 0; placed = 0
while k < n:
    if quiet[k]:
        j = k
        while j + 1 < n and quiet[j + 1]: j += 1
        dur = (j - k + 1) / 100
        if k > 0 and j < n - 1 and dur >= o.min_pausa and rng.random() < (1.0 if dur > 0.8 else o.prob):
            bd = float(np.clip(dur - 0.12, 0.22, rng.uniform(0.32, 0.48)))
            end = (j + 1) * fr - int(rng.uniform(0.03, 0.08) * sr)         # termina logo antes da frase
            st = end - int(bd * sr)
            if st > k * fr:
                b = breath(bd) * (10 ** ((peak + o.resp) / 20))          # RMS da respiração = fala − resp dB
                out[st:end] += b[:end - st]; placed += 1
        k = j + 1
    else:
        k += 1
air = pink(len(a)) * 10 ** ((peak + o.ar) / 20)
air = bandpass(air, 60, 7000) if len(air) < sr * 600 else air
out += air
mx = np.abs(out).max()
if mx > 0.99: out *= 0.99 / mx
parselmouth.Sound(out, sr).save(o.out, "WAV")
print(f"respirações: {placed}  ar: {o.ar} dB  resp: {o.resp} dB")
