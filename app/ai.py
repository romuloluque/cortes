"""Usa o Claude (via `claude -p`, pela assinatura) para escolher cortes e revisar legendas."""
import json
import re
import subprocess
import tempfile

from . import config

SYSTEM = ("Você é um editor sênior de vídeos curtos (TikTok, Reels, Shorts) no Brasil. "
          "Responde sempre só com JSON válido, sem texto antes ou depois.")


def ask_claude(prompt: str, model: str, timeout=900) -> str:
    cmd = [config.CLAUDE, "-p", "--model", model, "--tools", "", "--strict-mcp-config",
           "--disable-slash-commands", "--setting-sources", "", "--no-session-persistence",
           "--system-prompt", SYSTEM, "--output-format", "json"]
    r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=timeout,
                       cwd=tempfile.gettempdir())
    if r.returncode != 0:
        raise RuntimeError(f"claude falhou: {(r.stderr or r.stdout)[-1500:]}")
    out = json.loads(r.stdout)
    if out.get("is_error"):
        raise RuntimeError(f"claude: {out.get('result')}")
    return out["result"]


def parse_json(text: str):
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    start = min([i for i in (text.find("["), text.find("{")) if i >= 0])
    return json.loads(text[start:])


def fmt_t(t):
    return f"{int(t // 60)}:{t % 60:04.1f}"


SELECT_PROMPT = """Abaixo está a transcrição de um vídeo ({kind}) com duração de {dur}.
Cada linha começa com o tempo em segundos: [segundos] fala.

Sua tarefa: escolher os {n} MELHORES trechos para virar vídeos curtos verticais, cada um com {min_s} a {max_s} segundos.

Critérios (nessa ordem de importância):
1. GANCHO: os primeiros 3 segundos precisam prender. Comece numa frase forte (pergunta, afirmação polêmica, número, revelação, "o problema é que..."). Nunca comece com "então", "é", "tipo", "e aí", cumprimentos ou contexto morno: pule para a frase forte.
2. HISTÓRIA COMPLETA: o trecho se entende sozinho, sem ter visto o resto do vídeo, e tem começo, desenvolvimento e um fechamento (conclusão, punchline, revelação). Nunca termine no meio de uma ideia ou de uma frase.
3. EMOÇÃO / VALOR: humor, surpresa, polêmica, história pessoal forte, dado chocante, conselho prático que vale compartilhar.
4. Trechos diferentes entre si: nada de dois cortes sobre a mesma coisa. Não se sobrepõem.
5. Palavrões, gírias e humor pesado são permitidos e muitas vezes são o que torna o trecho bom. Nunca evite um trecho por causa disso.
{extra}{signals}
Regras de tempo:
- "start" é o segundo exato do início da primeira frase do corte e "end" o fim da última (use os tempos da transcrição).
- Para chegar no fim da ideia, pode passar um pouco do limite de duração; não corte a conclusão.

Responda com um array JSON, do melhor para o pior:
[{{"start": 123.4, "end": 178.9, "score": 0-100 (potencial de viralizar, seja exigente: 90+ só se for excepcional), "notas": {{"gancho": 0-10, "historia": 0-10, "emocao": 0-10, "compartilhavel": 0-10}}, "evidencia": "quais sinais de dados apoiam (🔥/💬/⚡/🏆) ou \"só o conteúdo\"", "ref": "id do Short que já viralizou nesse trecho, ou null", "title": "título curto e chamativo para a capa (até 60 caracteres)", "hook": "a primeira frase do corte, como foi dita (sem censurar palavrões)", "why": "por que funciona, em uma frase", "caption": "legenda para postar com 2-4 hashtags"}}]

TRANSCRIÇÃO:
{transcript}"""


SIGNALS_HELP = """
SINAIS REAIS DE AUDIÊNCIA (dados do YouTube e do áudio, marcados no fim das linhas entre chaves):
- 🔥N = trecho entre os 20% MAIS REPETIDOS do vídeo (N = 0–100, intensidade do gráfico "mais repetidos"). As pessoas voltaram para rever: forte sinal de momento viral.
- 💬N(M♥) = N comentários citam esse minuto exato, somando M curtidas. O público apontou esse momento.
- ⚡ = pico de volume (risada, grito, reação forte).
- 🏆V = um Short de outro canal com ESSE trecho já viralizou com V visualizações. Prova de que funciona.
Use os sinais como evidência forte, mas o corte ainda precisa de gancho e história completa. Trechos 🏆 e 🔥 com 💬 devem entrar, ajustando início e fim para o melhor gancho e para a duração pedida.
{refs}"""


