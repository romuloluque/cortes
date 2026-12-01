# uso: .venv-nota/bin/python ouvir.py <job_id>  → fonemas de cada palavra (janela com 60 ms de folga)
import json, sys
sys.path.insert(0, "/Users/romulo/cortes/app")
import numpy as np, soundfile as sf, torch, torchaudio.functional as AF
from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
M = "facebook/wav2vec2-xlsr-53-espeak-cv-ft"
proc = Wav2Vec2Processor.from_pretrained(M); m = Wav2Vec2ForCTC.from_pretrained(M).eval()
jid = sys.argv[1]
a, sr = sf.read(f"/Users/romulo/cortes/data/voz/out/{jid}.wav", dtype="float32")
w = json.load(open(f"/Users/romulo/cortes/data/voz/out/{jid}.json"))
def ph(x):
    t = AF.resample(torch.from_numpy(np.ascontiguousarray(x)), sr, 16000)
    with torch.no_grad():
        ids = m(proc(t.numpy(), sampling_rate=16000, return_tensors="pt").input_values).logits.argmax(-1)
    return proc.batch_decode(ids)[0].replace(" ", "")
# frases inteiras (mais confiável) e palavras
words = [x for x in w if x["w"].strip()]
line, s0 = [], words[0]["s"]
for k, x in enumerate(words):
    line.append(x["w"])
    if x["w"].rstrip().endswith((".", "?", "!", ",")) or k == len(words) - 1:
        print(f'{" ".join(line):60s} {ph(a[int(max(0,s0-0.05)*sr):int((x["e"]+0.1)*sr)])}')
        line = []; s0 = words[k + 1]["s"] if k + 1 < len(words) else 0
