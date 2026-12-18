`timescale 1ns/1ps
// S5cert companion lemma. The sequencer only requests step when idle.
// All other inputs, including start, maximum and table writes, are free.
module cert_formal(input logic clk, reset, start, request, tbl_we,
    input logic [1:0] tbl_sel, input logic [7:0] tbl_row, tbl_j, x_val, step_h,
    input logic [31:0] tbl_data, input logic [15:0] m1, input logic [4:0] sh1);
    logic started = 0;
    wire rst = !started || reset;
    wire ready, idle, certified, contract_err;
    wire step = request && idle;
    wire [3:0] cert_class;
    wire [7:0] steps, x_f;
    wire [127:0] u_dbg;
    fv2_cert_unit dut(.*);
    always_ff @(posedge clk) begin
        started <= 1;
        if (started) assert ({steps,ready,idle,certified,contract_err,cert_class} == 0);
    end
endmodule
