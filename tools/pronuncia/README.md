# Conferir pronúncia de uma narração (aberto/fechado, trema)

    .venv/bin/python tools/pronuncia/esperado.py <job>      # frases (whisper) + pronúncia pedida (texto marcado)
    .venv-nota/bin/python tools/pronuncia/conferir.py <job> [<job>…]   # ouve (wav2vec2 fonético) e compara
    .venv-nota/bin/python tools/pronuncia/ouvir.py <job>    # fonemas de cada frase, para olhar à mão

Ouvido fonético: facebook/wav2vec2-xlsr-53-espeak-cv-ft (no .venv-nota). Distingue e/ɛ e o/ɔ (conferido com
espeak: "este" e × "festa" ɛ) e "kw" do trema. Resultado 2026-12-01 nos 13 capítulos das orcas: 304 vogais
tônicas certas, ~10 suspeitas — quase todas desalinhamento ou variação de uma geração para outra.
Para dúvida em uma palavra: gerar com opts {"tonica": false} várias grafias e medir F1 (aberto ~500 Hz, fechado ~335 Hz).
