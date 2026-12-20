/* PalaBits Guard en C puro: sin PyTorch, sin librerías (solo libm).
 *
 * Lee un modelo exportado por exportar_c.py (pesos ternarios empaquetados a 2 bits)
 * y calcula la "sorpresa" (bits por byte) de cada ventana de tráfico.
 *
 *   gcc -O2 -o guardia guardia.c -lm
 *   ./guardia modelo.bin ventanas.bin [esperado.bin]
 *
 * Todo el modelo es causal: lo que viene después del último byte real de una ventana
 * no cambia el resultado, así que solo se calcula hasta ese byte.
 */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

typedef struct { int filas, cols, ternario; float escala; uint8_t *cod; float *w; } Lin;
typedef struct { float *w, *b; } LN;
typedef struct { LN ln1; Lin qkv, proy; LN ln2; Lin a, b; } Bloque;

static int K, P, D, CAPAS, CAB, DL, CAPAS_L, CAB_L;
static float *emb_bit, *pos_local, *inicio, *pos_global, *inicio_local, *salida;
static Lin a_global, a_local;
static Bloque *bg, *bl;
static LN ln_g, ln_l;
static size_t bytes_pesos = 0, bytes_activ = 0;

static FILE *fm;
static void leer(void *p, size_t n) {
    if (fread(p, 1, n, fm) != n) { fprintf(stderr, "modelo truncado\n"); exit(1); }
    bytes_pesos += n;
}
static float *vec(size_t n) { float *p = malloc(n * sizeof(float)); leer(p, n * sizeof(float)); return p; }
static LN ln(int d) { LN l; l.w = vec(d); l.b = vec(d); return l; }
static Lin lin(int filas, int cols) {
    Lin l; l.filas = filas; l.cols = cols;
    uint8_t t; leer(&t, 1); l.ternario = t; l.cod = NULL; l.w = NULL;
    if (t) {
        leer(&l.escala, 4);
        size_t nb = ((size_t)filas * cols + 3) / 4;
        l.cod = malloc(nb); leer(l.cod, nb);
    } else l.w = vec((size_t)filas * cols);
    return l;
}
static Bloque bloque(int d) {
    Bloque b; b.ln1 = ln(d); b.qkv = lin(3 * d, d); b.proy = lin(d, d);
    b.ln2 = ln(d); b.a = lin(4 * d, d); b.b = lin(d, 4 * d); return b;
}

/* y[T][filas] = x[T][cols] · Wᵀ. Pesos ternarios: cada fila se decodifica una vez a -1/0/+1
 * y para cada token solo se suman o restan entradas; la escala se aplica al final. */
static float *fila_buf;
static void aplicar(const Lin *l, const float *x, float *y, int T) {
    for (int o = 0; o < l->filas; o++) {
        if (l->ternario) {
            size_t base = (size_t)o * l->cols;
            for (int i = 0; i < l->cols; i++) {
                size_t k = base + i;
                int c = (l->cod[k >> 2] >> ((k & 3) * 2)) & 3;
                fila_buf[i] = (float)(c == 1) - (float)(c == 2);
            }
            for (int t = 0; t < T; t++) {
                const float *xt = x + (size_t)t * l->cols;
                float acc = 0;
                for (int i = 0; i < l->cols; i++) acc += xt[i] * fila_buf[i];
                y[(size_t)t * l->filas + o] = acc * l->escala;
            }
        } else {
            const float *w = l->w + (size_t)o * l->cols;
            for (int t = 0; t < T; t++) {
                const float *xt = x + (size_t)t * l->cols;
                float acc = 0;
                for (int i = 0; i < l->cols; i++) acc += xt[i] * w[i];
                y[(size_t)t * l->filas + o] = acc;
            }
        }
    }
}

static void norma(const LN *l, const float *x, float *y, int T, int d) {
    for (int t = 0; t < T; t++) {
        const float *a = x + (size_t)t * d; float *b = y + (size_t)t * d;
        float m = 0, v = 0;
        for (int i = 0; i < d; i++) m += a[i];
        m /= d;
        for (int i = 0; i < d; i++) v += (a[i] - m) * (a[i] - m);
        v = 1.f / sqrtf(v / d + 1e-5f);
        for (int i = 0; i < d; i++) b[i] = (a[i] - m) * v * l->w[i] + l->b[i];
    }
}

/* buffers de trabajo (se piden una vez, para el peor caso) */
static float *h, *qkv, *att, *tmp, *grande, *pesos_att;

