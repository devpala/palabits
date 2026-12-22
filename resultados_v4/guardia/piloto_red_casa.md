# Piloto en una red real (casa de Rubén), diciembre de 2026

> **Corrección (22/12/2026).** La corrida del modelo de bits que se informa abajo usó datos con dos errores del conversor:
> 1. **Etiquetas:** 3.044 de los 5.064 paquetes marcados como escaneo eran DNS sobre TCP con el router (puerto 53),
>    o sea tráfico normal. El escaneo real son 2.020 paquetes. En ventanas, unas 96 de las 1.119 "de ataque" eran DNS.
> 2. **Tamaños:** el tamaño del contenido salía de la captura cortada a 128 bytes, no del tamaño real. Afecta a
>    cerca del 39% de los paquetes normales.
>
> El conversor ya está corregido, pero **el modelo de bits todavía no se volvió a correr**: sus números son provisorios.

## Qué se hizo
- **Captura:** 2 horas de tráfico normal de una compu con Windows por Wi-Fi, con `pktmon`, que viene con Windows.
  Solo se ve el tráfico de esa compu. Se guardaron 128 bytes por paquete. Script: `guardia/piloto/capturar_windows.ps1`.
- **Ataque controlado:** escaneo TCP de los puertos 1 a 1024, desde la misma compu y contra el router de la casa.
  Duró unos 4 minutos y se capturó aparte.
- **Conversión:** `pcap_a_parquet.py`. Como ataque se marcó solo el TCP entre la compu y el router durante el escaneo.
  Antes de subir a Kaggle, las IPs se reemplazaron por números. El dataset de Kaggle es privado.
- **Datos:** 282.603 paquetes normales y 20.863 del archivo de escaneo, de los cuales 5.064 son del escaneo.
  Se armaron 10.715 ventanas: 9.596 normales limpias y 1.119 de escaneo.
  Se aprende con 7.604 ventanas normales y se prueba con 1.992 normales que el modelo no vio y las 1.119 de escaneo.
- **Corrida:** notebook de Kaggle `notebook51c7638415`, versión 2, sin GPU. Tardó 28.974 s.
  Script: `guardia/piloto/correr_piloto_kaggle.sh`.

## Resultados

| Modelo | Corridas | Tamaño | AUC | Detecta con 1% de falsas alarmas |
|---|---|---|---|---|
| Contar conexiones nuevas (sin aprendizaje) | 1 | 0 KB | 0,920 | 3,3% |
| Pares de bytes | 1 | 128 KB | 0,154 | 0,0% |
| Bits, ternario, base | 3 | 330 KB | 0,263 ± 0,012 | 0,0% |
| Bits, ternario, chico | 3 | 82 KB | 0,222 ± 0,016 | 0,0% |

Los resultados son iguales con el límite global y con el límite por servicio.

## Lectura honesta
1. **El detector no ve este escaneo.** Su AUC está muy por debajo de 0,5, así que el escaneo le resulta *más predecible* que
   el tráfico normal. Cada puerto escaneado deja una ventana de 2 paquetes vacíos (SYN, RST),
   y en una casa ese tipo de paquetes es de lo más común: confirmaciones TCP, cierres de conexión.
   Medir cuánta sorpresa causa el contenido no sirve para un ataque que casi no tiene contenido.
2. **Esto contrasta con CIC-IDS2017, donde PortScan daba 99%.** Ahí el escaneo era de otra máquina, hacia un
   servidor con un perfil de tráfico muy distinto. En una red de casa, con el escaneo saliendo de la propia compu,
   el resultado no se trasladó. Es una limitación real y va al paper.
3. **Las falsas alarmas tampoco alcanzan para un producto.** Esta compu genera unas 4.800 ventanas normales por hora.
   Con el límite elegido (1% de falsas alarmas) serían unas **48 alarmas por hora**, más de mil por día, y sin contar un usuario más activo.
   Un producto de casa necesita uno o dos avisos por día, o sea un nivel de falsas alarmas cerca de 0,001%.
4. **Contar conexiones nuevas separa mejor (AUC 0,92)**, pero en el nivel útil detecta solo el 3,3%.
   La señal del escaneo es el *patrón* de muchas conexiones cortas a puertos distintos, no el contenido de cada una.

## Qué se puede probar después
- **Un puntaje de dos lados:** marcar también lo que es *demasiado* predecible. Invirtiendo el puntaje, el AUC
  pasaría a 0,74–0,78, que sigue siendo poco.
- **Una ventana por máquina en lugar de por servicio:** que el modelo vea todas las conexiones de un cliente
  seguidas, porque ahí es donde se nota el patrón del escaneo.
- **Avisar por máquina y por período, no por ventana:** juntar muchas ventanas raras antes de avisar, para bajar
  las falsas alarmas de 48 por hora a algo razonable.
- **Probar otros ataques reales:** fuerza bruta de contraseñas y descargas raras, siempre contra equipos propios.

## Segunda capa: mirar al equipo entero (`guardia/piloto/por_equipo.py`)
En vez de puntuar cada conexión, cuenta qué hace cada equipo en cada tramo de tiempo: conexiones nuevas, puertos
distintos a un mismo destino, conexiones vacías, rechazos (RST) y paquetes. Avisa si alguna medida supera lo más alto
que vio en lo normal. **No usa el modelo de bits ni una red neuronal:** son estadísticas simples.

Usa los datos corregidos. La captura normal se parte en 5 bloques de tiempo y cada uno se prueba sin haberlo visto.

| Tramo | Equipos | Tramos normales | Escaneo detectado | Falsas alarmas en 2 h |
|---|---|---|---|---|
| 60 s | todos | 397 | 4 de 4 | 2 |
| 60 s | solo la PC | 120 | 4 de 4 | 4 |
| 10 s | todos | 1.103 | 16 o 17 de 17 | 2 |
| 10 s | solo la PC | 720 | 16 o 17 de 17 | 2 |

El AUC da 1,000 (redondeado) en todos los bloques.

**Límites de esta prueba:**
- **Es un solo escaneo, rápido y ruidoso** (unos 1.000 puertos en menos de 3 minutos). Los tramos no son ataques
  independientes. Uno lento, repartido en horas, no se probó y podría pasar.
- **Las medidas se eligieron sabiendo cuál era el ataque.** Falta probarlas con ataques nuevos.
- **2 a 4 falsas alarmas en 2 horas sigue siendo mucho** para una casa, donde el objetivo es 1 o 2 por día. Todas cayeron
  en el primer bloque de la captura. Con 2 horas no se puede estimar bien una tasa diaria: hacen falta varios días.
- **Detectar escaneos contando conexiones no es nuevo.** Es un complemento del modelo de bits, no un aporte propio.
