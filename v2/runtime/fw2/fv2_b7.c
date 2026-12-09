/* Fault-V 2.0 G10 baseline B7 (ADR-0025): firmware-managed exact streaming reuse on the same engine as B10.
   Built from tools/fv2c_b7.py output. No hardware rings: every conv layer reads a linear buffer (the newest
   keep = k - s frames moved to the front each hop, then the new frames), and every output frame is one DENSE_BUF
   job whose buffer word (entry word f7) the firmware writes before the RUN. The head input is a linear buffer of
   T + E frames, compacted only when full. Optimizations, all exact: constant job table built by the compiler,
   busy-poll without per-job error check (the error bit is sticky; checked once per hop), word copies, rolling
   frame sum + the 1.0 RQNT8 instruction for GAP heads (as B10's FAST_GAP).
   Output per hop as fv2_main.c (0xF2000000 | hop, K logits, class); -DSTAMP adds the same stamps as fv2_main.c,
   placed right before the hop's first sequencer command (after the input copy, as in B10). */
#include "fv2_model.h"
typedef unsigned int u32;
#define REG(a) (*(volatile u32 *)(a))
#define SEQ_CFG(a) REG(0x20001000u + 4u * (a))
#define SEQ_CMD REG(0x20001400u)
#define SEQ_STAT(a) REG(0x20001800u + 4u * (a))
#define SIO_IN REG(0x20002000u)
#define SIO_OUT REG(0x20002008u)
enum { OP_EPOCH = 0, OP_INPUT = 1, OP_RUN = 2, OP_RELEASE = 3 };
#define F7(e) (0x40u + 8u * (e) + 7u)
#define FW (FV2_C / 4)                                          /* words per head frame */

static void fail(u32 st) { SIO_OUT = 0xEE000000u | (st & 0xFFFFFFu); __asm__ volatile("ebreak"); for (;;) ; }
static inline void wait_idle(void) { while (SEQ_STAT(0) & 2u) ; }
static inline void run(u32 e) { SEQ_CMD = (OP_RUN << 20) | (e << 16); wait_idle(); }
static inline void wcopy(volatile u32 *d, volatile const u32 *s, u32 n) { for (u32 i = 0; i < n; i++) d[i] = s[i]; }

#if FV2_GAP
static int fsum[FV2_C];
static void frame_acc(u32 pos, int sign) {                      /* fsum += sign * head-buffer frame at pos */
    volatile const signed char *f = (volatile const signed char *)(B7_HEAD_BASE + pos * FV2_C);
    for (u32 c = 0; c < FV2_C; c++) fsum[c] += sign * f[c];
}
static inline int rqnt8_hw(int acc, int cfg) {                 /* 1.0 RQNT8: clamp(round(acc*M >> sh) + zp) */
    int r;
    __asm__ volatile(".insn r 0x0b, 4, 1, %0, %1, %2" : "=r"(r) : "r"(acc), "r"(cfg));
    return r;
}
#endif

int main(void) {
    for (u32 i = 0; i < FV2_NCFG; i++) SEQ_CFG(fv2_cfg_addr[i]) = fv2_cfg_data[i];
    SEQ_CMD = (OP_EPOCH << 20);                                 /* RUN needs an epoch; no rings are configured */
    wait_idle();
    volatile u32 *head = (volatile u32 *)B7_HEAD_BASE;
    volatile int *logits = (volatile int *)FV2_LBUF;
    u32 p = FV2_T, hop = 0;                                     /* head frames [p-T, p) are the window (zeros at start) */
    for (;;) {
#ifdef EPOCH_AT
        if (hop == EPOCH_AT) {                                  /* G10 gate: the stream restarts here */
            for (u32 l = 0; l < B7_NBUF; l++) {
                volatile u32 *b = (volatile u32 *)b7_buf_base[l];
                for (u32 i = 0; i < (u32)b7_keep_words[l] + b7_new_words[l]; i++) b[i] = 0;
            }
            for (u32 i = 0; i < FV2_T * FW; i++) head[i] = 0;
            p = FV2_T;
#if FV2_GAP
            for (u32 c = 0; c < FV2_C; c++) fsum[c] = 0;
#endif
        }
#endif
        /* move the newest keep frames of every conv-input buffer to its front (buffer 0 first: the input lands after) */
        for (u32 l = 0; l < B7_NBUF; l++) {
            volatile u32 *b = (volatile u32 *)b7_buf_base[l];
            wcopy(b, b + b7_new_words[l], b7_keep_words[l]);
        }
        volatile u32 *in = (volatile u32 *)B7_BUF0 + B7_KEEP0_WORDS;
        for (u32 i = 0; i < FV2_HOP / 4; i++) in[i] = SIO_IN;
#ifdef STAMP
        SIO_OUT = 0xF3000000u | (hop & 0xFFFFFFu);
#endif
        for (u32 j = 0; j < B7_NJOBS; j++) {                    /* conv layers 0..L-2: constant job table */
            SEQ_CFG(F7(b7_job_entry[j])) = b7_job_f7[j];
            run(b7_job_entry[j]);
        }
#if FV2_GAP
        for (u32 j = 0; j < FV2_ADV; j++) frame_acc(p - FV2_T + j, -1);   /* frames leaving the window */
#endif
        if (p + FV2_ADV > B7_HEAD_FRAMES) {                     /* compact: keep the newest T - adv frames */
            wcopy(head, head + (p - (FV2_T - FV2_ADV)) * FW, (FV2_T - FV2_ADV) * FW);
            p = FV2_T - FV2_ADV;
        }
        for (u32 j = 0; j < FV2_ADV; j++) {                     /* last conv layer: out = head frame p + j */
            SEQ_CFG(F7(FV2_NCONV - 1)) = (B7_HEAD_WORD + (p + j) * FW) | b7_last_in[j] << 16;
            run(FV2_NCONV - 1);
        }
#if FV2_GAP
        for (u32 j = 0; j < FV2_ADV; j++) frame_acc(p + j, +1);
#endif
        p += FV2_ADV;
#if FV2_GAP
        {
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
        }
#else
        SEQ_CFG(F7(FV2_E_FC1)) = B7_HBUF_WORD | (B7_HEAD_WORD + (p - FV2_T) * FW) << 16;
        run(FV2_E_FC1);
#endif
        run(FV2_E_FC2);
        u32 st = SEQ_STAT(0);
        if (st & 4u) fail(st);                                  /* sticky error, checked once per hop */
        u32 best = 0;
        SIO_OUT = 0xF2000000u | (hop & 0xFFFFFFu);
        for (u32 k = 0; k < FV2_K; k++) {
            int z = logits[k];
            SIO_OUT = (u32)z;
            if (z > logits[best]) best = k;
        }
        SIO_OUT = best;
#ifdef STAMP
        SIO_OUT = 0xF4000000u | (hop & 0xFFFFFFu);
        SIO_OUT = SEQ_STAT(2);
        SIO_OUT = SEQ_STAT(1);
#endif
        hop++;
    }
    return 0;
}
