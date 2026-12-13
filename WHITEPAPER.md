# PalaBits: language models that read raw bits

**Preliminary results, December 2026. Rubén Palavecino.**

> Status: early, small-scale experiments (~1M-parameter models, one corpus, one seed).
> The numbers below are real measurements, but they are a starting point, not a final claim.

## Abstract

Most language models read text through a *tokenizer*: a fixed dictionary of word pieces.
PalaBits asks what happens when a model reads **only zeros and ones**, with no dictionary at all.

We trained the same small transformer (4 layers, width 128, 256-step window, ~0.8–1.1M parameters).
Each version read the same Spanish text, split in a different way:
- words;
- BPE tokens;
- bytes;
- single bits;
- bits with ternary weights (−1, 0, +1);
- bits grouped into patches;
- bits with a linear-time (recurrent) model.

Every version got the same training budget.

Plain bit-level models learn, but they are clearly worse:
- **+34% bits per character** compared with bytes;
- **~10× slower** to generate text;
- their 256-step window holds only ~31 characters.

Grouping bits into **patches** changes this. The model still reads only bits, but a large model looks at one patch of 8 bits per step while a tiny model writes the bits inside each patch. This comes within **6.5% of the byte model**, and it was still improving when training stopped. Its large network runs once per character, just like the byte model.

This is the first result of PalaBits. The goal is an "all-bit" model, which would suit very simple hardware, including photonic accelerators:
- bits in;
- ternary weights;
- patches;
- linear-time steps.

## 1. Motivation

Tokenizers are a design choice, not a law of nature. They:
- tie a model to one language mix and one dictionary;
- break numbers and code into irregular pieces;
- handle non-text data badly (compiled binaries, firmware, sensor streams).

A model that reads raw bits needs no dictionary and can read anything.

Bits also connect naturally to cheap and low-energy hardware. Ternary weights turn most multiplications into additions and subtractions. Analog and photonic accelerators compute with low precision and noise, which suits simple weights.

The well-known problem is cost: a character is 8 bits, so a bit model needs 8× more steps for the same text.
PalaBits measures that cost honestly and tests ways to remove it.

## 2. Setup

| | |
|---|---|
| Corpus | *Don Quixote* (Spanish), 2.11M characters. First 90% for training; held-out text after that. |
| Model | Pre-LayerNorm transformer, 4 layers, width 128, 4 heads, tied embeddings, 256-step window. |
| Budget | 5,000 steps × batch 64 × 256 positions, identical for every variant (AdamW, warmup + cosine). |
| Hardware | One NVIDIA T4 (free Google Colab). Generation also timed on CPU. |
| Main metric | **Bits per character** on held-out text (lower is better), comparable across all splittings. |

Variants (all lossless: the original text can be rebuilt exactly):

| Variant | What the model reads |
|---|---|
| `palabra` | whole words (8,000 most frequent; rare words spelled in bytes) |
| `token` | byte-level BPE, 2,000 pieces (the ChatGPT approach) |
| `byte` | UTF-8 bytes (≈1 per character) |
| `bit` | single bits (8 per byte) |
| `bit_ternario` | single bits; every weight is −1, 0 or +1 (BitNet b1.58 style, straight-through estimator) |
| `bit_parches` | bits grouped in patches of 8: a global transformer over patches, a 2-layer local transformer writes each bit (MEGABYTE-style, applied to bits) |
| `bit@lineal` | single bits with a linear-time recurrent model (minGRU, Mamba family) |

## 3. Results

### Run 2 (held-out text measured during training)

Measured on 10,000 held-out characters every 500 steps. Final score on 50,000 held-out characters.

| Reads | Params | Best on held-out (step) | Final, test | Characters in window | Steps for 500 chars | Large-model passes | Seconds, T4 | Seconds, CPU |
|---|---|---|---|---|---|---|---|---|
| words | 1.88M | 1.808 (1000) | 3.516 | 675 | 165 | 165 | 0.68 | 1.9 |
| tokens | 1.08M | 1.729 (1000) | 2.445 | 787 | 155 | 155 | 0.40 | 0.85 |
| **bytes** | 0.85M | **1.686** (4500) | 1.765 | 249 | 517 | 517 | 1.29 | 4.06 |
| bits | 0.82M | 2.252 (5000) | 2.282 | 31 | 4,072 | 4,072 | 9.27 | 39.4 |
| bits, ternary | 0.82M | 2.468 (5000) | 2.495 | 31 | 4,064 | 4,064 | 20.7 | 58.0 |
| **bits, patches** | 1.00M | **1.796** (5000, still improving) | 1.831 | 249 | 4,064 | **508** | 7.01 | 9.13 |
| bits, linear | 1.05M | 2.381 (5000) | 2.422 | 31 | 4,032 | 4,031 | 8.83 | 6.78 |

