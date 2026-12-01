# Ouve o fim da fala antes de cada pausa de comando ([short pause]/[long pause]) para ver se a última palavra
# saiu inteira. Pausa de comando = silêncio que contém zeros digitais (inseridos pelo gerador).
# uso: .venv-nota/bin/python fim_pausa.py <job>…
import json, re, subprocess, sys, urllib.request
import numpy as np, soundfile as sf, torch, torchaudio.functional as AF
from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
M = "facebook/wav2vec2-xlsr-53-espeak-cv-ft"
proc = Wav2Vec2Processor.from_pretrained(M); m = Wav2Vec2ForCTC.from_pretrained(M).eval()
OUT = "/Users/romulo/cortes/data/voz/out"
jobs = {j["id"]: j for j in json.load(urllib.request.urlopen("http://127.0.0.1:8765/api/voz/jobs"))}
def ph(x, sr):
    t = AF.resample(torch.from_numpy(np.ascontiguousarray(x)), sr, 16000)
    with torch.no_grad():
        ids = m(proc(t.numpy(), sampling_rate=16000, return_tensors="pt").input_values).logits.argmax(-1)
    return proc.batch_decode(ids)[0].replace(" ", "")
for jid in sys.argv[1:]:
    a, sr = sf.read(f"{OUT}/{jid}.wav", dtype="float32")
    if a.ndim > 1: a = a.mean(1)
    r = subprocess.run(["ffmpeg", "-i", f"{OUT}/{jid}.wav", "-af", "silencedetect=n=-45dB:d=0.2", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    sil = list(zip([float(x) for x in re.findall(r"silence_start: ([\d.]+)", r)],
                   [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r)]))
    txt = jobs[jid]["text"]
    want = [re.sub(r"\[[^\]]*\]", "", x).split()[-2:] for x in re.split(r"\[(?:short|long) pause\]", txt)[:-1]]
    cmd = [(s, e) for s, e in sil if (np.abs(a[int(s * sr):int(e * sr)]) < 1e-6).sum() > 0.1 * sr]
    print("==", jobs[jid]["title"], f"({len(cmd)} pausas de comando, {len(want)} no texto)")
    for k, (s, e) in enumerate(cmd):
        w = " ".join(want[k]) if k < len(want) else "?"
        print(f"  {s:6.2f}s  {w:28s} → …{ph(a[int(max(0, s - 0.9) * sr):int((s + 0.05) * sr)], sr)}")
