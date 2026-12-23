// Rehearsal of the board run on the PC: rd and wr of stream_host.c as AXI4-Lite accesses to the RTL of the board payload (fv2_board_impl) in Verilator.
// About the latency of the real bus: 12 clocks per access.
#include "Vfv2_board_impl.h"
static Vfv2_board_impl *t;
static void tick(int n) { while (n--) { t->clk = 0; t->eval(); t->clk = 1; t->eval(); } }
extern "C" {
int map_regs(void) {
    if (t) return 0;
    t = new Vfv2_board_impl;
    t->s_axi_wstrb = 15; t->s_axi_bready = 1; t->s_axi_rready = 1;
    tick(20); t->resetn = 1; tick(5);
    return 0;
}
void wr(uint32_t a, uint32_t v) {
    t->s_axi_awaddr = a; t->s_axi_wdata = v; t->s_axi_awvalid = t->s_axi_wvalid = 1; tick(1);
    t->s_axi_awvalid = t->s_axi_wvalid = 0; tick(11);
}
uint32_t rd(uint32_t a) {
    t->s_axi_araddr = a; t->s_axi_arvalid = 1; tick(1);
    uint32_t v = t->s_axi_rdata;
    t->s_axi_arvalid = 0; tick(11);
    return v;
}
}
