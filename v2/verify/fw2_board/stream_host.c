/* Board side of the fw2 board run, loaded by board_host.py: boots the SoC, feeds a periodic stream and drains every result word.
   It judges nothing. Every register access is one volatile 32-bit load or store.
   With -DREHEARSAL rd, wr and map_regs come from rehearse.cpp (the same RTL in Verilator instead of the PL). */
#include <stdint.h>
#include <time.h>

enum { CTRL = 0x00, STAT = 0x04, BOOT_ADDR = 0x08, BOOT_DATA = 0x0C, IN_DATA = 0x10, IN_LEVEL = 0x14, OUT_TS = 0x18, OUT_DATA = 0x1C, OUT_LEVEL = 0x20 };
enum { IN_DEPTH = 512, OUT_DEPTH = 256, BAD = 0x2E1 };      /* button reset, boot error, FIFO overflows, halted */

#ifdef REHEARSAL
int map_regs(void);
uint32_t rd(uint32_t a);
void wr(uint32_t a, uint32_t v);
#else
#include <fcntl.h>
#include <sys/mman.h>
static volatile uint32_t *regs;
int map_regs(void) {
    int fd = open("/dev/mem", O_RDWR | O_SYNC);
    if (fd < 0) return -1;
    regs = mmap(0, 0x10000, PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0x43C00000);
    return regs == MAP_FAILED ? -2 : 0;
}
uint32_t rd(uint32_t a) { return regs[a >> 2]; }
void wr(uint32_t a, uint32_t v) { regs[a >> 2] = v; }
#endif

static double now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC, &t); return t.tv_sec + 1e-9 * t.tv_nsec; }

static uint32_t crc_table[256];
static uint32_t crc_word(uint32_t c, uint32_t w) {          /* zlib CRC-32 of the four bytes, without the final inversion */
    for (int i = 0; i < 4; i++, w >>= 8) c = crc_table[(c ^ w) & 0xFF] ^ (c >> 8);
    return c;
}

int boot(uint32_t base, const uint32_t *w, uint32_t n) {    /* the boot port takes one word at a time */
    for (uint32_t i = 0; i < n; i++) {
        for (int k = 0; rd(STAT) & 2; k++) if (k > 100000) return -1;
        wr(BOOT_ADDR, base + 4 * i);
        wr(BOOT_DATA, w[i]);
    }
    for (int k = 0; rd(STAT) & 2; k++) if (k > 100000) return -1;
    return 0;
}

struct job { uint64_t period, hop_words, hops, frame, block; double max_s; };       /* sizes in 32-bit words, block in hops */
struct result { uint64_t sent, got, raw, blocks; uint32_t crc, status, stop, min_hop, max_hop; double wall; };
enum { DONE = 0, STOPPED = 1, SILENT = 2, OUT_OF_TIME = 3 };                        /* result.stop */

/* x: the stream, repeated for ever. blocks: {CRC-32 of the words of that block, stamp of its last word} per full block.
   keep: n_keep pairs {first hop, end hop} of which every {stamp, word} goes to raw. */
void stream_run(const struct job *j, const uint32_t *x, uint32_t *blocks, const uint64_t *keep, uint32_t n_keep, uint32_t *raw, struct result *r) {
    const uint64_t in = j->hops * j->hop_words, out = j->hops * j->frame, in_flight = OUT_DEPTH / j->frame;
    uint64_t sent = 0, got = 0, pos = 0, k = 0, n_raw = 0, n_blocks = 0, in_block = 0, in_frame = 0;
    uint32_t crc = ~0u, bcrc = ~0u, head = 0, k_range = 0;
    double start = now(), last = start;
    for (int i = 0; i < 256; i++) { uint32_t c = i; for (int b = 0; b < 8; b++) c = c & 1 ? c >> 1 ^ 0xEDB88320u : c >> 1; crc_table[i] = c; }
    r->stop = DONE; r->min_hop = ~0u; r->max_hop = 0;
    while (got < out) {
        /* never more hops under way than the output FIFO can hold, so it cannot overflow however long Linux keeps this program waiting */
        uint64_t end = sent + IN_DEPTH - rd(IN_LEVEL), most = (got / j->frame + in_flight) * j->hop_words;
        if (end > most) end = most;
        if (end > in) end = in;
        for (; sent < end; sent++) { wr(IN_DATA, x[pos]); if (++pos == j->period) pos = 0; }
        uint32_t n = rd(OUT_LEVEL);
        if (!n) {
            double t = now();
            uint32_t st = rd(STAT);
            if (st & BAD && !rd(OUT_LEVEL)) { r->stop = STOPPED; break; }
            if (t - last > 5) { r->stop = SILENT; break; }
            if (t - start > j->max_s) { r->stop = OUT_OF_TIME; break; }
            continue;
        }
        for (; n && got < out; n--, got++) {
            uint32_t ts = rd(OUT_TS), w = rd(OUT_DATA);
            crc = crc_word(crc, w); bcrc = crc_word(bcrc, w);
            while (k_range < n_keep && k >= keep[2 * k_range + 1]) k_range++;
            if (k_range < n_keep && k >= keep[2 * k_range]) { raw[2 * n_raw] = ts; raw[2 * n_raw + 1] = w; n_raw++; }
            if (!in_frame) {
                if (got) { uint32_t d = ts - head; if (d < r->min_hop) r->min_hop = d; if (d > r->max_hop) r->max_hop = d; }
                head = ts;
            }
            if (++in_frame == j->frame) {
                in_frame = 0; k++;
                if (++in_block == j->block) { blocks[2 * n_blocks] = ~bcrc; blocks[2 * n_blocks + 1] = ts; n_blocks++; in_block = 0; bcrc = ~0u; }
            }
        }
        last = now();
    }
    r->sent = sent; r->got = got; r->raw = n_raw; r->blocks = n_blocks; r->crc = ~crc; r->status = rd(STAT); r->wall = now() - start;
}
