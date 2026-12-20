#!/bin/bash
# Prueba modelos ternarios más chicos (para que el detector en C vaya más rápido):
# entrena cada tamaño, mide cuánto detecta y lo corre en C midiendo velocidad. En Kaggle (GPU + Internet):
#   !cd /kaggle/working && rm -rf palabits && git clone -q https://github.com/devpala/palabits && bash palabits/guardia/c/correr_chicos_kaggle.sh
cd /kaggle/working/palabits || exit 1
pip -q install nids-datasets
F=CIC-IDS2017/Packet-Bytes/Packet_Bytes_File_
python -c "from nids_datasets import Dataset; Dataset(dataset='CIC-IDS2017', subset=['Packet-Bytes'], files=[10, 14, 17]).download()"
A="${F}10.parquet ${F}14.parquet ${F}17.parquet"
gcc -O3 -march=native -ffast-math -Wall -o /kaggle/working/guardia_c guardia/c/guardia.c -lm || exit 1
lscpu | grep -E "Model name|^CPU\(s\)"
correr() {  # nombre, semillas, argumentos del modelo
  n=$1; s=$2; shift 2
  echo; echo "################ $n ($*)"
  python guardia/guardia_conexiones.py $A --modelos bit_parches --ternario --semillas $s "$@" \
     --guardar-modelo /kaggle/working/$n --salida /kaggle/working/$n
  python guardia/c/exportar_c.py /kaggle/working/$n
  ls -l /kaggle/working/$n/modelo.bin
  echo "######## C $n"
  /kaggle/working/guardia_c /kaggle/working/$n/modelo.bin /kaggle/working/$n/ventanas.bin /kaggle/working/$n/esperado.bin
}
correr base 1
correr chico 2 --dim 64 --capas 2 --dim-local 32
correr mini 2 --dim 32 --capas 2 --dim-local 16
rm -rf CIC-IDS2017
echo "################ FIN"
