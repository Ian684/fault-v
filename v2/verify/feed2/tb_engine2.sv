`timescale 1ns/1ps
// G4: fv2_dot_engine2 testbench. Args file tb_args.txt: "<dir>" with mem.hex, jobs.txt, expect.txt from gen_jobs.py.
// Memory model: P read ports for A + 1 for B, data one cycle after the request; write port with random backpressure.
// Checks: every expected word; no error on valid jobs; P = 4 lane reads of one cycle hit 4 distinct banks (addr % 4);
// error jobs (OVERLAP, RANGE, ALIGN, LENGTH) touch no memory; abort stops all accesses and still completes.
// Prints per-job "JOB j cycles busy issue bias stall writes" and a final ALL/FAILED line.
module tb_engine2 #(parameter int P = 1);
    localparam int AW = 14, N = 1 << AW;
    logic clk = 0; always #5 clk = ~clk;
    logic rst = 1, start = 0, abort = 0;
    logic [AW-1:0] a_base, b_base, dst_base, a_stride, b_stride, bias_base;
    logic [AW:0] b_lim = 0, b_wrap = 0;   // linear B (ring mode is exercised through fv2_seq, G5)
    logic [10:0] groups, outputs; logic [31:0] bias; logic bias_tbl, rq, relu; logic [15:0] rq_m; logic [4:0] rq_sh;
    wire busy, done, accept, error, aborted; wire [2:0] cause;
    wire [P-1:0] ra_en; wire [P*AW-1:0] ra_addr; logic [P*32-1:0] ra_data;
    wire rb_en; wire [AW-1:0] rb_addr; logic [31:0] rb_data;
    wire w_valid; logic w_ready; wire [AW-1:0] w_addr; wire [31:0] w_data;
    wire [31:0] cnt_busy, cnt_issue, cnt_bias, cnt_stall_wq; wire [3:0] dbg_q_count, dbg_inflight;
    fv2_dot_engine2 #(.AW(AW), .P(P)) dut(.*);

    logic [31:0] mem [N];
    int n_reads = 0, n_writes = 0, errors = 0, bank_conf = 0;
    always @(posedge clk) begin
        for (int k = 0; k < P; k++) if (ra_en[k]) begin ra_data[k*32 +: 32] <= mem[ra_addr[k*AW +: AW]]; n_reads++; end
        if (rb_en) begin rb_data <= mem[rb_addr]; n_reads++; end
        if (w_valid && w_ready) begin mem[w_addr] <= w_data; n_writes++; end
        w_ready <= ($urandom % 10) < 7;
        if (P == 4)
            for (int x = 0; x < P; x++) for (int y = x + 1; y < P; y++)
                if (ra_en[x] && ra_en[y] && ra_addr[x*AW +: 2] == ra_addr[y*AW +: 2]) bank_conf++;
    end

    string dir; int fd, nj, ne, r;
    int job [1024][14];
    int ej [], ea [], ew [];
    task automatic drive(input int j);
        a_base = job[j][0]; b_base = job[j][1]; dst_base = job[j][2]; a_stride = job[j][3]; b_stride = job[j][4];
        bias_base = job[j][5]; groups = job[j][6]; outputs = job[j][7]; bias = job[j][8]; bias_tbl = job[j][9];
        rq = job[j][10]; relu = job[j][11]; rq_m = job[j][12]; rq_sh = job[j][13];
    endtask
    task automatic run(input int j, input bit expect_err, input int exp_cause, output int cyc);
        int t0, r0, w0;
        @(negedge clk); start = 1;
        do @(posedge clk); while (!accept);
        t0 = $time; r0 = n_reads; w0 = n_writes;
        @(negedge clk); start = 0;
        a_base = 'x; b_base = 'x; dst_base = 'x; groups = 'x; outputs = 'x;      // descriptor must be latched
        do @(posedge clk); while (!done);
        cyc = ($time - t0) / 10;
        if (error !== expect_err || (expect_err && cause !== exp_cause)) begin
            errors++; $display("ERROR job %0d error=%b cause=%0d expected %b/%0d", j, error, cause, expect_err, exp_cause);
        end
        if (expect_err && (n_reads != r0 || n_writes != w0)) begin errors++; $display("ERROR job %0d error job accessed memory", j); end
    endtask
    initial begin
        int cyc, bad, words;
        fd = $fopen("tb_args.txt", "r"); r = $fscanf(fd, "%s", dir); $fclose(fd);
        $readmemh($sformatf("%s/mem.hex", dir), mem);
        fd = $fopen($sformatf("%s/jobs.txt", dir), "r"); r = $fscanf(fd, "%d", nj);
        for (int j = 0; j < nj; j++) for (int f = 0; f < 14; f++) r = $fscanf(fd, "%d", job[j][f]);
        $fclose(fd);
        fd = $fopen($sformatf("%s/expect.txt", dir), "r"); r = $fscanf(fd, "%d", ne);
        ej = new[ne]; ea = new[ne]; ew = new[ne];
        for (int e = 0; e < ne; e++) r = $fscanf(fd, "%d %d %d", ej[e], ea[e], ew[e]);
        $fclose(fd);
        w_ready = 1; drive(0);
        repeat (3) @(posedge clk); @(negedge clk); rst = 0;
        words = 0;
        for (int j = 0; j < nj; j++) begin
            int w0, r0;
            drive(j); w0 = n_writes; r0 = n_reads;
            run(j, 0, 0, cyc);
            bad = 0;
            for (int e = 0; e < ne; e++) if (ej[e] == j) begin
                words++;
                if (mem[ea[e]] !== ew[e]) begin
                    bad++; errors++;
                    if (errors < 10) $display("ERROR job %0d addr %0d got %h exp %h", j, ea[e], mem[ea[e]], ew[e]);
                end
            end
            $display("JOB %0d cycles=%0d busy=%0d issue=%0d bias=%0d stall=%0d writes=%0d G=%0d M=%0d rq=%0d bad=%0d reads=%0d",
                     j, cyc, cnt_busy, cnt_issue, cnt_bias, cnt_stall_wq, n_writes - w0, job[j][6], job[j][7], job[j][10], bad, n_reads - r0);
        end
        // error cases on job 0 (must not access memory)
        drive(0); dst_base = job[0][0];                    run(-1, 1, 3, cyc);   // dst over the weights
        drive(0); a_base = N - 1; groups = 2;              run(-2, 1, 2, cyc);   // weights out of range
        drive(0); groups = 0;                              run(-3, 1, 1, cyc);
        drive(0); outputs = 1025;                          run(-4, 1, 1, cyc);
        if (P == 4) begin drive(0); a_base = job[0][0] + 1; run(-5, 1, 4, cyc); end
        // abort: longest job, abort a few cycles in; no access after the abort cycle; done with aborted = 1
        begin
            int jl = 0, r0, w0;
            for (int j = 0; j < nj; j++) if (job[j][6] * job[j][7] > job[jl][6] * job[jl][7]) jl = j;
            drive(jl);
            @(negedge clk); start = 1; do @(posedge clk); while (!accept); @(negedge clk); start = 0;
            repeat (7) @(posedge clk); @(negedge clk); abort = 1; @(posedge clk); @(negedge clk); abort = 0;
            r0 = n_reads; w0 = n_writes;
            do @(posedge clk); while (!done);
            if (!aborted) begin errors++; $display("ERROR abort: aborted flag not set"); end
            if (n_reads != r0 || n_writes != w0) begin errors++; $display("ERROR abort: access after abort reads=%0d writes=%0d", n_reads - r0, n_writes - w0); end
            drive(0); run(0, 0, 0, cyc);                    // engine usable after abort
        end
        if (bank_conf) begin errors++; $display("ERROR %0d bank conflicts", bank_conf); end
        if (errors == 0) $display("ALL %0d JOBS PASS words=%0d P=%0d", nj, words, P);
        else $display("FAILED errors=%0d", errors);
        $finish;
    end
    initial begin #400ms; $display("FAILED TIMEOUT"); $finish; end
endmodule
module tb_e2_p1; tb_engine2 #(.P(1)) t(); endmodule
module tb_e2_p4; tb_engine2 #(.P(4)) t(); endmodule
