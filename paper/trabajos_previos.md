# Trabajos previos — detector de anomalías de red por sorpresa a nivel de bit

Revisión hecha el 2026-12-20 con búsqueda web (arXiv, ACM, IEEE, USENIX, AAAI, Crossref, páginas de autores).
Regla: solo entran al BibTeX las referencias cuyos título, autores y venue se comprobaron en una fuente primaria
(página de arXiv, Crossref/DOI, actas o página oficial). Lo que no se pudo comprobar queda marcado como tal.

---

## 1. Veredicto

**(a) Modelo autorregresivo que predice el contenido del paquete A NIVEL DE BIT para detectar anomalías: no encontramos nada publicado.**

- Lo más cercano predice a otras granularidades:
  - **Bytes:** Prabowo et al. 2026 (LSTM que predice el siguiente byte del payload, UNSW-NB15). ByteFlow (taller ACSAC 2025, ByT5 sobre bytes de PCAP; no pudimos leer el texto completo).
  - **Tokens de campo o de número:** NIDS-GPT / «Take Package as Language» (GPT-2 sobre CIC-IDS2017, un token por número). PLUME (802.11, tokens que siguen los campos del protocolo, puntaje por pérdida por token). PLM-NIDS (RWKV sobre metadatos de flujo, puntaje por perplejidad).
  - **Bytes con predicción bidireccional:** BiPred (IJCAI 2026, Mamba entrenado solo con tráfico normal, predice una mitad del flujo a partir de la otra, sobre bytes de paquete; no es autorregresivo a nivel de bit).
- **El único precedente «a nivel de bit»** es Pawelec, Bridges y Combs 2018: predicen los bits del campo de datos de mensajes del bus CAN de un auto y usan el error de predicción. Es tráfico vehicular, no paquetes IP, y no es un modelo de lenguaje autorregresivo sobre secuencias de paquetes.
- **nPrint (Holland et al., CCS 2021) es una representación, no un modelo.** Codifica cada bit de cabecera en {-1, 0, 1} (-1 = cabecera ausente), con payload opcional, en un vector de largo fijo. Luego entrena clasificadores **supervisados** con AutoML (AutoGluon) en 8 tareas, entre ellas intrusiones en CIC-IDS2017. No es generativo, no es secuencial y no detecta anomalías; el propio artículo deja el uso no supervisado como trabajo futuro. Hay trabajos que usan nPrint para *generar* tráfico (difusión, HotNets 2023), pero tampoco detectan anomalías.
- netFound usa explícitamente tokens de 16 bits y menciona a nPrint como el diseño «de un bit por atributo». Ningún modelo base de tráfico revisado (ET-BERT, NetGPT, YaTC, TrafficFormer, netFound, Lens) predice bits.

**(b) Modelo de pesos ternarios para detectar anomalías a nivel de paquete, ejecutado en C plano en hardware chico: tampoco encontramos nada publicado.**

- Hay **redes binarizadas (BNN) y cuantizadas para detectar intrusiones**, pero son *clasificadores supervisados* sobre atributos de flujo o de cabecera, y apuntan a FPGA, SmartNIC o switches:
  - Vreča et al. 2021: BNN sobre UNSW-NB15 en un Zynq-7000.
  - N3IC (NSDI 2022): BNN dentro de NICs.
  - Búsqueda de arquitectura con cuantización (arXiv 2311.04194).
  - Qin et al. 2020: BNN en switches.
- No encontramos **ningún** trabajo que use BitNet b1.58 o pesos ternarios {-1, 0, +1} para detectar intrusiones, ni ningún *modelo de lenguaje* ternario para tráfico de red.
- Lo más parecido en «C embebido» son los IDS TinyML (autoencoders cuantizados en TFLite, árboles convertidos a C con m2cgen en ESP32/AVR). Kitsune corre en una Raspberry Pi, pero es un ensamble de autoencoders sobre atributos estadísticos, sin pesos ternarios ni predicción de bits.

**Reserva importante.** Esto es una búsqueda web extensa, no una revisión sistemática. El área se mueve rápido (varios trabajos de 2026 aparecieron recién en esta búsqueda) y no pudimos leer completos BiPred, ByteFlow ni NIDS-GPT. Antes de enviar, conviene repetir la búsqueda en arXiv con «bit-level» + traffic/packet, y en Google Scholar con «ternary» + «intrusion».

