# Guard en C puro: primera medición

Corrida en Kaggle (2026-12-20), script `guardia/c/correr_c_kaggle.sh`. Se entrena `bit_parches` (ternario y normal) en CIC-IDS2017 (archivos 10, 14, 17), se exporta con `guardia/c/exportar_c.py` y se corre `guardia/c/guardia.c` (C99 + libm, sin librerías de ML), compilado con `gcc -O2`, **un solo hilo** de un Intel Xeon a 2,0 GHz. Se miden 400 ventanas de prueba (200 normales y 200 de ataque).

| | Ternario | Normal (float32) |
|---|---|---|
| Archivo del modelo | **427 KB** | 3.937 KB |
| RAM total del proceso (pico) | **5,9 MB** | 9,3 MB |
| Diferencia máxima con PyTorch | 0,000004 bits/byte | 0,000001 bits/byte |
| Velocidad (1 hilo) | 0,7 ventanas/s ≈ **21 paquetes/s** | 1,5 ventanas/s ≈ 43 paquetes/s |

## Qué dice

1. **Es exacto.** El detector en C da el mismo puntaje que PyTorch (diferencia menor a 1 en 100.000). Lo que se midió en los experimentos es lo que hace el programa chico.
2. **La memoria entra en hardware barato.** 427 KB de pesos (los 330 KB del informe cuentan los valores no ternarios a 16 bits; acá van a 32) y menos de 6 MB de RAM en total. Entra en una Raspberry Pi y en microcontroladores grandes.
3. **La velocidad todavía NO alcanza para tiempo real.** 21 paquetes por segundo en un núcleo es muy poco: una red hogareña mueve cientos o miles por segundo. Esta primera versión es didáctica, sin optimizar: el ternario es incluso más lento que el normal porque decodifica los pesos con saltos en cada cuenta.

## Próximos pasos de velocidad
- Decodificar los pesos una sola vez al cargar y usar cuentas que el procesador vectoriza.
- Usar varios núcleos (cada ventana es independiente).
- Si no alcanza: modelo más chico, o analizar solo los primeros paquetes de cada conexión.

## Versión acelerada (misma fecha)

Mismos modelos entrenados (salida de la corrida anterior, sin reentrenar), `gcc -O3 -march=native -ffast-math`, Intel Xeon 2,2 GHz. Cambios: los pesos ternarios se decodifican una vez por fila y por lote; el modelo chico procesa todos los bytes de la ventana juntos.

| | Ternario | Normal (float32) |
|---|---|---|
| Archivo del modelo | 427 KB | 3.937 KB |
| RAM total del proceso (pico) | 12 MB | 15,6 MB |
| Diferencia máxima con PyTorch | 0,000004 bits/byte | 0,000002 bits/byte |
| Velocidad, 1 núcleo | 7,3 ventanas/s ≈ **214 paquetes/s** | 7,4 ventanas/s ≈ 218 paquetes/s |
| Velocidad, máquina entera (4 hilos, 2 núcleos físicos) | 15,4 ventanas/s ≈ **450 paquetes/s** | — |

**Lectura honesta:** 10 veces más rápido que la primera versión y sigue siendo exacto. Alcanza para una red chica tranquila, pero **no** para una red cargada (miles de paquetes por segundo). En una computadora común el ternario no corre más rápido que el normal: su ventaja hoy es el tamaño (9 veces menos archivo); la ventaja de velocidad de "solo sumar" aparece en hardware hecho para eso (FPGA, chips a medida), no en un procesador común.

Próximo: modelo más chico y/o mirar solo los primeros paquetes de cada conexión.
