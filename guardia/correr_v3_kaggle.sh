#!/bin/bash
# Medición v3 completa en Kaggle con GPU T4 x2: dos carriles, uno por placa.
# Una sola celda (Internet + GPU T4 x2; para el piloto, el dataset privado agregado como entrada):
#   !cd /kaggle/working && rm -rf palabits && git clone -q https://github.com/devpala/palabits && bash palabits/guardia/correr_v3_kaggle.sh
S=/kaggle/working/v3; T=/tmp/v3; R=/kaggle/working/palabits/guardia
mkdir -p $S $T; pip -q install nids-datasets; df -h /tmp /kaggle/working; free -g; nvidia-smi -L
TODOS="conexiones largo pares bosque byte byte_ternario bit_parches bit_parches_ternario"
python $R/probar_medicion.py | tail -1

bajar() { python -c "from nids_datasets import Dataset; Dataset(dataset='$1', subset=['Packet-Bytes'], files=[$2]).download()" 2>&1 | tail -2; }
medir() { # salida, archivos..., -- opciones
  local n=$1; shift; echo "$(date +%T) empieza $n"
  python $R/guardia_conexiones.py "$@" --salida $S/$n > $S/$n.log 2>&1; echo "$(date +%T) termina $n (código $?)"; tail -4 $S/$n.log; }

# datos del piloto (si están)
D=$(dirname "$(find /kaggle/input -name 'piloto_normal.csv*' 2>/dev/null | head -1)")
if [ "$D" != "." ]; then
  python - "$D" $T <<'PY'
import glob, sys, numpy as np, pandas as pd
for n in ["normal", "escaneo"]:
    df = pd.read_csv(sorted(glob.glob(f"{sys.argv[1]}/piloto_{n}.csv*"))[0])
    for c in [c for c in df.columns if c.startswith("payload_byte_")]:
        df[c] = df[c].astype(np.uint8)
    df.to_parquet(f"{sys.argv[2]}/piloto_{n}.parquet", index=False)
PY
  P="$T/piloto_normal.parquet $T/piloto_escaneo.parquet"
  # ensayo corto: si algo está roto, se ve en minutos y no se gasta la placa
  CUDA_VISIBLE_DEVICES=0 medir ensayo $P --semillas 1 --pasos 20 --modelos $TODOS chico_ternario mini_ternario
  grep -q "mini_ternario |" $S/ensayo.log || { tail -30 $S/ensayo.log; echo "ENSAYO FALLÓ"; exit 1; }
fi

carril0() { export CUDA_VISIBLE_DEVICES=0; mkdir -p $T/a $T/u; cd $T/a
  bajar CIC-IDS2017 "6, 13, 16"; F=CIC-IDS2017/Packet-Bytes/Packet_Bytes_File_
  medir cic_a ${F}6.parquet ${F}13.parquet ${F}16.parquet --semillas 3 --modelos $TODOS; rm -rf CIC-IDS2017
  cd $T/u; bajar UNSW-NB15 "12, 17"; F=UNSW-NB15/Packet-Bytes/Packet_Bytes_File_
  medir unsw ${F}12.parquet ${F}17.parquet --max-por-archivo 8000000 --semillas 3 --modelos $TODOS; rm -rf UNSW-NB15; }
carril1() { export CUDA_VISIBLE_DEVICES=1; mkdir -p $T/b; cd $T/b
  bajar CIC-IDS2017 "10, 14, 17"; F=CIC-IDS2017/Packet-Bytes/Packet_Bytes_File_
  medir cic_b ${F}10.parquet ${F}14.parquet ${F}17.parquet --semillas 3 --modelos $TODOS chico_ternario mini_ternario; rm -rf CIC-IDS2017
  [ -n "$P" ] && medir piloto $P --semillas 3 --modelos $TODOS chico_ternario; }
carril0 & carril1 & wait

for d in cic_a cic_b unsw piloto; do
  echo; echo "################ $d"; grep -hE "^Conversaciones|^#####|archivo.*paquetes le|^Ventanas" $S/$d.log; cat $S/$d/guardia_conexiones.md
done
echo "################ FIN"
