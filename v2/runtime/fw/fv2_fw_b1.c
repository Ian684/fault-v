/* B1 / B7-SW(B1) firmware: same model, same streaming/dense control as fv2_fw.c, but every inner product uses the
 * Fault-V 1.0 custom ISA (opcode 0x0b): DOT4ACC (funct7=1,funct3=0: rd += dot4(rs1,rs2)), MAC16 (funct7=1,funct3=1:
 * rd += rs1[15:0]*rs2[15:0]) and RQNT8 (funct7=1,funct3=4: clamp(round(rs1*M>>sh)+zp), rs2 = zp<<21|sh<<16|M).
 * Ring slots hold int8 channels packed into 32-bit words (C0=8 -> 2 words, C1=C2=16 -> 4 words per time step).
 */
#include <stdint.h>
#include "model_fw.h"
#include "model_b1.h"

#define STATUS (*(volatile uint32_t *)0x20000000u)
extern const int8_t X_STREAM[];
#ifdef G10_LOGITS
volatile int32_t g_out[N_WINDOWS * (NCLS + 1)];   /* G10 (ADR-0027): per window the class, then the NCLS logits */
static int32_t g_z[NCLS];
#else
volatile int32_t g_out[N_WINDOWS];
#endif

#ifndef PLAIN_C
#define DOT4ACC(acc, a, b) __asm__ volatile(".insn r 0x0b, 0, 1, %0, %1, %2" : "+r"(acc) : "r"(a), "r"(b))
#define MAC16(acc, a, b)   __asm__ volatile(".insn r 0x0b, 1, 1, %0, %1, %2" : "+r"(acc) : "r"(a), "r"(b))
static inline int32_t rqnt8(int32_t acc, int32_t cfg) {
    int32_t r;
    __asm__ volatile(".insn r 0x0b, 4, 1, %0, %1, %2" : "=r"(r) : "r"(acc), "r"(cfg));
    return r;
}
#else
/* PLAIN_C (B0 on rv32i, B3/B4 on rv32im): identical algorithm and data layout, standard ISA only. */
#define DOT4ACC(acc, a, b) do { int32_t _a = (a), _b = (b);     (acc) += (int32_t)(int8_t)_a * (int8_t)_b + (int32_t)(int8_t)(_a >> 8) * (int8_t)(_b >> 8)            + (int32_t)(int8_t)(_a >> 16) * (int8_t)(_b >> 16) + (int32_t)(int8_t)(_a >> 24) * (int8_t)(_b >> 24); } while (0)
#define MAC16(acc, a, b) do { (acc) += (int32_t)(int16_t)(a) * (int16_t)(b); } while (0)
static inline int32_t rqnt8(int32_t acc, int32_t cfg) {     /* Fault-V RQNT8, zero point 0 */
    int32_t M = (int16_t)(cfg & 0xffff), sh = (cfg >> 16) & 31;
    int64_t sc = (int64_t)acc * M;
    uint64_t mag = sc < 0 ? (uint64_t)(-sc) : (uint64_t)sc;
    if (sh) mag = (mag + ((uint64_t)1 << (sh - 1))) >> sh;
    int64_t v = sc < 0 ? -(int64_t)mag : (int64_t)mag;
    return v > 127 ? 127 : (v < -128 ? -128 : (int32_t)v);
}
#endif
#if defined(B5_XPULP) && defined(PLAIN_C)
/* G10 B5 (ADR-0027): CV32E40P Xpulp SIMD dot product cv.sdotsp.b rD += sum of 4 signed int8 products (funct7 0x54,
   funct3 1, opcode 0x7B; CV32E40P user manual, SIMD dot product). Same semantics as the 1.0 DOT4ACC. */
#undef DOT4ACC
#define DOT4ACC(acc, a, b) __asm__ volatile(".insn r 0x7b, 1, 0x54, %0, %1, %2" : "+r"(acc) : "r"(a), "r"(b))
#endif
static inline int32_t relu_q(int32_t acc, int32_t cfg) { int32_t v = rqnt8(acc, cfg); return v > 0 ? v : 0; }
#define CFG(M, SH) ((int32_t)(((SH) << 16) | ((M) & 0xffff)))

#define W0N (C0 / 4)
#define W1N (C1 / 4)
#define W2N (C2 / 4)
static int32_t r0[CAP0 * W0N]; static int32_t t0[CAP0];
static int32_t r1[CAP1 * W1N]; static int32_t t1[CAP1];
static int32_t r2[CAP2 * W2N]; static int32_t t2[CAP2];
static int32_t done0, done1, done2;
static const int32_t ZERO4[4] = {0, 0, 0, 0};

