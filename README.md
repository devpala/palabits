# PalaBits

**Language models that read raw bits: no tokenizer, no dictionary, just zeros and ones.**

PalaBits trains the same small model on text split as words, tokens, bytes and bits, with the same budget, and measures the result honestly:
- quality (bits per character on unseen text);
- how much text fits in the window;
- generation speed.

The long-term goal is an **all-bit model** that suits simple, low-energy hardware, including photonic accelerators:
- bits in;
- ternary weights (−1/0/+1);
- patches;
- linear-time steps.

📄 **Read the white paper:** [WHITEPAPER.md](WHITEPAPER.md)

## First results (1M-parameter models, *Don Quixote*, one T4)

| Reads | Best bits/char on unseen text | Characters in window | CPU seconds for 500 chars |
|---|---|---|---|
| tokens (BPE) | 1.73 (then memorizes) | 787 | 0.85 |
| bytes | **1.69** | 249 | 4.1 |
| bits | 2.25 | 31 | 39.4 |
| **bits in patches** | **1.80** (still improving) | 249 | 9.1 |

Plain bits pay the full 8× cost. Grouping bits into patches keeps pure-bit input and comes within 6.5% of bytes.

## Files

| File | What it is |
|---|---|
| `tokenizadores.py` | Word, BPE, byte and bit splitters (pure Python, lossless) |
| `experimento.py` | Models (transformer, ternary, bit patches, linear minGRU), training, measurements |
| `experimento_colab.ipynb` | Free Google Colab notebook that runs everything |
| `probar.py` | Type the start of a text and each trained model continues it |
| `exportar_web.py`, `web/` | Turns the byte model into a single HTML page that runs offline in a browser |
| `router/` | Side experiment: choose a command from a closed list (bytes vs bits vs simple similarity search) |
| `resultados/`, `resultados_v2/` | Raw results |
| `INFORME.md`, `LEEME.md`, `GUIA_GPU_PAGA.md` | Notes in Spanish |

## Run it

Colab: upload `experimento_colab.ipynb`, select a T4 GPU, then run all cells.

Local: `python experimento.py --variantes byte bit bit_parches`

## License

Apache 2.0.
