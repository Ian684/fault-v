// Runs one riscv-arch-test program: arch_tb <image from 0x80000000> <tohost> <begin_signature> <end_signature> <signature file> <seed>
// One memory for instructions and data (8 MB); outside of it every access is an error. Ends with the store to tohost.
#include "Vcosim_top.h"
#include "verilated.h"
#include <cstdio>
#include <cstdlib>
#include <vector>
static const uint32_t BASE = 0x80000000u, SIZE = 1u << 23;
int main(int argc, char** argv) {
    if (argc < 7) return 2;
    std::vector<uint32_t> m(SIZE / 4);
    FILE* f = fopen(argv[1], "rb");
    if (!f || !fread(m.data(), 1, SIZE, f)) return 2;
    uint32_t tohost = strtoul(argv[2], 0, 16), b = strtoul(argv[3], 0, 16), e = strtoul(argv[4], 0, 16), done = 0;
    uint64_t rs = strtoull(argv[6], 0, 0) * 0x9e3779b97f4a7c15ull | 1;
    auto rnd = [&] { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return uint32_t(rs >> 16); };
    VerilatedContext ctx;
    Vcosim_top* d = new Vcosim_top(&ctx);
    d->rst = 1, d->clk = 0, d->lines = 0;
    for (int i = 0; i < 4; i++) { d->clk = 1; d->eval(); d->clk = 0; d->eval(); }
    d->rst = 0;
    int iw = -1, dw = -1;
    uint32_t ia = 0, da = 0;
    long cyc = 0, retired = 0, traps = 0, irqs = 0;
    for (; cyc < 40000000 && !done && !d->halted; cyc++) {
        bool in = ia - BASE < SIZE, dn = da - BASE < SIZE, boot = retired < 2;       // the core starts at 0: lui x1, 0x80000; jr x1
        d->mtime = cyc;
        d->imem_req_ready = iw < 0; d->imem_rsp_valid = iw == 0; d->imem_rsp_err = !in && !boot; d->imem_rsp_data = in ? m[(ia - BASE) / 4] : boot ? (ia ? 0x00008067 : 0x800000b7) : rnd();
        d->dmem_req_ready = dw < 0; d->dmem_rsp_valid = dw == 0; d->dmem_rsp_err = !dn; d->dmem_rsp_data = dn ? m[(da - BASE) / 4] : rnd();
        d->eval();
        retired += d->retire, traps += d->trap && !d->irq, irqs += d->trap && d->irq;
        if (iw > 0) iw--; else if (iw == 0 && d->imem_rsp_ready) iw = -1;
        if (dw > 0) dw--; else if (dw == 0 && d->dmem_rsp_ready) dw = -1;
        if (d->imem_req_valid && d->imem_req_ready) ia = d->imem_req_addr, iw = rnd() % 4 ? 0 : rnd() % 3;
        if (d->dmem_req_valid && d->dmem_req_ready) {
            da = d->dmem_req_addr, dw = rnd() % 4 ? 0 : rnd() % 3;
            if (d->dmem_req_write && da - BASE < SIZE)
                for (int i = 0; i < 4; i++) if (d->dmem_req_wstrb >> i & 1) { uint32_t& w = m[(da - BASE) / 4]; w = (w & ~(255u << 8 * i)) | (d->dmem_req_wdata & 255u << 8 * i); }
            if (d->dmem_req_write && da == tohost) done = d->dmem_req_wdata;
        }
        d->clk = 1; d->eval(); d->clk = 0; d->eval();
    }
    FILE* s = fopen(argv[5], "w");
    for (uint32_t a = b; a < e; a += 4) fprintf(s, "%08x\n", m[(a - BASE) / 4]);
    fclose(s);
    printf("{\"end\": %u, \"halted\": %d, \"cycles\": %ld, \"retired\": %ld, \"traps\": %ld, \"interrupts\": %ld}\n", done, d->halted, cyc, retired, traps, irqs);
    return 0;
}
