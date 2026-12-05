`timescale 1ns/1ps
// G6 (E31): reduced-domain EXHAUSTIVE check of the RTL fv2_cert_unit (row-serial), all cases enumerated:
//   K=3, H=2, T=1; W2 in {-1,0,1}^(3x2), B2 in {-1,0,1}^3, U in {0,1,2}^2 (via B1 with Pos=0, M1=1, sh1=0),
//   h_j in [0, U_j]. After the box (s=0) and after each step (s=1,2) the RTL's (certified, class) must EQUAL the
//   exact box test computed here independently (no unsound and no missed certificate), and any certified class
//   must equal argmax(B2 + W2 h) with the lowest-index tie rule. Prints counts and ALL PASS / FAILED.
module tb_cert_exh #(parameter int SCHEME = 0);
    localparam int K = 3, H = 2, T = 1, R = (SCHEME == 0) ? K * (K - 1) : K;
    logic clk = 0; always #5 clk = ~clk;
    logic rst = 1, tbl_we = 0, start = 0, step = 0; logic [1:0] tbl_sel; logic [7:0] tbl_row, tbl_j, step_h;
    logic [31:0] tbl_data;
    wire ready, idle, certified, contract_err; wire [3:0] cert_class; wire [7:0] steps, x_f; wire [H*8-1:0] u_dbg;
    fv2_cert_unit #(.K(K), .H(H), .T(T), .SCHEME(SCHEME), .WL(16)) dut(.clk, .rst, .tbl_we, .tbl_sel, .tbl_row, .tbl_j,
        .tbl_data, .start, .m1(16'd1), .sh1(5'd0), .x_f, .x_val(8'd0), .step, .step_h, .ready, .idle, .certified,
        .cert_class, .steps, .contract_err, .u_dbg);
    int W2 [K][H], B2 [K], U [H], h [H];
    longint cases = 0, checks = 0, certs = 0, errors = 0, wsum = 0, bsum = 0;
    task automatic wr(input int sel, input int row, input int j, input int d);
        @(negedge clk); tbl_we = 1; tbl_sel = sel; tbl_row = row; tbl_j = j; tbl_data = d; @(negedge clk); tbl_we = 0;
    endtask
    function automatic int kofr(input int r);
        if (SCHEME == 0) return r / (K - 1); else return r;
    endfunction
    function automatic int mofr(input int r);
        int k, m;
        k = r / (K - 1); m = r % (K - 1);
        if (m >= k) m = m + 1;
        return m;
    endfunction
    // exact box test after s consumed units; returns the certified class or -1
    function automatic int box(input int s);
        int res, k, m, j, L, d, lk, hm, t;
        bit ok;
        res = -1;
        for (k = 0; k < K; k++) begin
            ok = 1;
            for (m = 0; m < K; m++) if (m != k) begin
                if (SCHEME == 0) begin
                    L = B2[k] - B2[m];
                    for (j = 0; j < H; j++) begin
                        d = W2[k][j] - W2[m][j];
                        if (j < s) L = L + d * h[j];
                        else begin t = d * U[j]; if (t < 0) L = L + t; end
                    end
                    if (!(L > 0)) ok = 0;
                end else begin
                    lk = B2[k]; hm = B2[m];
                    for (j = 0; j < H; j++) begin
                        if (j < s) begin lk = lk + W2[k][j] * h[j]; hm = hm + W2[m][j] * h[j]; end
                        else begin
                            t = W2[k][j] * U[j]; if (t < 0) lk = lk + t;
                            t = W2[m][j] * U[j]; if (t > 0) hm = hm + t;
                        end
                    end
                    if (!(lk > hm)) ok = 0;
                end
            end
            if (ok) res = k;
        end
        return res;
    endfunction
    function automatic int truth();
        int best, k, j, zk, zb;
        best = 0;
        for (k = 1; k < K; k++) begin
            zk = B2[k]; zb = B2[best];
            for (j = 0; j < H; j++) begin zk = zk + W2[k][j] * h[j]; zb = zb + W2[best][j] * h[j]; end
            if (zk > zb) best = k;
        end
        return best;
    endfunction
    task automatic check(input int s);
        int exp;
        exp = box(s);
        checks++;
        if (exp >= 0) certs++;
        if ((exp >= 0) != certified || (certified && cert_class != exp) || (certified && cert_class != truth()) || contract_err) begin
            errors++;
            if (errors < 6) $display("ERROR s=%0d exp=%0d got cert=%0d class=%0d truth=%0d W2=%0d %0d %0d %0d %0d %0d B2=%0d %0d %0d U=%0d %0d h=%0d %0d",
                                     s, exp, certified, cert_class, truth(), W2[0][0], W2[0][1], W2[1][0], W2[1][1],
                                     W2[2][0], W2[2][1], B2[0], B2[1], B2[2], U[0], U[1], h[0], h[1]);
        end
    endtask
    function automatic int p3(input int e); int r = 1; for (int i = 0; i < e; i++) r = r * 3; return r; endfunction
    // Independent expected count (Python brute force over explicit box corners, scratch brute.py): pair 949,776, class 812,592.
    initial begin
        repeat (3) @(posedge clk); @(negedge clk); rst = 0;
        wr(2, 0, 0, 0); wr(2, 1, 0, 0);                             // Pos = 0
        for (int wcode = 0; wcode < 729; wcode++) for (int bcode = 0; bcode < 27; bcode++) begin
            // Non-mutating base-3 decode. A first version used "automatic int wc = wcode, bc = bcode;" with
            // in-place "wc /= 3"; xsim 2022.2 mis-decoded it (wcode=0 gave W2 = -1 -1 0 0 0 0), so that run did
            // not cover the stated domain. Its result is kept as exh_result_bad_decode.txt.
            for (int k = 0; k < K; k++) for (int j = 0; j < H; j++) W2[k][j] = (wcode / p3(k * H + j)) % 3 - 1;
            for (int k = 0; k < K; k++) B2[k] = (bcode / p3(k)) % 3 - 1;
            for (int k = 0; k < K; k++) begin bsum += B2[k]; for (int j = 0; j < H; j++) wsum += W2[k][j]; end
            for (int r = 0; r < R; r++) begin
                automatic int k = kofr(r);
                wr(1, r, 0, (SCHEME == 0) ? B2[k] - B2[mofr(r)] : B2[k]);
                for (int j = 0; j < H; j++) wr(0, r, j, (SCHEME == 0) ? W2[k][j] - W2[mofr(r)][j] : W2[k][j]);
            end
            for (int u0 = 0; u0 <= 2; u0++) for (int u1 = 0; u1 <= 2; u1++) begin
                U[0] = u0; U[1] = u1;
                wr(3, 0, 0, u0); wr(3, 1, 0, u1);                   // B1 -> U via the unit's own UCOMP
                for (int h0 = 0; h0 <= u0; h0++) for (int h1 = 0; h1 <= u1; h1++) begin
                    h[0] = h0; h[1] = h1; cases++;
                    @(negedge clk); start = 1; @(negedge clk); start = 0;
                    while (!idle) @(negedge clk);
                    check(0);
                    for (int s = 0; s < H; s++) begin
                        step_h = h[s]; step = 1; @(negedge clk); step = 0;
                        while (!idle) @(negedge clk);
                        check(s + 1);
                    end
                end
            end
        end
        $display("DOMAIN w_sum=%0d b_sum=%0d (expect 0 0: every value of the symmetric domain hit equally)", wsum, bsum);
        if (errors == 0) $display("ALL PASS scheme=%0d cases=%0d checks=%0d certified=%0d", SCHEME, cases, checks, certs);
        else $display("FAILED scheme=%0d errors=%0d cases=%0d checks=%0d", SCHEME, errors, cases, checks);
        $finish;
    end
endmodule
module tb_exh_s0; tb_cert_exh #(.SCHEME(0)) t(); endmodule
module tb_exh_s1; tb_cert_exh #(.SCHEME(1)) t(); endmodule