### Afirmación de novedad segura y honesta

> «To our knowledge, this is the first network anomaly detector that models raw packet content autoregressively **at the bit level**: a MEGABYTE-style byte/bit hierarchy trained only on benign traffic, scoring packets by their surprise in bits per byte. We are also not aware of prior work that uses ternary (BitNet b1.58-style) weights for packet-level anomaly detection, nor of one that exports such a model to a dependency-free C program that runs in about 12 MB of RAM.»

Qué **no** conviene afirmar:

- ser los primeros en usar sorpresa o perplejidad de un modelo de lenguaje sobre paquetes. Ya existen PLM-NIDS, NIDS-GPT, PLUME y el LSTM de bytes de Prabowo et al.; además PAYL y Anagram modelan payloads desde 2004–2006;
- ser los primeros en usar una representación de paquetes a nivel de bit (eso es nPrint);
- ser los primeros en un NIDS con red de baja precisión o binarizada (existen Vreča 2021 y N3IC 2022);
- ser los primeros en entrenar solo con tráfico normal (es el planteo clásico: Kitsune, PAYL, BiPred).

La novedad está en la **combinación**: predicción autorregresiva de bits + jerarquía byte/bit tipo MEGABYTE + pesos ternarios + inferencia en C plano, aplicada a ventanas de paquetes agrupadas por (cliente, servidor, puerto, protocolo).

---

## 2. Referencias por grupo (con su relación con nuestro trabajo)

### Grupo 1 — Modelos de lenguaje y transformers sobre bytes o paquetes; detectores de payload clásicos

- **PAYL** — K. Wang, S. J. Stolfo. «Anomalous Payload-Based Network Intrusion Detection». RAID 2004, LNCS 3224, pp. 203–222. DOI 10.1007/978-3-540-30143-1_11.
  Modelo no supervisado de la distribución de bytes (1-gramas) del payload normal, uno por puerto y largo. Es el antecesor clásico de «modelar el contenido normal y medir la desviación».
- **Anagram** — K. Wang, J. J. Parekh, S. J. Stolfo. «Anagram: A Content Anomaly Detector Resistant to Mimicry Attack». RAID 2006, LNCS 4219, pp. 226–248. DOI 10.1007/11856214_12.
  N-gramas de orden alto guardados en filtros de Bloom. Es la base de comparación natural para «sorpresa sobre bytes de payload».
- **Kitsune** — Y. Mirsky, T. Doitshman, Y. Elovici, A. Shabtai. «Kitsune: An Ensemble of Autoencoders for Online Network Intrusion Detection». NDSS 2018. arXiv:1802.09089.
  Detector en línea y no supervisado basado en atributos estadísticos de paquetes, que corre en una Raspberry Pi. Es la referencia para «detector liviano entrenado solo con tráfico normal».
- **ET-BERT** — X. Lin, G. Xiong, G. Gou, Z. Li, J. Shi, J. Yu. «ET-BERT: A Contextualized Datagram Representation with Pre-training Transformers for Encrypted Traffic Classification». WWW 2022. arXiv:2202.06335.
  Preentrenamiento enmascarado sobre bytes de datagramas y clasificación supervisada. No es autorregresivo ni detecta anomalías.
- **NetGPT** — X. Meng, C. Lin, Y. Wang, Y. Zhang. «NetGPT: Generative Pretrained Transformer for Network Traffic». arXiv:2304.09513 (2023).
  GPT generativo sobre tráfico codificado en hexadecimal, pensado para clasificar y generar. Es el antecedente autorregresivo más citado, pero trabaja con tokens hexadecimales y no detecta anomalías por sorpresa.
- **YaTC** — R. Zhao, M. Zhan, X. Deng, Y. Wang, Y. Wang, G. Gui, Z. Xue. «Yet Another Traffic Classifier: A Masked Autoencoder Based Traffic Transformer with Multi-Level Flow Representation». AAAI 2023, 37(4):5420–5427. DOI 10.1609/aaai.v37i4.25674.
  Autoencoder enmascarado sobre matrices de bytes de flujo. Clasificación supervisada.
