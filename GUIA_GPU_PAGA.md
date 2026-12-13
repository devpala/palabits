# Etapa 2: modelos más grandes en una GPU paga

Esta guía es para cuando el experimento chico en Colab gratis ya esté claro y quieras probar
con modelos de 10 a 50 millones de números y unos 100 MB de texto en español.
**Pagar y crear cuentas lo hacés vos**; acá está todo lo demás.

## Qué cambia respecto de la prueba chica

| | Prueba chica (Colab gratis) | Etapa 2 |
|---|---|---|
| Tamaño del modelo | `--tamano chico` (~0,8 millones) | `--tamano mediano` (~14 millones) o `grande` (~38 millones) |
| Texto | el Quijote (2 MB) | `--corpus wikipedia --mb 100` (100 MB de Wikipedia en español) |
| Placa | T4 (gratis) | L4, A100 o H100 (con `--amp` para hacer las cuentas en bfloat16, más rápido) |
| Problema principal | los tokens memorizan el libro | ninguna variante repite texto, que es lo que pasa en los modelos grandes de verdad |

Con 100 MB de texto, el de tokens ve cada parte del texto menos de una vez. Ahí sí se mide la
ventaja real de los tokens contra los bytes y los bits.

## Dónde correrlo

Cualquiera de estas sirve. Todas cobran por hora de placa:

- **Colab Pro / Pay-as-you-go:** el mismo cuaderno, sin cambiar nada. En *Cambiar tipo de entorno* elegís L4 o A100.
- **RunPod, Lambda, Vast.ai u otros:** alquilás una máquina con placa y Linux, subís la carpeta `llm-bits` y corrés el comando de abajo.

## Paso a paso (en Colab)

1. Subí `experimento_colab.ipynb` (*Archivo → Subir cuaderno*).
2. *Entorno de ejecución → Cambiar tipo de entorno* → L4 o A100.
3. En la celda de **Configuración** poné:
   ```python
   TAMANO = "mediano"
   CORPUS = "wikipedia"
   MB = 100
   PASOS = 20000
   VARIANTES = "token byte bit bit_parches bit@lineal byte@lineal"
   EXTRA = "--amp --lote 32"
   USAR_DRIVE = True
   ```
4. *Ejecutar todas*. Te va a pedir permiso para usar tu Google Drive: es para guardar el avance cada 500 pasos.
5. Si se corta, volvé a *Ejecutar todas*: las variantes terminadas no se repiten y la que estaba a medias sigue desde su último guardado.

## Paso a paso (en una máquina alquilada con Linux)

```bash
pip install torch numpy matplotlib datasets      # si la máquina no los trae
python experimento.py --tamano mediano --corpus wikipedia --mb 100 --pasos 20000 \
    --variantes token byte bit bit_parches bit@lineal byte@lineal --amp --lote 32 --salida resultados_etapa2
```

Si la conexión se corta, conviene correrlo dentro de `tmux` o con `nohup` para que siga solo.
Con el mismo comando y la misma `--salida`, sigue desde donde quedó.

## Cuánto puede tardar (estimación, a confirmar)

Medido en la T4 con el modelo chico: entre 55 y 105 milisegundos por paso según la variante
(bit_parches es la más lenta). El modelo mediano hace unas 17 veces más cuentas por paso. En una
A100 con `--amp` (varias veces más rápida que la T4), calculo entre 0,2 y 0,6 segundos por paso,
o sea **1 a 3 horas por variante con 20.000 pasos**. La primera vez corré `--pasos 200` para medir
el tiempo real antes de largar todo.

## Las dos variantes nuevas

### 1. Bits en parches (`bit_parches`)

Es la idea de MEGABYTE y de BLT (Meta), pero arrancando desde bits:

- Un **modelo grande** mira el texto de a *parches* de `--parche` bits (8 por defecto, o sea una letra).
- Un **modelo chiquito** escribe, dentro de cada parche, los bits de a uno.

Así el modelo grande ve la misma ventana que el de bytes (256 letras en vez de 31) y, al escribir, anda una vez por parche y no una vez por bit. La prueba rápida lo confirmó: para escribir 60 letras el modelo grande anduvo 61 veces, contra 488 del de bits común.

Para la etapa 2 conviene probar parches más grandes (`EXTRA = "--parche 32"`: 4 letras por parche, ventana de unas 1.000 letras).

**Lo que falta para que sea "parches aprendidos" como BLT:** acá los parches tienen tamaño fijo. En BLT, un modelito aparte decide dónde cortar: corta donde el texto se pone difícil de adivinar (al empezar una palabra nueva) y junta lo fácil (el final de una palabra). Es el siguiente paso natural, pero es bastante más complicado: cada fila del lote tiene parches de distinto largo. Conviene hacerlo solo si los parches fijos ya muestran que vale la pena.

### 2. Modelo de costo lineal (`@lineal`, familia Mamba)

El transformer, en cada paso, vuelve a mirar toda la ventana: si la ventana es el doble de larga, cada paso cuesta el doble, y el entrenamiento cuesta cuatro veces más. El modelo lineal lleva una *memoria resumida* que se actualiza de a un paso, así que la ventana larga sale barata. Escribir una letra nueva cuesta lo mismo sin importar cuánto texto haya atrás.

Está hecho con **minGRU** (de "Were RNNs All We Needed?", 2024), que es de la misma familia que Mamba y anda en PyTorch puro sin instalar nada. Para la etapa 2 se puede probar **Mamba de verdad** con `bit@mamba`:

```bash
pip install mamba-ssm causal-conv1d   # solo en Linux con placa NVIDIA; puede tardar en instalarse
```

Ojo: esa variante **no está probada todavía** (no se pudo instalar en el Colab gratis), y la medición de velocidad al escribir de `@mamba` vuelve a pasar la ventana entera en cada paso, así que no muestra su ventaja de velocidad.

Para la etapa 2, lo interesante del modelo lineal es usar ventanas largas. Por ejemplo, `--ctx 2048` con `bit@lineal` le da a la variante de bits una ventana de unas 250 letras, la misma que la de bytes.

## Qué comparar al final

- **Calidad** (bits por carácter en texto nuevo, y el mejor punto de la curva).
- **Costo de escribir:** pasadas del modelo grande y segundos.
- **Ventana:** cuántas letras ve hacia atrás.
- La pregunta de fondo: ¿alguna de las dos ideas (parches o lineal) logra que leer bits quede cerca de leer bytes o tokens en calidad, con un costo parecido?
