`timescale 1ns/1ps
module tb_margin_cert;
    localparam int K = 4, P = K*(K-1), WL = 32;
    logic clk = 0, rst = 1, init_valid = 0, step_valid = 0;
    logic [P-1:0][WL-1:0] init_L, L_out;
    logic [7:0] step_h, step_U;
    logic [P-1:0][8:0] step_D;
    logic certified;
    logic [1:0] cert_class;
    logic [15:0] steps;
    logic contract_err;
    fv2_margin_cert #(.K(K)) dut(.*);
    always #5 clk = ~clk;
    integer fd, r, v, h, u, ec, ek, ece, nstep = 0, nseq = 0, errors = 0, ncert = 0;
    integer d[P], e[P];
    integer typ, expect_steps, done_flag;
    initial begin
        if (!$value$plusargs("VEC=%s", vecfile)) vecfile = "vectors.txt";
        if (!$value$plusargs("NSTEP=%d", expect_steps)) expect_steps = -1;
        fd = $fopen(vecfile, "r");
        if (fd == 0) begin $display("FAIL cannot open %0s", vecfile); $finish; end
        repeat (2) @(posedge clk);
        rst = 0;
        done_flag = 0;
        while (!done_flag) begin
            r = $fscanf(fd, " %d", typ);
            if (r != 1) done_flag = 1;
            else if (typ == 0) begin
                for (int p = 0; p < P; p++) begin r = $fscanf(fd, " %d", v); init_L[p] = v; end
                init_valid = 1; @(posedge clk); #1 init_valid = 0;
                nseq++;
            end else begin
                r = $fscanf(fd, " %d %d", h, u);
                for (int p = 0; p < P; p++) begin r = $fscanf(fd, " %d", d[p]); step_D[p] = d[p][8:0]; end
                for (int p = 0; p < P; p++) r = $fscanf(fd, " %d", e[p]);
                r = $fscanf(fd, " %d %d %d", ec, ek, ece);
                step_h = h; step_U = u; step_valid = 1;
                @(posedge clk); #1 step_valid = 0;
                nstep++;
                for (int p = 0; p < P; p++)
                    if ($signed(L_out[p]) !== e[p]) begin
                        errors++;
                        if (errors < 10) $display("MISMATCH seq %0d step %0d pair %0d: rtl %0d exp %0d", nseq, nstep, p, $signed(L_out[p]), e[p]);
                    end
                if (certified !== ec[0] || contract_err !== ece[0] || (ec != 0 && cert_class !== ek[1:0])) begin
                    errors++;
                    if (errors < 10) $display("CERT MISMATCH seq %0d step %0d rtl %0d/%0d exp %0d/%0d", nseq, nstep, certified, cert_class, ec, ek);
                end
                if (ec != 0) ncert++;
            end
        end
        $display("RESULT sequences=%0d steps=%0d certified_steps=%0d errors=%0d %s", nseq, nstep, ncert, errors, (errors == 0 && nstep == expect_steps) ? "PASS" : "FAIL");
        $finish;
    end
    string vecfile;
endmodule
