/* Host harness: read int8 stream + window ends, run full-recompute and streaming C paths, print results.
 * usage: test_host stream.bin windows.txt hop > out.txt
 * out line: t_end full_class stream_class stream_rc macs logits_full... | logits_stream... */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "fv2_ref.h"

extern const fv2_model FV2_MODEL;
static int16_t scratch[1 << 20];
static fv2_stream st;

int main(int argc, char **argv) {
    if (argc < 3) return 2;
    FILE *f = fopen(argv[1], "rb");
    if (!f) return 3;
    fseek(f, 0, SEEK_END); long len = ftell(f); fseek(f, 0, SEEK_SET);
    int8_t *x = malloc(len);
    if (fread(x, 1, len, f) != (size_t)len) return 4;
    fclose(f);
    FILE *w = fopen(argv[2], "r");
    if (!w) return 5;
    fv2_stream_init(&st, &FV2_MODEL);
    int32_t pushed = 0, t_end;
    int32_t lf[64], ls[64];
    while (fscanf(w, "%d", &t_end) == 1) {
        if (t_end + 1 > pushed) { fv2_stream_push(&st, x + pushed, t_end + 1 - pushed); pushed = t_end + 1; }
        int cf = fv2_full_window(&FV2_MODEL, x, (int32_t)len, t_end, lf, scratch, (int32_t)(sizeof scratch / 2));
        uint32_t macs = 0;
        int cs = fv2_stream_window(&st, t_end, ls, &macs);
        printf("%d %d %d %u", t_end, cf, cs, macs);
        for (int k = 0; k < FV2_MODEL.classes; k++) printf(" %d", lf[k]);
        printf(" |");
        for (int k = 0; k < FV2_MODEL.classes; k++) printf(" %d", cs >= 0 ? ls[k] : 0);
        printf("\n");
    }
    return 0;
}