def select_clips(segments, duration, n=10, min_s=25, max_s=75, instructions="", kind="podcast/conversa", history="",
                 annotated=None, refs=None):
    lines = annotated or "\n".join(f"[{s['s']:.1f}] {s['text']}" for s in segments)
    signals = ""
    if annotated and "{" in annotated:
        rl = "\n".join(f"- id {r['id']}: \"{r['title']}\" ({r['views']} visualizações, canal {r['channel']}) = trecho {r['start']:.0f}s–{r['end']:.0f}s do original"
                       for r in refs or [])
        signals = SIGNALS_HELP.format(refs=("\nShorts deste vídeo que já viralizaram:\n" + rl) if rl else "")
    extra = f"\nPedido específico do usuário (prioridade máxima): {instructions}\n" if instructions.strip() else ""
    if history:
        extra += "\n" + history + "\n"
    prompt = SELECT_PROMPT.format(kind=kind, dur=fmt_t(duration), n=n, min_s=min_s, max_s=max_s,
                                  extra=extra, signals=signals, transcript=lines)
    clips = parse_json(ask_claude(prompt, config.CLAUDE_SELECT_MODEL))
    return [c for c in clips if isinstance(c, dict) and "start" in c and "end" in c]


def snap_clip(clip, words, duration):
    """Ajusta início/fim às palavras reais: começa no início de uma palavra, termina no fim de uma."""
    s, e = float(clip["start"]), float(clip["end"])
    # primeira palavra que começa a partir de (s - 0.3)
    i0 = next((i for i, w in enumerate(words) if w["s"] >= s - 0.3), 0)
    # última palavra que termina até (e + 0.6)
    i1 = max((i for i, w in enumerate(words) if w["e"] <= e + 0.6), default=len(words) - 1)
    if i1 < i0:
        i1 = i0
    # se o fim cai no meio de frase, estende até a pontuação mais próxima (máx. 6 s)
    j = i1
    while j < len(words) - 1 and not re.search(r"[.!?…]$", words[j]["w"]) and words[j]["e"] - words[i1]["e"] < 6:
        j += 1
    if re.search(r"[.!?…]$", words[j]["w"]):
        i1 = j
    start = max(0.0, words[i0]["s"] - 0.12)
    end = min(duration, words[i1]["e"] + 0.35)
    return start, end


FIX_PROMPT = """Estas são legendas de cortes de vídeo transcritas automaticamente em português do Brasil.
Corrija SOMENTE erros reais de transcrição: palavras trocadas por outras parecidas no som, nomes próprios e marcas escritos errado, acentuação e ortografia.
Não reescreva o jeito de falar, não troque gírias, não corrija concordância falada, não junte nem divida palavras.
PALAVRÕES: mantenha exatamente como foram ditos, sem censurar, sem asteriscos e sem trocar por palavras mais leves. Se uma palavra veio censurada (ex.: "f***ing", "p*rra"), escreva a palavra completa.

Além disso, marque os MOMENTOS FORTES de cada corte, onde vai entrar um zoom rápido na imagem: a palavra exata da punchline, da revelação, do dado chocante, da piada ou da reação forte (grito, xingamento de surpresa, "não acredito"). Seja seletivo: no máximo 1 a cada 8 segundos de fala, e só onde realmente tem impacto.

E escolha o GANCHO de cada corte: a frase mais forte, curiosa ou chocante do MEIO ou do FIM do corte (nunca a primeira frase), entre 1 e 4 segundos falados, que vai ser mostrada antes do começo para prender quem está rolando o feed. Deve fazer sentido sozinha e deixar vontade de ver o resto. Dê o índice da primeira e da última palavra. Se nenhuma frase servir, use null.

Cada corte vem como lista "índice:palavra". Responda com JSON:
{{"<id do corte>": {{"fix": [[índice, "palavra corrigida"], ...], "zoom": [índice, ...], "hook": [índice_inicial, índice_final] ou null}}}}
Em "fix" inclua só as palavras que mudaram (lista vazia se nada mudou).

Contexto do vídeo: {title}

{blocks}"""


def fix_captions(clips_words: dict, title=""):
    """clips_words: {clip_id: [palavra, ...]} → (correções, índices de zoom, gancho (início, fim)) por corte"""
    blocks = "\n\n".join(f"### {cid}\n" + " ".join(f"{i}:{w}" for i, w in enumerate(ws))
                         for cid, ws in clips_words.items())
    res = parse_json(ask_claude(FIX_PROMPT.format(title=title, blocks=blocks), config.CLAUDE_FIX_MODEL))
    fixes, zooms, hooks = {}, {}, {}
    for cid, v in res.items():
        if isinstance(v, list):                      # formato antigo: só correções
            v = {"fix": v, "zoom": []}
        fixes[cid] = {int(i): str(w) for i, w in v.get("fix", []) if str(w).strip()}
        zooms[cid] = [int(i) for i in v.get("zoom", []) if str(i).lstrip("-").isdigit()]
        h = v.get("hook")
        if isinstance(h, list) and len(h) == 2 and all(str(x).isdigit() for x in h):
            hooks[cid] = (int(h[0]), int(h[1]))
    return fixes, zooms, hooks
