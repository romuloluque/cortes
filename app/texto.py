"""Prepara o texto para a voz em português do Brasil: tudo que não é palavra vira palavra falada.

"R$ 7.299,90" → "sete mil duzentos e noventa e nove reais e noventa centavos"; "15/03/2025" → "quinze de março de
dois mil e vinte e cinco"; "14h30" → "quatorze e trinta"; "35%" → "trinta e cinco por cento"; "1º" → "primeiro";
"GTA" → "gê tê á"; emojis e links saem. Também aplica o dicionário de pronúncias do usuário.
Usado na narração (antes de gerar) e na conferência (o que o whisper ouviu passa pelo mesmo filtro).
"""
import re
import unicodedata

from num2words import num2words

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro"]
LETRAS = {"a": "á", "b": "bê", "c": "cê", "d": "dê", "e": "é", "f": "éfe", "g": "gê", "h": "agá", "i": "í", "j": "jota",
          "k": "cá", "l": "éle", "m": "ême", "n": "êne", "o": "ó", "p": "pê", "q": "quê", "r": "érre", "s": "ésse",
          "t": "tê", "u": "ú", "v": "vê", "w": "dáblio", "x": "xis", "y": "ípsilon", "z": "zê"}
# siglas que se falam como palavra (não soletrar)
FALA = {"EUA": "Estados Unidos", "UE": "União Europeia", "RJ": "Rio de Janeiro", "SP": "São Paulo", "BH": "Belo Horizonte",
        "IA": "í á", "TV": "tê vê", "PC": "pê cê", "CEO": "cê é ó", "DJ": "dí djêi", "MC": "ême cê", "VAR": "var"}
PALAVRA = {"ONU", "OTAN", "NASA", "FIFA", "UNESCO", "PIX", "INSS", "FGTS", "ENEM", "SUS", "DETRAN", "IBAMA", "PETROBRAS",
           "UFO", "OVNI", "AIDS", "LOL", "COVID", "UNICEF", "MEC", "IPVA", "IPTU", "CEP", "ONG", "OK"}
ABREV = {"dr": "doutor", "dra": "doutora", "sr": "senhor", "sra": "senhora", "srta": "senhorita", "prof": "professor",
         "profa": "professora", "etc": "etcétera", "vs": "versus", "obs": "observação", "pág": "página", "tel": "telefone",
         "av": "avenida", "aprox": "aproximadamente", "min": "minutos", "máx": "máximo", "mín": "mínimo"}
UNIDADES = {"km/h": ("quilômetro por hora", "quilômetros por hora"), "km": ("quilômetro", "quilômetros"),
            "kg": ("quilo", "quilos"), "cm": ("centímetro", "centímetros"), "mm": ("milímetro", "milímetros"),
            "m²": ("metro quadrado", "metros quadrados"), "ml": ("mililitro", "mililitros"), "l": ("litro", "litros"),
            "°c": ("grau", "graus"), "°": ("grau", "graus"), "gb": ("gigabyte", "gigabytes"), "mb": ("megabyte", "megabytes"),
            "tb": ("terabyte", "terabytes"), "fps": ("quadro por segundo", "quadros por segundo"), "hz": ("hertz", "hertz"),
            "mil": ("mil", "mil"), "mi": ("milhão", "milhões"), "bi": ("bilhão", "bilhões"), "tri": ("trilhão", "trilhões")}


def _n(x, fem=False):
    s = num2words(x, lang="pt_BR").replace(",", "")          # sem vírgula no meio do número (viraria pausa)
    if fem:                                       # "duas", "uma", "duzentas"…
        s = re.sub(r"\bum\b", "uma", s)
        s = re.sub(r"\bdois\b", "duas", s)
        s = re.sub(r"(\w+)entos\b", r"\1entas", s)
    return s


def _num(txt):
    """'7.299,90' → 7299.90 (padrão brasileiro: ponto separa milhar, vírgula decimal)."""
    t = txt.replace(".", "") if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", txt) else txt
    return float(t.replace(",", ".")) if "," in t else int(t)


def _decimal(v):
    i, d = str(v).split(".") if "." in str(v) else (str(v), "")
    if not d or set(d) == {"0"}:
        return _n(int(i))
    zeros = len(d) - len(d.lstrip("0"))
    return _n(int(i)) + " vírgula " + " ".join(["zero"] * zeros) + (" " + _n(int(d)) if d.strip("0") else "")


def _money(m):
    v = _num(m.group(1))
    reais, cent = int(v), round((v - int(v)) * 100) if isinstance(v, float) else 0
    out = []
    if reais:
        out.append(_n(reais) + (" de" if reais >= 1_000_000 and reais % 1_000_000 == 0 else "") + (" real" if reais == 1 else " reais"))
    if cent:
        out.append(_n(cent) + (" centavo" if cent == 1 else " centavos"))
    return " e ".join(out) or "zero reais"