Held-out curve, every 500 steps:

| Reads | 500 | 1000 | 1500 | 2000 | 2500 | 3000 | 3500 | 4000 | 4500 | 5000 |
|---|---|---|---|---|---|---|---|---|---|---|
| bytes | 2.43 | 1.94 | 1.80 | 1.74 | 1.71 | 1.70 | 1.69 | 1.69 | **1.69** | 1.71 |
| bits | 4.49 | 3.18 | 2.86 | 2.69 | 2.55 | 2.45 | 2.39 | 2.31 | 2.27 | 2.25 |
| bits, patches | 3.43 | 2.84 | 2.38 | 2.11 | 2.00 | 1.92 | 1.86 | 1.83 | 1.80 | **1.80** |
| bits, linear | 5.55 | 4.36 | 3.13 | 2.83 | 2.68 | 2.57 | 2.51 | 2.45 | 2.40 | 2.38 |

### Run 1

Same setup, but scored only at the end. Run 1 reproduced the same ordering:
- bytes 1.75;
- tokens 2.44;
- bits 2.27;
- ternary bits 2.53;
- words 3.45.

Full tables are in `resultados/` and `resultados_v2/`.

### Side experiment: choosing a command from a closed list

Can a tiny model pick the right one of 24 commands from a spoken-style request it never saw? It learns from 144 examples and is tested on 72 rephrased requests (chance = 4%).

| Method | Seen requests | **New requests** | ms per request |
|---|---|---|---|
| character-trigram similarity (no neural net) | 100% | **40%** | 1.6 |
| bytes, from scratch | 99% | 19% | 4.0 |
| bits, from scratch | 9% | 6% | 17.5 |
| bytes, pre-trained on *Don Quixote* | 100% | 15% | 6.9 |
| bits, pre-trained on *Don Quixote* | 39% | 4% | 8.3 |

This is a negative result, reported as such. With 144 examples, the small models memorize instead of generalizing, and simple similarity wins. Pre-training on 17th-century prose does not help with modern commands. A useful command picker will need much more varied data, or pre-training on modern text.

### Browser demo

`resultados_v3/escribir_byte.html` runs the byte model in plain JavaScript, offline, with no install. It was checked against PyTorch: for the prompt "En un lugar de la Mancha", the top-5 next-byte scores match to 4 decimals. On an ordinary PC it writes 400 characters in 1.1 s.

### Run 3: longer training and a simulated photonic chip

Setup: 10,000 steps on *Don Quixote*. Each model is the checkpoint with the best score on a separate validation slice. Scores are bits per character on held-out text.

| Reads | Params | Best (held-out test) | vs bytes | CPU seconds for 500 chars |
|---|---|---|---|---|
| bytes | 0.85M | **1.738** | — | 4.2 |
| **bits, patches** | 1.00M | **1.790** | +3% | 7.9 |
| bits, patches, ternary weights ("all-bit") | 1.00M | 1.925 | +11% | 14.8* |

\*Ternary weights are simulated with ordinary floating-point numbers here. On dedicated hardware they would be the cheapest to run.

On this small corpus, both bytes and bit patches reach their best score before step 10,000 and then start to memorize. Closing the remaining 3% gap needs more text.

**Simulated photonic chip.** An optical matrix multiplier is fast and efficient, but it is noisy and has few levels of precision at its inputs and outputs (DAC/ADC). We ran each trained model, without retraining, with:
- Gaussian noise added to every linear layer's output, relative to that output's RMS;
- inputs and outputs of those layers rounded to *k* bits.

About 92–96% of each model's weights sit in these layers. Below: bits per character on 20,000 held-out characters (lower is better), and how much worse than ideal.

