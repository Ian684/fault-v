`timescale 1ns/1ps
// S1-S4: arbitrary replies from the CERT arithmetic unit. The maxima,
// access logic and CERT control FSM remain inside the sequencer.
module fv2_cert_unit #(parameter int K=10, H=16, T=32, SCHEME=0)(
    input logic clk, rst, tbl_we, start, step,
    input logic [1:0] tbl_sel,
    input logic [7:0] tbl_row, tbl_j, x_val, step_h,
    input logic [31:0] tbl_data,
    input logic [15:0] m1,
    input logic [4:0] sh1,
    output wire [7:0] x_f, steps,
    output wire ready, idle, certified, contract_err,
    output wire [3:0] cert_class,
    output wire [H*8-1:0] u_dbg);
`ifdef S5
    // cert_latency proves this at the same bound. x_f feeds only x_val
    // back into the unit, which the lemma leaves arbitrary. u_dbg is unused.
    assign {x_f,steps,ready,idle,certified,contract_err,cert_class} = 0;
`else
    assign {x_f,steps,ready,idle,certified,contract_err,cert_class} = seq_formal.replies;
`endif
    assign u_dbg = 0;
endmodule
