// SRAM macro with a test bypass. In test mode the macro is switched off, its 57 input pins are captured in 32 scan flops, and the
// flops replace both read ports. So no unknown value reaches the logic, and the pins in front of the macro can be observed.
module sram_dft (
    input         test_mode,
    input         clk0, csb0, web0,
    input  [3:0]  wmask0,
    input  [8:0]  addr0,
    input  [31:0] din0,
    output [31:0] dout0,
    input         clk1, csb1,
    input  [8:0]  addr1,
    output [31:0] dout1
);
    wire [31:0] q0, q1;
    reg  [31:0] t;
    always @(posedge clk0) t <= {32{test_mode}} & (din0 ^ {7'd0, csb1, csb0, web0, wmask0, addr1, addr0});
    assign dout0 = test_mode ? t : q0;
    assign dout1 = test_mode ? {t[15:0], t[31:16]} : q1;
    sky130_sram_2kbyte_1rw1r_32x512_8 macro (.clk0(clk0), .csb0(csb0 | test_mode), .web0(web0), .wmask0(wmask0), .addr0(addr0), .din0(din0),
        .dout0(q0), .clk1(clk1), .csb1(csb1 | test_mode), .addr1(addr1), .dout1(q1));
endmodule
