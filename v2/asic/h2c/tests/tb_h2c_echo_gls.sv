`timescale 1ns/1ps
// H2C gate-level UART test (xsim, synthesized netlist h2c_s3, zero delay; copy of tb_h2c_echo.sv with the synthesized
// UART rate 217 clocks per bit and the Wishbone inputs tied idle): boot a short program through the loader on uart_rx, then send one byte on the same
// pin; the program reads it from the H2T UART RX (0x2000_0108), pops it and transmits byte+1 on uart_tx.
// frame.hex: one boot-frame byte per line (built by run_echo_gls.py).
module tb_h2c_echo_gls;
    localparam int BIT = 217;
    bit clk, reset_n;
    logic rx = 1;
    wire tx, running, boot_error, trap_seen;
    wire [3:0] gpio_out; wire [31:0] debug_status, fault_pc, fault_addr, trap_cause;
    always #5 clk = ~clk;
    fault_v_h2c_top dut(.clk, .reset_n, .wbs_cyc_i(1'b0), .wbs_stb_i(1'b0), .wbs_we_i(1'b0), .wbs_sel_i(4'h0),
        .wbs_adr_i(32'h0), .wbs_dat_i(32'h0), .wbs_ack_o(), .wbs_dat_o(), .uart_rx(rx), .gpio_in(2'b0), .uart_tx(tx),
        .running, .boot_error, .trap_seen, .gpio_out, .debug_status, .fault_pc, .fault_addr, .trap_cause);
    logic [7:0] frame [0:255];
    integer n;
    task automatic send(input logic [7:0] b);
        logic [9:0] f; f = {1'b1, b, 1'b0};
        for (int i = 0; i < 10; i++) begin rx = f[i]; repeat (BIT) @(negedge clk); end
    endtask
    task automatic recv(output logic [7:0] b);
        int t; t = 0;
        while (tx !== 1'b0) begin @(negedge clk); t++; if (t > 2000000) $fatal(1, "no start bit"); end
        repeat (BIT / 2) @(negedge clk);
        for (int i = 0; i < 8; i++) begin repeat (BIT) @(negedge clk); b[i] = tx; end
        repeat (BIT) @(negedge clk);
        if (tx !== 1'b1) $fatal(1, "bad stop bit");
    endtask
    initial begin
        logic [7:0] got;
        $readmemh("frame.hex", frame);
        n = 0; while (n < 256 && frame[n] !== 8'bx) n++;
        repeat (5) @(negedge clk); reset_n = 1; repeat (10) @(negedge clk);
        if (running || boot_error) $fatal(1, "state before boot");
        for (int i = 0; i < n; i++) send(frame[i]);
        while (!running) begin @(negedge clk); if (boot_error) $fatal(1, "boot_error"); end
        $display("BOOTED frame_bytes=%0d", n);
        repeat (200) @(negedge clk);
        send(8'h5a);
        recv(got);
        $display("ECHO sent=5a got=%02h running=%b boot_error=%b halted=%b trap_seen=%b", got, running, boot_error,
                 debug_status[2], trap_seen);
        if (got !== 8'h5b) $fatal(1, "wrong echo");
        send(8'hc3);
        recv(got);
        $display("ECHO sent=c3 got=%02h", got);
        if (got !== 8'hc4) $fatal(1, "wrong echo 2");
        $display("PASS");
        $finish;
    end
endmodule
