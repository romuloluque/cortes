# .venv do cortes: segmentos do whisper (tempo) + pronúncia esperada por palavra (espeak, com a vogal tônica
# trocada pela que o texto marcado pede). Saída: esp_<job>.json
import json, sys, re, subprocess, tempfile, unicodedata
sys.path.insert(0, "/Users/romulo/cortes")
from app import texto, config, voz
jid = sys.argv[1]
wav = f"/Users/romulo/cortes/data/voz/out/{jid}.wav"
with tempfile.TemporaryDirectory() as d:
    subprocess.run(["ffmpeg", "-loglevel", "error", "-i", wav, "-ar", "16000", "-ac", "1", f"{d}/a.wav"], check=True)
    subprocess.run([config.WHISPER_BIN, "-m", str(config.WHISPER_MODEL), "-f", f"{d}/a.wav", "-l", "pt", "-ojf", "-of",
                    f"{d}/w", "-t", "8", "-np", "-ml", "1", "-sow"], capture_output=True, check=True)
    raw = json.load(open(f"{d}/w.json"))
# junta palavras em frases pela pontuação
segs, cur = [], None
for s in raw["transcription"]:
    t = s["text"]
    if not t.strip():
        continue
    a, b = s["offsets"]["from"] / 1000, s["offsets"]["to"] / 1000
    if cur is None:
        cur = {"t": "", "s": a}
    cur["t"] += t; cur["e"] = b
    if re.search(r"[.!?,;:]\s*$", t):
        segs.append(cur); cur = None
if cur:
    segs.append(cur)
P = voz.pronunciations()
def esp(word):
    r = subprocess.run(["espeak-ng", "-v", "pt-br", "-q", "--ipa", word], capture_output=True, text=True).stdout.strip()
    return r.replace("ˌ", "")
out = []
for sg in segs:
    marked = texto.normalize(sg["t"], P)
    words = []
    for w in re.findall(r"[A-Za-zÀ-ÿ]+", marked):
        plain = "".join(c for c in unicodedata.normalize("NFKD", w) if not unicodedata.combining(c) or c == "̃")
        plain = unicodedata.normalize("NFC", plain)
        ipa = esp(plain.lower())
        mk = re.search(r"[éêóô]", w)
        want = None
        if mk and not re.search(r"[éêóô][mn]", w):
            want = {"é": "ɛ", "ê": "e", "ó": "ɔ", "ô": "o"}[mk.group(0)]
        words.append({"w": w, "ipa": ipa, "want": want})
    out.append({"s": sg["s"], "e": sg["e"], "text": marked, "words": words})
json.dump(out, open(f"/Users/romulo/cortes/data/voz/teste/esp_{jid}.json", "w"), ensure_ascii=False)
print(len(out), "frases")
