`timescale 1ns/1ps
// Verilog shell of fv2_board_impl for the block-design module reference (Vivado 2022.2 does not accept an SV top
// for module references). Parameters are set per candidate by fpga/g8_board/create_project.tcl (CONFIG.*).
module fv2_board_payload #(
    parameter CAND_ID = 32'h0,
    parameter SEQ_P = 1, parameter SEQ_CERT = 0, parameter SEQ_W = 16, parameter SEQ_QD = 8,
    parameter SEQ_CSCHEME = 0, parameter DMEM_DELAY = 1, parameter CPU_REQ_REG = 0, parameter CPU_REQ_DEC = 0, parameter V1SOC = 0, parameter UART_CLKS_PER_BIT = 434
) (
    (* X_INTERFACE_INFO = "xilinx.com:signal:clock:1.0 clk CLK", X_INTERFACE_PARAMETER = "ASSOCIATED_BUSIF S_AXI, ASSOCIATED_RESET resetn" *)
    input wire clk,
    (* X_INTERFACE_INFO = "xilinx.com:signal:reset:1.0 resetn RST", X_INTERFACE_PARAMETER = "POLARITY ACTIVE_LOW" *)
    input wire resetn,
    input wire [7:0] s_axi_awaddr, input wire s_axi_awvalid, output wire s_axi_awready,
    input wire [31:0] s_axi_wdata, input wire [3:0] s_axi_wstrb, input wire s_axi_wvalid, output wire s_axi_wready,
    output wire [1:0] s_axi_bresp, output wire s_axi_bvalid, input wire s_axi_bready,
    input wire [7:0] s_axi_araddr, input wire s_axi_arvalid, output wire s_axi_arready,
    output wire [31:0] s_axi_rdata, output wire [1:0] s_axi_rresp, output wire s_axi_rvalid, input wire s_axi_rready,
    input wire btn_reset,
    output wire [3:0] led,
    output wire uart_tx
);
    fv2_board_impl #(.CAND_ID(CAND_ID), .SEQ_P(SEQ_P), .SEQ_CERT(SEQ_CERT), .SEQ_W(SEQ_W), .SEQ_QD(SEQ_QD),
                     .SEQ_CSCHEME(SEQ_CSCHEME), .DMEM_DELAY(DMEM_DELAY), .CPU_REQ_REG(CPU_REQ_REG), .CPU_REQ_DEC(CPU_REQ_DEC), .V1SOC(V1SOC),
                     .UART_CLKS_PER_BIT(UART_CLKS_PER_BIT)) u_impl (
        .clk(clk), .resetn(resetn),
        .s_axi_awaddr(s_axi_awaddr), .s_axi_awvalid(s_axi_awvalid), .s_axi_awready(s_axi_awready),
        .s_axi_wdata(s_axi_wdata), .s_axi_wstrb(s_axi_wstrb), .s_axi_wvalid(s_axi_wvalid), .s_axi_wready(s_axi_wready),
        .s_axi_bresp(s_axi_bresp), .s_axi_bvalid(s_axi_bvalid), .s_axi_bready(s_axi_bready),
        .s_axi_araddr(s_axi_araddr), .s_axi_arvalid(s_axi_arvalid), .s_axi_arready(s_axi_arready),
        .s_axi_rdata(s_axi_rdata), .s_axi_rresp(s_axi_rresp), .s_axi_rvalid(s_axi_rvalid), .s_axi_rready(s_axi_rready),
        .btn_reset(btn_reset), .led(led), .uart_tx(uart_tx));
endmodule