static inline const int32_t *slot(const int32_t *r, const int32_t *t, int cap, int wn, int32_t g) {
    if (g < 0) return ZERO4;
    int p = g % cap;
    return t[p] == g ? &r[p * wn] : ZERO4;   /* missing -> zeros (only possible outside the receptive field) */
}
static inline int8_t byte_of(int32_t w, int k) { return (int8_t)(w >> (8 * k)); }
#ifdef B2_ACCEL
/* G10 B2 (ADR-0027): the 1.0 DOT4 accelerator (job registers at 0x20000400). A run of frames that are contiguous in
   their ring becomes one job of run*wn words when it is at least L words long; shorter runs stay on DOT4ACC. */
#define ACC_REG ((volatile uint32_t *)0x20000400u)
static volatile int32_t b2_res;
/* always inlined: wn, nf and L are compile-time constants at every call site, so the in-core path compiles to the same
   unrolled loop as B1, and L = 0 compiles to exactly the B1 loop (no run detection). */
static inline __attribute__((always_inline))
int32_t dotrun(int32_t acc, const int32_t **in, int nf, int wn, const int32_t *w, int L) {
    if (L <= 0) {
        for (int t = 0; t < nf; t++)
            for (int q = 0; q < wn; q++) DOT4ACC(acc, in[t][q], w[t * wn + q]);
        return acc;
    }
    int f = 0;
    while (f < nf) {
        int e = f + 1;
        if (in[f] != ZERO4)
            while (e < nf && in[e] == in[e - 1] + wn) e++;
        int n = (e - f) * wn;
        if (L > 0 && n >= L && in[f] != ZERO4) {
            ACC_REG[2] = (uint32_t)in[f]; ACC_REG[3] = (uint32_t)&w[f * wn]; ACC_REG[4] = (uint32_t)&b2_res;
            ACC_REG[5] = (uint32_t)n; ACC_REG[0] = 1u;
            uint32_t st;
            while ((st = ACC_REG[1]) & 1u) ;
            if (st & 4u) { STATUS = 0xE0000000u | st; for (;;) ; }      /* job rejected: stop, the run fails */
            acc += b2_res;
        } else {
            for (int t = f; t < e; t++)
                for (int q = 0; q < wn; q++) DOT4ACC(acc, in[t][q], w[t * wn + q]);
        }
        f = e;
    }
    return acc;
}
#endif

static void layer0(int32_t n) {
    int p = n % CAP0;
    const int32_t *xw = (const int32_t *)(X_STREAM + (n * S0 + S0 - K0));   /* aligned: S0 | K0, K0 = 8 */
    int32_t a0 = n * S0 + S0 - K0 >= 0 ? xw[0] : 0, a1 = n * S0 + S0 - K0 + 4 >= 0 ? xw[1] : 0;
    int8_t outb[C0];
    for (int c = 0; c < C0; c++) {
        int32_t acc = B0V[c];
        DOT4ACC(acc, a0, W0P[c * 2]);
        DOT4ACC(acc, a1, W0P[c * 2 + 1]);
        outb[c] = (int8_t)relu_q(acc, CFG(M0, SH0));
    }
    for (int q = 0; q < W0N; q++)
        r0[p * W0N + q] = (outb[4*q] & 0xff) | ((outb[4*q+1] & 0xff) << 8) | ((outb[4*q+2] & 0xff) << 16) | ((uint32_t)(outb[4*q+3] & 0xff) << 24);
    t0[p] = n;
}
static void layer1(int32_t n) {
    int p = n % CAP1;
    const int32_t *in[K1];
    for (int t = 0; t < K1; t++) in[t] = slot(r0, t0, CAP0, W0N, n * S1 + S1 - K1 + t);
    int8_t outb[C1];
    for (int c = 0; c < C1; c++) {
        int32_t acc = B1V[c];
        const int32_t *w = &W1P[c * K1 * W0N];
#ifdef B2_ACCEL
        acc = dotrun(acc, in, K1, W0N, w, B2_L1);
#else
        for (int t = 0; t < K1; t++)
            for (int q = 0; q < W0N; q++) DOT4ACC(acc, in[t][q], w[t * W0N + q]);
#endif
        outb[c] = (int8_t)relu_q(acc, CFG(M1, SH1));
    }
    for (int q = 0; q < W1N; q++)
        r1[p * W1N + q] = (outb[4*q] & 0xff) | ((outb[4*q+1] & 0xff) << 8) | ((outb[4*q+2] & 0xff) << 16) | ((uint32_t)(outb[4*q+3] & 0xff) << 24);
    t1[p] = n;
}
static void layer2(int32_t n) {
    int p = n % CAP2;
    const int32_t *in[K2];
    for (int t = 0; t < K2; t++) in[t] = slot(r1, t1, CAP1, W1N, n * S2 + S2 - K2 + t);
    int8_t outb[C2];
    for (int c = 0; c < C2; c++) {
        int32_t acc = B2V[c];
        const int32_t *w = &W2P[c * K2 * W1N];
#ifdef B2_ACCEL
        acc = dotrun(acc, in, K2, W1N, w, B2_L2);
#else
        for (int t = 0; t < K2; t++)
            for (int q = 0; q < W1N; q++) DOT4ACC(acc, in[t][q], w[t * W1N + q]);
#endif
        outb[c] = (int8_t)relu_q(acc, CFG(M2, SH2));
    }
    for (int q = 0; q < W2N; q++)
        r2[p * W2N + q] = (outb[4*q] & 0xff) | ((outb[4*q+1] & 0xff) << 8) | ((outb[4*q+2] & 0xff) << 16) | ((uint32_t)(outb[4*q+3] & 0xff) << 24);
    t2[p] = n;
}


