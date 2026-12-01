#!/bin/zsh
# Conferência completa de narrações: texto (whisper do gerador), vogais tônicas e fim de fala antes das pausas.
# uso: tools/pronuncia/checar.sh <job>…
cd /Users/romulo/cortes
for j in "$@"; do
  .venv/bin/python tools/pronuncia/esperado.py $j >/dev/null 2>&1
  python3 -c "
import json,urllib.request
j={x['id']:x for x in json.load(urllib.request.urlopen('http://127.0.0.1:8765/api/voz/jobs'))}['$j']
print('##', j['title'], '| precisão', j.get('accuracy'), '| refeitos', j.get('retries'), '| diferenças', j.get('diff'))
for i in j.get('issues') or []: print('   ouviu:', i['heard'][:120], '| nota', i['score'])"
  .venv-nota/bin/python tools/pronuncia/conferir.py $j 2>&1 | grep -v -i warn | sed 's/^/   /'
done
