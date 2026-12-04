`timescale 1ns/1ps
// Fault-V 2.0 Alt-1 descriptor-driven decoupled DOT4 engine.
//
// One descriptor computes M outputs, each the signed INT8 dot product of G 32-bit words:
//   out[m] = bias + sum_{i<G} dot4( A[a_base + m*a_stride + i], B[b_base + m*b_stride + i] )
// and writes out[m] (raw int32) to dst_base + m. With a_stride = weight-row pitch and b_stride = input-window
// pitch this covers Conv1D (one descriptor per output channel group) and Dense rows.
//
// Memory interface (word addresses): stream A on read port RA, stream B on read port RB, results on write port W.
// Each read returns data exactly one cycle after the request (synchronous SRAM). The wrapper maps streams to
// macro ports (A -> port0, B -> port1 read-only, W -> port0 when free).
// Accumulation is exact: G <= 1024 groups -> |sum| <= 1024*4*128*128 = 2^26 < 2^31.
//
// Descriptor contract (G2, E16): the descriptor is LATCHED at accept; inputs may change afterwards.
//   cause 1 LENGTH : G or M outside 1..1024
//   cause 2 RANGE  : any A, B or dst word outside [0, MEM_WORDS) (computed in widened arithmetic, no wrap)
//   cause 3 OVERLAP: dst range intersects the A or B footprint [base, base + (M-1)*stride + G - 1]
//   An invalid descriptor issues NO memory access; done fires next cycle with error=1 and the cause.
// Abort (E15): `abort` while busy stops issue immediately, drops queued results, lets the fixed-latency read
//   pipeline drain (no orphan responses), then fires done with aborted=1. Writes complete only up to and
//   including the abort cycle; none afterwards.
module fv2_dot_engine #(
    parameter int AW = 12,
    parameter int MEM_WORDS = 1 << AW,
    parameter bit DUAL = 1   // 1: A and B read in the same cycle (two ports, M2); 0: one port, A then B (M1)
) (
    input  logic          clk, rst,
    // descriptor
    input  logic          start, abort,
    input  logic [AW-1:0] a_base, b_base, dst_base,
    input  logic [AW-1:0] a_stride, b_stride,
    input  logic [10:0]   groups,     // G, 1..1024
    input  logic [10:0]   outputs,    // M, 1..1024
    input  logic [31:0]   bias,
    output logic          busy, done,
    output logic          accept,     // start accepted this cycle (never while the previous job's done is pending)
    output logic          error, aborted,
    output logic [1:0]    cause,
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
    // Widths: (M-1) <= 2047 (11 b) times stride (AW b) fits AW+11 bits; base + span + G <= 2^(AW+11) + 2^(AW+1)
    // fits AW+13 bits, so no intermediate can wrap. The multiplier is kept at its natural 11 x AW width (a 36x36
    // product made bounded model checking intractable; G2 note).
    localparam int WW = AW + 13;
    // ---------------- descriptor validation (combinational on the inputs, used only at accept) ----------------
    wire [AW+10:0] a_span = (outputs - 11'd1) * a_stride;
    wire [AW+10:0] b_span = (outputs - 11'd1) * b_stride;
    wire [WW-1:0] a_end = WW'(a_base) + WW'(a_span) + WW'(groups) - 1;
    wire [WW-1:0] b_end = WW'(b_base) + WW'(b_span) + WW'(groups) - 1;
    wire [WW-1:0] d_end = WW'(dst_base) + WW'(outputs) - 1;
    wire bad_len = groups == 0 || groups > 11'd1024 || outputs == 0 || outputs > 11'd1024;
    wire bad_range = a_end >= WW'(MEM_WORDS) || b_end >= WW'(MEM_WORDS) || d_end >= WW'(MEM_WORDS);
    wire ov_a = WW'(dst_base) <= a_end && WW'(a_base) <= d_end;
    wire ov_b = WW'(dst_base) <= b_end && WW'(b_base) <= d_end;
    wire [1:0] chk = bad_len ? 2'd1 : bad_range ? 2'd2 : (ov_a || ov_b) ? 2'd3 : 2'd0;

    // ---------------- latched descriptor ----------------
    logic [10:0] g_r, m_r;
    logic [AW-1:0] dst_r, as_r, bs_r;
    logic [31:0] bias_r;
    // ---------------- issue stage ----------------
    logic [10:0] m, i;
    logic [AW-1:0] a_row, b_row;
    logic issuing, aborting, err_pend;
    logic [31:0] q_data [4];
    logic [AW-1:0] q_addr [4];
    logic [2:0] q_count;
    logic [1:0] q_head, q_tail;
    logic [2:0] inflight_outputs;
    wire q_full_soon = (q_count + inflight_outputs) >= 3'd4;
    logic phase;                 // M1 only: 0 = issue A read, 1 = issue B read of the same group
    logic [31:0] a_hold;         // M1 only: A word held until its B word arrives
    wire grp_issue;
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
    wire last_i = (i == g_r - 1);
    wire last_m = (m == m_r - 1);

    logic v1, l1; logic [AW-1:0] d1;
    logic v2, l2; logic [AW-1:0] d2;
    logic v3, l3; logic [AW-1:0] d3;
    logic signed [15:0] p2 [4];
    logic signed [17:0] s3;
    logic signed [31:0] acc;
    logic busy_q;
    wire push = v3 && l3 && !aborting;
    wire do_abort = abort && busy && !aborting;

    always_ff @(posedge clk) begin
        if (rst) begin
            issuing <= 0; aborting <= 0; err_pend <= 0; m <= 0; i <= 0; a_row <= 0; b_row <= 0; done <= 0;
            v1 <= 0; v2 <= 0; v3 <= 0; l1 <= 0; l2 <= 0; l3 <= 0; acc <= 0;
            q_count <= 0; q_head <= 0; q_tail <= 0; inflight_outputs <= 0; busy_q <= 0; phase <= 0; a_hold <= 0;
            cnt_busy <= 0; cnt_issue <= 0; cnt_stall_wq <= 0; error <= 0; aborted <= 0; cause <= 0;
            g_r <= 1; m_r <= 1; dst_r <= 0; as_r <= 0; bs_r <= 0; bias_r <= 0;
        end else begin
            done <= 0;
            if (accept) begin
                error <= chk != 0; cause <= chk; aborted <= 0;
                cnt_busy <= 0; cnt_issue <= 0; cnt_stall_wq <= 0;
                if (chk != 0) err_pend <= 1;               // no access at all; done next cycle
                else begin
                    issuing <= 1; m <= 0; i <= 0; a_row <= a_base; b_row <= b_base; acc <= $signed(bias);
                    g_r <= groups; m_r <= outputs; dst_r <= dst_base; as_r <= a_stride; bs_r <= b_stride;
                    bias_r <= bias;
                end
            end
            if (err_pend) begin err_pend <= 0; done <= 1; end
            if (do_abort) begin
                issuing <= 0; aborting <= 1; aborted <= 1;
            end
            if (busy) cnt_busy <= cnt_busy + 1;
            if (issuing && q_full_soon) cnt_stall_wq <= cnt_stall_wq + 1;
            v1 <= grp_issue && !do_abort; l1 <= grp_issue && last_i; d1 <= dst_r + AW'(m);
            if (!DUAL) begin
                if (ra_en) phase <= 1'b1;
                if (rb_en) begin phase <= 1'b0; a_hold <= ra_data; end
                if (do_abort) phase <= 1'b0;
            end
            if (grp_issue && !do_abort) begin
                cnt_issue <= cnt_issue + 1;
                if (last_i) begin
                    i <= 0; m <= m + 1;
                    a_row <= a_row + as_r; b_row <= b_row + bs_r;
                    if (last_m) issuing <= 0;
                end else i <= i + 1;
            end
            v2 <= v1; l2 <= l1; d2 <= d1;
            for (int k = 0; k < 4; k++)
                p2[k] <= $signed(DUAL ? ra_data[k*8+:8] : a_hold[k*8+:8]) * $signed(rb_data[k*8+:8]);
            v3 <= v2; l3 <= l2; d3 <= d2;
            s3 <= p2[0] + p2[1] + p2[2] + p2[3];
            if (v3) begin
                if (l3) begin
                    if (push) begin q_data[q_tail] <= acc + s3; q_addr[q_tail] <= d3; q_tail <= q_tail + 1; end
                    acc <= $signed(bias_r);
                end else acc <= acc + s3;
            end
            if (do_abort || aborting) begin
                q_count <= 0; q_head <= q_tail; inflight_outputs <= 0;   // drop queued and future results
            end else begin
                q_count <= q_count + push - (w_valid && w_ready);
                inflight_outputs <= inflight_outputs + (grp_issue && last_i) - (v3 && l3);
                if (w_valid && w_ready) q_head <= q_head + 1;
            end
            if (aborting && !v1 && !v2 && !v3) aborting <= 0;        // read pipeline drained
            busy_q <= busy;
            if (busy_q && !busy) done <= 1;
        end
    end
    assign w_valid = q_count != 0 && !aborting;
    assign w_addr = q_addr[q_head];
    assign w_data = q_data[q_head];
    // BMC (G2): start is accepted only after the previous job's done has fired (no stale completion).
    assign accept = start && !busy && !err_pend;  // MUTANT f6: stale completion (fix reverted)
    assign dbg_q_count = q_count;
    assign dbg_inflight = inflight_outputs;
    assign busy = issuing || aborting || v1 || v2 || v3 || q_count != 0 || inflight_outputs != 0;
endmodule
