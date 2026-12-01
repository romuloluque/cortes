# .venv-nota: ouve cada frase e alinha fonemas ouvidos × esperados; confere a vogal tônica das palavras marcadas
import json, sys, re
from difflib import SequenceMatcher
import numpy as np, soundfile as sf, torch, torchaudio.functional as AF
from transformers import Wav2Vec2ForCTC, Wav2Vec2Processor
M = "facebook/wav2vec2-xlsr-53-espeak-cv-ft"
proc = Wav2Vec2Processor.from_pretrained(M); m = Wav2Vec2ForCTC.from_pretrained(M).eval()
D = "/Users/romulo/cortes/data/voz/teste"
SYM = re.compile(r"tʃ|dʒ|[a-zɐɑɒæɛɔəɨɪʊʌøœyɲʎŋɾɹʁʒʃχɡβðθɣ]")
CLS = {"ɛ": "e", "ɔ": "o", "ɐ": "a", "ə": "a", "ʊ": "u", "ɪ": "i", "ɨ": "i", "y": "i", "æ": "a", "ʌ": "a", "ɑ": "a",
       "ɾ": "r", "ɹ": "r", "ʁ": "r", "χ": "r", "h": "r", "ɡ": "g", "tʃ": "t", "dʒ": "d"}
cls = lambda p: CLS.get(p, p)
res = {"ok": 0, "bad": []}
for jid in sys.argv[1:]:
    a, sr = sf.read(f"/Users/romulo/cortes/data/voz/out/{jid}.wav", dtype="float32")
    for sg in json.load(open(f"{D}/esp_{jid}.json")):
        x = a[int(max(0, sg["s"] - 0.1) * sr):int((sg["e"] + 0.15) * sr)]
        t = AF.resample(torch.from_numpy(np.ascontiguousarray(x)), sr, 16000)
        with torch.no_grad():
            ids = m(proc(t.numpy(), sampling_rate=16000, return_tensors="pt").input_values).logits.argmax(-1)
        heard = SYM.findall(proc.batch_decode(ids)[0].replace(" ", ""))
        exp, tgt = [], []          # tgt: (índice em exp, palavra, vogal pedida)
        for w in sg["words"]:
            ipa = w["ipa"]
            k = ipa.find("ˈ")
            syms_before = SYM.findall(ipa[:k]) if k >= 0 else []
            syms = SYM.findall(ipa.replace("ˈ", ""))
            if w["want"] and k >= 0:
                after = SYM.findall(ipa[k + 1:])
                vi = next((i for i, p in enumerate(after) if cls(p) in "eo"), None)
                if vi is not None:
                    tgt.append((len(exp) + len(syms_before) + vi, w["w"], w["want"]))
            exp += syms
        mp = {}
        for op, i1, i2, j1, j2 in SequenceMatcher(None, [cls(p) for p in exp], [cls(p) for p in heard], autojunk=False).get_opcodes():
            if op in ("equal", "replace") and i2 - i1 == j2 - j1:
                for i, j in zip(range(i1, i2), range(j1, j2)):
                    mp[i] = j
        for idx, w, want in tgt:
            if idx not in mp:
                continue
            h = heard[mp[idx]]
            if cls(h) != cls(want):
                continue                       # não alinhou na vogal certa
            if h == want:
                res["ok"] += 1
            else:
                ctx = "".join(heard[max(0, mp[idx] - 3):mp[idx] + 4])
                res["bad"].append((w, want, h, ctx, jid))
print(f"certas: {res['ok']}  erradas: {len(res['bad'])}")
for w, want, h, ctx, jid in res["bad"]:
    print(f"  {w:16s} pedi {want} ouvi {h}   …{ctx}…")
