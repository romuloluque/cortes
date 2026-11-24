"""Montagem do corte: gancho no início, pausas removidas. Tudo em tempo relativo ao início do corte.

Um segmento é (s, e, tipo) em segundos da fonte (relativos ao corte), na ORDEM de saída.
"""
import re

# hesitações do português (nunca "um", que aqui é artigo: "um carro")
FILLER = re.compile(r"^(hã+|ha+n|hum+|hmm+|ahn+|éé+|ã+)[.,!?…]*$", re.I)


def speech_segments(words, duration, gap=0.45, pad_in=0.10, pad_out=0.16):
    """Trechos com fala, juntando palavras separadas por menos de `gap` segundos."""
    ws = [w for w in words if not FILLER.match(w["w"].strip())]
    if not ws:
        return [(0.0, duration)]
    segs = []
    s, e = max(0.0, ws[0]["s"] - pad_in), ws[0]["e"]
    for w in ws[1:]:
        if w["s"] - e > gap:
            segs.append((s, min(duration, e + pad_out)))
            s = max(0.0, w["s"] - pad_in)
        e = max(e, w["e"])
    segs.append((s, min(duration, e + pad_out)))
    # junta sobreposições criadas pelas margens
    out = [list(segs[0])]
    for a, b in segs[1:]:
        if a <= out[-1][1] + 0.02:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    # começa do zero e vai até o fim (sem cortar respiração inicial/final do corte)
    out[0][0] = 0.0 if out[0][0] < 0.35 else out[0][0]
    out[-1][1] = duration if duration - out[-1][1] < 0.35 else out[-1][1]
    return [(a, b) for a, b in out if b - a > 0.08]


def build(words, duration, cut_pauses=True, gap=0.45, hook=None):
    """Lista de segmentos na ordem de saída. hook = (s, e) relativo ao corte, ou None."""
    body = speech_segments(words, duration, gap) if cut_pauses else [(0.0, duration)]
    segs = []
    if hook:
        hs, he = hook
        segs.append((max(0.0, hs - 0.05), min(duration, he + 0.12), "hook"))
    segs += [(a, b, "main") for a, b in body]
    return segs


def remap(t, segs, fps):
    """Tempo da fonte (relativo) → lista de tempos na saída (pode aparecer 2x: no gancho e no corpo)."""
    out, off = [], 0.0
    for a, b, _ in segs:
        fa, fb = round(a * fps), round(b * fps)
        if fa / fps - 1e-6 <= t < fb / fps:
            out.append(off + t - fa / fps)
        off += (fb - fa) / fps
    return out


def out_duration(segs, fps):
    return sum(round(b * fps) - round(a * fps) for a, b, _ in segs) / fps


def remap_words(words, segs, fps):
    """Palavras com tempos na saída. Palavras cortadas somem; as do gancho aparecem duas vezes."""
    out = []
    for w in words:
        for ts in remap(w["s"] + 0.001, segs, fps):
            out.append(dict(w, s=round(ts, 3), e=round(ts + (w["e"] - w["s"]), 3)))
    return sorted(out, key=lambda w: w["s"])


def boundaries(segs, fps):
    """Instante (na saída) em que o gancho acaba e o corte começa."""
    off = 0.0
    for a, b, kind in segs:
        off += (round(b * fps) - round(a * fps)) / fps
        if kind == "hook":
            return off
    return None
