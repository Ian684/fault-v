// H2 with built-in self test and scan compression: the scan netlist of flow.sh and h2l_test.
module h2l_top #(parameter int LEN = 126) (
    input  logic        clk, reset_n, uart_rx,
    input  logic [1:0]  gpio_in,
    output logic        uart_tx, running, boot_error,
    output logic [3:0]  gpio_out,
    output logic [31:0] debug_status, fault_pc, fault_addr,
    input  logic [1:0]  mode,
    input  logic        start, ch_shift, ch_clear,
    input  logic [`H2L_CIN-1:0]  ch_in,
    output logic [`H2L_COUT-1:0] ch_out,
    output logic        busy, done, pass
`ifdef H2L_FAULT
    , input logic [31:0] fault
`endif
);
    logic test_mode, scan_enable;
    logic [`H2L_CH-1:0] scan_in, scan_out;
    h2l_test #(.LEN(LEN)) u_test (.*);
    fault_v_asic_top u_core (.clk, .reset_n(reset_n | test_mode), .uart_rx, .gpio_in, .uart_tx, .running, .boot_error, .gpio_out, .debug_status, .fault_pc,
        .fault_addr, .test_mode, .scan_enable_0(scan_enable),
`ifdef H2L_FAULT
        .fault,
`endif
        `H2L_CHAINS);
endmodule
