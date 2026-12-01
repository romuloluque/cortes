"""Vogal tônica aberta ou fechada (é/ê, ó/ô) para a voz não errar: "orcas" → "órcas", "controle" → "contrôle".

O português escreve igual "e"/"o" abertos e fechados, e o modelo de voz chuta (lia "Ôrcas", "contróle").
Aqui cada palavra conhecida ganha o acento da sílaba tônica só no texto que vai para a voz. A conferência
tira os acentos dos dois lados, então "contrôle" falado e "controle" ouvido contam igual.

Ordem: dicionário do usuário (Pronúncias) → palavras desta lista → regras de terminação (-oso/-osa,
-ote, -ola, -oque, -eza, -esa, -ela, -dor/-tor/-sor, -ores). Palavra que já tem acento não é mexida.
Palavras que mudam pelo sentido ("o jogo"/"eu jogo", "o começo"/"eu começo") olham a palavra anterior.
"""
import re
import unicodedata

# Como se fala. A chave (como se escreve) é a mesma palavra sem o acento de é/ê/ó/ô que foi posto.
FALA = """
órca órcas fóca fócas cósta cóstas pésca lême lêmes prêsa prêsas pérto nórte léste oéste
balêia balêias
nôvo nóva nóvos nóvas revólta revóltas vólta vóltas nóta nótas fóto fótos móto mótos vóto vótos
remóto remóta devóto pilôto pilôtos garôto garôtos garóta garótas esgôto esgôtos brôto brôtos
róta rótas fróta frótas cóta cótas derróta derrótas idióta idiótas gôta gôtas
fórma fórmas platafórma platafórmas refórma refórmas infórma transfórma transfórmam nórma nórmas
enórme enórmes confórme unifórme unifórmes dórme dórmem fórte fórtes mórte mórtes sórte córte córtes
pórte supórte supórtes transpórte espórte espórtes pórta pórtas mórta mórtas tórta tórtas hórta
contrôle contrôles tôdo tôdos tôda tôdas hôje mêsmo mêsma mêsmos mêsmas
vermêlho vermêlha vermêlhos vermêlhas vélho vélha vélhos vélhas espêlho espêlhos consêlho consêlhos
joêlho joêlhos coêlho coêlhos orêlha orêlhas abêlha abêlhas ovêlha ovêlhas têlha têlhas aparêlho aparêlhos
fôrça fôrças bôca bôcas blóco blócos fóco fócos côco côcos éco écos bêco bêcos bonéco bonécos
caréca canéca canécas bibliotéca bibliotécas cuéca
bôlo bôlos lôbo lôbos tôlo sólo sólos pólo pólos cólo protocólo protocólos miôlo
brinquêdo brinquêdos mêdo mêdos cêdo dêdo dêdos segrêdo segrêdos enrêdo azêdo azêda rochêdo
cabêça cabêças prêço prêços péça péças enderêço enderêços têrço bêrço tropêço
mêsa mêsas emprêsa emprêsas surprêsa surprêsas defêsa despêsa despêsas princêsa
diréto diréta dirétos dirétas compléto compléta concréto secréto secréta objéto objétos projéto projétos
dialéto néto néta nétos nétas této tétos féto inséto insétos quiéto quiéta discréto discréta discrétas
corréto corréta incorréto réto réta arquitéto trajéto alfabéto aféto decréto
prêto prêta prêtos prêtas esquelêto sonêto planêta planêtas canêta canêtas atléta atlétas séta métas méta
diéta bicicléta gavêta camisêta camisêtas etiquêta lêtra lêtras tapête sorvête foguête foguêtes
séte dezesséte
córda córdas acórda acórdam acórde acórdes bórda bórdas bórdo gôrdo gôrda gôrdos gôrdas
móda módas róda ródas róde módo módos lôdo bóde nóve chóve móve móvem comóve dezenóve
sôbre sóbra sóbras sóbram óbra óbras cóbra cóbras dóbra manóbra
sóbe sóbem sóme sómem mórre mórrem morrêram córre córrem corrêram envólve envólvem resólve
devólve desenvólve desenvólvem promóve absórve
póde pódem déve dévem ségue séguem perségue perséguem escréve escrévem inscréve inscrévem
méxe méxem prefére preférem fére interfére refére sugére gére géra géram espéra espéram
éra éram déram fizéram tivéram estivéram pudéram quiséram soubéram trouxéram disséram viéram puséram
fôram fóra agóra embóra hóra hóras senhóra senhóras demóra melhóra pióra chóra móra móram namóra
devóra ignóra explóra adóra adóram colabóra auróra
vêz vêzes fêz déz talvêz vóz vózes nóz fóz feróz atróz velóz arrôz
qualquér mulhér mulhéres
sêja sêjam desêja vêja vêjo vêjam invéja igrêja igrêjas cervêja bandêja planêja estêja estêjam
cêrca pésca péscas fésta féstas tésta résta présta florésta floréstas protésta detésta manifésta orquéstra
résto réstos gésto géstos protésto têxto têxtos pretêxto contêxto sêxta cêsta
céga cégo cégos chêga chêgam péga pégam néga négam navéga navégam carréga carrégam entréga entrégam
entrégo sossêgo morcêgo morcêgos grêgo grêgos coléga colégas prégo prégos
abérto abérta abértos abértas cérto cérta cértos cértas espérto desérto desértos cobérto cobérta
térra térras guérra guérras sérra sérras êrro êrros fêrro entêrro bêrro érra
déla délas néla nélas éla élas aquéla aquélas daquéla naquéla
dêle dêles nêle nêles êle êles aquêle aquêles daquêle naquêle
êsse êsses dêsse dêsses nêsse nêsses éssa éssas déssa déssas néssa néssas
êste êstes dêste dêstes nêste nêstes ésta éstas désta déstas nésta néstas
néve léve léves bréve gréve relêvo trêvo
sêlo gêlo cabêlo cabêlos modêlo modêlos cotovêlo apêlo camêlo novêlo pesadêlo zêlo
martélo castélo castélos amarélo amaréla amarélos amarélas chinélo bélo béla bélos bélas paraléla
élo duélo flagélo singélo
trêcho trêchos fêcho fêcha fêcham flécha
désce crésce aparéce aparécem acontéce acontécem conhéce conhécem
esquéce meréce oferéce obedéce permanéce coméça coméçam péço paréce parécem
rêde rêdes parêde parêdes vêrde vêrdes sêda moéda moédas quéda quédas alamêda
méme mémes excésso sucésso sucéssos procésso procéssos acésso progrésso congrésso exprésso imprésso
avêsso travêsso
nêgra nêgro nêgras nêgros
pessôa pessôas bôa bôas lagôa lagôas canôa canôas corôa corôas vôa vôam
respósta respóstas apósta apóstas propósta propóstas encósta gósta góstam lagôsta crôsta
tôrre tôrres cachôrro cachôrros fôrro
fôlha fôlhas escôlha escôlhas bôlha bôlhas rôlha ólha ólham mólha
pôça môça môças môço almôço pescôço
glôbo glôbos mêdo
tósse dôce dôces pósse
móle próle
fóge fógem lója lójas sója jóia jóias bóia bóias jibóia heróico paranóico asteróide
idéia idéias assembléia assembléias platéia platéias estréia estréias européia européias coréia
epopéia geléia apnéia odisséia
tóque tóques chóque chóques estóque estóques enfóque
léque léques chéque chéques moléque moléques
québra québram régra régras esquêrda esquêrdo órdem órdens
nóto colóco colóca colócam móstra móstram
papél hotél pastél anél mél fiél cruél quartél painél coronél aluguél cordél pincél cartél tonél
sól faról anzól lençól futeból girassól espanhól caracól atól
dôze trêze quatôrze
concêrto
nósso nóssa nóssos nóssas vósso vóssa
Mitéco Alfrêdo
"""