/* `grupo`: cada `grupo` tokens seguidos forman una secuencia aparte (atención causal dentro de ella) */
static void correr_bloque(const Bloque *b, float *x, int T, int d, int cab, int grupo) {
    int dh = d / cab;
    float esc = 1.f / sqrtf((float)dh);
    norma(&b->ln1, x, h, T, d);
    aplicar(&b->qkv, h, qkv, T);
    for (int c = 0; c < cab; c++)
        for (int t = 0; t < T; t++) {
            const float *q = qkv + (size_t)t * 3 * d + c * dh;
            int s0 = (t / grupo) * grupo;
            float mx = -1e30f;
            for (int s = s0; s <= t; s++) {
                const float *k = qkv + (size_t)s * 3 * d + d + c * dh;
                float a = 0;
                for (int i = 0; i < dh; i++) a += q[i] * k[i];
                a *= esc; pesos_att[s] = a; if (a > mx) mx = a;
            }
            float suma = 0;
            for (int s = s0; s <= t; s++) { pesos_att[s] = expf(pesos_att[s] - mx); suma += pesos_att[s]; }
            float *o = att + (size_t)t * d + c * dh;
            for (int i = 0; i < dh; i++) o[i] = 0;
            for (int s = s0; s <= t; s++) {
                const float *v = qkv + (size_t)s * 3 * d + 2 * d + c * dh;
                float p = pesos_att[s] / suma;
                for (int i = 0; i < dh; i++) o[i] += p * v[i];
            }
        }
    aplicar(&b->proy, att, tmp, T);
    for (size_t i = 0; i < (size_t)T * d; i++) x[i] += tmp[i];
    norma(&b->ln2, x, h, T, d);
    aplicar(&b->a, h, grande, T);
    for (size_t i = 0; i < (size_t)T * 4 * d; i++) {
        float z = grande[i]; grande[i] = 0.5f * z * (1.f + erff(z * 0.70710678f));
    }
    aplicar(&b->b, grande, tmp, T);
    for (size_t i = 0; i < (size_t)T * d; i++) x[i] += tmp[i];
}

static float *xg, *parche_in, *parches, *ctx, *xl;

/* bits por byte de una ventana (L bytes reales de `ventana`) */
static double sorpresa(const uint8_t *ventana, int L) {
    int T = L;                 /* un parche por byte; lo de después no influye */
    for (int k = 0; k < T; k++)
        for (int p = 0; p < P; p++) {
            int bit = (ventana[k] >> (7 - p)) & 1;
            for (int j = 0; j < DL; j++)
                parche_in[(size_t)k * P * DL + p * DL + j] = emb_bit[bit * DL + j] + pos_local[p * DL + j];
        }
    aplicar(&a_global, parche_in, parches, T);
    for (int j = 0; j < D; j++) xg[j] = inicio[j];
    memcpy(xg + D, parches, sizeof(float) * (size_t)(T - 1) * D);
    for (int k = 0; k < T; k++) for (int j = 0; j < D; j++) xg[(size_t)k * D + j] += pos_global[(size_t)k * D + j];
    for (int c = 0; c < CAPAS; c++) correr_bloque(&bg[c], xg, T, D, CAB, T);
    norma(&ln_g, xg, h, T, D);
    aplicar(&a_local, h, ctx, T);

    /* modelo chico: todos los parches juntos, cada uno como una secuencia aparte de P tokens */
    for (int k = 0; k < T; k++)
        for (int r = 0; r < P; r++) {
            float *xr = xl + ((size_t)k * P + r) * DL;
            int previo = r == 0 ? 0 : (ventana[k] >> (8 - r)) & 1;
            for (int j = 0; j < DL; j++) {
                float e = r == 0 ? inicio_local[j] : emb_bit[previo * DL + j];
                xr[j] = e + pos_local[r * DL + j] + ctx[(size_t)k * DL + j];
            }
        }
    for (int c = 0; c < CAPAS_L; c++) correr_bloque(&bl[c], xl, T * P, DL, CAB_L, P);
    norma(&ln_l, xl, h, T * P, DL);
    double total = 0;
    for (int k = 0; k < T; k++)
        for (int r = 0; r < P; r++) {
            const float *hr = h + ((size_t)k * P + r) * DL;
            int bit = (ventana[k] >> (7 - r)) & 1;
            float l0 = 0, l1 = 0;
            for (int j = 0; j < DL; j++) { l0 += hr[j] * salida[j]; l1 += hr[j] * salida[DL + j]; }
            float mx = l0 > l1 ? l0 : l1;
            double lse = mx + log(exp(l0 - mx) + exp(l1 - mx));
            total += lse - (bit ? l1 : l0);
        }
    return total / L / log(2.0);
}

