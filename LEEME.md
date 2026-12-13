# llm-bits

Experimento personal: el mismo modelo de lenguaje chiquito (~1 millón de números
ajustables, 4 capas, ventana de 256 pasos) leyendo el Quijote cortado de cinco formas:
palabras, tokens (como ChatGPT), bytes, bits, y bits con pesos de -1/0/+1 (estilo BitNet).

## Cómo correrlo

**En Google Colab (recomendado, gratis):**
1. Entrá a https://colab.research.google.com → *Archivo → Subir cuaderno* → elegí `experimento_colab.ipynb`.
2. *Entorno de ejecución → Cambiar tipo de entorno → T4 GPU*.
3. *Entorno de ejecución → Ejecutar todas*. Tarda unos 15–25 minutos.
4. Se descarga `resultados.zip`: descomprimilo acá, en `llm-bits/` (queda la carpeta `resultados/`).

**En una PC con PyTorch:** `python experimento.py` (en procesador solo, bajá los pasos: `--pasos 1500`).

## Archivos

- `tokenizadores.py`: las formas de cortar el texto (no necesita PyTorch).
- `experimento.py`: el modelo, el entrenamiento y las mediciones.
- `armar_cuaderno.py`: vuelve a generar `experimento_colab.ipynb` si cambiás los scripts.
- `resultados/`: tabla, muestras de texto, curvas y números crudos (`resultados.json`).
- `INFORME.md`: qué dio y qué significa.