# Concordância de número e gênero que abre a vogal (metafonia): masculino singular fechado, o resto aberto.
# "o corpo" ô, "os corpos" ó; "morto" ô, "morta/mortos" ó.
METAFONIA = """corpo jogo fogo olho ovo porco poço esforço osso imposto posto proposto composto exposto
oposto disposto suposto forno socorro tijolo caroço destroço torto morto povo porto grosso
miolo""".split()

# palavras que mudam pelo sentido: (substantivo, verbo, padrão) — "o jogo" ô, "eu jogo" ó
SENTIDO = {
    "começo": ("comêço", "coméço", "n"), "governo": ("govêrno", "govérno", "n"), "governos": ("govêrnos", "govêrnos", "n"),
    "gosto": ("gôsto", "gósto", "v"), "olho": ("ôlho", "ólho", "n"), "jogo": ("jôgo", "jógo", "n"),
    "acordo": ("acôrdo", "acórdo", "n"), "apoio": ("apôio", "apóio", "n"), "esforço": ("esfôrço", "esfórço", "n"),
    "almoço": ("almôço", "almóço", "n"), "troco": ("trôco", "tróco", "n"), "choro": ("chôro", "chóro", "n"),
    "socorro": ("socôrro", "socórro", "n"), "molho": ("môlho", "mólho", "n"), "torno": ("tôrno", "tórno", "n"),
    "seca": ("sêca", "séca", "n"), "seco": ("sêco", "séco", "n"), "erro": ("êrro", "érro", "n"),
    "peso": ("pêso", "péso", "n"), "interesse": ("interêsse", "interésse", "n"), "emprego": ("emprêgo", "emprégo", "n"),
    "colher": ("colhér", "colhêr", "v"), "pelo": ("pêlo", "pelo", "x"), "soco": ("sôco", "sóco", "n"),
    "contorno": ("contôrno", "contórno", "n"),
    # sede: "a séde da empresa" × "com sêde" (aqui o "verbo" é o sentido de sede de beber)
    "sede": ("séde", "sêde", "n"), "sedes": ("sédes", "sêdes", "n"), "conserto": ("consêrto", "consérto", "n"), "rego": ("rêgo", "rêgo", "n"),
}
# antes de verbo (eu gosto, não olho, ele seca) / antes de substantivo (o jogo, de acordo, sem esforço)
SEDE_BEBER = set("com de sem muita pouca tenho tem tinha tive sinto sente sentia mata matar morrer morrendo".split())
VERBAL = set("eu me te lhe se nao não nunca também tambem já ja ainda ele ela você voce gente sempre só so".split())
NOMINAL = set("""o os a as um uns uma umas do dos da das no nos na nas ao aos pelo pela pelos pelas meu minha meus
minhas teu tua seu sua seus suas nosso nossa esse essa este esta aquele aquela desse dessa deste desta nesse
nessa neste nesta cada outro outra primeiro primeira bom boa novo nova grande mesmo num numa de em com sem por
para pra sob sobre até ate qualquer todo toda""".split())

