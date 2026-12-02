# Nota de "parecido com o alvo" (0–100): junta ritmo, melodia, fim de frase, distribuição de volume,
# nível das pausas e duração das pausas por pontuação. Compara cada arquivo com o alvo (ElevenLabs).
# uso: .venv/bin/python tools/voz_parecido.py alvo.wav texto_alvo.txt  a.wav texto_a.txt  [b.wav texto_b.txt …]
import json, subprocess, sys
import numpy as np, parselmouth
def feats(wav, txt):
    s = parselmouth.Sound(wav); it = s.to_intensity(time_step=0.01, minimum_pitch=75); I = it.values[0]; xs = it.xs()
    pt = s.to_pitch(time_step=0.01, pitch_floor=60, pitch_ceiling=400)
    P = np.nan_to_num(np.array([pt.get_value_at_time(x) for x in xs]))
    pk = np.percentile(I, 95); f0 = P[P > 0]; st = 12 * np.log2(f0 / np.median(f0))
    q = I < pk - 28; ends = []; k = 0; n = len(I); talk = 0
    while k < n:
        if not q[k]:
            j = k
            while j + 1 < n and not q[j + 1]: j += 1
            if j - k > 60:
                seg = I[k:j + 1] - pk; ends.append(seg[-15:].mean() - seg[:-15].mean())
            talk += j - k + 1; k = j + 1
        else: k += 1
    vh, _ = np.histogram((I - pk)[P > 0], bins=[-28, -20, -12, -6, -2, 10]); vh = vh / vh.sum()
    ph, _ = np.histogram((I - pk)[I < pk - 28], bins=[-200, -60, -50, -40, -28]); ph = ph / max(1, ph.sum())
    sty = json.loads(subprocess.run(["/Users/romulo/cortes/.venv/bin/python", "/Users/romulo/cortes/tools/voz_estilo.py", wav, txt],
                                    capture_output=True, text=True).stdout)
    pz = {c: sty[c]["media"] for c in ("ponto", "vírgula", "reticências", "parágrafo", "pergunta") if c in sty}
    return {"f0dp": np.std(st), "queda": np.mean(ends), "volume": vh, "pausa_nivel": ph, "pausas": pz,
            "dur": s.duration, "resp": sty["_resumo"]["resp_por_min"]}
import os, pickle
_c = sys.argv[1] + ".feats.pkl"                 # o alvo não muda: mede uma vez só
if os.path.exists(_c): alvo = pickle.load(open(_c, "rb"))
else: alvo = feats(sys.argv[1], sys.argv[2]); pickle.dump(alvo, open(_c, "wb"))
print(f"{'arquivo':34s} {'NOTA':>5}  melodia  fim-frase  volume  ar-pausa  pausas  duração  resp/min")
for wav, txt in zip(sys.argv[3::2], sys.argv[4::2]):
    f = feats(wav, txt)
    d_mel = min(1, abs(f["f0dp"] - alvo["f0dp"]) / 1.5)
    d_fim = min(1, abs(f["queda"] - alvo["queda"]) / 4)
    d_vol = min(1, np.abs(f["volume"] - alvo["volume"]).sum() / 0.6)
    d_ar = min(1, np.abs(f["pausa_nivel"] - alvo["pausa_nivel"]).sum() / 1.2)
    cs = [c for c in alvo["pausas"] if c in f["pausas"]]
    d_pz = min(1, np.mean([abs(f["pausas"][c] - alvo["pausas"][c]) / max(0.15, alvo["pausas"][c]) for c in cs]) / 1.0)
    d_dur = min(1, abs(f["dur"] - alvo["dur"]) / alvo["dur"] / 0.15)
    d_resp = min(1, abs(f["resp"] - alvo["resp"]) / max(5, alvo["resp"]))
    w = {"mel": 2, "fim": 2, "vol": 2, "ar": 1.5, "pz": 2, "dur": 1, "resp": 1}
    D = (w["mel"]*d_mel + w["fim"]*d_fim + w["vol"]*d_vol + w["ar"]*d_ar + w["pz"]*d_pz + w["dur"]*d_dur + w["resp"]*d_resp) / sum(w.values())
    print(f"{wav.split('/')[-1][:34]:34s} {100*(1-D):5.1f}  {f['f0dp']:5.2f}   {f['queda']:6.1f}   {1-d_vol:5.2f}   {1-d_ar:5.2f}   {1-d_pz:5.2f}  {f['dur']:6.1f}   {f['resp']:5.1f}")
