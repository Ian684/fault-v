`timescale 1ns/1ps
// Sv32 address translation of the S-mode variant: one TLB for fetch and data, fully associative, pages of 4 KB and 4 MB, and the
// page-table walker, which uses the data port of the core. No ASID (satp.ASID reads 0), the G bit has no effect. A page fault is
// always decided from memory: an entry that does not allow the access leads to a new walk. A = 0, or D = 0 for a store, is a page
// fault (Svade). Page tables must lie in the 256 MB region
// TABLES (0x1xxxxxxx, the data memory); anywhere else the walk ends in an access fault.
module h2t_mmu #(parameter int ENTRIES = 8, parameter logic [5:0] TABLES = 6'h01) (
    input  logic        clk, rst, flush,
    input  logic [31:0] va,                     // stable during ST_TLB and ST_WALK
    input  logic [2:0]  perm,                   // one-hot: load, store, fetch
    input  logic        user, sum, mxr,         // effective mode is U; mstatus.SUM and MXR
    input  logic [21:0] root,
    output logic        hit,                    // in the TLB and allowed
    output logic [33:0] pa,
    input  logic        start, walking,         // ST_TLB without a hit; ST_WALK
    output logic        checking,               // pte_addr goes to the PMP register
    output logic [33:0] pte_addr,
    input  logic        pte_ok,                 // PMP and memory map allow the read, one cycle after `checking`
    output logic        req, rsp_ready,
    input  logic        req_ready, rsp_valid, rsp_err,
    input  logic [31:0] rsp_data,
    output logic        done, page_fault, access_fault
);
    typedef struct packed { logic valid, mega; logic [19:0] vpn; logic [21:0] ppn; logic d, u, x, w, r; } entry_t;
    entry_t tlb [ENTRIES];
    logic [ENTRIES-1:0] match;
    logic [$clog2(ENTRIES)-1:0] at, next;
    function automatic logic allowed(input logic d, u, x, w, r, input logic [2:0] p, input logic is_user, s, m);
        return (is_user ? u : !u || (s && !p[2])) && ((p[0] && (r || (m && x))) || (p[1] && w && d) || (p[2] && x));
    endfunction
    always_comb begin
        at = 0;
        for (int i = ENTRIES - 1; i >= 0; i--) begin
            match[i] = tlb[i].valid && tlb[i].vpn[19:10] == va[31:22] && (tlb[i].mega || tlb[i].vpn[9:0] == va[21:12]);
            if (match[i]) at = ($clog2(ENTRIES))'(i);
        end
    end
    wire entry_t e = tlb[at];
    assign hit = |match && allowed(e.d, e.u, e.x, e.w, e.r, perm, user, sum, mxr);
    assign pa = {e.ppn[21:10], e.mega ? va[21:12] : e.ppn[9:0], va[11:0]};

    typedef enum logic [2:0] {W_ADDR, W_CHECK, W_REQ, W_RSP, W_EVAL} walk_t;
    walk_t w;
    logic level;                                // 1: root table
    logic [21:0] base;
    logic [31:0] pte;
    assign pte_addr = {base, level ? va[31:22] : va[21:12], 2'b00};
    assign checking = walking && w == W_ADDR, req = walking && w == W_REQ, rsp_ready = walking && w == W_RSP;
    wire leaf = pte[1] || pte[3];
    wire bad = !pte[0] || (pte[2] && !pte[1]) || (leaf ? (level && pte[19:10] != 0) || !pte[6] || !allowed(pte[7], pte[4], pte[3], pte[2], pte[1], perm, user, sum, mxr)
                                                      : !level || pte[7] || pte[6] || pte[4]);     // D, A and U of a pointer are reserved
    assign page_fault = walking && w == W_EVAL && bad;
    assign done = walking && w == W_EVAL && !bad && leaf;
    assign access_fault = walking && ((w == W_CHECK && !(pte_ok && pte_addr[33:28] == TABLES)) || (w == W_RSP && rsp_valid && rsp_err));
    always_ff @(posedge clk) begin
        if (start) begin w <= W_ADDR; level <= 1; base <= root; end
        else if (walking) case (w)
            W_ADDR: w <= W_CHECK;
            W_CHECK: w <= W_REQ;
            W_REQ: if (req_ready) w <= W_RSP;
            W_RSP: if (rsp_valid) begin pte <= rsp_data; w <= W_EVAL; end
            default: begin w <= W_ADDR; level <= 0; base <= pte[31:10]; end       // W_EVAL
        endcase
        if (done) begin
            tlb[|match ? at : next] <= '{1'b1, level, va[31:12], pte[31:10], pte[7], pte[4], pte[3], pte[2], pte[1]};
            if (!(|match)) next <= next + 1'b1;
        end
        if (rst || flush) for (int i = 0; i < ENTRIES; i++) tlb[i].valid <= 0;
        if (rst) next <= 0;
    end
endmodule
