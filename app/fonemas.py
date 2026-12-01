"""Ouvido fonético para testar pronúncia: transcreve o áudio em fonemas (IPA), sem corrigir para palavras.
O whisper escreve "56" e esconde "cinkênta"; aqui aparece se saiu "kw" ou "k", "ɛ" ou "e", "ɔ" ou "o".

Roda no .venv-nota (torch): .venv-nota/bin/python app/fonemas.py a.wav [início fim] …
Modelo: facebook/wav2vec2-xlsr-53-espeak-cv-ft (multilíngue, inclui português do Common Voice)."""
import json
import sys

import numpy as np
import soundfile as sf
import torch
import torchaudio.functional as AF
from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor

MODEL = "facebook/wav2vec2-xlsr-53-espeak-cv-ft"


def main(args):
    proc = Wav2Vec2Processor.from_pretrained(MODEL)
    m = Wav2Vec2ForCTC.from_pretrained(MODEL).eval()
    out, i = {}, 0
    while i < len(args):
        f = args[i]; i += 1
        a, sr = sf.read(f, dtype="float32")
        if a.ndim > 1:
            a = a.mean(1)
        s0 = e0 = None
        if i + 1 < len(args) and args[i].replace(".", "").isdigit():
            s0, e0 = float(args[i]), float(args[i + 1]); i += 2
            a = a[int(s0 * sr):int(e0 * sr)]
        w = AF.resample(torch.from_numpy(np.ascontiguousarray(a)), sr, 16000)
        with torch.no_grad():
            ids = m(proc(w.numpy(), sampling_rate=16000, return_tensors="pt").input_values).logits.argmax(-1)
        out[f if s0 is None else f"{f} {s0}-{e0}"] = proc.batch_decode(ids)[0]
    print(json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:])
