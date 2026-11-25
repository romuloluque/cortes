"""Efeitos sonoros gerados por código (sem arquivos de terceiros, sem problema de licença)."""
import numpy as np

SR = 48000


def _lowpass(x, cutoff):
    """Filtro passa-baixa de 1 polo com corte variável (cutoff em Hz, por amostra)."""
    a = np.exp(-2 * np.pi * np.asarray(cutoff, np.float64) / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc = (1 - a[i]) * x[i] + a[i] * acc
        y[i] = acc
    return y


def _whoosh(dur, peak, f0, f1, seed):
    n = int(dur * SR)
    t = np.arange(n) / SR
    rng = np.random.default_rng(seed)
    noise = rng.standard_normal(n)
    # o corte sobe até o pico e desce: dá a sensação de algo passando
    cut = np.where(t < peak, f0 + (f1 - f0) * (t / peak) ** 2, f1 - (f1 - f0) * ((t - peak) / (dur - peak)))
    x = _lowpass(noise, cut) - _lowpass(noise, cut * 0.25)        # banda que se move
    env = np.where(t < peak, (t / peak) ** 2.5, np.exp(-(t - peak) / (dur - peak) * 5))
    x = x * env
    x /= np.abs(x).max() + 1e-9
    return np.stack([x, np.roll(x, 40)], 1).astype(np.float32)   # leve abertura estéreo


def _boom(dur=0.5):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 70 * np.exp(-t * 4) + 38
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7)
    x[: int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
    x /= np.abs(x).max()
    return np.stack([x, x], 1).astype(np.float32)


def _pop(dur=0.12):
    """Estalo curtinho (texto aparecendo)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 1400 * np.exp(-t * 30) + 380
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 38)
    x /= np.abs(x).max()
    return np.stack([x, x], 1).astype(np.float32)


def _ding(dur=1.2):
    """Sino suave (dica, destaque)."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in ((1318.5, 1, 3.2), (2637, 0.35, 5), (3951, 0.15, 7)))
    x[: int(0.003 * SR)] *= np.linspace(0, 1, int(0.003 * SR))
    x /= np.abs(x).max()
    return np.stack([x, np.roll(x, 25)], 1).astype(np.float32)


_CACHE = {}


def get(name):
    """Devolve (amostras estéreo float32, segundo do 'pico' dentro do som)."""
    if name not in _CACHE:
        if name == "swish":                  # curtinho, para o zoom
            _CACHE[name] = (_whoosh(0.32, 0.2, 900, 7000, 1) * 0.55, 0.2)
        elif name == "whoosh":               # transição do gancho para o corte
            _CACHE[name] = (_whoosh(0.6, 0.42, 500, 9000, 2) * 0.7, 0.42)
        elif name == "boom":
            _CACHE[name] = (_boom() * 0.6, 0.0)
        elif name == "pop":
            _CACHE[name] = (_pop() * 0.6, 0.0)
        elif name == "ding":
            _CACHE[name] = (_ding() * 0.5, 0.0)
        else:
            raise KeyError(name)
    return _CACHE[name]


def mix(audio, events, gain=0.32):
    """Soma os efeitos no áudio (float32 estéreo). events: [(segundo, nome)] — o pico cai no segundo."""
    for t, name in events:
        snd, peak = get(name)
        i0 = int((t - peak) * SR)
        a0, s0 = max(0, i0), max(0, -i0)
        a1 = min(len(audio), i0 + len(snd))
        if a1 > a0:
            audio[a0:a1] += snd[s0:s0 + (a1 - a0)] * gain
    return audio
