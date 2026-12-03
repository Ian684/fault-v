#ifndef FV2_REF_H
#define FV2_REF_H
#include <stdint.h>

#define FV2_MAX_LAYERS 3
#define FV2_MAX_CH 32
#define FV2_MAX_HIDDEN 32
#define FV2_MAX_FRAMES 64
#define FV2_MAX_RING 160
#define FV2_XRING 16384  /* host-test input ring: must hold every pushed-but-unconsumed sample (a first speech window pushes 8192) */

typedef struct {
    int cin, cout, k, s;
    const int8_t *w;     /* [cout][cin][k], tap 0 = newest input */
    const int32_t *bias;
    int32_t M, sh;
} fv2_conv;

typedef struct {
    int nconv, T, hidden, classes, gap;
    fv2_conv conv[FV2_MAX_LAYERS];
    const int8_t *fc1_w; const int32_t *fc1_b; int32_t fc1_M, fc1_sh;
    const int8_t *fc2_w; const int32_t *fc2_b;
    int ring_cap[FV2_MAX_LAYERS];
} fv2_model;

typedef struct {
    const fv2_model *m;
    int32_t nx, epoch;
    int8_t xring[FV2_XRING]; int32_t xtag[FV2_XRING];
    int16_t ring[FV2_MAX_LAYERS][FV2_MAX_RING * FV2_MAX_CH];
    int32_t tag[FV2_MAX_LAYERS][FV2_MAX_RING];
    int32_t done[FV2_MAX_LAYERS];
} fv2_stream;

int32_t fv2_rqnt8(int64_t acc, int32_t M, int32_t sh);
int fv2_full_window(const fv2_model *m, const int8_t *x, int32_t len, int32_t t_end, int32_t *logits,
                    int16_t *scratch, int32_t scratch_words);
void fv2_stream_init(fv2_stream *st, const fv2_model *m);
int fv2_stream_push(fv2_stream *st, const int8_t *x, int32_t n);
int fv2_stream_window(fv2_stream *st, int32_t t_end, int32_t *logits, uint32_t *macs);
#endif
