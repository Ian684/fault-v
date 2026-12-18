`timescale 1ns/1ps
// H2C core-top image runner (xsim): boot frame.hex over uart_rx (gpio_in, echo bytes, cycle limit from params.txt),
// log every UART TX byte, stop at halt or the cycle limit, then print GPIO and the LA words. 16 clocks per UART bit.
module tb_h2c_image;
    localparam int BIT = 16;
    bit clk, reset_n;
    logic rx = 1;
    logic [1:0] gin;
    wire tx, running, boot_error, trap_seen;
    wire [3:0] gpio_out; wire [31:0] debug_status, fault_pc, fault_addr, trap_cause;
    always #5 clk = ~clk;
    fault_v_h2c_top #(.UART_CLKS_PER_BIT(BIT)) dut(.clk, .reset_n, .uart_rx(rx), .gpio_in(gin), .uart_tx(tx),
        .running, .boot_error, .trap_seen, .gpio_out, .debug_status, .fault_pc, .fault_addr, .trap_cause);
    logic [7:0] frame [0:1023];
    integer n, gpio, maxcyc, cyc, fd;
    string echo;
    task automatic send(input logic [7:0] b);
        logic [9:0] f; f = {1'b1, b, 1'b0};
        for (int i = 0; i < 10; i++) begin rx = f[i]; repeat (BIT) @(negedge clk); end
    endtask
    // TX monitor: runs for the whole test
    initial forever begin
        logic [7:0] b;
        @(negedge clk);
        if (reset_n && tx === 1'b0) begin
            repeat (BIT / 2) @(negedge clk);
            for (int i = 0; i < 8; i++) begin repeat (BIT) @(negedge clk); b[i] = tx; end
            repeat (BIT) @(negedge clk);
            $display("TX %02h%s", b, tx === 1'b1 ? "" : " BADSTOP");
        end
    end
    initial begin
        // params.txt: gpio maxcyc echo-hex-or-dash (the xsim .bat wrapper drops '=' in plusargs)
        fd = $fopen("params.txt", "r");
        if (fd == 0 || $fscanf(fd, "%d %d %s", gpio, maxcyc, echo) != 3) $fatal(1, "params.txt");
        $fclose(fd);
        if (echo == "-") echo = "";
        gin = gpio[1:0];
        $readmemh("frame.hex", frame);
        n = 0; while (n < 1024 && frame[n] !== 8'bx) n++;
        repeat (5) @(negedge clk); reset_n = 1; repeat (10) @(negedge clk);
        for (int i = 0; i < n; i++) send(frame[i]);
        cyc = 0;
        while (!running) begin @(negedge clk); cyc++; if (boot_error || cyc > 100000) begin
            $display("NOBOOT boot_error=%b", boot_error); $finish; end end
        $display("BOOTED frame_bytes=%0d", n);
        if (echo.len() > 0) begin
            repeat (200) @(negedge clk);
            for (int i = 0; i + 1 < echo.len(); i += 2) begin
                send(echo.substr(i, i + 1).atohex());
                repeat (20 * BIT) @(negedge clk);
            end
        end
        cyc = 0;
        while (!debug_status[2] && cyc < maxcyc) begin @(negedge clk); cyc++; end
        repeat (12 * BIT) @(negedge clk);   // let a last TX byte finish
        $display("END halted=%b cause=%0d gpio=%h fault_pc=%h fault_addr=%h trap_cause=%h trap_seen=%b running=%b",
                 debug_status[2], debug_status[12:9], gpio_out, fault_pc, fault_addr, trap_cause, trap_seen, running);
        $finish;
    end
endmodule
