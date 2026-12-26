# Guard v2: varias semillas, ternario y ataques más difíciles

> **Reemplazado (2026-12-26).** La precisión de este informe se midió con un reparto que podía repetir conversaciones entre entreno y prueba. Los números vigentes están en [medicion_v3.md](medicion_v3.md).

Corrida en Kaggle (GPU T4 x2), versión guardada del cuaderno, script `guardia/correr_kaggle.sh` (2026-12-19, 8.662 s en total).
Ventanas de hasta 32 paquetes seguidos entre el mismo cliente y servicio. Aprende solo con tráfico normal. Las IP no se le muestran al modelo. Puerto visible. Con varias corridas: promedio ± desvío (3 semillas).

"Tamaño" cuenta los pesos ternarios a 2 bits y el resto a 16 bits.

## A) Fuerza bruta y web (archivos 6, 13, 16)

| Modelo | Corridas | Parámetros | Tamaño (KB) | AUC | Detecta, un solo límite (1% falsas) | Detecta, límite por servicio (1% falsas) |
|---|---|---|---|---|---|---|
| conexiones | 1 | 0 | 0 | 0.639 | 0.0% | 2.3% |
| pares | 1 | 65,792 | 128 | 0.875 | 0.0% | 28.0% |
| byte | 3 | 867,200 | 1,694 | 0.980 ± 0.002 | 85.1% ± 4.3% | 85.9% ± 3.7% |
| bit_parches | 3 | 1,007,808 | 1,968 | 0.962 ± 0.017 | 47.0% ± 29.7% | 76.0% ± 11.6% |
| **bit_parches_ternario** | 3 | 1,007,808 | **330** | 0.978 ± 0.004 | 81.8% ± 14.0% | **88.1% ± 5.4%** |

Por ataque (límite por servicio, 1% falsas):

| Ataque | Ventanas | byte | bit_parches | bit_parches_ternario |
|---|---|---|---|---|
| Bot | 759 | 29.7% ± 10.7% (AUC 0.895) | 20.5% ± 12.2% (AUC 0.889) | 40.1% ± 20.4% (AUC 0.891) |
| FTP-Patator | 1,153 | 94.3% ± 7.1% (AUC 0.997) | 64.1% ± 34.8% (AUC 0.986) | 95.4% ± 6.4% (AUC 0.998) |
| SSH-Patator | 1,231 | 100.0% (AUC 0.999) | 100.0% (AUC 0.981) | 100.0% (AUC 0.999) |
| Web Brute Force | 695 | 100.0% (AUC 0.999) | 100.0% (AUC 0.970) | 100.0% (AUC 0.994) |
| Web XSS | 403 | 99.9% (AUC 0.998) | 99.7% (AUC 0.960) | 100.0% (AUC 0.989) |

## B) Ataques más difíciles (archivos 10, 14, 17)

| Modelo | Corridas | Parámetros | Tamaño (KB) | AUC | Detecta, un solo límite (1% falsas) | Detecta, límite por servicio (1% falsas) |
|---|---|---|---|---|---|---|
| conexiones | 1 | 0 | 0 | 0.743 | 0.0% | 0.0% |
| pares | 1 | 65,792 | 128 | 0.892 | 3.4% | 41.1% |
| byte | 3 | 867,200 | 1,694 | 0.937 ± 0.014 | 39.4% ± 3.8% | 59.6% ± 7.7% |
| bit_parches | 3 | 1,007,808 | 1,968 | 0.991 ± 0.004 | 89.1% ± 12.4% | **97.0% ± 1.6%** |
| **bit_parches_ternario** | 3 | 1,007,808 | **330** | **0.991 ± 0.002** | **91.7% ± 7.0%** | 95.4% ± 3.0% |

Por ataque (límite por servicio, 1% falsas):

| Ataque | Ventanas | pares | byte | bit_parches | bit_parches_ternario |
|---|---|---|---|---|---|
| DDoS | 33,825 | 44.3% | 56.0% ± 7.9% (AUC 0.921) | 98.5% ± 2.2% (AUC 0.995) | 100.0% (AUC 0.996) |
| DoS Hulk | 48,518 | 46.0% | 72.7% ± 10.9% (AUC 0.966) | 99.5% ± 0.7% (AUC 0.996) | 100.0% (AUC 0.997) |
| DoS Slowhttptest | 651 | 35.5% | 33.0% ± 5.3% (AUC 0.802) | 97.5% ± 1.7% (AUC 0.993) | 100.0% (AUC 0.993) |
| Infiltration | 1,868 | 0.0% | 39.1% ± 1.6% (AUC 0.769) | 15.0% ± 10.0% (AUC 0.739) | 0.0% (AUC 0.730) |
| PortScan | 13,100 | 21.1% | 24.8% (AUC 0.898) | 95.5% ± 4.4% (AUC 0.994) | 79.7% ± 22.4% (AUC 0.993) |

## Qué dice

1. **Ternario ≈ normal, 6 veces más chico.** El modelo de bits con pesos −1/0/+1 ocupa 330 KB contra 1.968 KB y detecta lo mismo o más (88% vs 76% en A; 95% vs 97% en B), con menos variación entre corridas.
2. **En ataques difíciles, bits le gana claro a bytes.** DoS/DDoS/PortScan: bits 95–100%, bytes 25–73%. AUC 0.991 vs 0.937, con desvíos chicos. En el set fácil pasa al revés (bytes algo mejor), así que no es "bits siempre gana": gana donde el ataque se ve en la forma de la conexión.
3. **Límites honestos.** Infiltración casi no se detecta con ningún modelo (AUC ~0.73–0.77; bytes 39%, el resto ≤15%). Bot queda bajo (20–40%). CIC-IDS2017 es un dataset de laboratorio conocido por ser fácil; falta probar en tráfico real y en otro dataset.
