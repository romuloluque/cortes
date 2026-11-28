"""Abaixa a música onde há voz (curva de volume calculada pela narração) e grava a trilha abaixada."""
import subprocess, sys
import numpy as np
MUS, VOZ, OUT = sys.argv[1:4]   # uso: python abaixar_musica.py musica.flac narracao.wav saida.wav
SR, BASE, DUCK = 48000, -5.0, -13.0          # música −5 dB; −13 dB a mais embaixo da voz
voz = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", VOZ, "-ac", "1",
                                    "-ar", str(SR), "-f", "f32le", "-"], capture_output=True, check=True).stdout, np.float32)
fr = SR // 100                                 # 10 ms
n = len(voz) // fr
rms = np.sqrt((voz[:n * fr].reshape(-1, fr) ** 2).mean(1) + 1e-12)
fala = rms > 10 ** (-45 / 20)
# antecipa 0,15 s e segura 0,35 s (não sobe a música entre palavras)
k = np.zeros(n, bool)
for i in np.nonzero(fala)[0]:
    k[max(0, i - 15):i + 35] = True
alvo = np.where(k, BASE + DUCK, BASE)
g = np.empty(n); cur = BASE
for i in range(n):                             # desce em ~0,12 s, sobe em ~0,6 s
    a = 0.08 if alvo[i] < cur else 0.016
    cur += (alvo[i] - cur) * a; g[i] = cur
gain = 10 ** (g / 20)
p_in = subprocess.Popen(["ffmpeg", "-v", "error", "-i", MUS, "-ar", str(SR), "-ac", "2", "-f", "f32le", "-"], stdout=subprocess.PIPE)
p_out = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", "pcm_s24le", OUT], stdin=subprocess.PIPE)
pos, blk = 0, SR * 10
while True:
    b = p_in.stdout.read(blk * 8)
    if not b: break
    x = np.frombuffer(b, np.float32).reshape(-1, 2).copy()
    t = (pos + np.arange(len(x))) / fr
    x *= np.interp(t, np.arange(n), gain, right=10 ** (BASE / 20))[:, None]
    p_out.stdin.write(x.astype(np.float32).tobytes()); pos += len(x)
p_out.stdin.close(); p_out.wait(); p_in.wait()
print(f"voz em {k.mean()*100:.0f}% do tempo")
