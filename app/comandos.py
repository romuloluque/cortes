"""Comandos no meio do texto da narração.

    [pausa] [pausa 2] [pausa 0,5]        silêncio exato (padrão 1 s, máximo 10 s)
    [devagar]…[/devagar]                 fala mais lenta (0,85×)
    [rápido]…[/rápido]                   fala mais rápida (1,15×)
    [velocidade 1,3]…[/velocidade]       velocidade exata do trecho (0,5 a 2)
    [baixo]…[/baixo]  [alto]…[/alto]     volume do trecho (−6 dB / +4 dB)
    [normal]                             volta velocidade e volume ao padrão
    palavra{como fala}                   pronúncia só naquele ponto: Nando{Nândo}
    [short pause] / [pausa curta]        pausa de 0,4 s     [long pause] / [pausa longa]  pausa de 1,5 s
    [serious] [calm] [curious] [question]  entonação do trecho (também [sério] [calmo] [curioso] [pergunta]);
                                         fecha com [/serious]… ou [normal]. O Qwen3 Base não aceita instrução de
                                         emoção, então a melodia é mexida depois (voz.apply_tones): altura, quanto a
                                         voz sobe e desce e o final da frase. Pergunta também termina a frase com "?".

Sem o fechamento, o comando vale até o fim do texto (ou até o próximo do mesmo tipo / [normal])."""
import re
import unicodedata

CMD = re.compile(r"\[\s*(/?)\s*([^\]\d/][^\]\d]*?)\s*(?:([+-]?\d+(?:[.,]\d+)?)\s*(?:s|seg|segundos?)?)?\s*\]", re.I)
PRON = re.compile(r"([\w'’-]+)\{([^{}]+)\}")

PAUSE = {"pausa", "espera", "esperar", "silencio", "pare"}
SPEED = {"devagar": 0.85, "lento": 0.85, "rapido": 1.15, "depressa": 1.15}
GAIN = {"baixo": -6.0, "alto": 4.0}
PAUSE_FIX = {"short pause": 0.4, "pausa curta": 0.4, "pausa rapida": 0.4, "long pause": 1.5, "pausa longa": 1.5}
TONE = {"serious": "serio", "serio": "serio", "seria": "serio", "calm": "calmo", "calmo": "calmo", "calma": "calmo",
        "curious": "curioso", "curioso": "curioso", "curiosa": "curioso", "question": "pergunta", "pergunta": "pergunta",
        "interrogacao": "pergunta"}
HELP = ("comandos: [pausa 2], [devagar]…[/devagar], [rápido]…[/rápido], [velocidade 1,2]…[/velocidade], "
        "[baixo]…[/baixo], [alto]…[/alto], [serious], [calm], [curious], [question], [normal] e "
        "palavra{pronúncia}")


def _key(s):
    s = unicodedata.normalize("NFKD", s.strip().lower())
    return re.sub(r"\s+", " ", "".join(c for c in s if not unicodedata.combining(c)))


def _num(x):
    return float(x.replace(",", ".")) if x else None


_SHORT = r"\[\s*(?:short pause|pausa curta|pausa rapida|pausa rápida)\s*\]"


def natural(text):
    """Pausa curta vira pontuação, para a voz pausar sozinha (respiração e entonação contínuas, sem emenda):
    no meio da frase → reticências ("ela tem… um nome"); depois de fim de frase → nada (o ponto já pausa).
    Teste 2026-12-01: cortar e colar silêncio soava emendado; com "…" a melodia variou mais (4,45→4,63 st)."""
    t = re.sub(r"([.!?…][\"”']?)\s*" + _SHORT + r"\s*", r"\1 ", text or "", flags=re.I)
    t = re.sub(r"[,;:]?\s*" + _SHORT + r"\s*", "… ", t, flags=re.I)
    return t


def parse(text):
    """→ {"segments": [{"text", "written", "speed", "gain"} | {"pause"}], "written": texto sem comandos}.
    "text" é o que a voz fala (com as pronúncias do ponto); "written" é o que foi escrito (para conferir)."""
    text = text or ""
    segs, speed, gain, pos = [], 1.0, 0.0, 0
    tone = None                                         # entonação do trecho (TONE)

    def add(chunk):
        if tone == "pergunta":                          # cada frase vira um trecho: a subida vai no fim de cada uma
            parts = [p for p in re.split(r"(?<=[.!?…])\s+", chunk) if p.strip()]
            for k, p in enumerate(parts):
                p = re.sub(r"[.!…;:,]*(\s*)$", "", p.rstrip()) + "?" if not p.rstrip().endswith("?") else p.rstrip()
                one(p + (" " if k < len(parts) - 1 or chunk[-1:].isspace() else ""))
        else:
            one(chunk)

    def one(chunk):
        if chunk.strip():
            say = PRON.sub(lambda m: m.group(2), chunk)
            wr = PRON.sub(lambda m: m.group(1), chunk)
            prons = [(m.group(2), m.group(1)) for m in PRON.finditer(chunk)]   # (falado, escrito)
            segs.append({"text": say, "written": wr, "speed": speed, "gain": gain, "prons": prons,
                         **({"tone": tone} if tone else {})})

    for m in CMD.finditer(text):
        add(text[pos:m.start()])
        pos = m.end()
        close, name, val = m.group(1) == "/", _key(m.group(2)), _num(m.group(3))
        if (name in PAUSE or name in PAUSE_FIX) and not close:
            d = PAUSE_FIX.get(name, 1.0) if val is None else val
            if not 0 < d <= 10:
                raise ValueError(f"pausa de {m.group(3)} s: use de 0,1 a 10 segundos")
            if segs and "pause" in segs[-1]:
                segs[-1]["pause"] = min(10.0, segs[-1]["pause"] + d)
            else:
                segs.append({"pause": d})
        elif name in SPEED:
            speed = 1.0 if close else SPEED[name]
        elif name == "velocidade":
            if close:
                speed = 1.0
            else:
                if val is None or not 0.5 <= val <= 2:
                    raise ValueError("velocidade: use um número de 0,5 a 2, ex.: [velocidade 1,2]")
                speed = val
        elif name in TONE:
            tone = None if close else TONE[name]
        elif name in GAIN:
            gain = 0.0 if close else GAIN[name]
        elif name == "normal":
            speed, gain, tone = 1.0, 0.0, None
        else:
            raise ValueError(f"comando desconhecido [{m.group(0)[1:-1].strip()}] — {HELP}")
    add(text[pos:])
    written = " ".join(s["written"] for s in segs if "written" in s)
    return {"segments": segs, "written": re.sub(r"[ \t]+", " ", written).strip()}


def plain(text):
    """Texto sem comandos, para contar letras/tempo e conferir a fala."""
    try:
        return parse(text)["written"]
    except ValueError:
        return CMD.sub(" ", PRON.sub(lambda m: m.group(1), text or ""))


def has_commands(text):
    return bool(CMD.search(text or "") or PRON.search(text or ""))
