# Lista as pausas reais de uma narração (silêncio ≥0.25 s) com a palavra antes/depois, e confere os comandos
# [short pause]/[long pause] do texto: pausa curta deve ter ≥0.3 s, longa ≥1.0 s; aponta pausa longa demais
# (>1.8 s fora de comando) e silêncio no meio de palavra (corte).
import json, re, subprocess, sys, urllib.request
OUT = "/Users/romulo/cortes/data/voz/out"
jobs = {j["id"]: j for j in json.load(urllib.request.urlopen("http://127.0.0.1:8765/api/voz/jobs"))}
for jid in sys.argv[1:]:
    words = json.load(open(f"{OUT}/{jid}.json"))
    r = subprocess.run(["ffmpeg", "-i", f"{OUT}/{jid}.wav", "-af", "silencedetect=n=-38dB:d=0.25", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r)]
    en = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r)]
    sil = list(zip(st, en))
    text = jobs[jid]["text"]
    cmds = re.findall(r"\[(short pause|long pause|pausa[^\]]*)\]", text)
    print(f"== {jobs[jid]['title']}  comandos: {len(cmds)} ({cmds.count('short pause')} curtas, {cmds.count('long pause')} longas)")
    probs = []
    for a, b in sil:
        before = [w for w in words if w["e"] <= a + 0.15]
        after = [w for w in words if w["s"] >= b - 0.15]
        inside = [w for w in words if w["s"] < a - 0.1 and w["e"] > b + 0.1]
        wb = before[-1]["w"] if before else "^"; wa = after[0]["w"] if after else "$"
        tag = ""
        if inside: tag = "  << SILÊNCIO DENTRO DE '%s'" % inside[0]["w"]
        elif b - a > 1.8: tag = "  << longa"
        print(f"  {a:6.2f} {b-a:4.2f}s  {wb:>16} | {wa}{tag}")
