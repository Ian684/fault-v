`timescale 1ns/1ps
// Fault-V 2.0 performance counters (E12).
//
// Two counter families, all W bits (default 64), counting only while `en`:
//   class[c]  : MUTUALLY EXCLUSIVE cycle classes (e.g. CPU FSM state groups). Exactly one class bit must be set on
//               every enabled cycle; this is checked in hardware: `cons_err` (sticky) latches if it ever fails.
//               With cons_err == 0, sum(class) == elapsed by construction (conservation).
//   event[e]  : INCLUSIVE event counters (any subset may fire per cycle, e.g. memory requests, MACs issued).
//   elapsed   : enabled cycles.
// Semantics:
//   clear     : synchronous; zeroes all counters, overflow and cons_err (takes priority over counting).
//   overflow  : sticky per counter; set when that counter wraps from all-ones to zero.
//   snapshot  : on `snap`, every counter is copied into a shadow register in the same cycle, so software reads a
//               coherent set across several 32-bit reads (rd_addr selects word: 2*idx = low, 2*idx+1 = high).
// Counter index map: 0 = elapsed, 1..NC = classes, NC+1..NC+NE = events.
module fv2_perf #(
    parameter int NC = 4,
    parameter int NE = 4,
    parameter int W  = 64
) (
    input  logic          clk, rst,
    input  logic          en, clear, snap,
    input  logic [NC-1:0] cls,
    input  logic [NE-1:0] evt,
    input  logic [7:0]    rd_addr,
    output logic [31:0]   rd_data,
    output logic          cons_err,
    output logic [NC+NE:0] overflow
);
    localparam int N = 1 + NC + NE;
    logic [W-1:0] cnt [N];
    logic [W-1:0] shadow [N];
    logic [N-1:0] inc;
    always_comb begin
        inc[0] = en;
        for (int c = 0; c < NC; c++) inc[1 + c] = en && cls[c];
        for (int e = 0; e < NE; e++) inc[1 + NC + e] = en && evt[e];
    end
    wire onehot = (cls != '0) && ((cls & (cls - 1'b1)) == '0);
    always_ff @(posedge clk) begin
        if (rst || clear) begin
            for (int i = 0; i < N; i++) cnt[i] <= '0;
            overflow <= '0;
            cons_err <= 1'b0;
        end else begin
            for (int i = 0; i < N; i++)
                if (inc[i]) begin
                    cnt[i] <= cnt[i] + 1'b1;
                    if (&cnt[i]) overflow[i] <= 1'b1;
                end
            if (en && !onehot) cons_err <= 1'b1;
        end
        if (rst) begin
            for (int i = 0; i < N; i++) shadow[i] <= '0;
        end else if (snap) begin
            for (int i = 0; i < N; i++) shadow[i] <= cnt[i];
        end
    end
    // 32-bit read of the shadow set (W <= 64)
    always_comb begin
        rd_data = '0;
        for (int i = 0; i < N; i++) begin
            if (rd_addr == 8'(2 * i)) rd_data = 32'(shadow[i]);
            if (rd_addr == 8'(2 * i + 1)) rd_data = (W > 32) ? 32'(shadow[i] >> 32) : 32'd0;
        end
    end
endmodule
