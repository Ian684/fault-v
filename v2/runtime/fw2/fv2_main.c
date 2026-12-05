/* Fault-V 2.0 G7 firmware (ABI v1, spec/abi_v1.md): streaming inference on fv2_seq, driven by tools/fv2c.py output.
   Per hop: hop samples from the sensor FIFO into the input ring, INPUT, RUN every conv layer, head, results out.
   Output words (stream IO +0x8): 0xF2000000 | hop, K logits, class. On a sequencer error: 0xEE000000 | status, EBREAK.
   -DFAST_GAP (GAP heads, G7 DSE): rolling frame sum (subtract the frames the last conv layer is about to overwrite,
   add the new ones) and FC1 with 32-bit accumulation + the 1.0 RQNT8 instruction, instead of re-summing T frames
   and 64-bit arithmetic every hop. Same results (checked against the oracle like the default build). */
#include "fv2_model.h"
typedef unsigned int u32;
#define REG(a) (*(volatile u32 *)(a))
#define SEQ_CFG(a) REG(0x20001000u + 4u * (a))
#define SEQ_CMD REG(0x20001400u)
#define SEQ_STAT(a) REG(0x20001800u + 4u * (a))
#define SIO_IN REG(0x20002000u)
#define SIO_OUT REG(0x20002008u)
enum { OP_EPOCH = 0, OP_INPUT = 1, OP_RUN = 2, OP_RELEASE = 3 };

static void fail(u32 st) { SIO_OUT = 0xEE000000u | (st & 0xFFFFFFu); __asm__ volatile("ebreak"); for (;;) ; }

#ifdef BUSY_TOUCH
/* G7 E34 test variant: touch DMEM while the sequencer owns it. The memory region must stall the access until the
   sequencer is idle (fv2_mem_region: legacy port not ready while eng_owns), so the probe always reads back. */
static volatile u32 probe[8];
static u32 probe_n;
static volatile const u32 *wt[2];                               /* weights of entry 0 and of the entry before FC2 (FC1 if flat) */
static u32 wsnap[2][16];
static volatile const u32 *eng_word(u32 w) {
    return (volatile const u32 *)(w < 4096u ? 0x10000000u + 4u * w : 0x10010000u + 4u * (w - 4096u));
}
static void probe_init(void) {                                  /* snapshot while the sequencer is idle */
    for (u32 i = 0; i < FV2_NCFG; i++) {
        if (fv2_cfg_addr[i] == 0x40u + 3u) wt[0] = eng_word(fv2_cfg_data[i]);
        if (fv2_cfg_addr[i] == 0x40u + 8u * FV2_E_FC2 - 8u + 3u) wt[1] = eng_word(fv2_cfg_data[i]);
    }
    for (u32 k = 0; k < 2; k++) for (u32 i = 0; i < 16; i++) wsnap[k][i] = wt[k][i];
}
#endif

static void cmd(u32 op, u32 id, u32 arg) {
    SEQ_CMD = (op << 20) | (id << 16) | (arg & 0xFFFFu);       /* the store completes when the sequencer accepts it */
    u32 st;
#ifdef BUSY_TOUCH
    do {
        st = SEQ_STAT(0);
        u32 i = probe_n & 7u, v = 0x5A000000u ^ (probe_n * 0x9E3779B1u);
        probe[i] = v;
        if (probe[i] != v) fail(0xBADDA7u);
        u32 k = probe_n & 1u, q = (probe_n >> 1) & 15u;
        if (wt[k][q] != wsnap[k][q]) fail(0xBADDA8u);
        probe_n++;
    } while (st & 2u);
#else
    do st = SEQ_STAT(0); while (st & 2u);                       /* busy */
#endif
    if (st & 4u) fail(st);                                      /* sticky error */
}

#if FV2_GAP && defined(FAST_GAP)
#if FV2_RINGL_C != FV2_T
#error "FAST_GAP needs the head ring capacity == T (fv2c plans it so)"
#endif
static int fsum[FV2_C];
static void frame_acc(int idx, int sign) {                     /* fsum += sign * frame idx (0 if idx < 0) */
    int slot = idx % FV2_RINGL_C;
    if (slot < 0) slot += FV2_RINGL_C;
    volatile const signed char *fr = (volatile const signed char *)(FV2_RINGL_BASE + (u32)slot * FV2_C);
    for (u32 c = 0; c < FV2_C; c++) fsum[c] += sign * fr[c];
}
static inline int rqnt8_hw(int acc, int cfg) {                 /* 1.0 RQNT8: clamp(round(acc*M >> sh) + zp) */
    int r;
    __asm__ volatile(".insn r 0x0b, 4, 1, %0, %1, %2" : "=r"(r) : "r"(acc), "r"(cfg));
    return r;
}
#endif
#if FV2_GAP && !defined(FAST_GAP)
static int rq(long long acc, int M, int sh) {                  /* relu(rqnt8(acc, M, sh)): contract §2 */
    long long p = acc * (long long)M;
    long long mag = p < 0 ? -p : p;
    if (sh > 0) mag = (mag + (1LL << (sh - 1))) >> sh;
    long long v = p < 0 ? -mag : mag;
    if (v > 127) v = 127;
    if (v < 0) v = 0;                                           /* ReLU (also covers the -128 clamp) */
    return (int)v;
}
#endif

