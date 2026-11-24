# Cortes

Transforma vídeos longos (podcast, live, gameplay, YouTube) em cortes verticais com legenda animada. Roda tudo no Mac.

## Instalar (uma vez)

Precisa de: Mac com chip Apple (M1 ou mais novo), [Homebrew](https://brew.sh) e [Claude Code](https://claude.com/claude-code) logado na sua conta.

```sh
git clone <link do repositório> ~/cortes
cd ~/cortes
./setup.sh
```

## Usar

Dois cliques em `cortes.command` (ou `./cortes.command` no terminal). Abre http://localhost:8765.

Cole um link ou arraste um vídeo, escolha quantos cortes quer e, se quiser, diga o que procurar. Depois ajuste início e fim, layout e legenda de cada corte, renderize e baixe.

## Como funciona

1. **yt-dlp** baixa o vídeo (até 1080p).
2. **whisper.cpp** (large-v3-turbo) transcreve no Mac com o tempo de cada palavra.
3. **Claude** (`claude -p`, pela sua assinatura) escolhe os melhores trechos e revisa a legenda.
4. **MediaPipe** acha rostos, quem está falando, trocas de câmera e a facecam de gameplay.
5. O render monta cada quadro em Python e codifica com o hardware do Mac.

Os vídeos ficam em `data/projects/`.

## Publicar nas redes (sem intermediários)

O app fala direto com as APIs oficiais. Em **Contas**, cada rede tem um passo a passo para criar o seu app de desenvolvedor (uma vez) e conectar as contas:

- **YouTube**: projeto no Google Cloud, cliente OAuth do tipo "App para computador". Publica público e agenda sozinho.
- **Instagram + Facebook**: app na Meta (modo Desenvolvimento serve para as suas contas). Instagram precisa ser conta Profissional ligada a uma Página. O Instagram não agenda pela API: o Mac publica na hora (deixe ligado).
- **TikTok**: app Desktop com Login Kit + Content Posting API. Sem auditoria do TikTok, o padrão é enviar para os rascunhos do app do TikTok.

As chaves e os acessos ficam em `data/hub/` (fora do git).
