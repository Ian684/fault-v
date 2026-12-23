// The simulated chip and a JTAG probe on its pins.
#pragma once
#include "Vdbg_top.h"
#include "verilated.h"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <deque>
#include <string>
#include <vector>
struct Rng { uint64_t s; uint32_t operator()() { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s >> 16; } uint32_t operator()(uint32_t n) { return (*this)() % n; } };
struct Event { bool trap; uint32_t pc, a, b, addr; bool mem, is_store, priv_m; };               // a: instruction or cause, b: value written to rd
struct Store { uint32_t addr, data, strb; bool operator!=(const Store& o) const { return addr != o.addr || strb != o.strb || data != o.data; } };
struct Chip {
    VerilatedContext ctx; Vdbg_top* t;
    long cycles = 0; uint32_t x[32] = {}; bool record = true;
    std::vector<uint32_t> imem, dmem = std::vector<uint32_t>(4096);
    std::deque<Event> events; std::deque<Store> stores; long n_events = 0, n_stores = 0;      // the deques hold what is not checked yet
    long hit[32][2] = {}; bool old_req = false;
    Chip() { t = new Vdbg_top(&ctx); t->clk = 0; t->rst = 1; t->boot_valid = 0; t->tck = 0; t->tms = 1; t->tdi = 0; t->trst_n = 0; t->uart_rx = 1; t->eval(); }
    ~Chip() { delete t; }
    void tick() {
        t->eval();
        if (t->haltreq && !old_req && !t->rst) hit[t->state][t->mem_pending]++;               // where a halt request finds the core
        old_req = t->haltreq;
        if (!t->rst && record) {
            if (t->store) { stores.push_back({t->st_addr, t->st_data, t->st_strb}); n_stores++;
                if (t->st_addr >> 14 == 0x10000000 >> 14) { uint32_t& m = dmem[(t->st_addr >> 2) & 4095]; for (int b = 0; b < 4; b++) if (t->st_strb >> b & 1) m = (m & ~(255u << 8*b)) | (t->st_data & 255u << 8*b); } }
            if (t->retire || t->trap) { n_events++;
                events.push_back({(bool)t->trap, t->trap ? t->epc : t->pc, t->trap ? t->cause : t->insn, t->retire && t->rd_we ? t->rd_data : 0, t->maddr, (bool)t->st_mem,
                                  t->trap ? (t->cause == 6 || t->cause == 7) : (t->insn & 0x7f) == 0x23, (bool)t->priv_m});
                if (t->retire && t->rd_we) x[t->rd] = t->rd_data; }
        }
        t->clk = 1; t->eval(); t->clk = 0; t->eval(); cycles++;
    }
    void ticks(int n) { while (n-- > 0) tick(); }
    bool load(const char* path) {                                                              // through the boot port, in reset of the core only at the end
        FILE* f = fopen(path, "r"); unsigned ni, nd, w;
        if (!f || fscanf(f, "%u %u", &ni, &nd) != 2) return false;
        ticks(3); t->rst = 0;
        std::vector<uint32_t> d;
        for (unsigned i = 0; i < ni + nd; i++) { if (fscanf(f, "%x", &w) != 1) return false; d.push_back(w); }
        fclose(f);
        // Hold the core with the reset of the bench: the memories take boot writes in its first cycles, before the first fetch completes.
        t->rst = 1; ticks(2); t->rst = 0; record = false; t->boot_valid = 1;
        for (unsigned i = 0; i < ni + nd; i++) { t->boot_addr = i < ni ? 4*i : 0x10000000 + 4*(i - ni); t->boot_wdata = d[i]; t->eval(); int k = 0; while (!t->boot_ready && k++ < 100) tick(); tick(); }
        t->boot_valid = 0; t->rst = 1; ticks(3); t->rst = 0; record = true;
        imem.assign(d.begin(), d.begin() + ni); dmem.assign(4096, 0); for (unsigned i = 0; i < nd; i++) dmem[i] = d[ni + i];
        return true;
    }
};
// JTAG probe. half: clock cycles per half period of TCK; 0: three edges of TCK for one cycle.
struct Probe {
    Chip& c; int half = 2, idle = 4, phase = 0; long busy_seen = 0, dmis = 0; bool broken = false;
    Probe(Chip& chip) : c(chip) { c.t->trst_n = 1; c.t->eval(); for (int i = 0; i < 6; i++) bit(1, 0); bit(0, 0); }
    void wait_half() { if (half) c.ticks(half); else { c.t->eval(); if (++phase % 3 == 0) c.tick(); } }
    int bit(int tms, int tdi) { c.t->tms = tms; c.t->tdi = tdi; c.t->tck = 0; wait_half(); c.t->eval(); int v = c.t->tdo; c.t->tck = 1; wait_half(); c.t->eval(); return v; }
    uint64_t scan(bool ir, uint64_t v, int n) {
        bit(1, 0); if (ir) bit(1, 0); bit(0, 0); bit(0, 0);
        uint64_t out = 0;
        for (int i = 0; i < n; i++) out |= (uint64_t)bit(i == n - 1, v >> i & 1) << i;
        bit(1, 0); bit(0, 0);
        return out;
    }
    int ir = -1;
    uint64_t dr(int reg, uint64_t v, int n) { if (ir != reg) { scan(true, reg, 5); ir = reg; } return scan(false, v, n); }
    uint32_t dmi(int op, int addr, uint32_t data) {                                            // one access with its answer; busy answers are repeated
        dmis++;
        dr(0x11, (uint64_t)addr << 34 | (uint64_t)data << 2 | op, 41);
        for (int k = 0; k < 50; k++) {
            for (int i = 0; i < idle; i++) bit(0, 0);
            uint64_t v = dr(0x11, 0, 41);
            if ((v & 3) == 0) return v >> 2;
            busy_seen++; dr(0x10, 1 << 16, 32); idle += 2;
        }
        broken = true; return 0;
    }
    uint32_t rd(int a) { return dmi(1, a, 0); }
    void wr(int a, uint32_t v) { dmi(2, a, v); }
    int command(uint32_t v) {                                                                  // returns cmderr and clears it
        wr(0x17, v); uint32_t s = 0; int k = 0;
        while ((s = rd(0x16)) & 1 << 12) if (k++ > 200) { broken = true; break; }
        int e = s >> 8 & 7; if (e) wr(0x16, 7 << 8);
        return e;
    }
    int read_x(int r, uint32_t& v) { int e = command(0x00220000 | 0x1000 | r); v = rd(4); return e; }
    int write_x(int r, uint32_t v) { wr(4, v); return command(0x00230000 | 0x1000 | r); }
    int run(std::vector<uint32_t> code) { for (size_t i = 0; i < 4; i++) wr(0x20 + i, i < code.size() ? code[i] : 0x100073); return command(0x00040000); }
    int read_csr(int n, uint32_t& v) { uint32_t s; int e = read_x(8, s); if (!e) e = run({(uint32_t)n << 20 | 2 << 12 | 8 << 7 | 0x73}); uint32_t w = 0; if (!e) e = read_x(8, w); v = w; write_x(8, s); return e; }
    int write_csr(int n, uint32_t v) { uint32_t s; int e = read_x(8, s); write_x(8, v); int f = run({(uint32_t)n << 20 | 8 << 15 | 1 << 12 | 0x73}); write_x(8, s); return e ? e : f; }
    bool wait_status(uint32_t mask, int n = 300) { for (int i = 0; i < n; i++) if ((rd(0x11) & mask) == mask) return true; return false; }
    bool halt() { wr(0x10, 0x80000001); bool ok = wait_status(3 << 8); wr(0x10, 1); return ok; }
    bool resume() { wr(0x10, 0x40000001); bool ok = wait_status(3 << 16); wr(0x10, 1); return ok; }
    bool resume_and_wait_halt() { wr(0x10, 0x40000001); bool ok = wait_status(3 << 16 | 3 << 8, 3000); wr(0x10, 1); return ok; }
    // System bus access: size 0, 1, 2. Returns sberror and clears it.
    int sb_status() { uint32_t s; int k = 0; while ((s = rd(0x38)) & 1 << 21) if (k++ > 200) { broken = true; break; } int e = s >> 12 & 7; if (s & 1 << 22) e = 8; if (e) wr(0x38, 7 << 12 | 1 << 22 | (s & 0x1f8000)); return e; }
    int sb_write(uint32_t a, uint32_t v, int size = 2) { wr(0x38, size << 17); wr(0x39, a); wr(0x3c, v); return sb_status(); }
    int sb_read(uint32_t a, uint32_t& v, int size = 2) { wr(0x38, size << 17 | 1 << 20); wr(0x39, a); int e = sb_status(); v = rd(0x3c); return e; }
};
