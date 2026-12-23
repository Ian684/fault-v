`timescale 1ns/1ps
// CLIC of the H2T-CLIC variant (P9, ADR-0041): Smclic + Smclicshv, tag v0.9 of riscv-fast-interrupt, registers behind
// miselect/mireg/mireg2, all interrupts M-mode (nmbits = 0), ids below 32 as given by IDS, no clicinttrig.
// A line is registered once. Level mode: pending = line after the polarity. Edge mode: pending is set by a rising edge after the
// polarity, cleared by software or by `service`; an edge in the same cycle wins, so it cannot get lost.
module h2t_clic #(parameter logic [31:0] IDS = 32'h01ff_0888, parameter int CTLBITS = 4) (
    input  logic        clk, rst,
    input  logic [31:0] src,
    input  logic [12:0] sel,              // miselect
    output logic        sel_ok,           // miselect names a CLIC register
    output logic [31:0] rd1, rd2,         // mireg, mireg2
    input  logic        we1, we2,
    input  logic [31:0] wdata,
    input  logic        service,          // hardware vectoring or an mnxti write takes interrupt `id`
    output logic        valid, shv,
    output logic [4:0]  id,
    output logic [7:0]  level             // of the highest-ranked pending and enabled interrupt
);
    localparam logic [7:0] ONES = 8'((1 << (8 - CTLBITS)) - 1);   // bits that are not implemented read 1
    logic [31:0] src_q, prev, ip, ie, is_edge, neg, vec;
    logic [7:0] ctl [32];
    logic [3:0] nlbits;
    wire [31:0] x = (src_q ^ neg) & IDS;
    wire [31:0] pend = (is_edge & ip) | (~is_edge & x);
    wire s_int = sel[12:10] == 3'b100;                            // 0x1000 + i: clicintctl / clicintattr of ids 4i .. 4i+3
    wire s_bits = sel[12:7] == 6'b101000;                         // 0x1400 + k: clicintip / clicintie of ids 32k .. 32k+31
    wire s_trig = sel[12:5] == 8'b10100100;                       // 0x1480 + i: clicinttrig, none
    wire s_cfg = sel == 13'h14a0;                                 // mcliccfg
    wire here = s_int && sel[9:3] == 0;
    assign sel_ok = s_int || s_bits || s_trig || s_cfg;
    always_comb begin
        rd1 = 0; rd2 = 0;
        if (here) for (int j = 0; j < 4; j++) if (IDS[{sel[2:0], 2'(j)}]) begin
            rd1[8*j +: 8] = ctl[{sel[2:0], 2'(j)}] | ONES;
            rd2[8*j +: 8] = {5'b11000, neg[{sel[2:0], 2'(j)}], is_edge[{sel[2:0], 2'(j)}], vec[{sel[2:0], 2'(j)}]};
        end
        if (s_bits && sel[6:0] == 0) begin rd1 = pend; rd2 = ie; end
        if (s_cfg) rd1 = {28'b0, nlbits};
    end
    // Highest {level, priority} wins, equal ones: highest id.
    logic [31:1] nv;
    logic [7:0] nc [1:31];
    logic [4:0] ni [1:31];
    for (genvar n = 1; n < 32; n++) begin : g_tree
        logic va, vb; logic [7:0] ca, cb; logic [4:0] ia, ib;     // a: lower ids, b: higher ids
        if (n < 16) begin
            assign va = nv[2*n], vb = nv[2*n+1], ca = nc[2*n], cb = nc[2*n+1], ia = ni[2*n], ib = ni[2*n+1];
        end else begin
            assign va = pend[2*n-32] && ie[2*n-32], vb = pend[2*n-31] && ie[2*n-31], ca = ctl[2*n-32], cb = ctl[2*n-31];
            assign ia = 5'(2*n-32), ib = 5'(2*n-31);
        end
        wire b = vb && (!va || cb >= ca);
        assign nv[n] = va || vb, nc[n] = b ? cb : ca, ni[n] = b ? ib : ia;
    end
    assign valid = nv[1], id = ni[1], shv = vec[ni[1]];
    assign level = nc[1] | ONES | 8'(9'hff >> nlbits);
    always_ff @(posedge clk) begin
        if (rst) begin
            src_q <= 0; prev <= 0; ip <= 0; ie <= 0; is_edge <= 0; neg <= 0; vec <= 0; nlbits <= 0;
            for (int i = 0; i < 32; i++) ctl[i] <= 0;
        end else begin
            src_q <= src; prev <= x;
            for (int i = 0; i < 32; i++) if (IDS[i]) begin
                if (!is_edge[i]) ip[i] <= x[i];
                else if (x[i] && !prev[i]) ip[i] <= 1;
                else if (we1 && s_bits && sel[6:0] == 0) ip[i] <= wdata[i];
                else if (service && id == 5'(i)) ip[i] <= 0;
                if (we2 && s_bits && sel[6:0] == 0) ie[i] <= wdata[i];
                if (here && sel[2:0] == 3'(i / 4)) begin
                    if (we1) ctl[i] <= wdata[8*(i%4) +: 8] & ~ONES;
                    if (we2) begin vec[i] <= wdata[8*(i%4)]; is_edge[i] <= wdata[8*(i%4)+1]; neg[i] <= wdata[8*(i%4)+2]; end
                end
            end
            if (we1 && s_cfg && wdata[3:0] <= 8) nlbits <= wdata[3:0];
        end
    end
endmodule
