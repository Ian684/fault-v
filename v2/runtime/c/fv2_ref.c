/* Fault-V 2.0 native integer reference (E09): independent C implementation of numeric contract v0.
 * Shares no code with the Python oracle/engine. Two entry points:
 *   fv2_full_window : recompute every needed output from the raw stream (B6-style, global causal semantics)
 *   fv2_stream_*    : ring-buffer streaming with tag checks (B7-SW-style)
 * Conv taps: tap i multiplies input n*s+s-1-i (numeric_contract.md §1; exporter reverses torch taps, ADR-0009).
 */
#include "fv2_ref.h"

int32_t fv2_rqnt8(int64_t acc, int32_t M, int32_t sh) {
    int64_t scaled = acc * (int64_t)M;           /* exact: |acc| < 2^31, |M| < 2^15 */
    int64_t mag = scaled < 0 ? -scaled : scaled;
    if (sh > 0) mag = (mag + ((int64_t)1 << (sh - 1))) >> sh;
    int64_t v = scaled < 0 ? -mag : mag;
    if (v > 127) v = 127;
    if (v < -128) v = -128;
    return (int32_t)v;
}

static int32_t relu8(int64_t acc, int32_t M, int32_t sh) {
    int32_t v = fv2_rqnt8(acc, M, sh);
    return v > 0 ? v : 0;
}

/* input value of layer l at global index g (negative -> 0); layer -1 = raw stream */
static int32_t conv_out(const fv2_model *m, const int8_t *x, int32_t len, int l, int32_t n, int c);

static int32_t layer_in(const fv2_model *m, const int8_t *x, int32_t len, int l, int32_t g, int ci) {
    if (g < 0) return 0;
    if (l == 0) return g < len ? x[g] : 0;
    return conv_out(m, x, len, l - 1, g, ci);
}

/* memoised full recompute: cache[l][n*C+c] with tags */
typedef struct { int32_t lo, hi; int16_t *val; } cache_t;
static cache_t g_cache[FV2_MAX_LAYERS];

static int32_t conv_out(const fv2_model *m, const int8_t *x, int32_t len, int l, int32_t n, int c) {
    const fv2_conv *L = &m->conv[l];
    cache_t *C = &g_cache[l];
    if (n < 0) return 0;
    if (C->val && n >= C->lo && n <= C->hi) {
        int16_t v = C->val[(n - C->lo) * L->cout + c];
        if (v >= 0) return v;
    }
    int64_t acc = L->bias[c];
    for (int ci = 0; ci < L->cin; ci++)
        for (int i = 0; i < L->k; i++)
            acc += (int64_t)L->w[(c * L->cin + ci) * L->k + i] * layer_in(m, x, len, l, n * L->s + L->s - 1 - i, ci);
    int32_t v = relu8(acc, L->M, L->sh);
    if (C->val && n >= C->lo && n <= C->hi) C->val[(n - C->lo) * L->cout + c] = (int16_t)v;
    return v;
}

static int head(const fv2_model *m, const int16_t *frames /* T x C frame-major */, int32_t *logits) {
    const int T = m->T, Cc = m->conv[m->nconv - 1].cout;
    int32_t h[FV2_MAX_HIDDEN];
    for (int j = 0; j < m->hidden; j++) {
        int64_t acc = m->fc1_b[j];
        if (m->gap) {
            for (int c = 0; c < Cc; c++) {
                int64_t s = 0;
                for (int f = 0; f < T; f++) s += frames[f * Cc + c];
                acc += (int64_t)m->fc1_w[j * Cc + c] * s;
            }
        } else {
            for (int i = 0; i < T * Cc; i++) acc += (int64_t)m->fc1_w[j * T * Cc + i] * frames[i];
        }
        h[j] = relu8(acc, m->fc1_M, m->fc1_sh);
    }
    int best = 0;
    for (int k = 0; k < m->classes; k++) {
        int64_t z = m->fc2_b[k];
        for (int j = 0; j < m->hidden; j++) z += (int64_t)m->fc2_w[k * m->hidden + j] * h[j];
        logits[k] = (int32_t)z;
        if (k > 0 && logits[k] > logits[best]) best = k;   /* ties -> lowest index */
    }
    return best;
}

static int16_t g_frames[FV2_MAX_FRAMES * FV2_MAX_CH];

