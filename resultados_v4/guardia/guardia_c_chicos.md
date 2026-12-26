# Guard: modelos ternarios más chicos (detección vs. velocidad)

> **Reemplazado (2026-12-26).** La precisión de este informe se midió con un reparto que podía repetir conversaciones entre entreno y prueba. Los números vigentes están en [medicion_v3.md](medicion_v3.md).

Corrida en Kaggle (GPU T4 x2 para entrenar; CPU Intel Xeon 2,0 GHz para el C), script `guardia/c/correr_chicos_kaggle.sh`, 2026-12-20, 2.394 s.
CIC-IDS2017 archivos 10, 14, 17 (DoS/DDoS, PortScan, Infiltration). Todos con pesos ternarios. Detector en C con `gcc -O3 -march=native -ffast-math`, 1 hilo, 400 ventanas.

| Modelo | Tamaño | Parámetros | Archivo C | Corridas | AUC | Detecta, un solo límite (1% falsas) | Detecta, límite por servicio | Falsas reales (por servicio) | RAM total | Velocidad 1 núcleo |
|---|---|---|---|---|---|---|---|---|---|---|
| base | d 128, 4 capas, local 64 | 1.007.808 | 427 KB | 1 | 0,993 | 98,0% | 98,0% | 1,89% | 12,2 MB | 7,8 ventanas/s ≈ 229 paq/s |
| **chico** | d 64, 2 capas, local 32 | 165.472 | **129 KB** | 2 | **0,988 ± 0,001** | 77,8% ± 6,7% | **88,7% ± 0,6%** | ~1,8% | **7,4 MB** | 32,2 ventanas/s ≈ **944 paq/s** |
| mini | d 32, 2 capas, local 16 | 47.408 | 56 KB | 2 | 0,942 ± 0,025 | 29,6% ± 18,0% | 81,2% ± 1,8% | ~1,75% | 5,1 MB | 73,5 ventanas/s ≈ 2.159 paq/s |

En los tres, el C da el mismo puntaje que PyTorch (diferencia máxima 0,000002 bits/byte).

Por ataque (límite por servicio):

| Ataque | Ventanas | base | chico | mini |
|---|---|---|---|---|
| DDoS | 33.825 | 100% | 99,9% | 88,6% ± 9,5% |
| DoS Hulk | 48.518 | 100% | 100% | 94,8% ± 3,5% |
| DoS Slowhttptest | 651 | 100% | 97,7% ± 2,3% | 67,1% ± 26,6% |
| PortScan | 13.100 | 99,3% | **30,0% ± 3,9%** | 23,7% ± 0,8% |
| Infiltration | 1.868 | 0% | 0,6% | 0% |

## Qué dice

1. **El chico es el punto dulce:** 4 veces más rápido (~944 paquetes/s por núcleo), archivo de 129 KB, 7 MB de RAM, y casi la misma nota (AUC 0,988 vs 0,993). Sigue agarrando DoS/DDoS casi al 100%.
2. **Lo que pierde el chico es el escaneo de puertos** (PortScan 30% vs 99%). El mini pierde más y varía mucho entre corridas.
3. **Velocidad:** con 4 núcleos el chico llegaría a ~3.000–4.000 paquetes/s (estimado, no medido): alcanza para una red hogareña o de oficina chica.
4. **Ojo con las falsas alarmas:** con el límite por servicio, las falsas reales salen ~1,8%, no 1% (los servicios con poco tráfico usan el límite general). La columna "un solo límite" sí es 1% exacto.