- **TrafficFormer** — G. Zhou, X. Guo, Z. Liu, T. Li, Q. Li, K. Xu. «TrafficFormer: An Efficient Pre-trained Model for Traffic Data». IEEE S&P 2025. https://www.computer.org/csdl/proceedings-article/sp/2025/223600a102/22K50xTq93y
  Preentrenamiento sobre bytes de tráfico para clasificación. DOI no verificado.
- **netFound** — S. Beltiukov, S. Guthula, H. Manda, J. Daneshamooz, W. Guo, W. Willinger, A. Gupta, I. Monga. «netFound: Principled Design for Network Foundation Models» (título de la v5; las versiones anteriores se llamaban «netFound: Foundation Model for Network Security»). arXiv:2310.17025.
  Modelo base de tráfico con tokens de 16 bits. Discute explícitamente los atributos de un bit de nPrint. Sirve para justificar nuestra elección de granularidad.
- **Lens** — arXiv:2402.03646 (T5 para clasificar y generar tráfico). La lista de autores cambia según la versión, así que no lo incluimos en el BibTeX.
- **NIDS-GPT** — J. Huang. «Take Package as Language: Anomaly Detection Using Transformer». arXiv:2412.04473 (2024; según la búsqueda, luego publicado en un capítulo de Springer que no verificamos).
  Modelo causal tipo GPT-2 donde cada número del paquete es un token, evaluado en CIC-IDS2017. **Es uno de los trabajos más cercanos**: autorregresivo sobre paquetes, pero a nivel de número/byte y sin pesos ternarios.
- **PLM-NIDS** — V. K. Sharma. «A Protocol-Language Model for Network Intrusion (Without Deep Packet Inspection)». arXiv:2606.00155 (mayo de 2026).
  RWKV como modelo de lenguaje causal sobre tokens de metadatos L3/L4 (largo, tiempo entre llegadas, TTL, flags, puertos con hash); el puntaje es la perplejidad del flujo. **Muy cercano en el planteo** (sorpresa de un modelo de lenguaje entrenado solo con tráfico benigno), pero no mira contenido ni bits.
- **PLUME** — S. Pradhan, S. Irshad, J. Henry. «PLUME: Building a Network-Native Foundation Model for Wireless Traces via Protocol-Aware Tokenization». arXiv:2603.13647 (2026). Continuación: arXiv:2606.20587.
  Modelo de 140M parámetros sobre trazas 802.11 disecadas; detecta anomalías sin ejemplos previos (zero-shot) con la pérdida por token. Misma idea de «la sorpresa como puntaje», con tokens que siguen los campos del protocolo.
- **BiPred** — X. Lian, C. Cao, F. Yu, T. Zhong, F. Zhou. «No More Shortcuts: Network Traffic Anomaly Detection via Bidirectional Prediction». IJCAI 2026, pp. 2807–2815. https://www.ijcai.org/proceedings/2026/312
  Entrenado solo con tráfico normal sobre bytes de paquete (6 paquetes × 400 bytes); predice una mitad del flujo a partir de la otra con Mamba. **Competidor directo en el planteo «predicción en lugar de reconstrucción»**. No verificamos qué datasets usa.
- **Prabowo et al. 2026** — A. O. Prabowo, D. J. Arrizki, B. A. Pratomo, A. I. Fajar, K. B. Wijaya, H. Studiawan, A. M. Shiddiqi, S. H. Othman. «Evaluation of Anomaly-Based Network Intrusion Detection Systems with Unclean Training Data for Low-Rate Attack Detection». J. Cybersecurity and Privacy 6(1):14, 2026. DOI 10.3390/jcp6010014.
  LSTM que predice el siguiente byte del payload en UNSW-NB15. Es el antecedente más directo de «error de predicción de bytes como puntaje»; no usa bits, transformer ni cuantización.
- **Pawelec et al. 2018** — K. Pawelec, R. A. Bridges, F. L. Combs. «Towards a CAN IDS based on a neural-network data field predictor». arXiv:1812.11596.
  **Único precedente de predicción a nivel de bit** para detectar intrusiones, pero en el bus CAN, no en paquetes IP. Conviene citarlo y diferenciarse.
