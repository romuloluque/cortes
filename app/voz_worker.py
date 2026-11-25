"""Processo de voz (roda no .venv-voz com MLX). Mantém o modelo carregado entre pedidos.

Protocolo: uma linha JSON por pedido no stdin; respostas JSON por linha no stdout.
  {"id": "...", "op": "design", "instruct": "...", "text": "...", "out": "x.wav"}
  {"id": "...", "op": "speak", "text": "...", "ref_audio": "r.wav", "ref_text": "...", "out": "x.wav", "speed": 1.0}
Respostas: {"id", "progress": 0..1} durante; {"id", "ok": true, "duration": s} ou {"id", "ok": false, "error": "..."} no fim.
Fecha sozinho depois de IDLE segundos sem pedidos (libera a memória do Mac).
"""
import json
import os
import re
import select
import sys
import time
import traceback

import numpy as np
import soundfile as sf

IDLE = int(os.environ.get("VOZ_IDLE", "600"))
MODELS = {
    "base": os.environ.get("VOZ_MODEL_BASE", "mlx-community/Qwen3-TTS-12Hz-1.7B-Base-8bit"),
    "design": os.environ.get("VOZ_MODEL_DESIGN", "mlx-community/Qwen3-TTS-12Hz-1.7B-VoiceDesign-bf16"),
    "kokoro": "mlx-community/Kokoro-82M-bf16",     # vozes brasileiras (pronúncia pt-BR pelo espeak): viram referência
}
_loaded = {"kind": None, "model": None}
_real_stdout = sys.stdout
sys.stdout = sys.stderr            # bibliotecas que imprimem não quebram o protocolo


def send(obj):
    _real_stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
    _real_stdout.flush()


def model(kind):
    if _loaded["kind"] != kind:
        _loaded["model"] = None                        # um modelo por vez: o Mac tem pouca memória
        import gc
        gc.collect()
        from mlx_audio.tts.utils import load_model
        _loaded["model"] = load_model(MODELS[kind])
        _loaded["kind"] = kind
    return _loaded["model"]


def split_text(text, limit=220):
    """Divide em frases (e frases longas em vírgulas) para a voz não perder o fôlego em textos longos.
    Devolve [(trecho, pausa_depois_em_s)]."""
    out = []
    for para in [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]:
        sents = re.findall(r"[^.!?…]+[.!?…]+[\"'”)]*|[^.!?…]+$", para.replace("\n", " "))
        sents = [s.strip() for s in sents if s.strip()]
        buf = ""
        for s in sents:
            parts = [s] if len(s) <= limit else re.split(r"(?<=[,;:])\s+", s)
            for p in parts:
                if buf and len(buf) + 1 + len(p) > limit:
                    out.append([buf, 0.28]); buf = p
                else:
                    buf = (buf + " " + p).strip()
        if buf:
            out.append([buf, 0.28])
        if out:
            out[-1][1] = 0.55                          # pausa maior entre parágrafos
    if out:
        out[-1][1] = 0.0
    return out


def gen(m, chunk, **kw):
    r = list(m.generate(text=chunk, **kw)) if "instruct" not in kw else list(m.generate_voice_design(text=chunk, **kw))
    return np.concatenate([np.array(x.audio, dtype=np.float32) for x in r])


def handle(req):
    rid, op = req["id"], req["op"]
    if op == "ping":
        return {"id": rid, "ok": True}
    if op == "design":
        m = model("design")
        a = gen(m, req["text"], language=req.get("language", "Portuguese"), instruct=req["instruct"])
        sr = m.sample_rate
    elif op == "kokoro":
        m = model("kokoro")
        a = np.concatenate([np.array(x.audio, dtype=np.float32) for x in
                            m.generate(text=req["text"], voice=req["voice"], lang_code="p", speed=float(req.get("speed", 1)))])
        sr = 24000
    elif op == "speak":
        m = model("base")
        chunks = split_text(req["text"])
        if not chunks:
            raise ValueError("texto vazio")
        sr, pieces = m.sample_rate, []
        for i, (c, pause) in enumerate(chunks):
            kw = dict(ref_audio=req["ref_audio"], ref_text=req["ref_text"], lang_code=req.get("lang", "portuguese"))
            if req.get("temperature"):
                kw["temperature"] = float(req["temperature"])
            a = gen(m, c, **kw)
            # tira silêncio sobrando no começo/fim de cada trecho, mantendo a pausa natural
            nz = np.nonzero(np.abs(a) > 0.01)[0]
            if len(nz):
                a = a[max(0, nz[0] - int(0.03 * sr)): nz[-1] + int(0.08 * sr)]
            pieces += [a, np.zeros(int(pause * sr), np.float32)]
            send({"id": rid, "progress": (i + 1) / len(chunks)})
        a = np.concatenate(pieces)
    else:
        raise ValueError("operação desconhecida: " + op)
    peak = float(np.abs(a).max() or 1)
    a = a / peak * 0.89                                # pico em -1 dB
    sf.write(req["out"], a, sr)
    return {"id": rid, "ok": True, "duration": len(a) / sr}


def main():
    send({"ready": True})
    last = time.time()
    while True:
        r, _, _ = select.select([sys.stdin], [], [], 5)
        if not r:
            if time.time() - last > IDLE:
                return
            continue
        line = sys.stdin.readline()
        if not line:
            return
        last = time.time()
        try:
            req = json.loads(line)
        except Exception:
            continue
        try:
            send(handle(req))
        except Exception as e:
            traceback.print_exc()
            send({"id": req.get("id"), "ok": False, "error": str(e)[:400]})
        last = time.time()


if __name__ == "__main__":
    main()
