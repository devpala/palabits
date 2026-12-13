# ¿Por qué los modelos grandes no leen bits? Lo que dio el experimento

## Qué hicimos

Entrenamos **el mismo modelo chiquito** cinco veces. Es un transformer, el mismo tipo de
modelo que ChatGPT pero miles de veces más chico: 4 capas, unos 820.000 números ajustables
y una ventana de 256 pasos. Lo entrenamos con el **Quijote** (1,9 millones de caracteres;
el último 10 % se guardó aparte para la prueba).
Las cinco variantes tuvieron **el mismo esfuerzo**: 5.000 pasos de entrenamiento con lotes
de 64 ventanas de 256 pedacitos. Lo único que cambió fue en qué pedacitos se le corta el texto:

- **palabra**: cada palabra frecuente es un pedacito (8.256 distintos).
- **token**: pedazos de palabra, como hace ChatGPT (2.000 distintos, aprendidos del mismo Quijote).
- **byte**: casi una letra por pedacito (256 distintos).
- **bit**: ceros y unos sueltos, 8 por letra (2 distintos).
- **bit_ternario**: ceros y unos, y además cada peso del modelo solo puede valer -1, 0 o +1 (estilo BitNet b1.58). Es la versión "0 y 1 de punta a punta".

Se corrió en Google Colab con una placa T4. Cada variante tardó entre 4,5 y 9 minutos.

## Los números

| Lee | Calidad: bits por carácter en texto nuevo (menos es mejor) | Letras que entran en la ventana | Palabras que entran | Pasadas del modelo para escribir 500 letras | Segundos para escribirlas (procesador) | Segundos (placa T4) |
|---|---|---|---|---|---|---|
| palabra | 3,45 | 675 | 121 | 155 | 1,4 | 0,7 |
| token | 2,44 | 787 | 142 | 153 | **1,0** | **0,4** |
| byte | **1,75** | 249 | 45 | 506 | 5,0 | 1,4 |
| bit | 2,27 | **31** | **5,6** | **4.024** | **46,3** | 9,6 |
| bit_ternario | 2,53 | 31 | 5,6 | 4.032 | 58,2 | 20,2 |

Cómo leer la columna de calidad: es cuántos "sí/no" necesita el modelo, en promedio, para
adivinar cada letra de un pedazo del Quijote que **nunca vio**. Si tirara letras al azar
necesitaría casi 7. Cuanto mejor conoce el castellano, más baja.

Otro dato que pesa en todo lo que sigue: con el mismo esfuerzo, cada variante **recorrió una
cantidad de texto muy distinta**:

| Lee | Texto que pasó por el modelo al entrenar | Vueltas al Quijote |
|---|---|---|
| palabra | 216 millones de letras | ~114 |
| token | 252 millones de letras | ~133 |
| byte | 80 millones de letras | ~42 |
| bit | 10 millones de letras | ~5 |

Esto pasa porque cada paso procesa 256 pedacitos, y 256 tokens son unas 790 letras, mientras que 256 bits son apenas 31.

## Qué se comprobó

**1. El modelo que lee bits aprende, pero escribe peor que el de bytes.**
Pasó de no saber nada a 2,27 bits por carácter. O sea que aprendió a armar palabras y frases
con forma de castellano. Pero el de bytes, con el mismo esfuerzo, llegó a 1,75, y eso es una diferencia
grande. Se nota en las muestras ([resultados/muestras.md](resultados/muestras.md)). El de bytes escribe
"*y, finalmente, don Quijote le hiciese roto a su esposo*", mientras que el de bits escribe
"*rodimerosar a todo verdador o aquel diacha del ropaldas*", con palabras inventadas a cada rato.

**2. Necesita 8 veces más pasadas que el de bytes y 26 veces más que el de tokens.**
Para escribir 500 letras, el de bits tuvo que hacer andar el modelo 4.024 veces. El de bytes lo hizo 506 veces
y el de tokens, 153. En el procesador eso fue 46 segundos contra 5 y contra 1: 9 y 48 veces más lento. Esto no tiene arreglo: cada letra
son 8 bits, y el modelo tiene que decidir uno por uno.

**3. Ve muy poco texto hacia atrás: 31 letras, unas 5 o 6 palabras.**
Con la misma ventana de 256 pasos, el de tokens "recuerda" unas 140 palabras para atrás y el de bits,
menos de una línea. Para estirar la ventana de bits hasta lo que ve el de tokens, habría que hacerla
25 veces más larga, y el costo de la ventana crece más rápido que su largo.