| Model | Ideal | Noise 5% | Noise 10% | 6-bit I/O | 4-bit I/O | "Realistic chip" (5% + 6 bits) | "Cheap chip" (10% + 4 bits) |
|---|---|---|---|---|---|---|---|
| bytes | 1.684 | 1.798 (+7%) | 2.281 (+35%) | 1.882 (+12%) | 5.220 (+210%) | 2.038 (+21%) | 5.514 (+228%) |
| bits, patches | 1.729 | 2.197 (+27%) | 4.000 (+131%) | 2.781 (+61%) | 9.887 (+472%) | 3.393 (+96%) | 10.275 (+494%) |
| **bits, patches, ternary** | 1.867 | 2.007 (+7%) | 2.575 (+38%) | **1.946 (+4%)** | **4.090 (+119%)** | 2.106 (+13%) | **4.604 (+147%)** |

What this shows:
- **The all-bit model (ternary weights) is the most robust to low precision.** At 6 bits it loses only 4%. At 4 bits, and on the "cheap chip", it ends up *better in absolute terms* than the byte model, even though it starts 11% behind.
- **Plain bit patches are the most fragile.** Reading bits alone does not make a model robust. The robustness comes from training with ternary weights.
- Under realistic noise (5%), the ternary model and the byte model lose the same share (+7%).

This is a simulation, not real hardware, and it uses a simple noise model. It does, however, give a measurable target for a first photonic prototype: an all-bit model that stays usable on a cheap, imprecise optical chip.

## 4. What we learned

1. **Plain bits learn, but pay the full 8× price.**
   - With the same budget they see 8× less text than bytes (5 passes over the book versus 42).
   - Their 256-step window holds ~31 characters, about 6 words.
   - They need ~8× more model passes to write.
   - Quality is 34% worse than bytes, and generation is ~10× slower on CPU.
2. **Tokens and words win early, then memorize.** On a 2M-character corpus, both peak at step 1000 and then get worse on new text: the model memorizes the book. With little data, splitting text finely acts as a regularizer. This is a property of the small corpus, not a general verdict.
3. **Patches recover most of the cost while keeping pure-bit input.**
   - The patched bit model reads only 0/1, yet its window covers 249 characters, the same as bytes.
   - Its large network runs 508 times per 500 characters, the same as bytes.
   - It ends within 6.5% of the byte model and was still improving.
   - CPU generation is 9.1 s versus 39.4 s for plain bits; the cost left is the tiny local model.
4. **Ternary weights cost about 10% at this scale** (2.47 vs 2.25 bits per character). This is the price of weights simple enough for adder-only or photonic hardware.
5. **The linear-time model is the cheapest per step on CPU** (6.8 s), but it learns more slowly at this size.

## 5. Limitations

- Tiny models (~1M parameters), one corpus (a single 17th-century novel), one random seed.
- Run 2 picked the "best step" on the first part of the test split. The code now uses a separate validation slice.
- Generation timing uses a simple Python loop that re-reads the whole window for each step, so the times are an upper bound.
- No learned patch boundaries yet: patches are fixed at 8 bits.

## 6. Roadmap

1. **All-bit model.** Combine patches, ternary weights and linear-time steps in one model.
2. **Real scale.** Train on Spanish Wikipedia (30–100 MB) with checkpoints, comparing all-bit models with bytes and tokens without memorization effects.
3. **Photonic simulation (first results in Run 3).** Next: train *with* the simulated noise (noise-aware training), which usually recovers most of the loss, and model real device noise more faithfully.
4. **Runtime without CUDA or PyTorch.** A small C runtime for the all-bit model that runs on any CPU. Measure speed and energy.
5. **Raw binaries.** Apply bit/byte models to compiled code, where tokenizers built for text do poorly: understanding machine code and analyzing binaries for defense.
6. **Command picking with real data.** Retry the closed-list command picker with many more varied examples and modern pre-training, as a small, deterministic piece inside voice-driven agents running on cheap servers.
7. **Machine sensors.** Use bit/byte models on raw sensor and machine-protocol streams for failure prediction on microcontrollers, starting from public bearing-failure datasets and a simple-threshold baseline.
8. **Learned patch boundaries.** Let the model decide where patches start (BLT-style).

## 7. Reproduce

- **Colab (free):** upload `experimento_colab.ipynb`, select a T4 GPU, then run all cells. Results download as `resultados.zip`.
- **Local:** `python experimento.py --variantes byte bit bit_parches`
- **Bigger runs:** see `GUIA_GPU_PAGA.md` and `vast/vast_wikipedia.ipynb` (Spanish Wikipedia, 20,000 steps).

All code is Apache-2.0. Issues and contributions are welcome, especially from people working on photonic or analog hardware.
