`timescale 1ns/1ps
// Bounded formal harness for fv2_dot_engine (G2: E15/E31-style transaction properties).
// Small instance: AW = 6, G and M in 1..3, arbitrary memory data and arbitrary write backpressure.
// Properties (all must hold at every step up to the BMC depth):
//   P1 result queue never exceeds its 4 entries; P2 in-flight output count never wraps;
//   P3 a write happens only when w_valid && w_ready (handshake) and its data is stable while stalled;
//   P4 when the job completes (done), exactly M results were written and exactly G*M groups were issued;
//   P5 no memory read is issued while the engine is idle.
module fv2_dot_engine_formal #(parameter bit DUAL = 1) (input logic clk);
    localparam int AW = 6;
    logic rst, start;
    logic [10:0] groups, outputs;
    logic [AW-1:0] a_base, b_base, dst_base, a_stride, b_stride;
    logic [31:0] bias, ra_data, rb_data;
    logic w_ready;
    wire busy, done, accept, ra_en, rb_en, w_valid;
    wire [AW-1:0] ra_addr, rb_addr, w_addr;
    wire [31:0] w_data, cnt_busy, cnt_issue, cnt_stall_wq;
    wire [2:0] dbg_q_count, dbg_inflight;
    fv2_dot_engine #(.AW(AW), .DUAL(DUAL)) dut(.*);

    // environment: arbitrary data, arbitrary backpressure, descriptor stable and legal
    assign ra_data = $anyseq;
    assign rb_data = $anyseq;
    assign w_ready = $anyseq;
    logic init = 1;
    always_ff @(posedge clk) init <= 0;
    assign rst = init;
    assign start = $anyseq;
    assign groups = $anyconst;
    assign outputs = $anyconst;
    assign a_base = $anyconst; assign b_base = $anyconst; assign dst_base = $anyconst;
    assign a_stride = $anyconst; assign b_stride = $anyconst; assign bias = $anyconst;
    always_comb begin
        assume (groups >= 1 && groups <= 3);
        assume (outputs >= 1 && outputs <= 3);
    end

    logic [7:0] writes, issued_groups;
    logic job;
    always_ff @(posedge clk) begin
        if (rst) begin writes <= 0; issued_groups <= 0; job <= 0; end
        else begin
            if (accept) begin job <= 1; writes <= 0; issued_groups <= 0; end
            else begin
                if (w_valid && w_ready) writes <= writes + 1;
                if (DUAL ? ra_en : rb_en) issued_groups <= issued_groups + 1;
            end
        end
    end
    // stability of the write payload while stalled
    logic [31:0] last_wdata; logic [AW-1:0] last_waddr; logic last_stall;
    always_ff @(posedge clk) begin
        last_stall <= w_valid && !w_ready && !rst;
        last_wdata <= w_data; last_waddr <= w_addr;
    end
    always_comb if (!rst) begin
        assert (dbg_q_count <= 4);                                   // P1
        assert (dbg_inflight <= 4);                          // P2 (3-bit, would read 7 on underflow)
        if (!busy) assert (!ra_en && !rb_en);                        // P5
    end
    always_ff @(posedge clk) if (!rst && !init) begin
        if (last_stall && w_valid) assert (w_data == last_wdata && w_addr == last_waddr);   // P3
        if (done && job) begin                                                              // P4
            assert (writes == outputs[7:0]);
            assert (issued_groups == groups[7:0] * outputs[7:0]);
        end
    end
endmodule
