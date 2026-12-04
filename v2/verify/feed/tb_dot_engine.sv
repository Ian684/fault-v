`timescale 1ns/1ps
// Alt-1 G0: fv2_dot_engine on 4 x sky130_sram_2kbyte_1rw1r_32x512_8 behavioural models (the same model file the
// Fault-V 1.0 ASIC flow simulates). Stream A uses port0 (RW) of its bank, stream B uses port1 (R) of its bank,
// writes use port0 when that bank's port0 is not reading A this cycle. Checks every output against a TB reference.
module tb_dot_engine #(parameter bit DUAL = 1);
    localparam int AW = 11, NB = 4;
    logic clk = 0, rst = 1;
    always #5 clk = ~clk;
    logic start = 0; logic [AW-1:0] a_base, b_base, dst_base, a_stride, b_stride; logic [10:0] groups, outputs;
    logic [31:0] bias;
    logic busy, done, accept, ra_en, rb_en, w_valid, w_ready;
    logic abort = 0; logic error, aborted; logic [1:0] cause;
    integer n_reads = 0, n_writes = 0;
    always @(posedge clk) begin if (ra_en || rb_en) n_reads++; if (w_valid && w_ready) n_writes++; end
    logic [AW-1:0] ra_addr, rb_addr, w_addr; logic [31:0] ra_data, rb_data, w_data;
    logic [31:0] cnt_busy, cnt_issue, cnt_stall_wq;
    logic [2:0] dbg_q_count, dbg_inflight;
    fv2_dot_engine #(.AW(AW), .DUAL(DUAL)) dut(.*);

    // ---- banked memory: bank = addr[10:9], row = addr[8:0] ----
    logic [NB-1:0] csb0, web0, csb1;
    logic [8:0] addr0 [NB], addr1 [NB];
    logic [31:0] din0 [NB], dout0 [NB], dout1 [NB];
    for (genvar b = 0; b < NB; b++) begin : banks
        sky130_sram_2kbyte_1rw1r_32x512_8 u_sram(.clk0(clk), .csb0(csb0[b]), .web0(web0[b]), .wmask0(4'hf),
            .addr0(addr0[b]), .din0(din0[b]), .dout0(dout0[b]), .clk1(clk), .csb1(csb1[b]), .addr1(addr1[b]),
            .dout1(dout1[b]));
    end
    wire [1:0] ba = ra_addr[10:9], bb = rb_addr[10:9], bw = w_addr[10:9];
    assign w_ready = !(ra_en && ba == bw) && !(!DUAL && rb_en && bb == bw);
    // TB preload port
    logic pl_en = 0; logic [AW-1:0] pl_addr; logic [31:0] pl_data;
    always_comb begin
        for (int b = 0; b < NB; b++) begin
            csb0[b] = 1; web0[b] = 1; addr0[b] = 0; din0[b] = 0; csb1[b] = 1; addr1[b] = 0;
        end
        if (pl_en) begin csb0[pl_addr[10:9]] = 0; web0[pl_addr[10:9]] = 0; addr0[pl_addr[10:9]] = pl_addr[8:0];
                         din0[pl_addr[10:9]] = pl_data; end
        if (ra_en) begin csb0[ba] = 0; addr0[ba] = ra_addr[8:0]; end
        if (rb_en && DUAL) begin csb1[bb] = 0; addr1[bb] = rb_addr[8:0]; end
        if (rb_en && !DUAL) begin csb0[bb] = 0; addr0[bb] = rb_addr[8:0]; end
        if (w_valid && w_ready) begin csb0[bw] = 0; web0[bw] = 0; addr0[bw] = w_addr[8:0]; din0[bw] = w_data; end
    end
    logic [1:0] ba_q, bb_q;
    always_ff @(posedge clk) begin ba_q <= ba; bb_q <= bb; end
    assign ra_data = dout0[ba_q];
    assign rb_data = DUAL ? dout1[bb_q] : dout0[bb_q];

    // ---- reference model ----
    logic [31:0] mem [0:2047];
    integer errors = 0;
    function automatic int dot4(input logic [31:0] a, b);
        int s; s = 0;
        for (int k = 0; k < 4; k++) s = s + $signed(a[k*8+:8]) * $signed(b[k*8+:8]);
        return s;
    endfunction
    task automatic preload(input int addr, input logic [31:0] v);
        mem[addr] = v; pl_addr = addr; pl_data = v; pl_en = 1; @(posedge clk); #1 pl_en = 0;
    endtask
    function automatic logic [31:0] peek(input int addr);
        case (addr / 512)
            0: return banks[0].u_sram.mem[addr % 512];
            1: return banks[1].u_sram.mem[addr % 512];
            2: return banks[2].u_sram.mem[addr % 512];
            default: return banks[3].u_sram.mem[addr % 512];
        endcase
    endfunction
    task automatic run(input string name, input int ab, ast, bbase, bst, dst, g, m, input logic [31:0] bi);
        longint t0, t1; int exp_v;
        a_base = ab; a_stride = ast; b_base = bbase; b_stride = bst; dst_base = dst; groups = g; outputs = m; bias = bi;
        @(posedge clk); #1 start = 1; @(posedge clk); #1 start = 0; t0 = $time / 10;
        do @(posedge clk); while (!done);
        t1 = $time / 10;
        repeat (3) @(posedge clk);
        for (int o = 0; o < m; o++) begin
            exp_v = $signed(bi);
            for (int i = 0; i < g; i++) exp_v = exp_v + dot4(mem[ab + o * ast + i], mem[bbase + o * bst + i]);
            if ($signed(peek(dst + o)) !== exp_v) begin
                errors++;
                if (errors < 8) $display("MISMATCH %s out %0d got %0d exp %0d", name, o, $signed(peek(dst + o)), exp_v);
            end
            mem[dst + o] = exp_v;
        end
        $display("RESULT dual=%0d case=%s G=%0d M=%0d groups_total=%0d cycles=%0d cyc_per_group=%0.3f mac_per_cycle=%0.3f issue=%0d stall_wq=%0d busy=%0d",
                 DUAL, name, g, m, g * m, t1 - t0, real'(t1 - t0) / (g * m), 4.0 * g * m / real'(t1 - t0), cnt_issue,
                 cnt_stall_wq, cnt_busy);
    endtask


    // ---- E16: invalid descriptors must be rejected with no memory access ----
    task automatic run_err(input string name, input int ab, ast, bbase, bst, dst, g, m, input int exp_cause);
        int r0, w0;
        a_base = ab; a_stride = ast; b_base = bbase; b_stride = bst; dst_base = dst; groups = g; outputs = m; bias = 0;
        r0 = n_reads; w0 = n_writes;
        @(posedge clk); #1 start = 1; @(posedge clk); #1 start = 0;
        do @(posedge clk); while (!done);
        #1;
        if (!(error === 1 && cause === exp_cause[1:0] && n_reads == r0 && n_writes == w0)) begin
            errors++; $display("ERRCASE FAIL %s error=%0d cause=%0d exp=%0d reads=%0d writes=%0d", name, error, cause, exp_cause, n_reads - r0, n_writes - w0);
        end else $display("ERRCASE PASS %s cause=%0d", name, cause);
    endtask
    // ---- E15: abort mid-job: no write after the abort cycle, done with aborted=1, engine reusable ----
    task automatic run_abort(input int after_cycles);
        int w_at_abort, w_after; int t;
        a_base = 0; a_stride = 32; b_base = 512; b_stride = 0; dst_base = 1536; groups = 32; outputs = 16; bias = 0;
        @(posedge clk); #1 start = 1; @(posedge clk); #1 start = 0;
        repeat (after_cycles) @(posedge clk);
        #1 abort = 1; @(posedge clk); w_at_abort = n_writes; #1 abort = 0;
        t = 0;
        do begin @(posedge clk); t++; end while (!done && t < 100);
        #1 w_after = n_writes;
        // loop exited on the done pulse (sampled at the edge) iff t < 100
        if (!(t < 100 && aborted === 1 && error === 0 && w_after == w_at_abort && t < 10)) begin
            errors++; $display("ABORT FAIL after=%0d done=%0d aborted=%0d writes_after_abort=%0d drain=%0d", after_cycles, done, aborted, w_after - w_at_abort, t);
        end else $display("ABORT PASS after=%0d drain_cycles=%0d writes_before=%0d", after_cycles, t, w_at_abort);
    endtask
    // ---- latched descriptor: change all inputs right after accept; results must follow the accepted values ----
    task automatic run_latch();
        int exp_v;
        a_base = 0; a_stride = 16; b_base = 512; b_stride = 2; dst_base = 1900; groups = 8; outputs = 8; bias = 7;
        @(posedge clk); #1 start = 1; @(posedge clk); #1 start = 0;
        a_base = 100; a_stride = 3; b_base = 700; b_stride = 5; dst_base = 1950; groups = 2; outputs = 3; bias = 99;
        do @(posedge clk); while (!done);
        repeat (3) @(posedge clk);
        for (int o = 0; o < 8; o++) begin
            exp_v = 7;
            for (int i = 0; i < 8; i++) exp_v = exp_v + dot4(mem[o * 16 + i], mem[512 + o * 2 + i]);
            if ($signed(peek(1900 + o)) !== exp_v) begin errors++; $display("LATCH FAIL out %0d", o); end
            mem[1900 + o] = exp_v;
        end
        $display("LATCH checked");
    endtask
    initial begin
        repeat (3) @(posedge clk); rst = 0;
        for (int a = 0; a < 2048; a++) preload(a, $urandom);
        // edge words: extreme int8 lanes
        preload(0, 32'h80808080); preload(512, 32'h80808080); preload(1, 32'h7f7f7f7f); preload(513, 32'h80808080);
        repeat (3) @(posedge clk);
        //        name                     a_base a_str b_base b_str dst  G    M   bias
        run("dense_A0_B1_long",            0,     0,    512,   0,    1536, 256, 1,  0);
        run("dense_rows_A0_B1",            0,     32,   512,   0,    1536, 32,  16, 32'd17);   // FC: 16 rows x 32 words
        run("conv_slide_A0_B1",            0,     0,    512,   2,    1600, 8,   64, -32'sd5);  // conv: same weights, input slides 2 words
        run("same_bank_A_B_bank0",         0,     16,   256,   16,   1700, 16,  16, 0);      // A and B both in bank 0 (port0 + port1)
        run("dst_in_A_bank_conflict",      0,     2,    512,   2,    300,  2,   64, 0);      // writes compete with A reads (bank 0)
        run("tiny_G1",                     0,     1,    512,   1,    1800, 1,   64, 0);
        run("boundary_end_exact",          0,     0,    1536,  1,    2040, 4,   8,  0);   // B ends at 2047, dst ends at 2047
        run_err("len_G0",                  0,     0,    512,   0,    1536, 0,   1,  1);
        run_err("len_M0",                  0,     0,    512,   0,    1536, 4,   0,  1);
        run_err("len_G1025",               0,     0,    512,   0,    1536, 1025, 1, 1);
        run_err("range_A_past_end",        2000,  0,    512,   0,    1536, 64,  1,  2);
        run_err("range_B_stride_wrap",     0,     0,    512,   1000, 1536, 4,   4,  2);  // 512+3*1000+3 > 2047 (would wrap at AW)
        run_err("range_dst_past_end",      0,     0,    512,   0,    2045, 4,   8,  2);
        run_err("overlap_dst_in_A",        0,     8,    512,   0,    20,   8,   4,  3);
        run_err("overlap_dst_in_B",        0,     0,    512,   4,    520,  8,   4,  3);
        run_latch();
        run_abort(5); run_abort(40); run_abort(1);
        run("after_abort_reuse",           0,     32,   512,   0,    1536, 32,  16, 32'd3);
        $display("DONE errors=%0d %s", errors, errors == 0 ? "PASS" : "FAIL");
        $finish;
    end
endmodule

module tb_m1; tb_dot_engine #(.DUAL(0)) u(); endmodule
module tb_m2; tb_dot_engine #(.DUAL(1)) u(); endmodule
