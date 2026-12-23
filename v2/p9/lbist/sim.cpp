// Verilator bench of h2l_top.
// sim self <patterns> <golden hex> [fault] [idle cycles]      loads the settings, runs the self test, reads the signature
// sim scan <file.vec> [fault]                                 applies the compressed patterns and compares the compactor outputs
#include "Vh2l_top.h"
#include "verilated.h"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <string>
static Vh2l_top* d;
static uint64_t cycles = 0;
static void tick() { d->clk = 1; d->eval(); d->clk = 0; d->eval(); cycles++; }
int main(int argc, char** argv) {
    Verilated::commandArgs(argc, argv);
    int n = 1;
    while (n < argc && argv[n][0] == '+') n++;
    std::string what = argv[n];
    d = new Vh2l_top;
    d->clk = 0, d->reset_n = 1, d->uart_rx = 1, d->mode = 0, d->start = d->ch_shift = d->ch_clear = 0, d->ch_in = 0;
    int f = n+(what == "self" ? 3 : 2);
#ifdef H2L_FAULT
    d->fault = argc > f ? strtoul(argv[f], 0, 0) : 0;
#endif
    d->eval();
    for (int i = 0; i < 4+(argc > f+1 ? atoi(argv[f+1]) : 0); i++) tick();
    if (what == "self") {
        uint32_t patterns = strtoul(argv[n+1], 0, 0);
        uint64_t golden = strtoull(argv[n+2], 0, 16), sig = 0;
        d->mode = 1;
        for (int i = 0; i < 88; i++) { d->ch_shift = 1; d->ch_in = i < 24 ? patterns >> i & 1 : golden >> (i-24) & 1; tick(); }
        d->ch_shift = 0, d->start = 1;
        tick();
        d->start = 0;
        uint64_t from = cycles;
        while (!d->done && cycles-from < 400000000) tick();
        uint64_t took = cycles-from;
        int pass = d->pass;
        d->ch_shift = 1, d->eval();
        for (int i = 0; i < 64; i++) { sig |= (uint64_t)(d->ch_out & 1) << i; tick(); }
        printf("SELF patterns %u signature %016lx pass %d done %d cycles %lu fault %s\n", patterns, sig, pass, d->done, took, argc > f ? argv[f] : "0");
        return 0;
    }
    std::ifstream in(argv[n+1]);
    size_t count, load, unload, wrong = 0, first = 0;
    in >> count >> load >> unload;
    std::string s, r, want;
    auto hex = [](char c) { return c <= '9' ? c-'0' : c-'a'+10; };
    d->mode = 2;
    d->ch_clear = 1;
    tick();
    d->ch_clear = 0;
    size_t bits = 0;
    for (size_t p = 0; p <= count; p++) {  // the last round only unloads
        if (p < count) in >> s >> r;
        d->ch_shift = 1;
        for (size_t t = 0; t < load; t++) {
            d->ch_in = p < count ? hex(s[t]) : 0;
            d->eval();
            if (p && t < unload) { bits += H2L_COUT; if (d->ch_out != hex(want[t])) { if (!wrong++) first = p; } }
            tick();
        }
        d->ch_shift = 0, d->ch_clear = 1;
        tick();
        d->ch_clear = 0;
        want = r;
    }
    printf("SCAN patterns %zu compared bits %zu wrong cycles %zu first wrong pattern %zu cycles %lu fault %s\n", count, bits, wrong, first, cycles, argc > f ? argv[f] : "0");
    return 0;
}
