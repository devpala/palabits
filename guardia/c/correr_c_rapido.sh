#!/bin/bash
# Mide el detector en C con modelos YA entrenados (salida de la versión anterior del cuaderno,
# agregada como "Input"). No necesita GPU.
#   !cd /kaggle/working && rm -rf palabits && git clone -q https://github.com/devpala/palabits && bash palabits/guardia/c/correr_c_rapido.sh
cd /kaggle/working/palabits || exit 1
lscpu | grep -E "Model name|^CPU\(s\)"
gcc -O3 -march=native -ffast-math -Wall -o /kaggle/working/guardia_c guardia/c/guardia.c -lm || exit 1
for tipo in c_ternario c_float; do
  d=$(dirname "$(find /kaggle/input -path "*$tipo/modelo.bin" | head -1)")
  [ -f "$d/modelo.bin" ] || { echo "no encuentro $tipo en /kaggle/input"; continue; }
  echo; echo "################ $tipo (1 núcleo)"
  /kaggle/working/guardia_c $d/modelo.bin $d/ventanas.bin $d/esperado.bin
  echo; echo "################ $tipo (4 procesos a la vez, uno por núcleo)"
  t0=$(date +%s.%N)
  for i in 1 2 3 4; do /kaggle/working/guardia_c $d/modelo.bin $d/ventanas.bin > /tmp/p$i.txt & done; wait
  t1=$(date +%s.%N)
  python -c "print(f'4 x 400 ventanas en {$t1-$t0:.1f} s: {1600/($t1-$t0):.1f} ventanas/s en total')"
done
echo "################ FIN"
