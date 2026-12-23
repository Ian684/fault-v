// Bench: runs images on one core and writes the trace that model.py checks.
// cosim <image file> <trace file> <seed> <max cycles> <stall percent> <toggle rate per 65536 cycles> <mask of random lines, hex>
// Image file: words of IMEM and DMEM: "<ni> <nd>" then hex words. Trace, one event per line (hex except cycles):
//   S cyc lines | R cyc d0 d1 w0 pc insn rd val addr rmask wmask wdata mdr | X cyc d0 d1 w0 epc insn cause tval | I cyc d0 d1 epc cause
//   Q d0 d1 (an earlier stretch of cycles that looked for interrupts) | V cyc addr word | C csr... | H cyc cause | W cyc (no event for 3000 cycles) | L cyc (cycle limit)
#include "Vcosim_top.h"
#include "verilated.h"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <deque>
#include <vector>
static uint64_t rs;
static uint32_t rnd() { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return rs >> 16; }
#ifndef NCSR
#define NCSR 16
#endif
int main(int argc, char** argv) {
    FILE* f = fopen(argv[1], "r");
    FILE* t = fopen(argv[2], "w");
    if (argc < 8 || !f || !t) return 2;
    rs = strtoull(argv[3], 0, 0)*0x9e3779b97f4a7c15ull | 1;
    long limit = atol(argv[4]);
    unsigned stall = atoi(argv[5]), rate = atoi(argv[6]), mask = strtoul(argv[7], 0, 16), ni, nd;
    if (fscanf(f, "%u %u", &ni, &nd) != 2) return 2;
    std::vector<uint32_t> im(1 << 20), dm(1 << 20);
    for (unsigned i = 0; i < ni; i++) if (fscanf(f, "%x", &im[i]) != 1) return 2;
    for (unsigned i = 0; i < nd; i++) if (fscanf(f, "%x", &dm[i]) != 1) return 2;
    VerilatedContext ctx;
    Vcosim_top* d = new Vcosim_top(&ctx);
    uint32_t lines = 0, shown = ~0u;
    int iw = -1, dw = -1;  // cycles until the response, -1: no request
    std::deque<std::pair<uint32_t, long>> fetches;  // PIPELINED: address and cycle of the response, several at a time
    const unsigned most = rnd() % 4 ? 8 : 1, latency = rnd() % 3;
    (void)most, (void)latency;
    uint32_t ia = 0, da = 0, dd = 0;
    bool de = false, change = false;
    long d0 = -1, d1 = -1, w0 = -1;
    d->rst = 1, d->clk = 0;
    for (int i = 0; i < 4; i++) { d->clk = 1; d->eval(); d->clk = 0; d->eval(); }
    d->rst = 0;
    long cyc = 0, event = 0;
    for (; cyc < limit && cyc - event < 3000; cyc++) {
        // inputs of this cycle
        if (rate && (rnd() & 65535) < rate) { uint32_t b = 1u << (rnd() & 31); if (b & mask) lines ^= b; }
        if (mask && cyc - event > 300 && (rnd() & 63) == 0) { uint32_t b = 1u << (rnd() & 31); if (b & mask) lines ^= b; }  // wake an idle core
        if (lines != shown) { fprintf(t, "S %ld %08x\n", cyc, lines); shown = lines; }
        d->lines = lines, d->mtime = cyc;
        d->imem_req_ready = iw < 0 && (rnd() % 100 >= stall);
        d->imem_rsp_valid = iw == 0, d->imem_rsp_data = iw == 0 ? im[(ia >> 2) & 0xfffff] : rnd(), d->imem_rsp_err = 0;
#ifdef PIPELINED
        bool answer = !fetches.empty() && fetches.front().second <= cyc;
        d->imem_req_ready = fetches.size() < most && (rnd() % 100 >= stall);
        d->imem_rsp_valid = answer, d->imem_rsp_data = answer ? im[(fetches.front().first >> 2) & 0xfffff] : rnd();
#endif
        d->dmem_req_ready = dw < 0 && (rnd() % 100 >= stall);
        d->dmem_rsp_valid = dw == 0, d->dmem_rsp_data = dw == 0 ? dd : rnd(), d->dmem_rsp_err = dw == 0 && de;
        d->eval();
        // the state after the last edge
        if (change) { fprintf(t, "C"); for (int i = 0; i < NCSR; i++) fprintf(t, " %x", d->csr[i]); fputc('\n', t); change = false; }
        if (d->halted) { fprintf(t, "H %ld %x\n", cyc, d->halt_cause); break; }
        if (d->deciding) { if (d0 >= 0 && d1 != cyc - 1) { fprintf(t, "Q %ld %ld\n", d0, d1); d0 = cyc; } if (d0 < 0) d0 = cyc; d1 = cyc; }
#ifdef PIPELINED
        if (d->retire || d->trap) d0 = d1 = d->issued;
#endif
        if (d->decoding && w0 < 0) w0 = cyc;
        if (d->table_done) fprintf(t, "V %ld %x %x\n", cyc, ia, d->imem_rsp_data);
        if (d->retire) fprintf(t, "R %ld %ld %ld %ld %x %x %x %x %x %x %x %x %x\n", cyc, d0, d1, w0, d->pc, d->insn, d->rd, d->rd_data, d->maddr, d->rmask,
                               d->dmem_rsp_valid && d->dmem_req_write ? d->dmem_req_wstrb : 0, d->dmem_req_wdata, d->mdr);
        else if (d->trap && d->irq) fprintf(t, "I %ld %ld %ld %x %x\n", cyc, d0, d1, d->epc, d->cause);
        else if (d->trap) fprintf(t, "X %ld %ld %ld %ld %x %x %x %x\n", cyc, d0, d1, w0, d->epc, d->insn, d->cause, d->tval);
        if (d->retire || d->trap) d0 = d1 = w0 = -1, event = cyc;
        change = d->state_change;
        // handshakes at this edge
        bool ireq = d->imem_req_valid && d->imem_req_ready, irsp = d->imem_rsp_valid && d->imem_rsp_ready;
        bool dreq = d->dmem_req_valid && d->dmem_req_ready, drsp = d->dmem_rsp_valid && d->dmem_rsp_ready;
        if (iw > 0) iw--;
        if (dw > 0) dw--;
#ifdef PIPELINED
        if (d->imem_rsp_valid) fetches.pop_front();
        if (ireq) { long due = cyc + 1 + latency + (rnd() % 100 < stall ? rnd() % 5 : 0); if (!fetches.empty() && due <= fetches.back().second) due = fetches.back().second + 1;
            fetches.push_back({d->imem_req_addr, due}); }
#endif
        if (irsp) iw = -1;
        if (drsp) dw = -1;
        if (ireq) ia = d->imem_req_addr, iw = rnd() % 100 < stall ? 1+rnd()%4 : 0;
        if (dreq) {
            da = d->dmem_req_addr, dw = rnd() % 100 < stall ? 1+rnd()%4 : 0, de = false, dd = 0;
            if (da >> 28 == 1 && (da & ~7u) == 0x10007008) de = true;     // two words that answer with a bus error (only the 32 KB of S-mode reach here)
            else if (da >> 28 == 1) {
                uint32_t& m = dm[(da >> 2) & 0xfffff];
                dd = m;
                if (d->dmem_req_write) for (int b = 0; b < 4; b++) if (d->dmem_req_wstrb >> b & 1) m = (m & ~(255u << 8*b)) | (d->dmem_req_wdata & 255u << 8*b);
            } else if ((da & 0xf00) == 0x100) de = true;
            else if ((da & 0xf00) == 0x200) { dd = lines; if (d->dmem_req_write) { if (da & 4) lines &= ~d->dmem_req_wdata; else lines |= d->dmem_req_wdata; } }
            else dd = rnd();
        }
        d->clk = 1; d->eval(); d->clk = 0; d->eval();
    }
    if (cyc - event >= 3000) fprintf(t, "W %ld\n", cyc);
    else if (cyc >= limit) fprintf(t, "L %ld\n", cyc);
    fclose(t);
    return 0;
}
