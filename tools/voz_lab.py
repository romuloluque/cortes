# Laboratório de voz: gera um texto pelo MESMO caminho do sistema (comandos → texto falado → motor → acabamento),
# mas fora da fila, trocando modelo/temperatura/tamanho de trecho/voz de referência. Para comparar versões.
# uso: .venv-voz/bin/python tools/voz_lab.py <texto.txt> <saida.wav> [--model 8bit|bf16|0.6b] [--temp 0.5]
#      [--limit 250] [--voice v_xxx] [--top_p 0.9] [--rep 1.05] [--no-check]
import argparse, json, os, subprocess, sys, tempfile
ap = argparse.ArgumentParser()
ap.add_argument("txt"); ap.add_argument("out")
ap.add_argument("--model", default="8bit"); ap.add_argument("--temp", type=float, default=0.5)
ap.add_argument("--limit", type=int, default=250); ap.add_argument("--voice", default="v_1760da658b")
ap.add_argument("--top_p", type=float); ap.add_argument("--rep", type=float); ap.add_argument("--no-check", action="store_true")
ap.add_argument("--ref"); ap.add_argument("--ref_text"); ap.add_argument("--takes", type=int, default=1)
a = ap.parse_args()
M = {"8bit": "mlx-community/Qwen3-TTS-12Hz-1.7B-Base-8bit", "bf16": "mlx-community/Qwen3-TTS-12Hz-1.7B-Base-bf16",
     "0.6b": "mlx-community/Qwen3-TTS-12Hz-0.6B-Base-bf16"}
os.environ["VOZ_MODEL_BASE"] = M.get(a.model, a.model)
sys.path.insert(0, "/Users/romulo/cortes")
from app import comandos, texto, voz, config
from app import voz_worker as W
W.MODELS["base"] = os.environ["VOZ_MODEL_BASE"]
if a.top_p or a.rep:                                    # parâmetros extras de amostragem, passados ao generate
    _g = W.gen
    def gen(m, chunk, **kw):
        if a.top_p: kw["top_p"] = a.top_p
        if a.rep: kw["repetition_penalty"] = a.rep
        return _g(m, chunk, **kw)
    W.gen = gen
v = voz.voice(a.voice)
cmd = comandos.parse(open(a.txt).read())
P = voz.pronunciations()
segs = [sg if "pause" in sg else dict({k: x for k, x in sg.items() if k != "tone"}, text=texto.normalize(sg["text"], P))
        for sg in cmd["segments"]]
d = tempfile.mkdtemp()
raw = f"{d}/raw.wav"
req = {"id": "lab", "op": "speak", "segments": [{"pause": sg["pause"]} if "pause" in sg else {"text": sg["text"]} for sg in segs],
       "wild": [], "ref_audio": a.ref or str(voz.VOICES / v["id"] / "ref.wav"), "ref_text": a.ref_text or v["ref_text"], "out": raw,
       "temperature": a.temp, "limit": a.limit, "takes": a.takes}
if not a.no_check:
    req["check"] = {"whisper": config.WHISPER_BIN, "model": str(config.WHISPER_MODEL)}
res = W.handle(req)
voz.finish_audio(raw, a.out if os.path.isabs(a.out) else os.path.abspath(a.out), segs, res.get("regions") or [], 1.0)
print(json.dumps({"out": a.out, "retries": res.get("retries"), "issues": len(res.get("issues") or [])}), file=sys.__stderr__)
