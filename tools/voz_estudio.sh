#!/bin/zsh
# Acabamento de estúdio para narração: corta grave inútil, tira "caixa" (300 Hz), dá corpo (120 Hz) e presença (3 kHz),
# suaviza sibilantes, comprime de leve (voz de locutor, estável), um ar de sala bem curto e volume de vídeo (-16 LUFS).
# uso: tools/voz_estudio.sh entrada.wav saida.wav [sala 0..1]
in=$1; out=$2; sala=${3:-0.5}; comp=${4:-1}; lra=${5:-9}
d1=$(python3 -c "print(round(0.10*$sala,3))"); d2=$(python3 -c "print(round(0.06*$sala,3))")
ffmpeg -loglevel error -y -i "$in" -af "highpass=f=70,\
equalizer=f=120:t=q:w=1:g=1.5,equalizer=f=300:t=q:w=1.2:g=-2.5,equalizer=f=3200:t=q:w=1.5:g=2,\
deesser=i=0.35,$( [ $comp = 1 ] && echo "acompressor=threshold=-20dB:ratio=2.5:attack=12:release=180:makeup=2," )\
aecho=1.0:1.0:23|41:$d1|$d2,loudnorm=I=-16:TP=-1.5:LRA=$lra" -ar 48000 -ac 1 "$out"
