# PalaBits Guard v2 — windows of packets per conversation (CIC-IDS2017, files 6, 13, 16)

Run on Kaggle (2× T4, ~15 min including download). Script: `guardia/guardia_conexiones.py`, 3,000 training steps.

Each window = up to 32 consecutive packets between the same client and the same service
(same server, port and protocol). Each packet is written as: direction + "opens a new connection",
payload size, first 8 payload bytes. The window starts with the service port and protocol.
IPs are only used to group packets; the model never sees them. Trains only on normal windows.

9,037,496 packets → 300,397 windows: 296,040 clean normal, 4,246 attack.
Train: 198,583 normal windows. Test: 97,457 normal windows from conversations it never saw + 4,246 attack windows.

| Model | Parameters | AUC (1 = perfect, 0.5 = chance) | Detects (1% false alarms) |
|---|---|---|---|
| conexiones (count of new connections, no learning) | 0 | 0.639 | 0.0% |
| pares (byte-pair baseline) | 65,792 | 0.875 | 0.0% |
| byte | 867,200 | 0.976 | 74.6% |
| **bit_parches (PalaBits)** | 1,007,808 | **0.977** | **83.2%** |

Per attack type (detected with 1% false alarms):

| Attack | Windows | conexiones | pares | byte | bit_parches |
|---|---|---|---|---|---|
| Bot | 759 | 0% (AUC 0.55) | 0% (AUC 0.70) | 12% (AUC 0.89) | 14% (AUC 0.88) |
| FTP-Patator | 1,153 | 0% (AUC 0.67) | 0% (AUC 0.91) | 75% (AUC 0.99) | 99% (AUC 1.00) |
| SSH-Patator | 1,231 | 0% (AUC 0.65) | 0% (AUC 0.91) | 99% (AUC 1.00) | 99% (AUC 1.00) |
| Web Attack – Brute Force | 695 | 0% (AUC 0.59) | 0% (AUC 0.92) | 99% (AUC 1.00) | 100% (AUC 1.00) |
| Web Attack – XSS | 403 | 0% (AUC 0.77) | 0% (AUC 0.90) | 74% (AUC 0.99) | 92% (AUC 1.00) |

## Reading

Big change from v1 (per packet, AUC ≈ 0.5): reading a whole conversation window, both neural models
separate attacks from normal traffic very well, and the bit model is the best at a strict 1% false-alarm
rate (83% vs 75% for bytes), mainly on FTP brute force (99% vs 75%) and XSS (92% vs 74%).
Bot traffic is still hard (14%).

## Caveats to check before claiming anything

- **Port shortcut.** The window header includes the service port. If normal traffic to ports 21/22
  is rare in training, the model may be flagging "unusual service" rather than "attack".
  Check: AUC using only normal windows on the same ports as the attacks; and a run without the port.
- One dataset, three files, one seed, a single run. Needs other days/files (DoS, PortScan, Infiltration)
  and repeated seeds.
- CIC-IDS2017 is a lab capture with known artifacts; results on real networks will be lower.