int fv2_full_window(const fv2_model *m, const int8_t *x, int32_t len, int32_t t_end, int32_t *logits,
                    int16_t *scratch, int32_t scratch_words) {
    int32_t S = 1;
    for (int l = 0; l < m->nconv; l++) S *= m->conv[l].s;
    if ((t_end + 1) % S) return -1;
    int32_t N = (t_end + 1) / S;
    /* set up memo windows covering exactly the outputs this window needs */
    int32_t lo = N - m->T, hi = N - 1, used = 0;
    for (int l = m->nconv - 1; l >= 0; l--) {
        const fv2_conv *L = &m->conv[l];
        int32_t cnt = hi - lo + 1;
        if (used + cnt * L->cout > scratch_words) return -2;
        g_cache[l].lo = lo; g_cache[l].hi = hi; g_cache[l].val = scratch + used;
        for (int32_t q = 0; q < cnt * L->cout; q++) g_cache[l].val[q] = -1;
        used += cnt * L->cout;
        int32_t nlo = lo * L->s + L->s - L->k, nhi = hi * L->s + L->s - 1;
        lo = nlo; hi = nhi;
    }
    const int Cc = m->conv[m->nconv - 1].cout;
    for (int f = 0; f < m->T; f++)
        for (int c = 0; c < Cc; c++)
            g_frames[f * Cc + c] = (int16_t)conv_out(m, x, len, m->nconv - 1, N - m->T + f, c);
    for (int l = 0; l < m->nconv; l++) g_cache[l].val = 0;
    return head(m, g_frames, logits);
}

/* ---------------- streaming (rings with global-index tags) ---------------- */
void fv2_stream_init(fv2_stream *st, const fv2_model *m) {
    st->m = m; st->nx = 0; st->epoch++;
    for (int l = 0; l < m->nconv; l++) {
        st->done[l] = 0;
        for (int p = 0; p < m->ring_cap[l]; p++) st->tag[l][p] = -1;
    }
}

static int ring_get(fv2_stream *st, int l, int32_t g, int c, int32_t *out) {
    if (g < 0) { *out = 0; return 0; }
    int cap = st->m->ring_cap[l];
    int p = g % cap;
    if (st->tag[l][p] != g) return -1;          /* stale or not yet computed: never use */
    *out = st->ring[l][p * FV2_MAX_CH + c];
    return 0;
}

static int stream_in(fv2_stream *st, int l, int32_t g, int ci, int32_t *out) {
    if (g < 0) { *out = 0; return 0; }
    if (l == 0) {
        if (g >= st->nx) return -1;
        *out = st->xring[g % FV2_XRING];
        if (st->xtag[g % FV2_XRING] != g) return -1;
        return 0;
    }
    return ring_get(st, l - 1, g, ci, out);
}

int fv2_stream_push(fv2_stream *st, const int8_t *x, int32_t n) {
    for (int32_t i = 0; i < n; i++) {
        st->xring[st->nx % FV2_XRING] = x[i];
        st->xtag[st->nx % FV2_XRING] = st->nx;
        st->nx++;
    }
    return 0;
}

int fv2_stream_window(fv2_stream *st, int32_t t_end, int32_t *logits, uint32_t *macs) {
    const fv2_model *m = st->m;
    int32_t cum[FV2_MAX_LAYERS], S = 1;
    for (int l = 0; l < m->nconv; l++) { S *= m->conv[l].s; cum[l] = S; }
    if ((t_end + 1) % S || t_end >= st->nx) return -1;
    for (int32_t b = (st->done[m->nconv - 1] + 1) * S; b <= t_end + 1; b += S) {
        for (int l = 0; l < m->nconv; l++) {
            const fv2_conv *L = &m->conv[l];
            for (int32_t n = st->done[l]; n < b / cum[l]; n++) {
                int p = n % m->ring_cap[l];
                for (int c = 0; c < L->cout; c++) {
                    int64_t acc = L->bias[c];
                    for (int ci = 0; ci < L->cin; ci++)
                        for (int i = 0; i < L->k; i++) {
                            int32_t v;
                            if (stream_in(st, l, n * L->s + L->s - 1 - i, ci, &v)) return -3;
                            acc += (int64_t)L->w[(c * L->cin + ci) * L->k + i] * v;
                        }
                    st->ring[l][p * FV2_MAX_CH + c] = (int16_t)relu8(acc, L->M, L->sh);
                    if (macs) *macs += (uint32_t)(L->cin * L->k);
                }
                st->tag[l][p] = n;
                st->done[l] = n + 1;
            }
        }
    }
    int32_t N = (t_end + 1) / S;
    const int Cc = m->conv[m->nconv - 1].cout;
    for (int f = 0; f < m->T; f++)
        for (int c = 0; c < Cc; c++) {
            int32_t v;
            if (ring_get(st, m->nconv - 1, N - m->T + f, c, &v)) return -4;
            g_frames[f * Cc + c] = (int16_t)v;
        }
    return head(m, g_frames, logits);
}