# não confundir com as regras de terminação
NAO_MEXE = set("""cebola cebolas tola tolas estrela estrelas pela pelas reza rezas preza despreza menospreza pesa
obesa obesas teresa adora adoram dora teodora pandora esposa esposas esposo esposos gota gotas porque sobre""".split())

MARCAS = str.maketrans("éêóô", "eeoo")


def _key(spoken):
    return spoken.lower().translate(MARCAS)


DIC = {}
for _w in FALA.split():
    if re.search(r"[éêóô]", _w):
        DIC.setdefault(_key(_w), _w.lower())
for _s in METAFONIA:
    _i = max(_s.rfind("o", 0, len(_s) - 1), 0)          # o tônico: a última "o" antes da vogal final
    _fecha, _abre = _s[:_i] + "ô" + _s[_i + 1:], _s[:_i] + "ó" + _s[_i + 1:]
    for _w, _v in ((_s, _fecha), (_s[:-1] + "a", _abre[:-1] + "a"), (_s + "s", _abre + "s"),
                   (_s[:-1] + "as", _abre[:-1] + "as")):
        DIC.setdefault(_w, _v)
DIC.update({"esposa": "espôsa", "esposas": "espôsas", "esposo": "espôso", "esposos": "espôsos",
            "pesa": "pésa", "reza": "réza", "despreza": "despréza", "estrela": "estrêla", "estrelas": "estrêlas",
            "cebola": "cebôla", "cebolas": "cebôlas", "tola": "tôla", "gota": "gôta", "gotas": "gôtas"})

