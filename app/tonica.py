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
    "contorno": ("contôrno", "contórno", "n"), "conserto": ("consêrto", "consérto", "n"), "rego": ("rêgo", "rêgo", "n"),
}
# antes de verbo (eu gosto, não olho, ele seca) / antes de substantivo (o jogo, de acordo, sem esforço)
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
    return new[0].upper() + new[1:] if orig[0].isupper() else new


def apply(text):
    text = unicodedata.normalize("NFC", text or "")
    toks = list(WORD.finditer(text))
    out, last = [], 0
    for n, m in enumerate(toks):
        w = m.group(0)
        lw = w.lower()
        new = None
        if not re.search(r"[áéíóúâêôãõàü]", lw):         # já acentuada: não mexe
            if lw in SENTIDO:
                prev = toks[n - 1].group(0).lower() if n and not re.search(r"[.!?]", text[toks[n - 1].end():m.start()]) else ""
                nom, verb, pad = SENTIDO[lw]
                if pad == "x":
                    new = nom if prev in ("o", "os", "do", "no", "seu", "meu", "um") else None
                else:
                    new = verb if prev in VERBAL else nom if prev in NOMINAL else (verb if pad == "v" else nom)
            else:
                new = DIC.get(lw) or _rule(lw)
        out.append(text[last:m.start()])
        out.append(_case(w, new) if new and new != lw else w)
        last = m.end()
    out.append(text[last:])
    return "".join(out)
