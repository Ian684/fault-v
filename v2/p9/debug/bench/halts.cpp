// Precise halts: halts <image> <seed> <operations>. Chip a is debugged over JTAG, chip b runs the same program undisturbed.
// Every instruction, exception, interrupt and store of a must be the one of b; at each halt dpc, dcsr, registers and memory must be
// those between two instructions. Prints one JSON line; exit code 1 on the first difference.
#include "chip.h"
static Chip *A, *B; static long checked = 0, checked_stores = 0; static std::vector<Event> ahead; static long ahead_base = 0;
static std::string why;
static bool fail(const std::string& s) { if (why.empty()) { char b[200]; snprintf(b, sizeof b, "%s at event %ld cycle %ld", s.c_str(), checked, A->cycles); why = b; } return false; }
static const Event& reference(long i) {                                                       // event i of the undisturbed chip
    while (B->n_events <= i) { long c = B->cycles; while (B->events.empty()) { B->tick(); if (B->cycles - c > 5000) { fail("reference stopped"); static Event e; return e; } } ahead.push_back(B->events.front()); B->events.pop_front(); }
    while (ahead_base + (long)ahead.size() <= i) { ahead.push_back(B->events.front()); B->events.pop_front(); }
    if (checked - ahead_base > 4096) { ahead.erase(ahead.begin(), ahead.begin() + (checked - ahead_base - 16)); ahead_base = checked - 16; }
    return ahead[i - ahead_base];
}
static bool check() {                                                                         // everything a did since the last call
    while (!A->events.empty()) {
        Event e = A->events.front(); A->events.pop_front();
        const Event& r = reference(checked);
        bool time = !e.trap && (e.a >> 7 & 31) == 31 && (e.a & 0x7f) != 0x23 && (e.a & 0x7f) != 0x63;      // x31 holds times
        if (e.trap != r.trap || e.pc != r.pc || e.a != r.a || (!time && e.b != r.b) || e.priv_m != r.priv_m) {
            char s[200]; snprintf(s, sizeof s, "event differs: %d %08x %08x %08x, expected %d %08x %08x %08x", e.trap, e.pc, e.a, e.b, r.trap, r.pc, r.a, r.b); return fail(s); }
        checked++;
    }
    while (!A->stores.empty() && !B->stores.empty()) {
        Store s = A->stores.front(), r = B->stores.front(); A->stores.pop_front(); B->stores.pop_front();
        if (s.addr == 0x02004000) r.data = s.data;
        if (s != r) return fail("store differs");
        checked_stores++;
    }
    return why.empty();
}
int main(int argc, char** argv) {
    Rng r{strtoull(argv[2], 0, 0) * 0x9e3779b97f4a7c15ull | 1}; long n = atol(argv[3]);
    A = new Chip; B = new Chip;
    if (!A->load(argv[1]) || !B->load(argv[1])) return 2;
    Probe p(*A); const int halves[] = {1, 2, 2, 3, 5, 0};
    p.wr(0x10, 1);
    long halts = 0, steps = 0, triggers = 0, ebreaks = 0, regs = 0, sbs = 0, edits = 0, user = 0;
    A->ticks(200);
    for (long i = 0; i < n && why.empty(); i++) {
        p.half = halves[r(6)]; p.idle = 1 + r(6);
        A->ticks(r(4) ? r(60) : r(1500));
        if (r(3) == 0) {                                                                       // memory while the core runs: a part that the program does not use
            uint32_t base = r(2) ? 0x10003000 : 0x00003f00, off = r(64) * 4, v = r(), w = 0, size = r(3), sh = size == 2 ? 0 : size ? r(2) * 2 : r(4), m = size == 2 ? ~0u : size ? 0xffff : 0xff;
            if (p.sb_write(base + off, 0x01020304) || p.sb_write(base + off + sh, v, size) || p.sb_read(base + off + sh, w, size)) fail("system bus error");
            if ((w & m) != (v & m)) fail("system bus value while running");
            uint32_t want = (0x01020304 & ~(m << 8*sh)) | (v & m) << 8*sh; if (p.sb_read(base + off, w) || w != want) fail("system bus byte lanes");
            uint32_t k = r(A->imem.size()); if (p.sb_read(4*k, w) || w != A->imem[k]) fail("instruction memory read while running");
            sbs++;
        }
        int kind = r(10); uint32_t cause = 3, v = 0; long stop = -1;
        if (!p.halt()) { fail("no halt"); break; }
        long here = A->n_events; if (!check()) break;
        for (int k = 0; ; k++) {                                                               // halted: look, change and restore, go on
            halts++;
            if (A->n_events != here || !A->stores.empty()) { check(); if (A->n_events != here) { fail("instruction while halted"); break; } }
            const Event next = reference(here);
            uint32_t dcsr; if (p.read_csr(0x7b0, dcsr) || p.read_csr(0x7b1, v)) { fail("dcsr or dpc not readable"); break; }
            if (v != next.pc) { char s[99]; snprintf(s, sizeof s, "dpc %08x, expected %08x", v, next.pc); fail(s); break; }
            if ((dcsr >> 6 & 7) != cause) { char s[99]; snprintf(s, sizeof s, "dcsr.cause %u, expected %u", dcsr >> 6 & 7, cause); fail(s); break; }
            bool m = next.priv_m; if ((dcsr & 3) != (m ? 3u : 0u)) { fail("dcsr.prv"); break; }
            user += !m;
            bool all = r(6) == 0;
            for (int j = 1; j < 32; j++) if (all || r(12) == 0) { if (p.read_x(j, v) || v != A->x[j]) { char s[99]; snprintf(s, sizeof s, "x%d %08x, expected %08x", j, v, A->x[j]); fail(s); break; } regs++; }
            if (r(3) == 0) { int j = 1 + r(31); uint32_t w = r(), g; if (p.write_x(j, w) || p.read_x(j, g) || g != w || p.write_x(j, A->x[j])) fail("register write"); edits++; }
            if (r(3) == 0) { uint32_t a = r(256); if (p.sb_read(0x10000000 + 4*a, v) || v != A->dmem[a]) fail("data memory at a halt"); sbs++; }
            if (r(4) == 0) {                                                                   // load through the program buffer: s0 = x8 holds the address
                uint32_t a = r(256); if (p.write_x(8, 0x10000000 + 4*a) || p.run({0x00042403}) || p.read_x(8, v) || v != A->dmem[a] || p.write_x(8, A->x[8])) fail("load by program buffer"); edits++; }
            if (r(20) == 0) {                                                                  // an exception in the program buffer changes no CSR of the program
                uint32_t s[4] = {A->t->mepc, A->t->mcause, A->t->mtval, A->t->mstatus};
                if (p.write_x(8, 0x50000000) || p.run({0x00042403}) != 3 || p.write_x(8, A->x[8])) fail("exception in the program buffer");
                if (s[0] != A->t->mepc || s[1] != A->t->mcause || s[2] != A->t->mtval || s[3] != A->t->mstatus) fail("CSR changed by the program buffer"); }
            if (!why.empty()) break;
            const uint32_t base_dcsr = 0x800;                                                  // stepie: interrupts stay where they are
            if (kind < 4 && k < 1 + (int)r(6)) {                                               // single steps
                if (p.write_csr(0x7b0, base_dcsr | 4 | (dcsr & 3)) || !p.resume_and_wait_halt()) { fail("no halt after a step"); break; }
                if (A->n_events != here + 1) { char s[99]; snprintf(s, sizeof s, "a step ran %ld instructions", A->n_events - here); fail(s); break; }
                steps++; here++; cause = 4; if (!check()) break;
                p.write_csr(0x7b0, base_dcsr | (reference(here).priv_m ? 3 : 0));
                continue;
            }
            if (kind >= 4 && kind < 7 && k == 0) {                                             // a trigger on something that will come
                long j = here + r(300); Event e = reference(j); int want = r(3), sel = r(2); uint32_t mode, at;
                if (want == 0 || !e.mem) { mode = 4; at = e.pc; } else { mode = e.is_store ? 2 : 1; at = e.addr; }
                if (want == 2 && e.mem) mode = 3;
                for (stop = here; ; stop++) { Event q = reference(stop); if (mode == 4 ? q.pc == at : q.mem && q.addr == at && (mode == 3 || (mode == 2) == q.is_store)) break; }
                if (p.write_csr(0x7a0, sel) || p.write_csr(0x7a1, 0x28001040 | 8 | mode) || p.write_csr(0x7a2, at)) { fail("trigger setup"); break; }
                if (!p.resume_and_wait_halt()) { fail("no halt by a trigger"); break; }
                if (A->n_events != stop) { char s[120]; snprintf(s, sizeof s, "trigger stopped after %ld instructions, expected %ld (mode %u)", A->n_events - here, stop - here, mode); fail(s); break; }
                if (p.write_csr(0x7a1, 0)) { fail("trigger off"); break; }
                triggers++; here = stop; cause = 2; if (!check()) break;
                continue;
            }
            if (kind == 7 && k == 0) {                                                         // ebreak enters debug mode
                for (stop = here; stop < here + 3000; stop++) { Event q = reference(stop); if (q.trap && q.a == 3) break; }
                if (stop == here + 3000) break;
                if (p.write_csr(0x7b0, 0x9800 | (dcsr & 3)) || !p.resume_and_wait_halt()) { fail("no halt by ebreak"); break; }
                if (A->n_events != stop) { fail("ebreak stopped elsewhere"); break; }
                ebreaks++; here = stop; cause = 1; if (!check()) break;
                p.write_csr(0x7b0, base_dcsr | (reference(here).priv_m ? 3 : 0));
                continue;
            }
            break;
        }
        if (!why.empty()) break;
        if (kind < 4) p.write_csr(0x7b0, 0x800 | (reference(here).priv_m ? 3 : 0));
        if (!p.resume()) fail("no resume");
        if (p.broken) fail("transport stuck");
    }
    A->ticks(3000); check();
    static const char* names[] = {"FETCH","DECODE","ALU_EXEC","ALU_WB","ADDR_EXEC","MEM_CHECK","LOAD_WAIT","LOAD_WB","STORE_WAIT","BR_EXEC","BR_COMMIT","JUMP_EXEC","JUMP_COMMIT","FENCE_COMMIT","HALTED","CUSTOM_START","CUSTOM_WAIT","CUSTOM_COMMIT","CUSTOM_ACC_READ","MUL_A","MUL_B","MUL_C"};
    printf("{\"operations\": %ld, \"halts\": %ld, \"steps\": %ld, \"triggers\": %ld, \"ebreaks\": %ld, \"halts_in_u_mode\": %ld, \"registers_read\": %ld, \"edits\": %ld, \"bus\": %ld, \"dmi\": %ld, \"busy\": %ld, \"cycles\": %ld, \"events\": %ld, \"stores\": %ld, \"states\": {",
           n, halts, steps, triggers, ebreaks, user, regs, edits, sbs, p.dmis, p.busy_seen, A->cycles, checked, checked_stores);
    bool first = true; for (int s = 0; s < 22; s++) for (int m = 0; m < 2; m++) if (A->hit[s][m]) { printf("%s\"%s%s\": %ld", first ? "" : ", ", names[s], m ? "+pending" : "", A->hit[s][m]); first = false; }
    printf("}, \"error\": \"%s\"}\n", why.c_str());
    return !why.empty();
}
