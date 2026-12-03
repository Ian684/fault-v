/* Fault-V 2.0 firmware baselines on the Fault-V 1.0 SoC (RV32I, no M): streaming (B7-SW) and dense (B6) windows.
 * Model dimensions/caps come from model_fw.h (generated). Accumulators are int32 (proved: |acc| < 2^31 for
 * fan-in <= 512, int8 x int8, int32 bias). Requant = Fault-V RQNT8 semantics, computed in software here.
 * Per-window timing: the firmware writes (window_index + 2) to the status MMIO at the end of every window; the TB
 * timestamps those writes. Results: class per window stored in g_out[] (DMEM), dumped by the TB.
 * Build flags: -DMODE_STREAM (B7-SW) or -DMODE_DENSE (B6: every window recomputed from a cold epoch).
 */
#include <stdint.h>
#include "model_fw.h"

#define STATUS (*(volatile uint32_t *)0x20000000u)

extern const int8_t X_STREAM[];       /* input stream (generated) */
extern const int32_t X_LEN;
volatile int32_t g_out[N_WINDOWS];

static int8_t r0[CAP0 * C0]; static int32_t t0[CAP0];
static int8_t r1[CAP1 * C1]; static int32_t t1[CAP1];
static int8_t r2[CAP2 * C2]; static int32_t t2[CAP2];
static int32_t done0, done1, done2;

static int32_t rq(int32_t acc, int32_t M, int32_t sh) {
    /* exact 48-bit product without a hardware multiplier: split acc into 16-bit halves */
    int neg = acc < 0;
    uint32_t a = neg ? (uint32_t)(-(int64_t)acc) : (uint32_t)acc;
    uint64_t prod = (uint64_t)(a & 0xffffu) * (uint32_t)M + (((uint64_t)(a >> 16) * (uint32_t)M) << 16);
    if (sh) prod = (prod + ((uint64_t)1 << (sh - 1))) >> sh;
    int64_t v = neg ? -(int64_t)prod : (int64_t)prod;
    if (v > 127) v = 127;
    if (v < 0) v = 0;            /* fused ReLU (all hidden layers are ReLU) */
    return (int32_t)v;
}

/* raw input = sensor buffer in DMEM (X_STREAM); index < 0 is zero padding */
static int8_t in0(int32_t g) { return g < 0 ? 0 : X_STREAM[g]; }

static void reset_epoch(void) {
    for (int i = 0; i < CAP0; i++) t0[i] = -1;
    for (int i = 0; i < CAP1; i++) t1[i] = -1;
    for (int i = 0; i < CAP2; i++) t2[i] = -1;
    done0 = done1 = done2 = 0;
}


#define RD(r, t, cap, ch, g, c) ((g) < 0 ? 0 : (t[(g) % (cap)] == (g) ? r[((g) % (cap)) * (ch) + (c)] : 0))

static void layer0(int32_t n) {
    int p = n % CAP0;
    for (int c = 0; c < C0; c++) {
        int32_t acc = B0V[c];
        for (int i = 0; i < K0; i++) acc += (int32_t)W0[c * K0 + i] * in0(n * S0 + S0 - 1 - i);
        r0[p * C0 + c] = (int8_t)rq(acc, M0, SH0);
    }
    t0[p] = n;
}
static void layer1(int32_t n) {
    int p = n % CAP1;
    for (int c = 0; c < C1; c++) {
        int32_t acc = B1V[c];
        for (int ci = 0; ci < C0; ci++)
            for (int i = 0; i < K1; i++) acc += (int32_t)W1[(c * C0 + ci) * K1 + i] * RD(r0, t0, CAP0, C0, n * S1 + S1 - 1 - i, ci);
        r1[p * C1 + c] = (int8_t)rq(acc, M1, SH1);
    }
    t1[p] = n;
}
static void layer2(int32_t n) {
    int p = n % CAP2;
    for (int c = 0; c < C2; c++) {
        int32_t acc = B2V[c];
        for (int ci = 0; ci < C1; ci++)
            for (int i = 0; i < K2; i++) acc += (int32_t)W2[(c * C1 + ci) * K2 + i] * RD(r1, t1, CAP1, C1, n * S2 + S2 - 1 - i, ci);
        r2[p * C2 + c] = (int8_t)rq(acc, M2, SH2);
    }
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
    for (int j = 0; j < HID; j++) {
        int32_t acc = FC1B[j];
#if GAP
        for (int c = 0; c < C2; c++) {
            int32_t s = 0;
            for (int f = 0; f < T; f++) s += RD(r2, t2, CAP2, C2, N - T + f, c);
            acc += (int32_t)FC1W[j * C2 + c] * s;
        }
#else
        for (int f = 0; f < T; f++)
            for (int c = 0; c < C2; c++) acc += (int32_t)FC1W[(j * T + f) * C2 + c] * RD(r2, t2, CAP2, C2, N - T + f, c);
#endif
        h[j] = rq(acc, FC1M, FC1SH);
    }
    int best = 0; int32_t bz = 0;
    for (int k = 0; k < NCLS; k++) {
        int32_t z = FC2B[k];
        for (int j = 0; j < HID; j++) z += (int32_t)FC2W[k * HID + j] * h[j];
        if (k == 0 || z > bz) { bz = z; best = k; }
    }
    return best;
}

int main(void) {
    reset_epoch();
    for (int w = 0; w < N_WINDOWS; w++) {
        int32_t t_end = FIRST_END + w * HOP;
#ifdef MODE_DENSE
        /* B6: forget all reuse - rewind every layer to start = window_start - 2*RF (aligned to S) and recompute.
         * Outputs near `start` may read not-recomputed inputs, but anything they influence lies before
         * window_start - RF, i.e. outside every frame the window reads (receptive field RF). */
        int32_t start = t_end + 1 - WINDOW - DENSE_HISTORY;
        if (start < 0) start = 0;
        start -= start % (S0 * S1 * S2);
        done0 = start / S0; done1 = start / (S0 * S1); done2 = start / (S0 * S1 * S2);
#endif
        g_out[w] = window(t_end);
        STATUS = (uint32_t)(w + 2);
    }
    STATUS = 1;
    return 0;
}
