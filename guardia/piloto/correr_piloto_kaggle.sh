#!/bin/bash
# Piloto en la red de Rubén, en Kaggle. Espera el dataset privado con piloto_normal.csv(.gz) y piloto_escaneo.csv(.gz)
# (salida de pcap_a_parquet.py, con las IPs ya anonimizadas). Kaggle a veces descomprime el .gz al subirlo.
set -e
cd /kaggle/working
D=$(dirname "$(find /kaggle/input -name 'piloto_normal.csv*' | head -1)")
echo "datos en: $D"; ls -la "$D"
mkdir -p datos
python - "$D" <<'EOF'
import glob, sys, pandas as pd, numpy as np
for n in ["normal", "escaneo"]:
    df = pd.read_csv(sorted(glob.glob(f"{sys.argv[1]}/piloto_{n}.csv*"))[0])
    for c in [c for c in df.columns if c.startswith("payload_byte_")]:
        df[c] = df[c].astype(np.uint8)
    df.to_parquet(f"datos/piloto_{n}.parquet", index=False)
    print(n, len(df), df["attack_label"].value_counts().to_dict())
EOF
R=palabits/guardia/guardia_conexiones.py
python $R datos/piloto_normal.parquet datos/piloto_escaneo.parquet --ternario --semillas 3 \
    --modelos conexiones pares bit_parches --salida res_piloto_base 2>&1 | tee piloto_base.log
python $R datos/piloto_normal.parquet datos/piloto_escaneo.parquet --ternario --semillas 3 \
    --dim 64 --capas 2 --dim-local 32 --modelos bit_parches --salida res_piloto_chico 2>&1 | tee piloto_chico.log
