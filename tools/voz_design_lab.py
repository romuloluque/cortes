# Cria vozes de referência com o Qwen3 VoiceDesign (voz nova a partir de descrição; não copia ninguém).
# uso: .venv-voz/bin/python tools/voz_design_lab.py <pasta_saida> <n_por_descricao>
import sys, json, soundfile as sf
sys.path.insert(0, "/Users/romulo/cortes")
from app.voz_worker import model, gen, trim
out, n = sys.argv[1], int(sys.argv[2])
TXT = ("Quinze de janeiro. Leimert Park, sul de Los Angeles. Um bairro ainda em construção, com terrenos vazios entre "
       "as casas. Primeiro, ela pensa que é um manequim. Não é. E, quase oitenta anos depois, ainda não sabemos quem a matou.")
D0 = {
 "grave": "A deep, mature Brazilian Portuguese male narrator in his forties, for a serious true-crime suspense documentary. "
          "Calm, low and firm voice, slow measured pace, natural human intonation with varied rhythm and dramatic pauses, "
          "warm studio microphone, no exaggeration.",
 "intimo": "Brazilian Portuguese male storyteller, middle-aged, baritone, speaking close to the microphone in a quiet, "
           "intimate and tense tone, like telling a dark true story at night. Natural pacing, subtle emotion, breathy pauses.",
 "noticia": "Brazilian Portuguese male documentary narrator with clear diction and authority, like a television investigative "
            "report. Serious, steady, expressive intonation that rises and falls naturally, medium-low pitch.",
}
D = {
 "br_grave": "Narrador brasileiro, homem de uns quarenta e cinco anos, sotaque paulistano neutro do Brasil, voz grave e encorpada. "
             "Documentário sério de crimes reais e suspense: fala calma, pausada, firme, com entonação natural que sobe e desce, "
             "como um locutor brasileiro de televisão. Microfone de estúdio, sem eco.",
 "br_contador": "Homem brasileiro de meia-idade contando uma história de mistério, sotaque carioca leve, português do Brasil "
                "bem pronunciado. Voz grave e próxima do microfone, tom baixo e tenso, ritmo variado, pausas naturais e respiração.",
}
D3 = {
 "br_expressivo": "Homem brasileiro de meia-idade, sotaque carioca leve, português do Brasil bem pronunciado, contando um caso "
                  "real de mistério para uma plateia. Voz grave e próxima do microfone. Entonação muito expressiva: sobe na "
                  "expectativa, desce e quase sussurra nas revelações, respira entre as frases, ritmo variado, pausas dramáticas.",
 "br_cinema": "Narrador brasileiro de trailer e documentário investigativo, homem de quarenta e poucos anos, sotaque do Rio de "
              "Janeiro suave. Voz grave e quente, interpretação humana e emotiva, melodia rica que sobe e desce, finais de frase "
              "suaves e baixos, respiração audível, tensão crescente.",
}
if len(sys.argv) > 3 and sys.argv[3] == "v1": D = D0
if len(sys.argv) > 3 and sys.argv[3] == "v3": D = D3
m = model("design")
for k, d in D.items():
    for r in range(n):
        a = trim(gen(m, TXT, language="Portuguese", instruct=d), m.sample_rate)
        sf.write(f"{out}/{k}{r}.wav", a, m.sample_rate); print(k, r, len(a) / m.sample_rate, flush=True)
json.dump({"text": TXT, "desc": D}, open(f"{out}/info.json", "w"), ensure_ascii=False, indent=1)
