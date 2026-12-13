# Elegidor de skills: resultados (Colab T4, 13/12/2026)

24 skills; 144 ejemplos para aprender; 72 pedidos nuevos dichos de otra manera. Azar puro: 4%.

| Cómo elige | Acierta lo que ya vio | Acierta pedidos nuevos | ms por pedido | Parámetros |
|---|---|---|---|---|
| similitud (trigramas, sin red) | 100% | **40%** | 1.6 | 0 |
| byte (desde cero) | 99% | 19% | 4.0 | 837,888 |
| bit (desde cero) | 9% | 6% | 17.5 | 920,064 |
| byte+base (ya leyó el Quijote) | 100% | 15% | 6.9 | 854,272 |
| bit+base (ya leyó el Quijote) | 39% | 4% | 8.3 | 821,760 |

Conclusión: con 144 ejemplos los modelos chicos memorizan y no generalizan; la búsqueda por parecido
gana. Haber leído el Quijote no ayuda (castellano del siglo XVII, otro tema). Los bits sueltos casi no aprenden.

# Página web (escribir_byte.html)

Modelo de bytes entrenado de nuevo (Quijote, 5000 pasos). Comprobación: para "En un lugar de la Mancha",
los 5 bytes más probables y sus puntajes coinciden entre PyTorch y la página (JavaScript) con 4 decimales:
coma 11.274, espacio 9.497, salto de línea 8.696, punto 8.585, punto y coma 7.957.
En una PC: 400 letras en 1,1 s (~370 pasadas por segundo), sin internet.
