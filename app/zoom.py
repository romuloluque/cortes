"""Zoom nos momentos fortes ("punch-in"): picos de voz + palavras que a IA marcou."""
import wave

import numpy as np

IN, HOLD, OUT = 0.12, 1.5, 0.35      # entra rápido, segura, sai suave
MIN_GAP = 5.0                        # nunca dois zooms em menos de 5 s
MAX_PER_SEC = 1 / 10                 # no máximo ~1 zoom a cada 10 s


def audio_peaks(wav_path, start, end, words):
    """Momentos em que a voz sobe bem acima do normal do trecho (grito, risada, exclamação).
    Devolve [(t_relativo, força)] já alinhados ao início da palavra."""
    with wave.open(str(wav_path)) as w:
        sr = w.getframerate()
        w.setpos(int(start * sr))
        x = np.frombuffer(w.readframes(int((end - start) * sr)), np.int16).astype(np.float32) / 32768
    hop = int(sr * 0.05)
    if len(x) < hop * 20:
        return []
    rms = np.sqrt(np.convolve(x ** 2, np.ones(hop) / hop, "valid")[::hop] + 1e-9)
    rms = np.convolve(rms, np.ones(4) / 4, "same")                 # suaviza 200 ms
    voiced = rms[rms > np.percentile(rms, 30)]
    if not len(voiced):
        return []
    base = float(np.median(voiced))
    thr = max(base * 1.9, float(np.percentile(rms, 93)))
    peaks = []
    for i in range(1, len(rms) - 1):
        if rms[i] >= thr and rms[i] >= rms[i - 1] and rms[i] >= rms[i + 1]:
            t = i * 0.05
            # alinha ao início da palavra que está sendo dita
            w = next((w for w in words if w["s"] - 0.1 <= t <= w["e"] + 0.05), None)
            peaks.append((w["s"] if w else max(0.0, t - 0.1), float(rms[i] / base)))
    return peaks


def plan(duration, words, ai_indices=(), peaks=()):
    """Escolhe os instantes dos zooms (tempo relativo ao corte). IA tem prioridade; áudio completa."""
    cands = []
    by_i = {w.get("i"): w for w in words}
    for i in ai_indices:
        w = by_i.get(i)
        if w:
            cands.append((w["s"], 100.0))
    cands += list(peaks)
    cands.sort(key=lambda c: -c[1])
    cap = max(1, int(duration * MAX_PER_SEC))
    chosen = []
    for t, _ in cands:
        if t < 1.0 or t > duration - 1.0:             # nada colado no começo/fim
            continue
        if all(abs(t - c) >= MIN_GAP for c in chosen):
            chosen.append(t)
        if len(chosen) >= cap:
            break
    return sorted(round(t, 2) for t in chosen)


def factor(t, zooms, strength):
    """Quanto ampliar no tempo t (1.0 = sem zoom)."""
    for z in zooms:
        d = t - z
        if 0 <= d < IN + HOLD + OUT:
            if d < IN:
                k = 1 - (1 - d / IN) ** 3                 # entra rápido (ease-out)
            elif d < IN + HOLD:
                k = 1.0
            else:
                u = (d - IN - HOLD) / OUT
                k = 1 - u * u * (3 - 2 * u)               # sai suave
            return 1 + (strength - 1) * k
    return 1.0