**4. La versión "0 y 1 de punta a punta" también aprende, pero un poco peor y, acá, más lenta.**
Con pesos de -1/0/+1 llegó a 2,53, contra 2,27 del de bits común. Que funcione es lo interesante,
y es la idea de BitNet. Que en este experimento sea *más lenta* es un detalle de cómo está programada: la
computadora igual hace las cuentas con números comunes y redondea en cada paso. La ventaja de velocidad
de los pesos ternarios aparece solo con programas o chips hechos a propósito para eso. Igual, ni así arreglaría
lo de las 4.000 pasadas: eso viene de leer bits, no de los pesos.

## La sorpresa: los tokens no ganaron en calidad

La hipótesis era que los tokens quedaban en el medio y ganaban. **En velocidad y en ventana ganaron
claramente.** En calidad sobre texto nuevo, en cambio, el mejor fue el de **bytes** (1,75), y el de
tokens quedó en 2,44.

La causa se ve en el gráfico ([resultados/curvas.png](resultados/curvas.png)), que mide el texto
*de entrenamiento*. Ahí el de tokens bajó hasta 0,90 y el de palabras hasta 0,50: mucho mejor que todos. Pero en texto
nuevo dieron 2,44 y 3,45. **Se aprendieron el Quijote de memoria.** Le dieron 114 a 133 vueltas
al mismo libro, y un modelo que memoriza no generaliza. El de bits, que le dio solo 5 vueltas, ni
llegó a memorizar: en el texto nuevo le fue parecido, incluso un poco mejor, que en el de entrenamiento.

Eso no contradice a ChatGPT, sino que explica por qué usa tokens. Los modelos grandes se entrenan con billones
de tokens y casi nunca ven dos veces el mismo texto, así que no les pasa esto. En ese escenario,
cada paso con tokens aporta casi 8 veces más texto nuevo que con bytes y unas 25 veces más que con bits.
Ese "más texto por el mismo esfuerzo" es justamente la ventaja. Con un solo libro de 2 MB, esa
ventaja se gasta en repetir. Para ver ganar a los tokens también en calidad haría falta mucho más texto o
cortar el entrenamiento antes de que memoricen (ver "Qué faltaría").

## Respuesta corta: ¿por qué los modelos grandes no leen bits?

Porque, con el mismo modelo y el mismo esfuerzo, leer bits:

- **cuesta 8 veces más pasadas que bytes y ~26 veces más que tokens** para escribir lo mismo (4.024 contra 506 y 153);
- **ve 25 veces menos texto hacia atrás** que con tokens (31 letras contra 787);
- **aprende de 8 a 25 veces menos texto** con el mismo esfuerzo (10 millones de letras contra 80 y 252);
- y **escribe peor** que leyendo bytes (2,27 contra 1,75 bits por letra).

Lo que se gana es un "diccionario" de solo 2 entradas en vez de 2.000 o 100.000. Pero esa tabla es
una parte chica del modelo, y la cuenta no da.

**¿Qué tan lejos llegó la versión en bits?** Aprendió castellano a medias: arma frases con la
música del Quijote, con artículos, comas y "don Quijote", pero inventa la mitad de las palabras.
Y la versión "todo ceros y unos" (bits + pesos ternarios) llega a lo mismo, solo un poco peor.

## Cuidado con estos números

- Es **un solo** entrenamiento por variante, con un modelo muy chico y un solo libro. Los números
  exactos pueden moverse un poco si se repite. Las diferencias grandes (las 4.024 pasadas, las 31 letras
  de ventana) no se mueven, porque salen de la cuenta y no del azar.
- Las variantes de palabra y token tienen más números ajustables (1,9 y 1,1 millones contra 0,82), porque
  su "diccionario" es más grande. El cuerpo del modelo es idéntico en las cinco.
- La versión ternaria solo tiene ternarios los pesos de adentro del modelo, no los cálculos intermedios.
  BitNet además achica esos cálculos a 8 bits.

## Qué faltaría

- Medir la calidad en texto nuevo **durante** el entrenamiento, para ver el mejor momento de cada variante
  antes de que empiece a memorizar. Eso compara mejor tokens contra bytes.
- Entrenar con mucho más texto en castellano (varios libros), para que nadie repita, que es lo
  que pasa en los modelos grandes.

## Archivos

- [resultados/tabla.md](resultados/tabla.md): la tabla completa.
- [resultados/muestras.md](resultados/muestras.md): 500 letras escritas por cada variante.
- [resultados/curvas.png](resultados/curvas.png): cómo bajó el error al entrenar (en el texto de entrenamiento).
- [resultados/resultados.json](resultados/resultados.json): todos los números crudos.
- [experimento.py](experimento.py), [tokenizadores.py](tokenizadores.py), [experimento_colab.ipynb](experimento_colab.ipynb): para repetirlo (ver [LEEME.md](LEEME.md)).