static int window(int32_t t_end) {
    const int32_t S = S0 * S1 * S2;
    for (int32_t b = (done2 + 1) * S; b <= t_end + 1; b += S) {
        for (; done0 < b / S0; done0++) layer0(done0);
        for (; done1 < b / (S0 * S1); done1++) layer1(done1);
        for (; done2 < b / S; done2++) layer2(done2);
    }
    int32_t N = (t_end + 1) / S;
    int32_t h[HID];
#if GAP
    int32_t sums[C2];
    for (int c = 0; c < C2; c++) sums[c] = 0;
    for (int f = 0; f < T; f++) {                 /* T*C2 adds per window: B1 does not keep a rolling sum */
        const int32_t *fr = slot(r2, t2, CAP2, W2N, N - T + f);
        for (int c = 0; c < C2; c++) sums[c] += byte_of(fr[c / 4], c % 4);
    }
    for (int j = 0; j < HID; j++) {
        int32_t acc = FC1B[j];
        for (int c = 0; c < C2; c++) MAC16(acc, sums[c], (int32_t)FC1W[j * C2 + c]);
        h[j] = relu_q(acc, CFG(FC1M, FC1SH));
    }
#elif defined(B2_ACCEL)
    const int32_t *fin[T];
    for (int f = 0; f < T; f++) fin[f] = slot(r2, t2, CAP2, W2N, N - T + f);
    for (int j = 0; j < HID; j++) {
        int32_t acc = dotrun(FC1B[j], fin, T, W2N, &FC1P[j * T * W2N], B2_LF);
        h[j] = relu_q(acc, CFG(FC1M, FC1SH));
    }
#else
    const int32_t *fin[T];                        /* G10 (ADR-0028 §2.5): ring lookups once per window, not per unit */
    for (int f = 0; f < T; f++) fin[f] = slot(r2, t2, CAP2, W2N, N - T + f);
    for (int j = 0; j < HID; j++) {
        int32_t acc = FC1B[j];
        const int32_t *w = &FC1P[j * T * W2N];
        for (int f = 0; f < T; f++) {
            const int32_t *fr = fin[f];
            for (int q = 0; q < W2N; q++) DOT4ACC(acc, fr[q], w[f * W2N + q]);
        }
        h[j] = relu_q(acc, CFG(FC1M, FC1SH));
    }
#endif
    int best = 0; int32_t bz = 0;
    for (int k = 0; k < NCLS; k++) {
        int32_t z = FC2B[k];
        for (int j = 0; j < HID; j++) MAC16(z, h[j], (int32_t)FC2W[k * HID + j]);
#ifdef G10_LOGITS
        g_z[k] = z;
#endif
        if (k == 0 || z > bz) { bz = z; best = k; }
    }
    return best;
}

int main(void) {
    for (int i = 0; i < CAP0; i++) t0[i] = -1;
    for (int i = 0; i < CAP1; i++) t1[i] = -1;
    for (int i = 0; i < CAP2; i++) t2[i] = -1;
    done0 = done1 = done2 = 0;
    for (int w = 0; w < N_WINDOWS; w++) {
        int32_t t_end = FIRST_END + w * HOP;
#ifdef MODE_DENSE
        int32_t start = t_end + 1 - WINDOW - DENSE_HISTORY;
        if (start < 0) start = 0;
        start -= start % (S0 * S1 * S2);
        done0 = start / S0; done1 = start / (S0 * S1); done2 = start / (S0 * S1 * S2);
#endif
#ifdef G10_LOGITS
        g_out[w * (NCLS + 1)] = window(t_end);
        for (int k = 0; k < NCLS; k++) g_out[w * (NCLS + 1) + 1 + k] = g_z[k];
#else
        g_out[w] = window(t_end);
#endif
        STATUS = (uint32_t)(w + 2);
    }
    STATUS = 1;
    return 0;
}
