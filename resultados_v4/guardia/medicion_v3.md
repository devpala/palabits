# Guard: medición v3 (la que vale)

Kaggle, GPU T4 x2, 2026-12-26, script `guardia/correr_v3_kaggle.sh` (código en el commit público 819c148). Reemplaza la precisión informada en
`guardia_conexiones.md`, `guardia_v2_semillas_ternario.md`, `guardia_v2_unsw.md`, `guardia_c_chicos.md` y `piloto_red_casa.md`.

**Por qué se midió de nuevo**
- Antes, una conversación presente en dos archivos contaba como dos y podía caer en entreno y en prueba. Pasaba con 5.202 de 29.983 conversaciones (CIC A), 2.660 de 35.385 (CIC B), 1.387 de 70.866 (UNSW) y 109 de 1.476 (piloto).
- Antes, el límite de alarma se fijaba con las mismas ventanas normales con que se medía. Ahora hay calibración aparte (70/15/15 por conversación) y se informan las falsas alarmas reales.
- El AUC no trataba bien los empates. El desvío ahora es el muestral. Cada corrida usa otro reparto.
- Se agregan bytes ternario, IsolationForest (9 números simples por ventana) y el largo de la ventana.

Promedio ± desvío de 3 repartos. "FA" = falsas alarmas reales en prueba (objetivo: 1%).

## CIC-IDS2017 A: fuerza bruta y web (archivos 6, 13, 16)

| Modelo | KB | AUC | Detecta, un límite | FA | Detecta, por servicio | FA |
|---|---|---|---|---|---|---|
| cambios de conexión | 0 | 0,654 ± 0,040 | 0,0% | 0,0% | 1,5% ± 1,3% | 0,0% |
| largo | 0 | 0,500 ± 0,014 | 0,0% | 0,0% | 0,0% | 0,0% |
| pares de bytes | 128 | 0,913 ± 0,001 | 0,1% | 1,1% ± 0,6% | 32,1% ± 8,0% | 3,1% ± 1,5% |
| IsolationForest | - | 0,682 ± 0,029 | 0,1% | 1,3% ± 0,5% | 10,4% ± 9,9% | 1,3% ± 0,4% |
| byte | 1.694 | 0,985 ± 0,001 | 81,6% ± 17,5% | 0,7% ± 0,7% | 85,2% ± 11,6% | 1,4% ± 0,4% |
| byte ternario | 350 | 0,985 ± 0,001 | 85,0% ± 11,7% | 0,7% ± 0,5% | 87,3% ± 9,0% | 1,5% ± 0,3% |
| bit | 1.968 | 0,983 ± 0,002 | 79,0% ± 26,2% | 2,0% ± 1,7% | 83,9% ± 17,7% | 4,4% ± 1,5% |
| bit ternario | 330 | 0,977 ± 0,010 | 64,1% ± 51,7% | 2,2% ± 1,9% | 82,4% ± 20,3% | 4,3% ± 1,1% |

## CIC-IDS2017 B: DoS/DDoS, escaneo, infiltración (archivos 10, 14, 17)

| Modelo | KB | AUC | Detecta, un límite | FA | Detecta, por servicio | FA |
|---|---|---|---|---|---|---|
| cambios de conexión | 0 | 0,725 ± 0,052 | 0,0% | 0,0% | 0,0% | 0,0% |
| largo | 0 | 0,591 ± 0,012 | 0,0% | 0,0% | 0,0% | 0,0% |
| pares de bytes | 128 | 0,823 ± 0,061 | 3,0% ± 0,2% | 4,8% ± 5,3% | 32,7% ± 18,6% | 3,0% ± 0,6% |
| IsolationForest | - | 0,851 ± 0,005 | 2,8% ± 0,1% | 1,2% ± 0,1% | 3,2% ± 0,8% | 1,4% ± 0,2% |
| byte | 1.694 | 0,948 ± 0,032 | 57,4% ± 5,2% | 4,7% ± 5,7% | 74,9% ± 11,1% | 6,9% ± 7,4% |
| byte ternario | 350 | 0,974 ± 0,019 | 84,3% ± 22,2% | 5,7% ± 7,9% | 89,8% ± 14,2% | 7,2% ± 7,8% |
| bit | 1.968 | 0,982 ± 0,017 | 98,0% ± 0,3% | 5,4% ± 7,5% | 98,0% ± 0,3% | 6,9% ± 7,7% |
| bit ternario | 330 | 0,970 ± 0,038 | 95,4% ± 3,6% | 5,3% ± 7,2% | 96,7% ± 2,2% | 7,0% ± 7,5% |
| bit ternario chico | 82 | 0,970 ± 0,022 | 67,6% ± 11,6% | 4,6% ± 6,5% | 90,4% ± 6,7% | 4,7% ± 4,8% |
| bit ternario mini | 32 | 0,896 ± 0,080 | 24,1% ± 37,0% | 2,2% ± 2,2% | 83,8% ± 7,9% | 3,6% ± 1,7% |

Por reparto (un límite: detecta / FA), porque el segundo reparto se comporta muy distinto:

| Modelo | Reparto 0 | Reparto 1 | Reparto 2 |
|---|---|---|---|
| byte | AUC 0,964; 51,4% / 1,2% | AUC 0,910; 60,3% / 11,3% | AUC 0,969; 60,5% / 1,5% |
| byte ternario | AUC 0,977; 58,6% / 1,2% | AUC 0,954; 97,8% / 14,8% | AUC 0,991; 96,4% / 1,2% |
| bit | AUC 0,992; 98,2% / 1,5% | AUC 0,963; 98,1% / 14,1% | AUC 0,993; 97,7% / 0,6% |
| bit ternario | AUC 0,991; 98,0% / 1,3% | AUC 0,926; 91,4% / 13,7% | AUC 0,992; 96,9% / 1,0% |