def _ordinal(m):
    n, suf = int(m.group(1)), m.group(2).lower()
    s = num2words(n, lang="pt_BR", to="ordinal")
    return re.sub(r"o\b", "a", s) if suf in ("ª", "a") else s


def _date(m):
    d, mo = int(m.group(1)), int(m.group(2))
    if not (1 <= d <= 31 and 1 <= mo <= 12):
        return m.group(0)
    y = m.group(3)
    s = ("primeiro" if d == 1 else _n(d)) + " de " + MESES[mo - 1]
    if y:
        y = int(y) + (2000 if len(y) == 2 else 0)
        s += " de " + _n(y)
    return s


def _hour(m):
    h, mi = int(m.group(1)), int((m.group(2) if m.lastindex and m.lastindex > 1 else 0) or 0)
    if h > 24 or mi > 59:
        return m.group(0)
    s = _n(h, fem=True) + (" hora" if h == 1 else " horas") if not mi else _n(h, fem=True) + " e " + _n(mi)
    return s


MASC_A = re.compile(r"(ma|mas|dia|dias|pa|pas|ta|tas|cara|caras|guarda|guardas|atleta|atletas|goleiro)$")


def _feminine(word):
    """'duas horas', 'uma pessoa', 'duzentas casas'; mas 'dois dias', 'dois problemas', 'dois mapas'."""
    w = word.lower()
    return bool(re.search(r"(a|as|ã|ãs|ção|ções|dade|dades|gem|gens)$", w)) and not MASC_A.search(w) or w in (
        "vez", "vezes", "mulher", "mulheres", "mãe", "mães", "noite", "noites", "tarde", "tardes", "ponte", "pontes",
        "fase", "fases", "parte", "partes", "chave", "chaves", "nave", "naves", "série", "séries", "temporada")


def _acronym(m):
    w = m.group(0)
    if w in FALA:
        return FALA[w]
    if w in PALAVRA or len(w) > 5 or not w.isalpha():
        return w
    return " ".join(LETRAS.get(c.lower(), c) for c in w)


def _unit(m):
    v, u = _num(m.group(1)), m.group(2).lower()
    one, many = UNIDADES[u]
    if u == "mil":                                # "1,5 mil" → "mil e quinhentos"
        return _n(int(round(v * 1000)))
    if u in ("mi", "bi", "tri"):                  # "1,5 mi" → "um milhão e meio"
        if isinstance(v, float) and abs(v - int(v) - 0.5) < 1e-9:
            return f"{_n(int(v))} {one if int(v) == 1 else many} e meio"
        return (_decimal(v) if isinstance(v, float) else _n(v)) + " " + (one if v == 1 else many)
    return (_decimal(v) if isinstance(v, float) else _n(v)) + " " + (one if v == 1 else many)


class m2:                                         # imita um match para reaproveitar _acronym
    def __init__(self, w):
        self.w = w

    def group(self, _=0):
        return self.w


