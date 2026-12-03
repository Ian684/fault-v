`timescale 1ns/1ps
// Fault-V 2.0 Alt-1 G0 microprototype: descriptor-driven decoupled DOT4 engine.
//
// One descriptor computes M outputs, each the signed INT8 dot product of G 32-bit words:
//   out[m] = bias + sum_{i<G} dot4( A[a_base + m*a_stride + i], B[b_base + m*b_stride + i] )
// and writes out[m] (raw int32) to dst_base + m. With a_stride = weight-row pitch and b_stride = input-window
// pitch this covers Conv1D (one descriptor per output channel group) and Dense rows.
//
// Memory interface (word addresses): stream A on read port RA, stream B on read port RB, results on write port W.
// Each read returns data exactly one cycle after the request (synchronous SRAM), which lets the engine issue one
// A/B word pair per cycle with no handshake bubbles. The memory wrapper decides which physical macro port serves
// each stream (see tb: A -> port0 of its bank, B -> port1 (read-only) of its bank, W -> port0 when free).
// Accumulation is exact: G <= 1024 groups -> |sum| <= 1024*4*128*128 = 2^26 < 2^31.
module fv2_dot_engine #(
    parameter int AW = 12,
    parameter bit DUAL = 1   // 1: A and B read in the same cycle (two ports, M2); 0: one port, A then B (M1)
) (
    input  logic          clk, rst,
    // descriptor
    input  logic          start,
    input  logic [AW-1:0] a_base, b_base, dst_base,
    input  logic [AW-1:0] a_stride, b_stride,
    input  logic [10:0]   groups,     // G, 1..1024
    input  logic [10:0]   outputs,    // M, 1..1024
    input  logic [31:0]   bias,
    output logic          busy, done,
    output logic          accept,     // start accepted this cycle (never while the previous job's done is pending)
    // memory ports
    output logic          ra_en, rb_en,
    output logic [AW-1:0] ra_addr, rb_addr,
    input  logic [31:0]   ra_data, rb_data,
    output logic          w_valid,
    input  logic          w_ready,
    output logic [AW-1:0] w_addr,
    output logic [31:0]   w_data,
    // counters (for utilization accounting)
    output logic [31:0]   cnt_busy, cnt_issue, cnt_stall_wq,
    // verification visibility (no functional use)
    output logic [2:0]    dbg_q_count, dbg_inflight
);
    // ---------------- issue stage ----------------
    logic [10:0] m, i;
    logic [AW-1:0] a_row, b_row;
    logic issuing;
    // result queue (depth 4) between accumulator and write port
    logic [31:0] q_data [4];
    logic [AW-1:0] q_addr [4];
    logic [2:0] q_count;
    logic [1:0] q_head, q_tail;
    // in-flight outputs that will still need a queue slot: conservative stall if queue could overflow
    logic [2:0] inflight_outputs;
    wire q_full_soon = (q_count + inflight_outputs) >= 3'd4;
    logic phase;                 // M1 only: 0 = issue A read, 1 = issue B read of the same group
    logic [31:0] a_hold;         // M1 only: A word held until its B word arrives
    wire grp_issue;              // the group's last read is issued this cycle (counters advance)
    generate if (DUAL) begin : g_dual
        assign ra_en = issuing && !q_full_soon;
        assign rb_en = ra_en;
        assign grp_issue = ra_en;
    end else begin : g_single
        assign ra_en = issuing && !q_full_soon && !phase;
        assign rb_en = issuing && phase;
        assign grp_issue = rb_en;
    end endgenerate
    assign ra_addr = a_row + AW'(i);
    assign rb_addr = b_row + AW'(i);
    wire last_i = (i == groups - 1);
    wire last_m = (m == outputs - 1);

    // ---------------- pipeline: s1 = memory data, s2 = products, s3 = pair sums ----------------
    logic v1, l1; logic [AW-1:0] d1;   // valid, last-of-output, dst address
    logic v2, l2; logic [AW-1:0] d2;
    logic v3, l3; logic [AW-1:0] d3;
    logic signed [15:0] p2 [4];
    logic signed [17:0] s3;
    logic signed [31:0] acc;
    logic busy_q;

    always_ff @(posedge clk) begin
        if (rst) begin
            issuing <= 0; m <= 0; i <= 0; a_row <= 0; b_row <= 0; done <= 0;
            v1 <= 0; v2 <= 0; v3 <= 0; l1 <= 0; l2 <= 0; l3 <= 0; acc <= 0;
            q_count <= 0; q_head <= 0; q_tail <= 0; inflight_outputs <= 0; busy_q <= 0; phase <= 0; a_hold <= 0;
            cnt_busy <= 0; cnt_issue <= 0; cnt_stall_wq <= 0;
        end else begin
            done <= 0;
            if (accept) begin
                issuing <= 1; m <= 0; i <= 0; a_row <= a_base; b_row <= b_base; acc <= $signed(bias);
                cnt_busy <= 0; cnt_issue <= 0; cnt_stall_wq <= 0;
            end
            if (busy) cnt_busy <= cnt_busy + 1;
            if (issuing && q_full_soon) cnt_stall_wq <= cnt_stall_wq + 1;
            // issue
            v1 <= grp_issue; l1 <= grp_issue && last_i; d1 <= dst_base + AW'(m);
            if (!DUAL) begin
                if (ra_en) phase <= 1'b1;
                if (rb_en) begin phase <= 1'b0; a_hold <= ra_data; end   // A data (read last cycle) is valid now
            end
            if (grp_issue) begin
                cnt_issue <= cnt_issue + 1;
                if (last_i) begin
                    i <= 0; m <= m + 1;
                    a_row <= a_row + a_stride; b_row <= b_row + b_stride;
                    if (last_m) issuing <= 0;
                end else i <= i + 1;
            end
            // s2: products of the word pair that arrived this cycle
            v2 <= v1; l2 <= l1; d2 <= d1;
            for (int k = 0; k < 4; k++)
                p2[k] <= $signed(DUAL ? ra_data[k*8+:8] : a_hold[k*8+:8]) * $signed({1'b0,rb_data[k*8+:8]});
            // s3: reduce
            v3 <= v2; l3 <= l2; d3 <= d2;
            s3 <= p2[0] + p2[1] + p2[2] + p2[3];
            // accumulate, emit on last
            if (v3) begin
                if (l3) begin
                    q_data[q_tail] <= acc + s3; q_addr[q_tail] <= d3; q_tail <= q_tail + 1;
                    acc <= $signed(bias);
                end else acc <= acc + s3;
            end
            // queue occupancy and in-flight bookkeeping
            q_count <= q_count + (v3 && l3) - (w_valid && w_ready);
            inflight_outputs <= inflight_outputs + (grp_issue && last_i) - (v3 && l3);
            if (w_valid && w_ready) q_head <= q_head + 1;
            busy_q <= busy;
            if (busy_q && !busy) done <= 1;
        end
    end
    assign w_valid = q_count != 0;
    assign w_addr = q_addr[q_head];
    assign w_data = q_data[q_head];
    // Found by BMC (G2): accepting start in the cycle busy falls let the previous job's done pulse (registered one
    // cycle later) land inside the new job (stale completion). Start is now accepted only after done has fired.
    assign accept = start && !busy && !busy_q;
    assign dbg_q_count = q_count;
    assign dbg_inflight = inflight_outputs;
    assign busy = issuing || v1 || v2 || v3 || q_count != 0 || inflight_outputs != 0;
endmodule
