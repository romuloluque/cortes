"""Nota de naturalidade da fala (UTMOS22, 1 a 5) — roda no ambiente separado .venv-nota (torch).

Uso: .venv-nota/bin/python app/nota.py a.wav b.wav …  → imprime {"a.wav": 4.12, …}
Funciona sem internet: o código e os pesos ficam no cache do torch (baixados na instalação)."""
import json
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
import torchaudio.functional as AF

REPO = Path.home() / ".cache/torch/hub/tarepan_SpeechMOS_v1.2.0"


def main(files):
    torch.set_num_threads(max(1, (os.cpu_count() or 4) // 2))
    if REPO.exists():
        m = torch.hub.load(str(REPO), "utmos22_strong", source="local", trust_repo=True, progress=False)
    else:
        m = torch.hub.load("tarepan/SpeechMOS:v1.2.0", "utmos22_strong", trust_repo=True, progress=False)
    out = {}
    with torch.no_grad():
        for f in files:
            a, sr = sf.read(f, dtype="float32")
            if a.ndim > 1:
                a = a.mean(1)
            w = torch.from_numpy(np.ascontiguousarray(a))[None]
            if sr != 16000:
                w = AF.resample(w, sr, 16000)
            out[f] = round(float(m(w, 16000).item()), 3)
    print(json.dumps(out))


if __name__ == "__main__":
    main(sys.argv[1:])
