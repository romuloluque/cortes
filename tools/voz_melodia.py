# Gera N versões de um trecho na NOSSA voz (mesmo timbre) e ordena pela semelhança de melodia com um áudio-alvo
# do mesmo texto (contorno de F0 em semitons, alinhado no tempo por DTW). A melhor pode virar nova referência:
# o timbre continua o nosso, o jeito de falar fica o do alvo.
# uso: .venv-voz/bin/python tools/voz_melodia.py alvo.wav t0 t1 "texto" pasta_saida N [--temp 0.8] [--voice v_x]
#      [--ref r.wav --ref_text "..."]
import argparse, json, os, subprocess, sys
import numpy as np, soundfile as sf
ap = argparse.ArgumentParser()
ap.add_argument("alvo"); ap.add_argument("t0", type=float); ap.add_argument("t1", type=float); ap.add_argument("texto")
ap.add_argument("out"); ap.add_argument("n", type=int); ap.add_argument("--temp", type=float, default=0.8)
ap.add_argument("--voice", default="v_1760da658b"); ap.add_argument("--ref"); ap.add_argument("--ref_text")
o = ap.parse_args(); os.makedirs(o.out, exist_ok=True)
sys.path.insert(0, "/Users/romulo/cortes")
from app import voz, texto
from app.voz_worker import model, gen, trim
v = voz.voice(o.voice)
kw = dict(ref_audio=o.ref or str(voz.VOICES / v["id"] / "ref.wav"), ref_text=o.ref_text or v["ref_text"],
          lang_code="portuguese", temperature=o.temp)
m = model("base"); said = texto.normalize(o.texto, voz.pronunciations())
for i in range(o.n):
    a = trim(gen(m, said, **kw), m.sample_rate)
    sf.write(f"{o.out}/take{i:02d}.wav", a, m.sample_rate); print("take", i, flush=True)
# nota de melodia (no .venv, que tem o praat)
r = subprocess.run(["/Users/romulo/cortes/.venv/bin/python", "/Users/romulo/cortes/tools/voz_melodia_nota.py", o.alvo,
                    str(o.t0), str(o.t1), *[f"{o.out}/take{i:02d}.wav" for i in range(o.n)]], capture_output=True, text=True)
print(r.stdout, r.stderr[-500:])