int main(void) {
    for (u32 i = 0; i < FV2_NCFG; i++) SEQ_CFG(fv2_cfg_addr[i]) = fv2_cfg_data[i];
#ifdef BUSY_TOUCH
    probe_init();
#endif
    cmd(OP_EPOCH, 0, 0);
    volatile u32 *ring0 = (volatile u32 *)FV2_RING0_BASE;
    volatile int *logits = (volatile int *)FV2_LBUF;
    u32 t = 0, s0 = 0, hop = 0;
    for (;;) {
        for (u32 i = 0; i < FV2_HOP / 4; i++) {                /* the ring slot of sample t+4i is (t+4i) mod C0 */
            ring0[s0 >> 2] = SIO_IN;
            s0 += 4;
            if (s0 >= FV2_RING0_C) s0 -= FV2_RING0_C;
        }
        cmd(OP_INPUT, 0, FV2_HOP);
        t += FV2_HOP;
#if FV2_GAP && defined(FAST_GAP)
        for (u32 e = 0; e + 1 < FV2_NCONV; e++) cmd(OP_RUN, e, t / fv2_cums[e]);
        {
            int n0 = (int)((t - FV2_HOP) / FV2_S), n1 = (int)(t / FV2_S);
            for (int idx = n0; idx < n1; idx++) frame_acc(idx - FV2_T, -1);   /* still resident: overwritten next */
            cmd(OP_RUN, FV2_NCONV - 1, t / fv2_cums[FV2_NCONV - 1]);
            for (int idx = n0; idx < n1; idx++) frame_acc(idx, +1);
            volatile const signed char *w1 = (volatile const signed char *)FV2_W1;
            volatile const int *b1 = (volatile const int *)FV2_B1;
            volatile u32 *hb = (volatile u32 *)FV2_HBUF;
            const int cfg = (FV2_S1 << 16) | (FV2_M1 & 0xFFFF);
            u32 word = 0;
            for (u32 j = 0; j < FV2_H; j++) {
                int acc = b1[j];                                /* |acc| < 2^31: scripts/g6_widths.py bounds */
                for (u32 c = 0; c < FV2_C; c++) acc += w1[j * FV2_C + c] * fsum[c];
                int v = rqnt8_hw(acc, cfg);
                word |= (u32)(v > 0 ? v : 0) << (8 * (j & 3));
                if ((j & 3) == 3) { hb[j >> 2] = word; word = 0; }
            }
            cmd(OP_RUN, FV2_E_FC2, 0);
            cmd(OP_RELEASE, FV2_RINGL, (u32)n1 - FV2_T + FV2_ADV);
        }
#else
        for (u32 e = 0; e < FV2_NCONV; e++) cmd(OP_RUN, e, t / fv2_cums[e]);
#endif
#if FV2_GAP && !defined(FAST_GAP)
        {
            u32 N = t / FV2_S;                                  /* frames 0..N-1 exist; the head uses N-T..N-1 */
            int feat[FV2_C];
            for (u32 c = 0; c < FV2_C; c++) feat[c] = 0;
            for (u32 f = 0; f < FV2_T; f++) {
                int idx = (int)N - FV2_T + (int)f;
                int slot = idx % FV2_RINGL_C;
                if (slot < 0) slot += FV2_RINGL_C;
                volatile const signed char *fr = (volatile const signed char *)(FV2_RINGL_BASE + (u32)slot * FV2_C);
                for (u32 c = 0; c < FV2_C; c++) feat[c] += fr[c];
            }
            volatile const signed char *w1 = (volatile const signed char *)FV2_W1;
            volatile const int *b1 = (volatile const int *)FV2_B1;
            volatile u32 *hb = (volatile u32 *)FV2_HBUF;
            u32 word = 0;
            for (u32 j = 0; j < FV2_H; j++) {
                long long acc = b1[j];
                for (u32 c = 0; c < FV2_C; c++) acc += (long long)(w1[j * FV2_C + c] * feat[c]);
                word |= (u32)rq(acc, FV2_M1, FV2_S1) << (8 * (j & 3));
                if ((j & 3) == 3) { hb[j >> 2] = word; word = 0; }
            }
            cmd(OP_RUN, FV2_E_FC2, 0);
            cmd(OP_RELEASE, FV2_RINGL, N - FV2_T + FV2_ADV);
        }
#elif !FV2_GAP
        cmd(OP_RUN, FV2_E_FC1, 0);
        cmd(OP_RUN, FV2_E_FC2, 0);
#endif
        u32 best = 0;
        SIO_OUT = 0xF2000000u | (hop & 0xFFFFFFu);
        for (u32 k = 0; k < FV2_K; k++) {
            int z = logits[k];
            SIO_OUT = (u32)z;
            if (z > logits[best]) best = k;
        }
        SIO_OUT = best;
        hop++;
    }
    return 0;
}