static void *pedir(size_t n) { bytes_activ += n; return calloc(1, n); }

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "uso: %s modelo.bin ventanas.bin [esperado.bin]\n", argv[0]); return 1; }
    fm = fopen(argv[1], "rb"); if (!fm) { perror(argv[1]); return 1; }
    char magia[4]; leer(magia, 4);
    if (memcmp(magia, "PBG1", 4)) { fprintf(stderr, "no es un modelo PalaBits Guard\n"); return 1; }
    int32_t cab[8]; leer(cab, sizeof cab);
    K = cab[0]; P = cab[1]; D = cab[2]; CAPAS = cab[3]; CAB = cab[4]; DL = cab[5]; CAPAS_L = cab[6]; CAB_L = cab[7];
    emb_bit = vec(2 * DL); pos_local = vec(P * DL);
    a_global = lin(D, P * DL);
    inicio = vec(D); pos_global = vec((size_t)K * D);
    bg = malloc(sizeof(Bloque) * CAPAS); for (int c = 0; c < CAPAS; c++) bg[c] = bloque(D);
    ln_g = ln(D); a_local = lin(DL, D); inicio_local = vec(DL);
    bl = malloc(sizeof(Bloque) * CAPAS_L); for (int c = 0; c < CAPAS_L; c++) bl[c] = bloque(DL);
    ln_l = ln(DL); salida = vec(2 * DL);
    fclose(fm);

    size_t td = (size_t)K * D > (size_t)K * P * DL ? (size_t)K * D : (size_t)K * P * DL;  /* tokens x ancho */
    fila_buf = pedir(sizeof(float) * (4 * D > P * DL ? 4 * D : P * DL));
    h = pedir(sizeof(float) * td); qkv = pedir(sizeof(float) * td * 3);
    att = pedir(sizeof(float) * td); tmp = pedir(sizeof(float) * td);
    grande = pedir(sizeof(float) * td * 4); pesos_att = pedir(sizeof(float) * (size_t)K * P);
    xg = pedir(sizeof(float) * K * D); parche_in = pedir(sizeof(float) * K * P * DL);
    parches = pedir(sizeof(float) * K * D); ctx = pedir(sizeof(float) * K * DL); xl = pedir(sizeof(float) * td);

    FILE *fv = fopen(argv[2], "rb"); if (!fv) { perror(argv[2]); return 1; }
    int32_t n, largo;
    if (fread(&n, 4, 1, fv) != 1 || fread(&largo, 4, 1, fv) != 1) return 1;
    int32_t *L = malloc(4 * n); uint8_t *v = malloc((size_t)n * largo);
    if (fread(L, 4, n, fv) != (size_t)n || fread(v, 1, (size_t)n * largo, fv) != (size_t)n * largo) return 1;
    fclose(fv);
    float *esperado = NULL;
    if (argc > 3) { FILE *fe = fopen(argv[3], "rb"); esperado = malloc(4 * n);
        if (fread(esperado, 4, n, fe) != (size_t)n) return 1; fclose(fe); }

    double max_dif = 0, bytes_tot = 0;
    struct timespec t0, t1; clock_gettime(CLOCK_MONOTONIC, &t0);
    for (int i = 0; i < n; i++) {
        int Li = L[i] < 1 ? 1 : (L[i] > largo ? largo : L[i]);
        double s = sorpresa(v + (size_t)i * largo, Li);
        bytes_tot += Li;
        if (esperado) { double dif = fabs(s - esperado[i]); if (dif > max_dif) max_dif = dif; }
        if (i < 5) printf("ventana %d: %d bytes, sorpresa %.4f bits/byte%s", i, Li, s, esperado ? "" : "\n");
        if (i < 5 && esperado) printf(" (PyTorch: %.4f)\n", esperado[i]);
    }
    clock_gettime(CLOCK_MONOTONIC, &t1);
    double seg = (t1.tv_sec - t0.tv_sec) + (t1.tv_nsec - t0.tv_nsec) / 1e9;
    double paquetes = (bytes_tot - 3.0 * n) / 11.0;
    printf("\nmodelo: %d capas grandes (d=%d) + %d chicas (d=%d), %s\n", CAPAS, D, CAPAS_L, DL,
           a_global.ternario ? "pesos ternarios" : "pesos de punto flotante");
    printf("memoria de pesos: %.1f KB | memoria de trabajo: %.1f KB\n", bytes_pesos / 1024.0, bytes_activ / 1024.0);
    printf("%d ventanas en %.2f s, 1 hilo: %.1f ventanas/s, ~%.0f paquetes/s\n", n, seg, n / seg, paquetes / seg);
    if (esperado) printf("diferencia máxima con PyTorch: %.6f bits/byte\n", max_dif);
    FILE *st = fopen("/proc/self/status", "r");
    if (st) {
        char lin_[256];
        while (fgets(lin_, sizeof lin_, st))
            if (!strncmp(lin_, "VmHWM", 5)) printf("memoria máxima del proceso (RAM total usada): %s", lin_ + 6);
        fclose(st);
    }
    return 0;
}
