# PalaBits Guard — first full run (CIC-IDS2017, files 6, 13, 16)

Copied from the Colab output (T4 GPU, 3,000 training steps per model).

Trains only on normal traffic; scores how surprising each new packet is. IPs zeroed.
Train: 200,000 normal packets. Test: 316,039 normal packets it never saw and 15,139 attack packets
(69,267 normal and 4,044 attack connections).

| Model | Parameters | AUC per packet (1 = perfect, 0.5 = chance) | Detects per packet (1% false alarms) | AUC per connection | Detects per connection | µs per packet |
|---|---|---|---|---|---|---|
| pares (byte-pair baseline) | 65,792 | 0.584 | 2.9% | 0.575 | 0.7% | 4.5 |
| byte | 838,144 | 0.484 | 0.3% | 0.476 | 0.6% | 107.8 |
| bit_parches | 978,752 | 0.528 | 0.8% | 0.531 | 0.5% | 475.4 |

Average surprise (bits per byte), normal vs attack:
pares 4.542 vs 4.908 · byte 2.789 vs 2.767 · bit_parches 2.877 vs 2.971.

Per attack type (detected with 1% false alarms, per packet / per connection):

| Attack | Packets | pares | byte | bit_parches |
|---|---|---|---|---|
| Bot | 1,690 | 1% / 2% | 3% / 2% | 7% / 2% |
| FTP-Patator | 4,252 | 0% / 0% | 0% / 0% | 0% / 0% |
| SSH-Patator | 5,709 | 7% / 1% | 0% / 0% | 0% / 0% |
| Web Attack – Brute Force | 2,287 | 0% / 0% | 0% / 0% | 0% / 0% |
| Web Attack – XSS | 1,182 | 0% / 0% | 0% / 0% | 0% / 0% |

## Reading

Negative result. No model separates attacks from normal traffic: all AUCs are close to 0.5 (chance).
The neural models are not better than the tiny baseline; byte is slightly *below* chance
(attack packets are, on average, a bit *less* surprising than normal ones).

Likely reasons:
- Most attacks here are brute force (FTP/SSH-Patator, web brute force). Each packet looks like an
  ordinary login attempt; the attack is in the *repetition and rate*, not in the bytes of one packet.
  Repetitive packets are easy to predict, so they score as *less* surprising.
- Scoring a packet (or averaging over a connection) by content alone throws away timing, counts and
  who-talks-to-whom, which is what gives these attacks away.
- Short training (3,000 steps); the validation surprise still jumps around (3.66–4.18 for byte).

Next ideas: score whole connections as one sequence (packet after packet, with sizes and timing);
add simple rate features; test attacks whose payload is unusual (exploits, Heartbleed, Infiltration)
where content-based surprise should matter more.