- **Transformer-autoencoder no supervisado** (Electronics 13(22):4570, 2024, DOI 10.3390/electronics13224570): reconstruye secuencias de paquetes entrenando solo con tráfico benigno de CIC-IDS2017. No verificamos los autores, así que no va al BibTeX.
- **LLMcap** — L. Tulczyjew, K. Jarrah, C. Abondo, D. Bennett, N. Weill. arXiv:2407.06085 (2024). Modelo de lenguaje enmascarado sobre PCAP para detectar fallas sin supervisión. Relación secundaria.
- **ByteFlow (taller WAITI, ACSAC 2025)** — «ByteFlow: A Byte-Level LLM for Deep Packet Inspection» (A. Orojo et al., según el nombre del archivo). ByT5 adaptado a bytes de PCAP. **No pudimos leer el PDF ni confirmar autores**, así que no va al BibTeX. Conviene revisarlo a mano porque podría ser cercano.

### Grupo 2 — Representaciones de paquetes a nivel de bit

- **nPrint / nPrintML** — J. Holland, P. Schmitt, N. Feamster, P. Mittal. «New Directions in Automated Traffic Analysis». ACM CCS 2021, pp. 3366–3383. DOI 10.1145/3460120.3484758. Preprint: arXiv:2008.02695, con el título anterior «nPrint: A Standard Data Representation for Network Traffic Analysis».
  **Qué hace exactamente:** un vector de largo fijo por paquete, con un atributo por bit de cabecera (Ethernet, IPv4, IPv6 fijo, TCP, UDP, ICMP) en {-1, 0, 1}, donde -1 marca una cabecera ausente; los bytes de payload son opcionales (`-p N`). Varios paquetes se concatenan. El aprendizaje es supervisado con AutoGluon en 8 tareas, una de ellas detección de intrusiones en CIC-IDS2017. No es generativo, secuencial ni no supervisado.
  **Relación:** nPrint es el antecedente de «tratar el paquete como bits alineados». Nosotros, en cambio, *predecimos* los bits de forma autorregresiva y usamos la sorpresa, sin etiquetas.
