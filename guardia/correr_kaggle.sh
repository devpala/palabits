#!/bin/bash
# Corre todo Guard v2 en Kaggle, de punta a punta, sin intervención.
# En un cuaderno de Kaggle (GPU + Internet prendidos), una sola celda:
#   !cd /kaggle/working && rm -rf palabits && git clone -q https://github.com/devpala/palabits && bash palabits/guardia/correr_kaggle.sh
# Los resultados quedan en /kaggle/working/g_* (se guardan con la versión del cuaderno).
set -x
cd /kaggle/working/palabits || exit 1
pip -q install nids-datasets
F=CIC-IDS2017/Packet-Bytes/Packet_Bytes_File_
bajar() { python -c "from nids_datasets import Dataset; Dataset(dataset='CIC-IDS2017', subset=['Packet-Bytes'], files=[$1]).download()"; }

# 1) ataques de fuerza bruta y web (archivos 6, 13, 16)
bajar "6, 13, 16"
python guardia/guardia_conexiones.py ${F}6.parquet ${F}13.parquet ${F}16.parquet --semillas 3 --salida /kaggle/working/g_facil
python guardia/guardia_conexiones.py ${F}6.parquet ${F}13.parquet ${F}16.parquet --modelos bit_parches --ternario --semillas 3 --salida /kaggle/working/g_facil_ternario
rm -rf CIC-IDS2017

# 2) ataques más difíciles (archivos 10, 14, 17: DoS, infiltración, ...)
bajar "10, 14, 17"
python guardia/guardia_conexiones.py ${F}10.parquet ${F}14.parquet ${F}17.parquet --semillas 3 --salida /kaggle/working/g_dificil
python guardia/guardia_conexiones.py ${F}10.parquet ${F}14.parquet ${F}17.parquet --modelos bit_parches --ternario --semillas 3 --salida /kaggle/working/g_dificil_ternario
rm -rf CIC-IDS2017

set +x
for d in g_facil g_facil_ternario g_dificil g_dificil_ternario; do
  echo; echo "################ $d"; cat /kaggle/working/$d/guardia_conexiones.md
done