# "este" saía "ÉSTE" (aberto) em qualquer grafia com acento (Êste, Êstchi, Êsthe: F1 ~500 Hz, igual a "festa").
# "Eiste" sai fechado (F1 335 Hz, igual a "esse"), com o leve "i" antes do s comum na fala brasileira. 2026-12-01
DIC.update({"este": "eiste", "estes": "eistes", "deste": "deiste", "destes": "deistes", "neste": "neiste",
            "nestes": "neistes"})

COMPARATIVO = re.compile(r"(ior|lhor|menor)(es)?$")


def _rule(w):
    """Regras de terminação para palavras fora da lista (só sem acento, minúsculas)."""
    if w in NAO_MEXE or len(w) < 4:
        return None
    rules = [
        (r"(?<=[^aeiou])oso$", "ôso"), (r"(?<=[^aeiou])osos$", "ósos"), (r"(?<=[^aeiou])osa(s?)$", r"ósa\1"),
        (r"(?<=[^aeiou])ote(s?)$", r"óte\1"), (r"(?<=[^aeiou])ola(s?)$", r"óla\1"), (r"(?<=[^aeiou])oque(s?)$", r"óque\1"),
        (r"(?<=[^aeiou])eza(s?)$", r"êza\1"), (r"(?<=[^aeiou])esa(s?)$", r"êsa\1"), (r"(?<=[^aeiou])ela(s?)$", r"éla\1"),
        (r"(?<=[dts])ora(s?)$", r"ôra\1"),
    ]
    if COMPARATIVO.search(w):                             # menor, maior, melhores, superior → ó
        return re.sub(r"or(es)?$", lambda m: "ór" + (m.group(1) or ""), w)
    rules += [(r"(?<=[dts])or$", "ôr"), (r"(?<=[^aeiou])ores$", "ôres")]
    for pat, rep in rules:
        if re.search(pat, w):
            return re.sub(pat, rep, w)
    return None


WORD = re.compile(r"[A-Za-zÀ-ÖØ-öø-ÿ]+")


def _case(orig, new):
    if orig.isupper() and len(orig) > 1:
        return new.upper()
    if orig[0].isupper() and new[0] in "êô":
        # Ê/Ô MAIÚSCULO a voz lê aberto: "Êle" saiu "éle" 3 de 3; "êle" e "Ele" saíram fechados 3 de 3 (2026-12-01)
        return new
    return new[0].upper() + new[1:] if orig[0].isupper() else new


def apply(text):
    text = unicodedata.normalize("NFC", text or "")
    toks = list(WORD.finditer(text))
    out, last = [], 0
    # nomes próprios: palavra que aparece com maiúscula no MEIO de uma frase; no começo de frase também não mexe
    # ("Geórge Hodel", "Margolís" saíam acentuados por estarem no início da frase)
    nomes = {m.group(0).lower() for m in toks if m.group(0)[:1].isupper() and m.start()
             and re.search(r"(^|[.!?:\n…\]])[\s\"'“(]*$", text[:m.start()]) is None}
    nomes -= {m.group(0) for m in toks if m.group(0).islower()}   # "Trinta e Nove" não faz de "nove" um nome
    for n, m in enumerate(toks):
        w = m.group(0)
        lw = w.lower()
        new = None
        if not re.search(r"[áéíóúâêôãõàü]", lw):         # já acentuada: não mexe
            if lw in SENTIDO:
                prev = toks[n - 1].group(0).lower() if n and not re.search(r"[.!?]", text[toks[n - 1].end():m.start()]) else ""
                nom, verb, pad = SENTIDO[lw]
                if lw in ("sede", "sedes"):
                    new = nom if prev not in SEDE_BEBER else verb
                elif pad == "x":
                    new = nom if prev in ("o", "os", "do", "no", "seu", "meu", "um") else None
                else:
                    new = verb if prev in VERBAL else nom if prev in NOMINAL else (verb if pad == "v" else nom)
            else:
                new = DIC.get(lw) or _rule(lw)
                start = not n or re.search(r"(^|[.!?:\n…\]])[\s\"'“(]*$", text[:m.start()]) is not None
                if not new and (w.islower() or (start and w[1:].islower() and lw not in nomes)):   # nome no meio da frase: não mexe
                    new = stress(lw)
        out.append(text[last:m.start()])
        res = _case(w, new) if new and new != lw else w
        out.append(trema(lw, res))
        last = m.end()
    out.append(text[last:])
    return "".join(out)