- **Tráfico generado sobre nPrint** (HotNets 2023, «Generative, High-Fidelity Network Traces», https://conferences.sigcomm.org/hotnets/2023/papers/hotnets23_jiang.pdf): genera imágenes nPrint con difusión. No pudimos leer el PDF para confirmar los autores, así que no va al BibTeX. Muestra que existen modelos *generativos* de bits de paquete, pero no autorregresivos ni para detectar anomalías.
- **NetSSM** (arXiv:2503.22663, 2025): genera trazas a nivel de byte crudo con modelos de espacio de estados. Es generación, no detección.

### Grupo 3 — Redes ternarias, binarias o cuantizadas y NIDS en el borde de la red

- **BitNet b1.58** — S. Ma, H. Wang, L. Ma, L. Wang, W. Wang, S. Huang, L. Dong, R. Wang, J. Xue, F. Wei. «The Era of 1-bit LLMs: All Large Language Models are in 1.58 Bits». arXiv:2402.17764 (2024).
  El esquema de cuantización ternaria absmean que usamos.
- **BNN para NIDS** — J. Vreča, I. Ivanov, G. Papa, A. Biasizzo. «Detecting Network Intrusion Using Binarized Neural Networks». IEEE WF-IoT 2021. DOI 10.1109/WF-IoT51360.2021.9595961.
  Clasificador binarizado supervisado sobre atributos de UNSW-NB15 (82,1 % de exactitud) en un Zynq-7000. Es el antecedente más directo de «NIDS de baja precisión en hardware chico», pero es supervisado, usa atributos de flujo y no predice nada.
- **N3IC** — G. Siracusano, S. Galea, D. Sanvito, M. Malekzadeh, G. Antichi, P. Costa, H. Haddadi, R. Bifulco. «Re-architecting Traffic Analysis with Neural Network Interface Cards». USENIX NSDI 2022, pp. 513–533.
  BNN dentro de NICs (FPGA, P4) para analizar tráfico. Comparte la motivación de baja precisión y hardware chico; trabaja con atributos de cabecera o flujo y es supervisado.
- **Búsqueda de arquitectura con cuantización para NIDS en FPGA** — arXiv:2311.04194 (2023, UNSW-NB15). No verificamos los autores, así que no va al BibTeX.
- **Qin, Poularakis, Leung, Tassiulas** — BNN en switches con aprendizaje federado (IFIP Networking 2020). No pudimos verificar título ni DOI, así que no va al BibTeX.
- **IDS TinyML** (por ejemplo, MDPI Electronics 15(13):2869, que convierte árboles a C con m2cgen en ESP32-C3/AVR): muestran que existe la inferencia en C plano en microcontroladores para detectar intrusiones, pero con árboles o perceptrones (MLP) sobre atributos, no con modelos de lenguaje ternarios. No verificamos los autores.

### Grupo 4 — Arquitecturas a nivel de byte

- **MEGABYTE** — L. Yu, D. Simig, C. Flaherty, A. Aghajanyan, L. Zettlemoyer, M. Lewis. «MEGABYTE: Predicting Million-byte Sequences with Multiscale Transformers». NeurIPS 2023. arXiv:2305.07185.
  Nuestro modelo usa su esquema global/local: el transformer global ve parches de 8 bits (bytes) y el local predice cada bit.
- **Byte Latent Transformer** — A. Pagnoni, R. Pasunuru, P. Rodriguez, J. Nguyen, B. Muller, M. Li, C. Zhou, L. Yu, J. Weston, L. Zettlemoyer, G. Ghosh, M. Lewis, A. Holtzman, S. Iyer. «Byte Latent Transformer: Patches Scale Better Than Tokens». arXiv:2412.09871 (2024).
  Parches dinámicos según la entropía; se cita como evolución de MEGABYTE. La página de arXiv no indica la venue, así que la citamos como preprint.

### Grupo 5 — Datasets y críticas metodológicas

- **CIC-IDS2017** — I. Sharafaldin, A. H. Lashkari, A. A. Ghorbani. «Toward Generating a New Intrusion Detection Dataset and Intrusion Traffic Characterization». ICISSP 2018, pp. 108–116. DOI 10.5220/0006639801080116.
- **UNSW-NB15** — N. Moustafa, J. Slay. «UNSW-NB15: a comprehensive data set for network intrusion detection systems (UNSW-NB15 network data set)». MilCIS 2015, pp. 1–6. DOI 10.1109/MilCIS.2015.7348942 (verificado en Crossref).
- **nids-datasets / Packet-Bytes** — paquete de Python de R. D. Pahalavan (GitHub `rdpahalavan/nids-datasets`; Hugging Face `rdpahalavan/CIC-IDS2017` y `rdpahalavan/UNSW-NB15`, licencia Apache-2.0). **No tiene artículo citable**: el README no pide cita ni nombra la herramienta de extracción. Recomendación: citarlo como software con `@misc` + URL, y citar los datasets originales. La herramienta académica afín para etiquetar PCAP es **Payload-Byte** (Y. A. Farrukh, I. Khan, S. Wali, D. Bierbrauer, J. Pavlik, N. D. Bastian, IEEE BigData 2022, IEEE Xplore doc. 10062281). Solo hay que citarla si se confirma que nids-datasets deriva de ella, cosa que no pudimos confirmar.
- **Engelen et al. 2021** — G. Engelen, V. Rimmer, W. Joosen. «Troubleshooting an Intrusion Detection Dataset: the CICIDS2017 Case Study». IEEE S&P Workshops (SPW) 2021, pp. 7–12. DOI 10.1109/SPW53761.2021.00009.
  Errores de etiquetado y de CICFlowMeter en CIC-IDS2017. Hay que citarlo al reportar resultados por ataque.
- **Arp et al. 2022** — D. Arp, E. Quiring, F. Pendlebury, A. Warnecke, F. Pierazzi, C. Wressnegger, L. Cavallaro, K. Rieck. «Dos and Don'ts of Machine Learning in Computer Security». USENIX Security 2022, pp. 3971–3988. arXiv:2010.09470.
  Errores típicos: sesgo de muestreo, etiquetas incorrectas, filtración de datos («data snooping»), correlaciones espurias. Conviene citarlo junto a nuestros controles de falsos positivos y de filtración.

---

## 3. BibTeX (solo entradas verificadas)

```bibtex
@inproceedings{wang2004payl,
  author    = {Wang, Ke and Stolfo, Salvatore J.},
  title     = {Anomalous Payload-Based Network Intrusion Detection},
  booktitle = {Recent Advances in Intrusion Detection (RAID 2004)},
  series    = {Lecture Notes in Computer Science},
  volume    = {3224},
  pages     = {203--222},
  publisher = {Springer},
  year      = {2004},
  doi       = {10.1007/978-3-540-30143-1_11}
}

@inproceedings{wang2006anagram,
  author    = {Wang, Ke and Parekh, Janak J. and Stolfo, Salvatore J.},
  title     = {Anagram: A Content Anomaly Detector Resistant to Mimicry Attack},
  booktitle = {Recent Advances in Intrusion Detection (RAID 2006)},
  series    = {Lecture Notes in Computer Science},
  volume    = {4219},
  pages     = {226--248},
  publisher = {Springer},
  year      = {2006},
  doi       = {10.1007/11856214_12}
}

@inproceedings{mirsky2018kitsune,
  author    = {Mirsky, Yisroel and Doitshman, Tomer and Elovici, Yuval and Shabtai, Asaf},
  title     = {Kitsune: An Ensemble of Autoencoders for Online Network Intrusion Detection},
  booktitle = {Network and Distributed System Security Symposium (NDSS)},
  year      = {2018},
  eprint    = {1802.09089},
  archivePrefix = {arXiv}
}

@inproceedings{lin2022etbert,
  author    = {Lin, Xinjie and Xiong, Gang and Gou, Gaopeng and Li, Zhen and Shi, Junzheng and Yu, Jing},
  title     = {{ET-BERT}: A Contextualized Datagram Representation with Pre-training Transformers for Encrypted Traffic Classification},
  booktitle = {Proceedings of the ACM Web Conference (WWW)},
  year      = {2022},
  eprint    = {2202.06335},
  archivePrefix = {arXiv}
}

@misc{meng2023netgpt,
  author    = {Meng, Xuying and Lin, Chungang and Wang, Yequan and Zhang, Yujun},
  title     = {{NetGPT}: Generative Pretrained Transformer for Network Traffic},
  year      = {2023},
  eprint    = {2304.09513},
  archivePrefix = {arXiv}
}

@inproceedings{zhao2023yatc,
  author    = {Zhao, Ruijie and Zhan, Mingwei and Deng, Xianwen and Wang, Yanhao and Wang, Yijun and Gui, Guan and Xue, Zhi},
  title     = {Yet Another Traffic Classifier: A Masked Autoencoder Based Traffic Transformer with Multi-Level Flow Representation},
  booktitle = {Proceedings of the AAAI Conference on Artificial Intelligence},
  volume    = {37},
  number    = {4},
  pages     = {5420--5427},
  year      = {2023},
  doi       = {10.1609/aaai.v37i4.25674}
}

@inproceedings{zhou2025trafficformer,
  author    = {Zhou, Guangmeng and Guo, Xiongwen and Liu, Zhuotao and Li, Tong and Li, Qi and Xu, Ke},
  title     = {{TrafficFormer}: An Efficient Pre-trained Model for Traffic Data},
  booktitle = {IEEE Symposium on Security and Privacy (S\&P)},
  year      = {2025},
  url       = {https://www.computer.org/csdl/proceedings-article/sp/2025/223600a102/22K50xTq93y}
}

@misc{beltiukov2023netfound,
  author    = {Beltiukov, Sylee and Guthula, Satyandra and Manda, Haarika and Daneshamooz, Jaber and Guo, Wenbo and Willinger, Walter and Gupta, Arpit and Monga, Inder},
  title     = {{netFound}: Principled Design for Network Foundation Models},
  year      = {2023},
  note      = {arXiv:2310.17025, v5 (2026)},
  eprint    = {2310.17025},
  archivePrefix = {arXiv}
}

@misc{huang2024nidsgpt,
  author    = {Huang, Jie},
  title     = {Take Package as Language: Anomaly Detection Using Transformer},
  year      = {2024},
  eprint    = {2412.04473},
  archivePrefix = {arXiv}
}

@misc{sharma2026plmnids,
  author    = {Sharma, Vivek Kumar},
  title     = {A Protocol-Language Model for Network Intrusion (Without Deep Packet Inspection)},
  year      = {2026},
  eprint    = {2606.00155},
  archivePrefix = {arXiv}
}

@misc{pradhan2026plume,
  author    = {Pradhan, Swadhin and Irshad, Shazal and Henry, Jerome},
  title     = {{PLUME}: Building a Network-Native Foundation Model for Wireless Traces via Protocol-Aware Tokenization},
  year      = {2026},
  eprint    = {2603.13647},
  archivePrefix = {arXiv}
}

@inproceedings{lian2026bipred,
  author    = {Lian, Xinglin and Cao, Chengtai and Yu, Fanglin and Zhong, Ting and Zhou, Fan},
  title     = {No More Shortcuts: Network Traffic Anomaly Detection via Bidirectional Prediction},
  booktitle = {Proceedings of the Thirty-Fifth International Joint Conference on Artificial Intelligence (IJCAI-26)},
  pages     = {2807--2815},
  year      = {2026},
  url       = {https://www.ijcai.org/proceedings/2026/312}
}

@article{prabowo2026unclean,
  author    = {Prabowo, Angela Oryza and Arrizki, Deka Julian and Pratomo, Baskoro Adi and Fajar, Ahmad Ibnu and Wijaya, Krisna Badru and Studiawan, Hudan and Shiddiqi, Ary Mazharuddin and Othman, Siti Hajar},
  title     = {Evaluation of Anomaly-Based Network Intrusion Detection Systems with Unclean Training Data for Low-Rate Attack Detection},
  journal   = {Journal of Cybersecurity and Privacy},
  volume    = {6},
  number    = {1},
  pages     = {14},
  year      = {2026},
  doi       = {10.3390/jcp6010014}
}

@misc{pawelec2018can,
  author    = {Pawelec, Krzysztof and Bridges, Robert A. and Combs, Frank L.},
  title     = {Towards a {CAN} {IDS} based on a neural-network data field predictor},
  year      = {2018},
  eprint    = {1812.11596},
  archivePrefix = {arXiv}
}

@misc{tulczyjew2024llmcap,
  author    = {Tulczyjew, Lukasz and Jarrah, Kinan and Abondo, Charles and Bennett, Dina and Weill, Nathanael},
  title     = {{LLMcap}: Large Language Model for Unsupervised {PCAP} Failure Detection},
  year      = {2024},
  eprint    = {2407.06085},
  archivePrefix = {arXiv}
}

@inproceedings{holland2021nprint,
  author    = {Holland, Jordan and Schmitt, Paul and Feamster, Nick and Mittal, Prateek},
  title     = {New Directions in Automated Traffic Analysis},
  booktitle = {Proceedings of the 2021 ACM SIGSAC Conference on Computer and Communications Security (CCS '21)},
  pages     = {3366--3383},
  publisher = {ACM},
  year      = {2021},
  doi       = {10.1145/3460120.3484758}
}

@misc{ma2024bitnet158,
  author    = {Ma, Shuming and Wang, Hongyu and Ma, Lingxiao and Wang, Lei and Wang, Wenhui and Huang, Shaohan and Dong, Li and Wang, Ruiping and Xue, Jilong and Wei, Furu},
  title     = {The Era of 1-bit {LLMs}: All Large Language Models are in 1.58 Bits},
  year      = {2024},
  eprint    = {2402.17764},
  archivePrefix = {arXiv}
}

@inproceedings{vreca2021bnnids,
  author    = {Vre{\v{c}}a, J. and Ivanov, I. and Papa, G. and Biasizzo, A.},
  title     = {Detecting Network Intrusion Using Binarized Neural Networks},
  booktitle = {IEEE 7th World Forum on Internet of Things (WF-IoT)},
  year      = {2021},
  doi       = {10.1109/WF-IoT51360.2021.9595961}
}

@inproceedings{siracusano2022n3ic,
  author    = {Siracusano, Giuseppe and Galea, Salvator and Sanvito, Davide and Malekzadeh, Mohammad and Antichi, Gianni and Costa, Paolo and Haddadi, Hamed and Bifulco, Roberto},
  title     = {Re-architecting Traffic Analysis with Neural Network Interface Cards},
  booktitle = {19th USENIX Symposium on Networked Systems Design and Implementation (NSDI 22)},
  pages     = {513--533},
  publisher = {USENIX Association},
  year      = {2022}
}

@inproceedings{yu2023megabyte,
  author    = {Yu, Lili and Simig, D{\'a}niel and Flaherty, Colin and Aghajanyan, Armen and Zettlemoyer, Luke and Lewis, Mike},
  title     = {{MEGABYTE}: Predicting Million-byte Sequences with Multiscale Transformers},
  booktitle = {Advances in Neural Information Processing Systems (NeurIPS)},
  year      = {2023},
  eprint    = {2305.07185},
  archivePrefix = {arXiv}
}

@misc{pagnoni2024blt,
  author    = {Pagnoni, Artidoro and Pasunuru, Ram and Rodriguez, Pedro and Nguyen, John and Muller, Benjamin and Li, Margaret and Zhou, Chunting and Yu, Lili and Weston, Jason and Zettlemoyer, Luke and Ghosh, Gargi and Lewis, Mike and Holtzman, Ari and Iyer, Srinivasan},
  title     = {Byte Latent Transformer: Patches Scale Better Than Tokens},
  year      = {2024},
  eprint    = {2412.09871},
  archivePrefix = {arXiv}
}

@inproceedings{sharafaldin2018cicids2017,
  author    = {Sharafaldin, Iman and Lashkari, Arash Habibi and Ghorbani, Ali A.},
  title     = {Toward Generating a New Intrusion Detection Dataset and Intrusion Traffic Characterization},
  booktitle = {Proceedings of the 4th International Conference on Information Systems Security and Privacy (ICISSP)},
  pages     = {108--116},
  publisher = {SciTePress},
  year      = {2018},
  doi       = {10.5220/0006639801080116}
}

@inproceedings{moustafa2015unswnb15,
  author    = {Moustafa, Nour and Slay, Jill},
  title     = {{UNSW-NB15}: a comprehensive data set for network intrusion detection systems ({UNSW-NB15} network data set)},
  booktitle = {2015 Military Communications and Information Systems Conference (MilCIS)},
  pages     = {1--6},
  year      = {2015},
  doi       = {10.1109/MilCIS.2015.7348942}
}

@misc{pahalavan_nidsdatasets,
  author       = {Pahalavan, R. D.},
  title        = {nids-datasets: curated packet-level data from {UNSW-NB15} and {CIC-IDS2017}},
  howpublished = {\url{https://github.com/rdpahalavan/nids-datasets}},
  note         = {Python package (PyPI: nids-datasets); Hugging Face datasets rdpahalavan/CIC-IDS2017 and rdpahalavan/UNSW-NB15}
}

@inproceedings{engelen2021troubleshooting,
  author    = {Engelen, Gints and Rimmer, Vera and Joosen, Wouter},
  title     = {Troubleshooting an Intrusion Detection Dataset: the {CICIDS2017} Case Study},
  booktitle = {2021 IEEE Security and Privacy Workshops (SPW)},
  pages     = {7--12},
  year      = {2021},
  doi       = {10.1109/SPW53761.2021.00009}
}

@inproceedings{arp2022dos,
  author    = {Arp, Daniel and Quiring, Erwin and Pendlebury, Feargus and Warnecke, Alexander and Pierazzi, Fabio and Wressnegger, Christian and Cavallaro, Lorenzo and Rieck, Konrad},
  title     = {Dos and Don'ts of Machine Learning in Computer Security},
  booktitle = {31st USENIX Security Symposium (USENIX Security 22)},
  pages     = {3971--3988},
  publisher = {USENIX Association},
  year      = {2022}
}
```

### Notas sobre el BibTeX

- `pahalavan_nidsdatasets`: el nombre completo del autor no figura en el README; «R. D. Pahalavan» sale del usuario de GitHub (`rdpahalavan`). Confirmar antes de enviar, o citar como `author = {{rdpahalavan}}`.
- Vreča et al.: en el BibTeX van solo las iniciales, que es lo que muestra la página del instituto. Los nombres de pila no se verificaron.
- TrafficFormer: la venue (IEEE S&P 2025) está confirmada por la página del grupo de autores y su enlace a IEEE CSDL; el DOI no se pudo verificar.
- MEGABYTE: la venue NeurIPS 2023 está confirmada por las actas de NeurIPS (proceedings.neurips.cc).
