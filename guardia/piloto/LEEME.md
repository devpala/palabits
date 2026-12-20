# Piloto en una red real (la tuya)

Objetivo: ver si Guard anda con **tráfico real**, no solo con datasets de laboratorio.

## Qué necesitás
- **Wireshark** (gratis, wireshark.org), instalado en tu compu.
- Otra máquina de **tu** red (notebook o celular con una app de escaneo, por ejemplo Fing o nmap) para simular un ataque **contra tu propia compu**. Nunca contra equipos de otros: es ilegal.

## Paso 1: tráfico normal (cuanto más, mejor; ideal 1 a 3 horas)
1. Abrí Wireshark, elegí tu conexión (Wi-Fi o Ethernet) y empezá a capturar.
2. Usá la compu como siempre: navegar, videos, WhatsApp Web, mails.
3. Pará la captura y guardala como `normal.pcapng`.

## Paso 2: un ataque controlado (5 minutos)
1. Empezá otra captura en tu compu.
2. Desde la otra máquina, escaneá los puertos de tu compu (en Fing: "Escanear servicios"; con nmap: `nmap -p 1-2000 IP_DE_TU_COMPU`).
3. Pará la captura y guardala como `ataque.pcapng`. Anotá la IP de la máquina que escaneó.

## Paso 3: convertir (lo hace Claude)
```
python guardia/piloto/pcap_a_parquet.py normal.pcapng normal.parquet
python guardia/piloto/pcap_a_parquet.py ataque.pcapng ataque.parquet --etiqueta escaneo --ip-atacante IP_DEL_ESCANER
```
Solo se guardan: IPs y puertos (para agrupar, el modelo no los ve), tamaño de cada paquete y los **primeros 8 bytes** del contenido (casi siempre cifrado).

## Paso 4: entrenar y medir (lo hace Claude, en Kaggle)
Los dos `.parquet` se suben como **dataset privado** de Kaggle y se corre:
```
python guardia/guardia_conexiones.py normal.parquet ataque.parquet --modelos conexiones pares bit_parches --ternario --semillas 3
```

## Privacidad
La captura tiene tu tráfico. Los `.pcapng` **no salen de tu compu**; a Kaggle solo van los `.parquet` (sin contenido completo) y en modo privado. Si preferís no subir nada, se puede entrenar en tu compu (más lento).