# ---------- tônica de TODAS as palavras (2026-12-01) ----------
# A lista acima só cobria é/ê/ó/ô; a voz também errava a sílaba ("fio" saía "fiô", em uma sílaba) e ditongos
# ("janeiro" → "janéiro"). Agora toda palavra portuguesa sem acento ganha o acento na tônica, achada pelas regras
# de acentuação (o português só deixa sem acento o que segue a regra, então a regra acerta a sílaba):
#   termina em a/e/o(s), am/em/ens → penúltima; termina em r/l/z/x/i(s)/u(s)/im/um/ns… → última.
# Vogal: a → á (â antes de m/n), i → í, u → ú; e/o → lista/regras acima, senão ê/ô antes de m/n e nos ditongos
# ei/eu/ou/oi, senão o espeak-ng (fonético pt-br) diz se é aberta ou fechada.
VOG = "aeiou"
SEM_ENFASE = set("""para pra pro pela pelo pelas pelos uma umas uns como porque porém entre desde contra quando
onde quanto quanta quantos quantas cada numa duma dela dele delas deles nela nele mas nem cujo cuja qual quais
sobre ante após perante mesmo mesma tudo nada algo alguém ninguém isso isto aquilo outro outra outros outras
tanto tanta muito muita muitos muitas pouco pouca seu sua seus suas meu minha teu tua nosso nossa nossos nossas
este esta estes estas esse essa esses essas aquele aquela aqueles aquelas ele ela eles elas você vocês
lhe lhes nos vos mim ti si aos""".split())
ESTRANGEIRO = re.compile(r"[kwy]|sh|th|ck|ph|oo|ee|[^aeiouáéíóúâêôãõàçrlzsmxn]$|[^aeiou]h(?<![cln]h)|"
                         r"([bcdfgjptv])\1|^[^aeiou]*$")


def _nuclei(w):
    """Núcleos vocálicos (sílabas) da palavra: [(início, fim)] no texto. qu/gu + vogal contam como consoante;
    vogal + i/u é ditongo, salvo hiato marcado pela ortografia (rainha, ruim, cair, juiz, Raul)."""
    out, i, n = [], 0, len(w)
    while i < n:
        c = w[i]
        if c in "qg" and i + 2 < n + 1 and w[i + 1:i + 2] == "u" and i + 2 < n and w[i + 2] in VOG:
            i += 2                                         # "qu"/"gu" antes de vogal: o u é semivogal
            continue
        if c in VOG:
            j = i + 1
            if j < n and w[j] in "iu" and c != w[j]:
                rest = w[j + 1:]
                hiato = rest.startswith("nh") or (rest[:1] and rest[0] in "lmnrz" and
                                                  (len(rest) == 1 or rest[1] not in VOG) and not rest.startswith("rr"))
                if rest == "u":                            # "caiu", "saiu", "recaiu": ca-IU, o i é a tônica
                    hiato = True
                if not hiato:                              # "saia" = sai-a, "praia", "cheio": ditongo
                    j += 1
            out.append((i, j))
            i = j
        else:
            i += 1
    return out


_ESPEAK = {}


def _espeak_open(word):
    """True se o espeak-ng diz vogal tônica aberta (ɛ/ɔ), False se fechada, None se não souber."""
    if word in _ESPEAK:
        return _ESPEAK[word]
    import subprocess
    try:
        ipa = subprocess.run(["espeak-ng", "-v", "pt-br", "-q", "--ipa", word], capture_output=True, text=True,
                             timeout=5).stdout
        m = re.search(r"ˈ[^aeiouɛɔəɐæɪʊyãẽĩõũ]*([aeiouɛɔəɐæɪʊ])", ipa)
        r = None if not m else (True if m.group(1) in "ɛɔ" else False if m.group(1) in "eo" else None)
    except Exception:
        r = None
    _ESPEAK[word] = r
    return r


