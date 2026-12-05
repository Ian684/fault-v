`timescale 1ns/1ps
// G6 (E31): soundness of fv2_cert_unit on a reduced instance, all values free (anyconst) within the stated ranges.
// K=3 classes, H=2 hidden units, T=1 frame; W2 in [-3,3], B2 in [-8,8]; U_j = b1_j in [0,15] (Pos = 0, M1 = 1,
// sh1 = 0, so the unit's own UCOMP/requant path produces U_j = b1_j); true hidden values h_j in [0, U_j];
// steps arrive at arbitrary cycles ($anyseq enable). WL = 12: every reachable accumulator is bounded by
// 16 + 2*6*15 = 196 in this instance (the full-width obligation for the real models is scripts/g6_widths.py). The harness writes the scheme's tables through the unit's table
// port (coef = W2[k]-W2[m] or W2[k], base = B2(k)-B2(m) or B2(k), Pos = 0, B1 = b1).
// Bound: depth 90 covers table writes, UCOMP, INIT, the box scan and both steps with their scans.
// Assertions (every cycle): certified -> cert_class == argmax(B2 + W2 h) with the lowest-index tie rule;
// no contract error in correct operation; steps <= H.
`ifndef CERT_WL
`define CERT_WL 12
`endif
// SMALL (E31 tractability variant): W2 in [-1,1], B2 in [-2,2], U_j in [0,3], WL = 8 (|acc| <= 2 + 2*2*3 = 14).
module cert_formal #(parameter int SCHEME = 0) (input logic clk);
    localparam int K = 3, H = 2, T = 1, R = (SCHEME == 0) ? K * (K - 1) : K;
    // packed free constants (yosys: no anyconst memories); accessors below
    (* anyconst *) logic [K*H*3-1:0] W2p;
    (* anyconst *) logic [K*5-1:0] B2p;
    (* anyconst *) logic [H*4-1:0] b1p;
    (* anyconst *) logic [H*4-1:0] htp;
    function automatic logic signed [31:0] W2(input int k, input int j); W2 = 32'($signed(W2p[(k*H+j)*3 +: 3])); endfunction
    function automatic logic signed [31:0] B2(input int k); B2 = 32'($signed(B2p[k*5 +: 5])); endfunction
    function automatic logic [3:0] b1(input int j); b1 = b1p[j*4 +: 4]; endfunction
    function automatic logic [3:0] ht(input int j); ht = htp[j*4 +: 4]; endfunction
    logic step_en; assign step_en = $anyseq;
    logic rst, tbl_we, start, step; logic [1:0] tbl_sel; logic [7:0] tbl_row, tbl_j, step_h; logic [31:0] tbl_data;
    wire ready, idle, certified, contract_err; wire [3:0] cert_class; wire [7:0] steps, x_f; wire [H*8-1:0] u_dbg;
    fv2_cert_unit #(.K(K), .H(H), .T(T), .SCHEME(SCHEME), .WL(`CERT_WL)) dut(.clk, .rst, .tbl_we, .tbl_sel, .tbl_row, .tbl_j,
        .tbl_data, .start, .m1(16'd1), .sh1(5'd0), .x_f, .x_val(8'd0), .step, .step_h, .ready, .idle, .certified,
        .cert_class, .steps, .contract_err, .u_dbg);
    always_comb for (int j = 0; j < H; j++) assume (ht(j) <= b1(j));
    always_comb for (int k = 0; k < K; k++) assume (B2(k) >= -8 && B2(k) <= 8);   // 5-bit range is -16..15; restrict
`ifdef SMALL
    always_comb for (int k = 0; k < K; k++) begin
        assume (B2(k) >= -2 && B2(k) <= 2);
        for (int j = 0; j < H; j++) assume (W2(k, j) >= -1 && W2(k, j) <= 1);
    end
    always_comb for (int j = 0; j < H; j++) assume (b1(j) <= 3);
`endif
    // table-write sequencer: coef (R*H), base (R), pos (H*T), b1 (H), then start, then steps
    localparam int NW = R * H + R + H * T + H;
    logic [7:0] cyc = 0; logic [7:0] wi = 0; logic init = 1;
    always_ff @(posedge clk) begin init <= 0; cyc <= cyc + 1; end
    assign rst = init;
    // decode write index wi -> (sel, row, j, data)
    function automatic logic signed [31:0] coef_val(input int r, input int j);
        int k, m;
        if (SCHEME == 0) k = r / (K - 1); else k = r;
        m = r % (K - 1); if (m >= k) m = m + 1;
        if (SCHEME == 0) coef_val = W2(k, j) - W2(m, j); else coef_val = W2(k, j);
    endfunction
    function automatic logic signed [31:0] base_val(input int r);
        int k, m;
        if (SCHEME == 0) k = r / (K - 1); else k = r;
        m = r % (K - 1); if (m >= k) m = m + 1;
        if (SCHEME == 0) base_val = B2(k) - B2(m); else base_val = B2(k);
    endfunction
    always_comb begin
        tbl_we = 0; tbl_sel = 0; tbl_row = 0; tbl_j = 0; tbl_data = 0;
        if (!init && wi < NW) begin
            tbl_we = 1;
            if (wi < R * H) begin tbl_sel = 0; tbl_row = wi / H; tbl_j = wi % H; tbl_data = coef_val(wi / H, wi % H); end
            else if (wi < R * H + R) begin tbl_sel = 1; tbl_row = wi - R * H; tbl_data = base_val(wi - R * H); end
            else if (wi < R * H + R + H * T) begin tbl_sel = 2; tbl_row = wi - R * H - R; tbl_data = 0; end
            else begin tbl_sel = 3; tbl_row = wi - R * H - R - H * T; tbl_data = 32'(b1(wi - R * H - R - H * T)); end
        end
    end
    always_ff @(posedge clk) if (!init && wi <= NW) wi <= wi + 1;
    assign start = !init && wi == NW;
    assign step = idle && step_en && steps < H;
    assign step_h = 8'(ht(steps < H ? steps : 0));
    // reference: argmax of B2 + W2 h (lowest index on ties)
    logic signed [15:0] z [K]; logic [3:0] best;
    always_comb begin
        for (int k = 0; k < K; k++) begin
            z[k] = 16'(B2(k));
            for (int j = 0; j < H; j++) z[k] = z[k] + 16'(W2(k, j)) * 16'(ht(j));
        end
        best = 0;
        for (int k = 1; k < K; k++) if (z[k] > z[best]) best = 4'(k);
    end
    always_comb if (!init) begin
        if (certified) assert (cert_class == best);
        assert (!contract_err);
        assert (steps <= H);
        // UCOMP/requant produced U_j = b1_j (checked on the unit's packed u_dbg port: a hierarchical reference to the
        // unit's U memory mis-evaluated in yosys and gave a spurious PDR counterexample whose trace had U == b1)
        if (ready) assert (u_dbg[7:0] == {4'd0, b1p[3:0]} && u_dbg[15:8] == {4'd0, b1p[7:4]});
    end
`ifdef VACUITY
    // non-vacuity job: this assertion MUST fail (certification, also before any step, is reachable)
    always_comb if (!init) assert (!(certified && steps == 0));
`endif
`ifdef VACUITY2
    // depth-coverage job: this assertion MUST fail within the BMC bound (a complete transaction -- table writes, UCOMP,
    // INIT, scan, both steps and their scans -- fits in the bound, so the bounded check covers whole transactions)
    always_comb if (!init) assert (!(steps == H && idle));
`endif
endmodule