Por ataque (límite por servicio):

| Ataque | Ventanas | pares | bosque | byte | byte ternario | bit | bit ternario | chico |
|---|---|---|---|---|---|---|---|---|
| DDoS | 33.825 | 37,5% | 0,8% | 79,0% ± 7,5% | 93,8% ± 10,8% | 100% | 100% | 97,5% ± 4,4% |
| DoS Hulk | 48.518 | 33,8% | 0,4% | 80,4% ± 12,9% | 90,9% ± 15,7% | 100% | 100% | 100% ± 0,1% |
| DoS Slowhttptest | 651 | 33,2% | 0,5% | 35,1% ± 3,8% | 80,1% ± 34,4% | 100% | 100% | 96,4% ± 3,3% |
| PortScan | 13.100 | 20,7% | 20,8% | 51,5% ± 26,5% | 83,4% ± 18,4% | 97,9% ± 1,0% | 89,3% ± 16,6% | 49,4% ± 43,5% |
| Infiltration | 1.868 | 0,0% | 0,0% | 38,5% ± 2,3% | 35,7% ± 1,3% | 9,6% ± 8,9% | 0,0% | 0,0% |

## UNSW-NB15 (archivos 12 y 17, primeros 8 millones de paquetes de cada uno)

| Modelo | KB | AUC | Detecta, un límite | FA | Detecta, por servicio | FA |
|---|---|---|---|---|---|---|
| cambios de conexión | 0 | 0,541 ± 0,012 | 2,7% ± 0,1% | 1,0% ± 0,4% | 4,1% ± 0,2% | 0,7% ± 0,1% |
| largo | 0 | 0,527 ± 0,007 | 0,0% | 0,0% | 0,0% | 0,0% |
| pares de bytes | 128 | 0,922 ± 0,006 | 55,1% ± 0,9% | 1,3% ± 0,2% | 78,5% ± 0,0% | 1,8% ± 0,1% |
| IsolationForest | - | 0,698 ± 0,019 | 4,1% ± 0,6% | 1,3% ± 0,2% | 22,7% ± 7,8% | 1,8% ± 0,1% |
| byte | 1.694 | 0,986 ± 0,002 | 59,5% ± 1,7% | 1,1% ± 0,2% | 85,3% ± 0,7% | 1,7% ± 0,2% |
| byte ternario | 350 | 0,988 ± 0,001 | 65,9% ± 4,2% | 1,1% ± 0,2% | 87,0% ± 0,9% | 1,7% ± 0,1% |
| bit | 1.968 | 0,986 ± 0,002 | 66,8% ± 5,8% | 1,1% ± 0,2% | 85,7% ± 1,1% | 1,7% ± 0,1% |
| bit ternario | 330 | 0,973 ± 0,007 | 35,1% ± 18,1% | 1,1% ± 0,2% | 80,3% ± 1,3% | 1,8% ± 0,2% |

Reconocimiento (1.131 ventanas): byte 96,3%, byte ternario 96,8%, bit 95,6%, **bit ternario 57,8% ± 4,9%**.

## Piloto en una red de casa (escaneo de puertos)

| Modelo | AUC | Detecta, un límite (cada reparto) | FA (cada reparto) |
|---|---|---|---|
| IsolationForest | 0,991 ± 0,005 | 100% / 2,9% / 100% | 1,9% / 0,3% / 1,6% |
| cambios de conexión | 0,890 ± 0,086 | 2,9% / 99,9% / 2,9% | 0,5% / 18,8% / 0,2% |
| largo | 0,006 ± 0,004 | 0% | 0% |
| pares de bytes | 0,131 ± 0,078 | 0% | 3,6% / 1,4% / 6,6% |
| byte | 0,254 ± 0,093 | 0% | 1,9% / 1,4% / 1,4% |
| byte ternario | 0,191 ± 0,069 | 0% | 1,5% / 1,7% / 0,9% |
| bit | 0,301 ± 0,088 | 0% | 0,7% / 0,2% / 3,3% |
| bit ternario | 0,234 ± 0,039 | 0% | 0,5% / 1,0% / 8,4% |
| bit ternario chico | 0,221 ± 0,053 | 0% | 2,9% / 1,8% / 3,7% |

## Qué dice

1. **Los modelos de lenguaje superan con claridad a los métodos simples en los datos públicos** (AUC 0,95–0,99 contra 0,68–0,85 de IsolationForest).
2. **La ventaja de bits sobre bytes no se sostiene en general.** Con pesos comunes, bits gana en los tres repartos de CIC B y empata en el resto. Con pesos ternarios, CIC B queda sin ganador claro y bytes gana en los tres repartos de UNSW.
3. **Comprimir le cuesta más a bits que a bytes.** Bytes ternario iguala o supera a bytes común en promedio, con 350 KB. Bits ternario pierde en UNSW (80,3% contra 85,7%).
4. **El 1% de falsas alarmas no se cumple en tráfico nuevo.** En un reparto de CIC B llegó al 11–15%.
5. **En la red de casa, ningún modelo de lenguaje detectó el escaneo**; un método simple sí, en dos de tres repartos.