def stress(w):
    """'fio' → 'fío', 'janeiro' → 'janêiro', 'cabelo' → 'cabêlo'. Só palavra minúscula, sem acento; None = não mexe."""
    if len(w) < 3 or w in SEM_ENFASE or ESTRANGEIRO.search(w) or re.search(r"[áéíóúâêôãõàü]", w):
        return None
    nuc = _nuclei(w)
    if len(nuc) < 2:
        return None
    oxi = re.search(r"([rlzx]|[iu]s?|[iu]m|[iu]ns|ns)$", w) and not re.search(r"(em|ens)$", w)
    a, b = nuc[-1] if oxi else nuc[-2]
    v, rest = w[a], w[b:]
    if w[max(0, a - 2):a] == "sc":
        return None          # "nascêu" a voz lia "naskêu" (3 de 3); "nasceu" sai certo — não marca depois de sc
    nasal = b - a == 1 and (rest[:1] in ("m", "n") and not rest.startswith("nh") or rest.startswith("nh") and v != "i")
    # ditongo antes de m/n não fica nasal: "trauma" = tráuma, "reuma"
    if v in "aiu":
        # a/i/u: o timbre não muda, só a sílaba. A voz já acerta a sílaba das palavras regulares; o acento só
        # atrapalhava ("ânos" saiu "ónos", "minútos" soava forçado — 2026-12-01). Marca só o HIATO, que a voz
        # juntava numa sílaba: fío, saía, caíu, vazío, rúa.
        semi = a >= 2 and w[a - 1] == "u" and w[a - 2] in "qg"        # qu/gu: o u não é vogal (quase, aqui)
        hiato = (a and w[a - 1] in VOG and not semi) or (b - a == 1 and b < len(w) and w[b] in VOG)
        if not hiato or v == "a":          # "a" nunca precisou (oficiáis, ampliádas eram só ruído)
            return None
    if v == "a":
        acc = "â" if nasal else "á"
    elif v in "iu":
        acc = "í" if v == "i" else "ú"
    else:
        dip = w[a:b]
        if dip == "ou":
            # "ou" é sempre fechado, não precisa marcar — e "matôu" a voz lia "matêl" (3 de 3); "matou" sai certo
            return None
        if nasal or dip in ("ei", "eu", "ou", "oi"):
            return None      # fechada de qualquer jeito: a voz já acerta, e a marca atrapalhava (matôu→"matêl")
        op = _espeak_open(w)
        if not op:
            # fechada: não marca. Nos testes a marca ê/ô em palavra comum PIORAVA ("estêve" saiu aberto 2 de 3,
            # "esteve" fechado 3 de 3). Fechada que a voz erra vai nas listas (contrôle, FALA) ou nas pronúncias.
            return None
        acc = "é" if v == "e" else "ó"
    return w[:a] + acc + w[a + 1:]


# ---------- trema (u pronunciado em qu/gu + e/i) ----------
# A reforma de 2009 tirou o trema, mas o u continua falado: "cinquenta" é cin-KWEN-ta. A voz lia "cinkênta".
# Só no texto falado, essas palavras voltam a ter ü (grafia antiga, muito presente no que o modelo aprendeu).
TREMA_RAIZ = """cinquent frequen frequent consequen sequen sequel tranquil eloquen delinquen quinquen quinquag equestr
equidade equin linguic linguist bilingu trilingu aguent unguent pingui sagui arguir arguis argui ambiguidade
contiguidade exiguidade ubiquidade iniquidade antiguidade""".split()
_TREMA = re.compile(r"^(?:" + "|".join(TREMA_RAIZ) + r")")


def trema(orig_lower, w):
    """Põe ü no qu/gu falado das palavras de TREMA_RAIZ. orig_lower = palavra escrita (minúscula, sem acento novo)."""
    base = unicodedata.normalize("NFKD", orig_lower)
    base = "".join(c for c in base if not unicodedata.combining(c))
    if not _TREMA.search(base):
        return w
    return re.sub(r"([qgQG])u(?=[eiéêíEI])", r"\1ü", w, count=1)