def normalize(text, dictionary=None, tonica=True):
    t = unicodedata.normalize("NFC", text or "")
    for k, v in (dictionary or {}).items():       # pronúncias do usuário primeiro (palavra inteira, sem maiúsculas)
        if k.strip():
            t = re.sub(r"(?<!\w)" + re.escape(k.strip()) + r"(?!\w)",       # mantém a maiúscula do início
                       lambda m, v=v: v[:1].upper() + v[1:] if m.group(0)[:1].isupper() and v[:1].islower() else v, t,
                       flags=re.I)
    t = re.sub(r"https?://\S+|www\.\S+", "", t)
    t = re.sub(r"[\U0001F000-\U0001FFFF☀-➿️‍]", "", t)      # emojis
    t = re.sub(r"@(\w+)", r"arroba \1", t)
    t = re.sub(r"#(\w+)", r"\1", t)
    t = t.replace("—", ", ").replace("–", ", ").replace("…", "...").replace("&", " e ")
    t = re.sub(r"R\$\s*(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)", _money, t)
    t = re.sub(r"US\$\s*(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)", lambda m: _money(m).replace("reais", "dólares").replace("real", "dólar"), t)
    t = re.sub(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}|\d{2}))?\b", _date, t)
    t = re.sub(r"\b(\d{1,2})[hH:](\d{2})\b", _hour, t)
    t = re.sub(r"\b(\d{1,2})[hH]\b", _hour, t)
    t = re.sub(r"\b(\d+)\s*([ºª°](?!c|C)|o\b|a\b)(?=\s|[.,;!?]|$)", lambda m: _ordinal(m) if m.group(2) in "ºª" else m.group(0), t)
    t = re.sub(r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)\s*%", lambda m: (_decimal(_num(m.group(1))) if "," in m.group(1) else _n(_num(m.group(1)))) + " por cento", t)
    t = re.sub(r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)\s*(km/h|km|kg|cm|mm|m²|ml|°C|°c|°|GB|MB|TB|gb|mb|tb|fps|Hz|hz|mil|mi|bi|tri)\b",
               _unit, t)
    t = re.sub(r"\b(\d+)[xX]\b", lambda m: _n(int(m.group(1)), fem=True) + " vezes", t)
    t = re.sub(r"\b([A-Z]{1,4})(\d{1,3})\b", lambda m: _acronym(m2(m.group(1))) + " " + m.group(2), t)   # PS5, A4, G7
    t = re.sub(r"\b[A-Z]{2,5}\b", _acronym, t)
    t = re.sub(r"\b(" + "|".join(ABREV) + r")\.", lambda m: ABREV[m.group(1).lower()], t, flags=re.I)
    t = re.sub(r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)(\s+(\w+))?",
               lambda m: ((_decimal(_num(m.group(1))) if "," in m.group(1)
                           else _n(_num(m.group(1)), fem=_feminine(m.group(3) or ""))) + (m.group(2) or "")), t)
    t = re.sub(r"\s+([,.!?;:])", r"\1", t)
    t = re.sub(r"[ \t]+", " ", t)
    if not tonica:                                # teste A/B (opts tonica=False)
        return t.strip()
    from . import tonica as _t
    return _t.apply(t.strip())                # é/ê, ó/ô na tônica: "orcas" → "órcas", "controle" → "contrôle"


def words_for_check(text):
    """Palavras sem acento/pontuação para comparar o pedido com o que o whisper ouviu."""
    t = unicodedata.normalize("NFKD", normalize(text).lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    out = []
    for w in re.sub(r"[^a-z ]+", " ", t.replace("-", " ")).split():
        out += SAME.get(w, [w])
    return out


# formas faladas que o whisper escreve por extenso ("pra" → "para"): os dois lados viram a mesma coisa
SAME = {"pra": ["para"], "pras": ["para", "as"], "pro": ["para", "o"], "pros": ["para", "os"], "ta": ["esta"]}


WILD = "zzpronzz"                                   # marca de "nome com pronúncia própria" na conferência


def _mark_wild(words, phrases):
    """Troca cada sequência de palavras de `phrases` por uma marca WILD. → (palavras, mapa nova→[originais])"""
    seqs = sorted({tuple(p) for p in phrases if p}, key=len, reverse=True)
    out, mp, i = [], [], 0
    while i < len(words):
        for s in seqs:
            if tuple(words[i:i + len(s)]) == s:
                out.append(WILD); mp.append(list(range(i, i + len(s)))); i += len(s)
                break
        else:
            out.append(words[i]); mp.append([i]); i += 1
    return out, mp


def _near(a, b):
    """Grafias quase iguais contam como certas: nomes estrangeiros que o whisper escreve do jeito dele
    ("Cooke"→"cook", "Fowler"→"foller", "Soundphoto"→"sound photo"). Antes disso, trechos com nomes eram
    reprovados 5×, gerados picados entre vírgulas e a narração ficava robótica. Palavras curtas não entram
    (ele/ela continua erro)."""
    from difflib import SequenceMatcher
    return min(len(a), len(b)) >= 4 and max(len(a), len(b)) >= 5 and "zzpronzz" not in a and SequenceMatcher(None, a, b).ratio() >= 0.8


def compare_ops(want, got, wild=()):
    """Alinha palavras pedidas × ouvidas. Nomes com pronúncia própria (wild: frases, ex. "gê tê ó á", "Tônhi") aceitam
    qualquer grafia do whisper ("GTOA", "Tony"), desde que algo tenha sido falado ali (1 a 4 palavras por nome).
    → [(op, [índices originais em want], j1, j2)] com op "equal", "wild" (aceito) ou o erro do SequenceMatcher."""
    from difflib import SequenceMatcher
    w2, mp = _mark_wild(want, [words_for_check(p) for p in wild])
    out = []
    for op, i1, i2, j1, j2 in SequenceMatcher(None, w2, got, autojunk=False).get_opcodes():
        idx = [k for n in range(i1, i2) for k in mp[n]]
        if op != "equal" and i2 > i1 and all(w2[n] == WILD for n in range(i1, i2)) and 1 <= j2 - j1 <= 4 * (i2 - i1):
            op = "wild"
        elif op == "replace" and _near("".join(w2[i1:i2]), "".join(got[j1:j2])):
            op = "wild"
        out.append((op, idx, j1, j2))
    return out
