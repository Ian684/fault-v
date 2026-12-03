`timescale 1ns/1ps
// Fault-V 2.0 G0 microprototype: incremental pairwise-margin certifier (hidden-major head).
//
// State: one signed lower margin L[p] per ordered class pair p=(k,m), k!=m (P = K*(K-1)).
// Box semantics: an unprocessed hidden unit j is known only to lie in [0, U_j]; the initial
// L[p] = (b_k-b_m) + sum_j min(0, D_p,j * U_j) is loaded by firmware (init). When unit j's exact
// value h_j arrives, L[p] += D_p,j*h_j - min(0, D_p,j*U_j)  (the box minimum for that coordinate
// is replaced by its exact contribution). Class k is certified iff L[p] > 0 for every pair (k,*).
// The strict inequality makes the lowest-index argmax tie rule irrelevant.
// Widths: D in [-254,254] (9b), h,U in [0,127] (8b unsigned held in 8b), products fit 17b signed;
// L is WL bits; the model compiler must prove |L| < 2^(WL-1) for all reachable states (checked offline).
module fv2_margin_cert #(
    parameter int K  = 4,
    parameter int P  = K*(K-1),
    parameter int WL = 32
) (
    input  logic                  clk, rst,
    input  logic                  init_valid,
    input  logic [P-1:0][WL-1:0]  init_L,
    input  logic                  step_valid,
    input  logic [7:0]            step_h,
    input  logic [7:0]            step_U,
    input  logic [P-1:0][8:0]     step_D,
    output logic [P-1:0][WL-1:0]  L_out,
    output logic                  certified,
    output logic [$clog2(K)-1:0]  cert_class,
    output logic [15:0]           steps,
    output logic                  contract_err   // sticky: h>U or U>127 seen since init -> never certify
);
    logic signed [WL-1:0] L [P];
    // pair index p -> (k = p / (K-1), m = the (p % (K-1))-th class != k)
    always_ff @(posedge clk) begin
        if (rst) begin
            for (int p = 0; p < P; p++) L[p] <= '0;
            steps <= '0;
            contract_err <= 1'b0;
        end else if (init_valid) begin
            for (int p = 0; p < P; p++) L[p] <= $signed(init_L[p]);
            steps <= '0;
            contract_err <= 1'b0;
        end else if (step_valid) begin
            if (step_h > step_U || step_U > 8'd127) contract_err <= 1'b1;
            for (int p = 0; p < P; p++) begin
                logic signed [8:0]  d;
                logic signed [17:0] dh, du, release_term;
                d  = $signed(step_D[p]);
                dh = d * $signed({1'b0, step_h});
                du = d * $signed({1'b0, step_U});
                release_term = (du < 0) ? du : 18'sd0;        // min(0, D*U)
                L[p] <= L[p] + WL'(dh) - WL'(release_term);
            end
            steps <= steps + 1'b1;
        end
    end
    always_comb begin
        certified  = 1'b0;
        cert_class = '0;
        for (int k = K-1; k >= 0; k--) begin   // at most one k can satisfy all-positive margins
            logic all_pos;
            all_pos = 1'b1;
            for (int q = 0; q < K-1; q++)
                if (!(L[k*(K-1)+q] >= 0)) all_pos = 1'b0;
            if (all_pos && !contract_err) begin certified = 1'b1; cert_class = k[$clog2(K)-1:0]; end
        end
        for (int p = 0; p < P; p++) L_out[p] = L[p];
    end
endmodule
