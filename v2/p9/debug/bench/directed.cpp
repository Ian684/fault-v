// Directed tests of the debug module, the JTAG port and debug mode: directed <image>. One JSON line per test, exit code 1 if one fails.
#include "chip.h"
#include <functional>
static int failed = 0;
static const char* image_path;
struct T { Chip c; Probe* p; std::string bad; void is(const char* what, uint64_t got, uint64_t want) { if (got != want) { char s[160]; snprintf(s, sizeof s, "%s %llx, expected %llx; ", what, (unsigned long long)got, (unsigned long long)want); bad += s; } }
    uint32_t x(int r) { uint32_t v = 0xdead; p->read_x(r, v); return v; } uint32_t csr(int n) { uint32_t v = 0xdead; p->read_csr(n, v); return v; }
    void go(uint32_t pc) { p->write_csr(0x7b1, pc); is("resume", p->resume(), 1); } };
static void test(const char* name, std::function<void(T&)> f, bool halted = true) {
    T t; t.c.load(image_path); t.p = new Probe(t.c); t.p->wr(0x10, 1); t.c.ticks(300);
    if (halted) t.is("halt", t.p->halt(), 1);
    f(t); if (t.p->broken) t.bad += "transport stuck";
    printf("{\"test\": \"%s\", \"pass\": %s, \"error\": \"%s\"}\n", name, t.bad.empty() ? "true" : "false", t.bad.c_str()); failed += !t.bad.empty(); delete t.p;
}
int main(int argc, char** argv) {
    if (argc < 2) return 2;
    image_path = argv[1];
    test("jtag_registers", [](T& t) {
        Probe& p = *t.p;
        t.is("idcode", p.dr(1, 0, 32), 0x1fa57001); t.is("dtmcs", p.dr(0x10, 0, 32), 0x1071);
        t.is("bypass delays by one bit", p.dr(0x1f, 0x2d, 7) & 0x7f, 0x5a);
        t.is("instruction register capture", p.scan(true, 1, 5), 1);
        for (int i = 0; i < 5; i++) p.bit(1, 0);
        p.bit(0, 0); p.ir = 1; t.is("idcode after test-logic-reset", p.scan(false, 0, 32), 0x1fa57001);
    }, false);
    test("dmi_too_fast", [](T& t) {                                                            // a second request at once: busy, sticky, cleared by dmireset
        Probe& p = *t.p; p.half = 0; uint64_t v = 0; bool seen = false;
        for (int i = 0; i < 40 && !seen; i++) { p.dr(0x11, (uint64_t)0x11 << 34 | 1, 41); v = p.dr(0x11, (uint64_t)0x04 << 34 | 0x55ull << 2 | 2, 41); seen = (v & 3) == 3; t.c.ticks(i % 7); }
        t.is("busy answer", seen, 1); t.c.ticks(200); t.is("sticky", p.dr(0x11, 0, 41) & 3, 3); t.is("dmistat", p.dr(0x10, 0, 32) >> 10 & 3, 3);
        p.dr(0x10, 1 << 16, 32); t.is("cleared", p.dr(0x10, 0, 32) >> 10 & 3, 0); p.half = 2; t.is("works again", p.rd(0x11) & 15, 2);
    });
    test("status_fields", [](T& t) {
        Probe& p = *t.p; t.is("running", p.rd(0x11), 0x4c0ca2 | 0); t.is("hartinfo", p.rd(0x12), 0x1017b4); t.is("abstractcs", p.rd(0x16), 0x04000001); t.is("sbcs", p.rd(0x38), 0x20040407);
        p.wr(0x10, 1 << 28 | 1); t.is("havereset cleared", p.rd(0x11), 0x400ca2); p.halt(); t.is("halted", p.rd(0x11), 0x4003a2); t.is("haltsum0", p.rd(0x40), 1);
        p.wr(0x10, 0x03ffffc1); t.is("one hart", p.rd(0x10), 1); p.wr(0x10, 0); t.is("inactive", p.rd(0x10), 0); p.wr(4, 5); t.is("no write while inactive", p.rd(4), 0);
        p.wr(0x10, 1); p.resume(); t.is("resumeack", p.rd(0x11), 0x430ca2);
    }, false);
    test("halt_on_reset", [](T& t) {
        Probe& p = *t.p; t.is("counter runs", t.x(5) > 3, 1); p.wr(0x10, 9); p.wr(0x10, 3); t.is("in reset", p.rd(0x11) >> 8 & 0x3f, 0x30 & 0x30); p.wr(0x10, 1); t.is("halted", p.wait_status(3 << 8), 1);
        t.is("havereset", p.rd(0x11) >> 18 & 3, 3); t.is("dpc", t.csr(0x7b1), 0); t.is("cause", t.csr(0x7b0) >> 6 & 7, 5); t.is("nothing ran", t.x(5), 0);
        p.wr(0x10, 5); p.wr(0x10, 3); p.wr(0x10, 1); t.c.ticks(200); t.is("runs after clearresethaltreq", p.rd(0x11) >> 8 & 15, 12);
        uint32_t v = 0; t.is("memory kept", p.sb_read(0x10000004, v), 0); t.is("word", v, 0x1001);
    });
    test("halt_state_of_h2t", [](T& t) {
        Probe& p = *t.p; t.go(0x200); t.c.ticks(500); t.is("halted output", t.c.t->halted, 1); t.is("running for the debugger", p.rd(0x11) >> 8 & 3, 0);
        t.is("halt", p.halt(), 1); t.is("dpc", t.csr(0x7b1), 0x208); t.is("x6", t.x(6), 77); t.is("cause", t.csr(0x7b0) >> 6 & 7, 3);
        p.resume(); t.c.ticks(300); t.is("halts at the same place", t.c.t->halted, 1); p.halt(); t.is("dpc again", t.csr(0x7b1), 0x208);
        t.go(0x20c); t.c.ticks(300); p.halt(); t.is("went on", t.x(6), 78); t.is("counts", t.x(5) > 0, 1); t.is("no trap", t.x(9), 0);
        t.go(0x200); t.c.ticks(500); p.halt(); p.write_csr(0x7b0, 0x8003); p.resume_and_wait_halt(); t.is("ebreakm in halt mode", t.csr(0x7b0) >> 6 & 7, 1); t.is("dpc ebreak", t.csr(0x7b1), 0x208);
    });
    test("command_errors", [](T& t) {
        Probe& p = *t.p; t.is("size 3", p.command(0x00331008), 2); t.is("CSR by abstract command", p.command(0x00220300), 2); t.is("postincrement", p.command(0x002a1008), 2); t.is("type 2", p.command(0x02000000), 2);
        p.wr(0x20, 0xffffffff); t.is("illegal instruction", p.command(0x00040000), 3); p.wr(0x20, 0x00000073); t.is("ecall", p.command(0x00040000), 3);
        p.wr(0x17, 0x00331008); t.is("sticky", p.rd(0x16) >> 8 & 7, 2); p.wr(4, 0x1234); p.wr(0x17, 0x00231005); t.is("not run after an error", p.rd(0x16) >> 8 & 7, 2); p.wr(0x16, 0x700); t.is("x5 unchanged", t.x(5) != 0x1234, 1);
        p.write_x(8, 200); p.wr(0x20, 0xfff40413); p.wr(0x21, 0xfe041ee3); p.wr(0x22, 0x100073); p.half = 1; p.wr(0x17, 0x00040000); p.wr(0x20, 0); uint32_t s = p.rd(0x16);
        t.is("busy", s >> 12 & 1, 1); t.is("cmderr busy", s >> 8 & 7, 1); p.half = 3; int k = 0; while (p.rd(0x16) & 1 << 12 && k++ < 400) ; p.wr(0x16, 0x700); t.is("loop in the program buffer", t.x(8), 0); t.is("progbuf kept", p.rd(0x20), 0xfff40413);
        p.resume(); t.is("running", p.command(0x00221005), 4);
    });
    test("autoexec", [](T& t) {
        Probe& p = *t.p; p.write_x(8, 0x10000000); p.write_x(9, 0); p.wr(0x20, 0x00042483); p.wr(0x21, 0x00440413); p.wr(0x22, 0x100073);                             // lw s1,0(s0); addi s0,s0,4
        p.wr(0x17, 0x00240000 | 0x20000 | 0x1009); while (p.rd(0x16) & 1 << 12) ; p.wr(0x18, 1); p.rd(4);
        for (int i = 0; i < 20; i++) { uint32_t v = p.rd(4); t.is("word", v, 0x1000 + i); }
        p.wr(0x18, 0); t.is("no error", p.rd(0x16) >> 8 & 7, 0);
    });
    test("system_bus", [](T& t) {
        Probe& p = *t.p; uint32_t v;
        t.is("misaligned word", p.sb_read(0x10000002, v), 3); t.is("misaligned half", p.sb_read(0x10000001, v, 1), 3); t.is("size 8", p.sb_read(0x10000000, v, 3), 4); t.is("size 16", p.sb_read(0x10000000, v, 4), 4);
        t.is("nothing there", p.sb_read(0x50000000, v), 2); t.is("byte of a device", p.sb_read(0x02000000, v, 0), 2); t.is("device register", p.sb_write(0x20000100, 0), 0);
        for (uint32_t base : {0x10002000u, 0x00002000u, 0x10010100u}) for (int size = 0; size < 3; size++) {
            uint32_t n = 24, m = size == 2 ? ~0u : (1u << (8 << size)) - 1; p.wr(0x38, size << 17 | 1 << 16); p.wr(0x39, base);
            for (uint32_t i = 0; i < n; i++) { p.wr(0x3c, 0x89abcdef * (i + 1 + size)); while (p.rd(0x38) & 1 << 21) ; } t.is("address after writes", p.rd(0x39), base + (n << size));
            p.wr(0x38, size << 17 | 1 << 16 | 1 << 20 | 1 << 15); p.wr(0x39, base); for (uint32_t i = 0; i < n; i++) { while (p.rd(0x38) & 1 << 21) ; t.is("read back", p.rd(0x3c) & m, 0x89abcdef * (i + 1 + size) & m); }                 // the other bits may be anything
            t.is("no error", p.sb_status(), 0); }
        t.is("error is sticky", (p.wr(0x38, 2 << 17 | 1 << 20), p.wr(0x39, 0x50000000), p.wr(0x39, 0x10000000), p.rd(0x38) >> 12 & 7), 2);
    });
    test("step_and_interrupts", [](T& t) {                                                     // msip pending and enabled
        Probe& p = *t.p; p.write_csr(0x304, 8); p.write_csr(0x300, 8); p.sb_write(0x02000000, 1); p.write_csr(0x7b1, 0x400); p.write_csr(0x7b0, 7);
        for (int i = 1; i < 5; i++) { p.resume_and_wait_halt(); t.is("dpc, stepie 0", t.csr(0x7b1), 0x400 + 4*i); } t.is("x13", t.x(13), 4); t.is("no trap", t.x(9), 0);
        p.write_csr(0x7b0, 0x807); p.resume_and_wait_halt(); t.is("dpc, stepie 1", t.csr(0x7b1), 0x40); t.is("cause", t.csr(0x7b0) >> 6 & 7, 4); t.is("mepc", t.csr(0x341), 0x410); t.is("handler not started", t.x(9), 0);
        p.write_csr(0x7b0, 3); p.resume(); t.c.ticks(500); p.halt(); t.is("handled", t.x(9), 1); t.is("mcause", t.x(10), 0x80000003); t.is("x13", t.x(13), 16);
    });
    test("step_over_exception", [](T& t) { Probe& p = *t.p; p.write_csr(0x7b1, 0x500); p.write_csr(0x7b0, 7); p.resume_and_wait_halt(); t.is("dpc", t.csr(0x7b1), 0x40); t.is("mcause", t.csr(0x342), 2); t.is("mepc", t.csr(0x341), 0x500); });
    test("debug_registers_outside", [](T& t) { Probe& p = *t.p; t.go(0x500); t.c.ticks(800); p.halt(); t.is("four illegal instructions", t.x(9), 4); t.is("mcause", t.x(10), 2); t.is("mepc", t.x(11), 0x50c); t.is("x14", t.x(14), 0); });
    test("user_mode", [](T& t) {
        Probe& p = *t.p; t.go(0x300); t.c.ticks(500); p.halt(); t.is("prv", t.csr(0x7b0) & 3, 0); t.is("dpc", t.csr(0x7b1) & ~4u, 0x340); t.is("machine CSR readable", t.csr(0x305), 0x40);
        p.write_csr(0x7b0, 0x8000); t.go(0x360); t.c.ticks(300); t.is("ebreakm does not hold in U-mode", t.x(0) | (p.rd(0x11) >> 8 & 3), 0); p.halt(); t.is("exception", t.x(9), 1); t.is("mcause", t.x(10), 3);
        p.write_csr(0x7b0, 0x1000); p.write_csr(0x7b1, 0x360); p.resume_and_wait_halt(); t.is("ebreaku", t.csr(0x7b0) & 0x1c3, 0x40); t.is("dpc ebreak", t.csr(0x7b1), 0x360);
        p.write_csr(0x7b0, 3); p.write_csr(0x7b1, 0x500); p.resume(); t.c.ticks(100); p.halt(); t.is("resumed in M-mode", t.csr(0x7b0) & 3, 3);
        p.write_csr(0x300, 0x20000); t.is("MPRV set", t.csr(0x300) >> 17 & 1, 1); p.write_csr(0x7b0, 0); t.go(0x340); t.c.ticks(50); p.halt(); t.is("MPRV cleared on the way to U-mode", t.csr(0x300) >> 17 & 1, 0);
    });
    test("mprv_in_debug_mode", [](T& t) {                                                      // dcsr.mprven = 0: loads of the program buffer are M-mode loads
        Probe& p = *t.p; p.write_csr(0x3a0, 0); p.write_csr(0x300, 0x20000); p.write_x(8, 0x10000004); t.is("load", p.run({0x00042403}), 0); t.is("value", t.x(8), 0x1001);
        t.go(0x100); t.c.ticks(50); p.halt(); t.is("still set", t.csr(0x300) >> 17 & 1, 1); });
    test("sleep", [](T& t) {
        Probe& p = *t.p; t.go(0x600); t.c.ticks(3000); t.is("sleeps", t.c.t->state, 1); long c = t.c.n_events; t.c.ticks(1000); t.is("no instruction", t.c.n_events, c); t.is("halt", p.halt(), 1); t.is("dpc", t.csr(0x7b1), 0x604); t.is("x15", t.x(15), 0);
        p.write_csr(0x7b1, 0x600); p.write_csr(0x7b0, 7); t.is("step over wfi", p.resume_and_wait_halt(), 1); t.is("dpc", t.csr(0x7b1), 0x604); });
    test("counters_stop", [](T& t) { uint32_t a = t.csr(0xb00), b = t.csr(0xb02); t.c.ticks(5000); t.is("mcycle", t.csr(0xb00), a); t.is("minstret", t.csr(0xb02), b);
        t.p->write_csr(0x7b0, 7); t.p->resume_and_wait_halt(); t.is("one instruction", t.csr(0xb02), b + 1); });
    test("trigger_registers", [](T& t) {
        Probe& p = *t.p; p.write_csr(0x7a0, 1); t.is("tselect", t.csr(0x7a0), 1); p.write_csr(0x7a0, 2); t.is("two triggers", t.csr(0x7a0), 0); t.is("tinfo", t.csr(0x7a4), 4); t.is("tdata1", t.csr(0x7a1), 0x28001000);
        p.write_csr(0x7a1, 0x2800104c); t.is("tdata1 written", t.csr(0x7a1), 0x2800104c); p.write_csr(0x7a1, 0x280010cc); t.is("match other than equal: off", t.csr(0x7a1), 0x28001000);
        p.write_csr(0x7a2, 0x100); p.write_csr(0x7a1, 0x2800100c); t.is("user only: no halt in M-mode", (p.resume(), t.c.ticks(100), p.rd(0x11) >> 8 & 3), 0); p.halt(); p.write_csr(0x7a1, 0x28001044);
        t.is("halt", p.resume_and_wait_halt(), 1); t.is("dpc", t.csr(0x7b1), 0x100); t.is("cause", t.csr(0x7b0) >> 6 & 7, 2); });
    test("trigger_on_a_byte", [](T& t) {
        Probe& p = *t.p; p.write_x(2, 0x10000004); p.write_csr(0x7a1, 0x28001041); p.write_csr(0x7a2, 0x10000005); p.write_csr(0x7b1, 0x720);
        t.is("halt", p.resume_and_wait_halt(), 1); t.is("dpc", t.csr(0x7b1), 0x724); t.is("first load done, second not", t.x(1), 1); });
    test("step_onto_a_trigger", [](T& t) {                                                     // two reasons at once: the trigger has priority
        Probe& p = *t.p; p.write_csr(0x7a1, 0x28001044); p.write_csr(0x7a2, 0x404); p.write_csr(0x7b1, 0x400); p.write_csr(0x7b0, 7);
        t.is("halt", p.resume_and_wait_halt(), 1); t.is("dpc", t.csr(0x7b1), 0x404); t.is("cause", t.csr(0x7b0) >> 6 & 7, 2); });
    test("bus_and_refused_stores", [](T& t) {                                                  // the bus access must not hide the check of a store
        Probe& p = *t.p; uint32_t v; p.write_x(2, 0x0c001000); t.go(0x740); p.half = 1; p.idle = 1;
        for (int i = 0; i < 300; i++) { t.is("read", p.sb_read(0x10000004, v), 0); t.is("word", v, 0x1001); t.c.ticks(i % 5); }
        p.halt(); uint32_t traps = t.x(9), stores = t.x(13);
        t.is("enough stores", stores > 1000, 1); t.is("every store refused", traps - stores <= 1, 1); });
    test("program_cannot_change_triggers", [](T& t) {
        Probe& p = *t.p; p.write_csr(0x7a1, 0x28001044); p.write_csr(0x7a2, 0x108); p.sb_write(0x700, 0x7a101073); p.sb_write(0x704, 0x7a201073); p.sb_write(0x708, 0x100006f | 0); p.sb_write(0x708, 0x9f9ff06f);
        t.go(0x700); t.c.ticks(100); p.halt(); t.is("tdata1", t.csr(0x7a1), 0x28001044); t.is("tdata2", t.csr(0x7a2), 0x108); });
    test("write_program", [](T& t) {                                                           // new instructions through the bus, then run them
        Probe& p = *t.p; p.sb_write(0x700, 0x02a00793); p.sb_write(0x704, 0x00100073); p.write_csr(0x7b0, 0x8003); p.write_csr(0x7b1, 0x700); t.is("halt", p.resume_and_wait_halt(), 1); t.is("x15", t.x(15), 42); t.is("dpc", t.csr(0x7b1), 0x704); });
    return failed != 0;
}
