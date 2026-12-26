# Guard v2 en un segundo dataset: UNSW-NB15

> **Reemplazado (2026-12-26).** La precisión de este informe se midió con un reparto que podía repetir conversaciones entre entreno y prueba. Los números vigentes están en [medicion_v3.md](medicion_v3.md).

Corrida en Kaggle (GPU T4 x2), script `guardia/correr_unsw.sh` (2026-12-20, 4.399 s). Archivos 12 y 17 de UNSW-NB15 Packet-Bytes (los 2 con más ataques), 8 millones de paquetes de cada uno: 539.606 ventanas, 514.622 normales limpias, 22.388 de ataque.
Mismo código y mismos ajustes que en CIC-IDS2017. 3 semillas por modelo neuronal: promedio ± desvío.

| Modelo | Corridas | Parámetros | Tamaño (KB) | AUC | Detecta, un solo límite (1% falsas) | Detecta, límite por servicio (~1% falsas) |
|---|---|---|---|---|---|---|
| conexiones | 1 | 0 | 0 | 0.452 | 2.7% | 3.2% |
| pares | 1 | 65,792 | 128 | 0.925 | 53.8% | 77.3% |
| byte | 3 | 867,200 | 1,694 | **0.988 ± 0.001** | 61.5% ± 4.2% | **85.5% ± 0.7%** |
| bit_parches | 3 | 1,007,808 | 1,968 | 0.982 ± 0.007 | 49.3% ± 26.2% | 83.4% ± 3.3% |
| bit_parches_ternario | 3 | 1,007,808 | **330** | 0.974 ± 0.006 | 48.0% ± 18.4% | 80.3% ± 2.0% |

Por ataque (límite por servicio):

| Ataque | Ventanas | pares | byte | bit_parches | bit_parches_ternario |
|---|---|---|---|---|---|
| analysis | 120 | 78.3% | 78.1% ± 4.5% | 77.2% ± 7.5% | 80.3% ± 3.1% |
| backdoor | 119 | 47.1% | 34.2% ± 4.0% | 36.4% ± 9.8% | 38.4% ± 3.4% |
| dos | 3,308 | 89.1% | 91.2% ± 2.1% | 86.6% ± 5.2% | 87.1% ± 1.3% |
| exploits | 12,861 | 84.8% | 91.1% ± 0.8% | 89.3% ± 3.7% | 87.5% ± 2.4% |
| fuzzers | 2,287 | 33.8% | 39.5% ± 1.0% | 38.3% ± 4.8% | 36.0% ± 5.1% |
| generic | 2,275 | 80.3% | 93.2% ± 0.2% | 92.1% ± 0.5% | 91.5% ± 1.0% |
| reconnaissance | 1,131 | 47.6% | 96.1% ± 0.6% | 93.1% ± 1.9% | 54.0% ± 3.2% |
| shellcode | 238 | 51.3% | 51.3% ± 0.0% | 51.3% ± 0.0% | 51.3% ± 0.0% |
| worms | 49 | 93.9% | 100.0% | 100.0% | 100.0% |

## Qué dice

1. **El método funciona en un segundo dataset independiente.** Los tres modelos neuronales logran AUC 0.97–0.99 y detectan 80–86% de los ataques con ~1% de falsas alarmas (límite por servicio). No fue suerte de CIC-IDS2017.
2. **Acá bits no le gana a bytes.** Bytes queda apenas arriba (0.988 vs 0.982). La ventaja grande de bits en CIC-IDS2017 (DoS/DDoS/PortScan) no se repite; en UNSW-NB15 empatan. Conclusión honesta: bits ≈ bytes en precisión; la ventaja de bits es que no depende del alineamiento a bytes y entra en el modelo ternario.
3. **Ternario: 6 veces más chico, unos puntos menos.** 80% vs 83% (bits normal). Pierde sobre todo en reconocimiento (54% vs 93%).
4. **Límites.** Backdoor (~35–47%), fuzzers (~35–40%) y shellcode (51%) quedan bajos en todos los modelos. El "un solo límite" varía mucho entre corridas; el límite por servicio es más estable.
