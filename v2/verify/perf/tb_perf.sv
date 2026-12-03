`timescale 1ns/1ps
// E12 unit test for fv2_perf: hand trace, random reference, conservation negative control, clear, snapshot
// coherence, en gating, and wrap/overflow on an 8-bit instance. Prints RESULT ... PASS/FAIL.
module tb_perf;
    logic clk = 0, rst = 1; always #5 clk = ~clk;
    logic en = 0, clear = 0, snap = 0;
    logic [2:0] cls = 3'b001; logic [1:0] evt = 0;
    logic [7:0] rd_addr = 0; wire [31:0] rd_data; wire cons_err; wire [5:0] ovf;
    fv2_perf #(.NC(3), .NE(2), .W(64)) dut(.clk, .rst, .en, .clear, .snap, .cls, .evt, .rd_addr, .rd_data,
                                           .cons_err, .overflow(ovf));
    // 8-bit instance for wrap/overflow
    logic en8 = 0; wire [31:0] rd8; wire ce8; wire [2:0] ovf8; logic [7:0] ra8 = 0;
    fv2_perf #(.NC(1), .NE(1), .W(8)) dut8(.clk, .rst, .en(en8), .clear(1'b0), .snap(1'b1), .cls(1'b1),
                                           .evt(1'b0), .rd_addr(ra8), .rd_data(rd8), .cons_err(ce8), .overflow(ovf8));
    integer errors = 0;
    longint ref_cnt [6];
    task automatic check(input string what, input logic ok);
        if (!ok) begin errors++; $display("FAIL %s", what); end
    endtask
    longint v [6];
    longint snap_val;
    task automatic read_all();   // reads every counter through the 32-bit snapshot port
        logic [31:0] lo, hi;
        for (int i = 0; i < 6; i++) begin
            rd_addr = 2 * i; #1 lo = rd_data;
            rd_addr = 2 * i + 1; #1 hi = rd_data;
            v[i] = {hi, lo};
        end
    endtask
    task automatic step(input logic e, input logic [2:0] c, input logic [1:0] ev);
        en = e; cls = c; evt = ev;
        @(posedge clk); #1;
        if (e) begin
            ref_cnt[0]++;
            for (int k = 0; k < 3; k++) if (c[k]) ref_cnt[1 + k]++;
            for (int k = 0; k < 2; k++) if (ev[k]) ref_cnt[4 + k]++;
        end
    endtask
    task automatic compare(input string tag);
        en = 0; snap = 1; @(posedge clk); #1 snap = 0; read_all();
        for (int i = 0; i < 6; i++) check($sformatf("%s cnt[%0d] got %0d exp %0d", tag, i, v[i], ref_cnt[i]), v[i] == ref_cnt[i]);
    endtask
    initial begin
        foreach (ref_cnt[i]) ref_cnt[i] = 0;
        repeat (2) @(posedge clk); rst = 0; @(posedge clk); #1;
        // ---- 1. hand trace (10 cycles), expected values written out by hand ----
        step(1, 3'b001, 2'b00); step(1, 3'b001, 2'b01); step(1, 3'b010, 2'b11); step(0, 3'b100, 2'b11);
        step(1, 3'b100, 2'b10); step(1, 3'b100, 2'b00); step(1, 3'b010, 2'b01); step(0, 3'b001, 2'b00);
        step(1, 3'b001, 2'b11); step(1, 3'b100, 2'b00);
        // enabled cycles: 8; class0: cycles 1,2,9 = 3; class1: 3,7 = 2; class2: 5,6,10 = 3; ev0: 2,3,7,9 = 4; ev1: 3,5,9 = 3
        en = 0; snap = 1; @(posedge clk); #1 snap = 0; read_all();
        check("hand elapsed", v[0] == 8); check("hand c0", v[1] == 3); check("hand c1", v[2] == 2);
        check("hand c2", v[3] == 3); check("hand e0", v[4] == 4); check("hand e1", v[5] == 3);
        check("hand conservation", v[1] + v[2] + v[3] == v[0]);
        check("no cons_err on one-hot", cons_err == 0);
        // ---- 2. random reference, 10k cycles ----
        for (int t = 0; t < 10000; t++) step(($urandom % 8) != 0, 3'b001 << ($urandom % 3), $urandom & 3);
        compare("random");
        check("random conservation", v[1] + v[2] + v[3] == v[0]);
        // ---- 3. snapshot coherence: counts move on, shadow must not ----
        en = 0; snap = 1; @(posedge clk); #1 snap = 0; read_all();
        begin
            snap_val = v[0];
            repeat (5) step(1, 3'b001, 2'b00);
            read_all();
            check("snapshot frozen", v[0] == snap_val);
        end
        // ---- 4. conservation negative control: two classes, then no class ----
        check("cons_err clear snap_val", cons_err == 0);
        step(1, 3'b011, 2'b00);
        check("cons_err on two classes", cons_err == 1);
        // ---- 5. clear ----
        clear = 1; @(posedge clk); #1 clear = 0; foreach (ref_cnt[i]) ref_cnt[i] = 0;
        check("cons_err cleared", cons_err == 0);
        step(1, 3'b000, 2'b00); ref_cnt[0] = 1;
        check("cons_err on zero classes", cons_err == 1);
        compare("after clear");
        // ---- 6. en gating ----
        clear = 1; @(posedge clk); #1 clear = 0; foreach (ref_cnt[i]) ref_cnt[i] = 0;
        repeat (20) step(0, 3'b001, 2'b11);
        compare("en gating");
        // ---- 7. 8-bit wrap and sticky overflow ----
        en8 = 1; repeat (300) @(posedge clk); #1 en8 = 0; @(posedge clk); #1;
        ra8 = 0; #1;
        check($sformatf("8-bit wrap elapsed %0d", rd8), rd8 == (300 % 256));
        check("8-bit overflow sticky", ovf8[0] == 1);
        check("no overflow on 64-bit", ovf == 0);
        $display("RESULT perf errors=%0d %s", errors, errors == 0 ? "PASS" : "FAIL");
        $finish;
    end
endmodule
