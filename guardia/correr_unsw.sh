#!/bin/bash
# Guard v2 en un segundo dataset: UNSW-NB15 (otra red, otros ataques).
# En Kaggle (GPU + Internet), una sola celda:
#   !cd /kaggle/working && rm -rf palabits && git clone -q https://github.com/devpala/palabits && bash palabits/guardia/correr_unsw.sh
# Cada archivo pesa ~6,3 GB: se bajan los 2 con más ataques (según DatasetInfo).
set -x
cd /kaggle/working/palabits || exit 1
pip -q install nids-datasets

ARCH=$(python - <<'PY'
import pandas as pd
from nids_datasets import DatasetInfo
try:
    df = DatasetInfo(dataset='UNSW-NB15')
    pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30)
    import sys; print(df, file=sys.stderr)
    d = df.copy()
    etiquetas = [str(x).strip().lower() for x in d.index]
    if 'normal' not in etiquetas:
        cols = [str(c).strip().lower() for c in d.columns]
        if 'normal' in cols:
            d = d.T; etiquetas = [str(x).strip().lower() for x in d.index]
        else:
            # etiquetas en una columna de texto
            col = [c for c in d.columns if d[c].astype(str).str.lower().eq('normal').any()][0]
            d = d.set_index(col); etiquetas = [str(x).strip().lower() for x in d.index]
    d.index = etiquetas
    d = d.apply(pd.to_numeric, errors='coerce')
    d = d[[c for c in d.columns if 'file' in str(c).lower() or str(c).strip().isdigit()]]
    ataques = d.drop(index=[i for i in d.index if i in ('normal', 'total')]).sum()
    import re
    mejores = ataques.sort_values(ascending=False).index[:2]
    print(" ".join(re.findall(r'\d+', str(c))[-1] for c in mejores))
except Exception as e:
    import sys; print("DatasetInfo falló:", e, file=sys.stderr)
    print("1 2")
PY
)
echo "Archivos elegidos: $ARCH"
LISTA=$(echo $ARCH | sed 's/ /, /g')
python -c "from nids_datasets import Dataset; Dataset(dataset='UNSW-NB15', subset=['Packet-Bytes'], files=[$LISTA]).download()"
RUTAS=""
for n in $ARCH; do RUTAS="$RUTAS UNSW-NB15/Packet-Bytes/Packet_Bytes_File_$n.parquet"; done

python guardia/guardia_conexiones.py $RUTAS --max-por-archivo 8000000 --semillas 3 --salida /kaggle/working/u_todos
python guardia/guardia_conexiones.py $RUTAS --max-por-archivo 8000000 --modelos bit_parches --ternario --semillas 3 --salida /kaggle/working/u_ternario
rm -rf UNSW-NB15

set +x
for d in u_todos u_ternario; do
  echo; echo "################ $d"; cat /kaggle/working/$d/guardia_conexiones.md
done
