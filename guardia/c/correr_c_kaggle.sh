#!/bin/bash
# Entrena Guard (bits, ternario y normal), lo exporta a C, compila el detector en C
# y compara contra PyTorch + mide memoria y velocidad. En Kaggle (GPU + Internet):
#   !cd /kaggle/working && rm -rf palabits && git clone -q https://github.com/devpala/palabits && bash palabits/guardia/c/correr_c_kaggle.sh
set -x
cd /kaggle/working/palabits || exit 1
pip -q install nids-datasets
F=CIC-IDS2017/Packet-Bytes/Packet_Bytes_File_
python -c "from nids_datasets import Dataset; Dataset(dataset='CIC-IDS2017', subset=['Packet-Bytes'], files=[10, 14, 17]).download()"
A="${F}10.parquet ${F}14.parquet ${F}17.parquet"
python guardia/guardia_conexiones.py $A --modelos bit_parches --ternario --guardar-modelo /kaggle/working/c_ternario --salida /kaggle/working/c_ternario
python guardia/guardia_conexiones.py $A --modelos bit_parches --guardar-modelo /kaggle/working/c_float --salida /kaggle/working/c_float
rm -rf CIC-IDS2017
gcc -O2 -o /kaggle/working/guardia_c guardia/c/guardia.c -lm
lscpu | grep -E "Model name|^CPU\(s\)"
for d in c_ternario c_float; do
  python guardia/c/exportar_c.py /kaggle/working/$d
  ls -l /kaggle/working/$d/modelo.bin
  /usr/bin/time -v /kaggle/working/guardia_c /kaggle/working/$d/modelo.bin /kaggle/working/$d/ventanas.bin /kaggle/working/$d/esperado.bin 2>&1 | grep -v -E "^\s+(Average|Exit|Socket|Signals|Swaps|File system|Page size|Voluntary|Involuntary|Minor|Major|Percent|System time|User time)"
done
set +x
echo "################ FIN"
