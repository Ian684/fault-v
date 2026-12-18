`timescale 1ns/1ps
module tb_h2c_wb;
    localparam int BIT = 16;
    localparam logic [31:0] CTRL = 32'h30000000, STATUS = CTRL+4, LOAD_ADDR = CTRL+8,
        LOAD_DATA = CTRL+12, STREAM_IN = CTRL+16, STREAM_OUT = CTRL+20, LEVEL = CTRL+24, ID = CTRL+28;
    bit clk, reset_n, req, we;
    logic [3:0] sel;
    logic [31:0] adr, data;
    wire ack, tx, running, boot_error, trap_seen;
    wire [31:0] dout, debug_status, fault_pc, fault_addr, trap_cause;
    wire [3:0] gpio_out;
    integer gpio, n, mode, fd;
    logic [31:0] words [0:4095];
    always #5 clk = ~clk;
    fault_v_h2c_top #(.UART_CLKS_PER_BIT(BIT)) dut(
        .clk, .reset_n, .uart_rx(1'b1), .uart_tx(tx), .gpio_in(gpio[1:0]), .gpio_out,
        .running, .boot_error, .trap_seen, .debug_status, .fault_pc, .fault_addr, .trap_cause,
        .wbs_cyc_i(req), .wbs_stb_i(req), .wbs_we_i(we), .wbs_sel_i(sel),
        .wbs_adr_i(adr), .wbs_dat_i(data), .wbs_ack_o(ack), .wbs_dat_o(dout));

    // Start at a falling edge. Hold through the rising edge sampling ACK.
    task automatic bus(input bit wr, input logic [31:0] a, d, input logic [3:0] mask,
                       output logic [31:0] r);
        int edges;
        req = 1; we = wr; adr = a; data = d; sel = mask;
        edges = 0;
        do begin
            @(posedge clk);
            edges++;
            if (edges > 2) $fatal(1, "ACK timeout %h", a);
        end while (ack !== 1'b1);
        r = dout;
        @(negedge clk);
        req = 0;
        if (ack !== 0) $fatal(1, "ACK held %h", a);
    endtask
    task automatic wr32(input logic [31:0] a, d);
        logic [31:0] r;
        bus(1, a, d, 15, r);
    endtask
    task automatic check32(input logic [31:0] a, want);
        logic [31:0] r;
        bus(0, a, 0, 15, r);
        if (r !== want) $fatal(1, "%h got %h expected %h", a, r, want);
    endtask
    task automatic reject(input bit wr, input logic [31:0] a, d, input logic [3:0] mask);
        logic [31:0] r;
        bus(wr, a, d, mask, r);
        if (r !== 0) $fatal(1, "illegal read data");
        repeat (3) @(negedge clk);
        bus(0, STATUS, 0, 15, r);
        if (r[4] !== 1) $fatal(1, "missing sticky error %h", a);
        wr32(STATUS, 16);
        bus(0, STATUS, 0, 15, r);
        if (r[4] !== 0) $fatal(1, "error clear");
    endtask

    function automatic logic [31:0] sample(input int i);
        return 32'hffffffff - i * 32'h01020305;
    endfunction
    task automatic stream_test;
        logic [31:0] level;
        for (int i = 0; i < 64; i += 4) begin
            for (int j = 0; j < 4; j++) begin
                bus(0, LEVEL, 0, 15, level);
                if (level[0] !== 0) $fatal(1, "unexpected input stall");
                wr32(STREAM_IN, sample(i+j));
            end
            do bus(0, LEVEL, 0, 15, level); while (level !== 32'h400);
            check32(STATUS, 1);
            for (int j = 0; j < 4; j++) begin
                check32(STREAM_OUT, sample(i+j)+1);
                check32(LEVEL, (3-j) << 8);
            end
        end
        repeat (500) @(negedge clk);
        check32(LEVEL, 0);
        check32(STATUS, 1);
        $display("STREAM 64 ordered");
        // Separate overload trial. Preserve the oldest four, flag the fifth.
        for (int i = 0; i < 5; i++) wr32(STREAM_IN, i);
        repeat (2000) @(negedge clk);
        check32(LEVEL, 'h400);
        check32(STATUS, 'h21);
        for (int i = 1; i <= 4; i++) check32(STREAM_OUT, i);
        wr32(STATUS, 'h20);
        check32(STATUS, 1);
        reject(0, STREAM_OUT, 0, 15);
        wr32(CTRL, 5);
        check32(CTRL, 1);
        check32(STATUS, 0);
        check32(LEVEL, 0);
        wr32(CTRL, 0);
        check32(CTRL, 0);
    endtask

    initial forever begin
        logic [7:0] b;
        @(negedge clk);
        if (reset_n && tx === 0) begin
            repeat (BIT/2) @(negedge clk);
            for (int i = 0; i < 8; i++) begin repeat (BIT) @(negedge clk); b[i] = tx; end
            repeat (BIT) @(negedge clk);
            if (tx !== 1) $fatal(1, "bad stop bit");
            $display("TX %02h", b);
        end
    end
    initial begin
        repeat (400000) @(posedge clk);
        $fatal(1, "watchdog");
    end
    initial begin
        fd = $fopen("params.txt", "r");
        if (!fd || $fscanf(fd, "%d %d %d", gpio, n, mode) != 3) $fatal(1, "params");
        $fclose(fd);
        $readmemh("image.hex", words, 0, n-1);
        repeat (5) @(negedge clk);
        reset_n = 1;
        repeat (8) @(negedge clk);
        check32(ID, 32'h46563201);
        check32(CTRL, 0);
        reject(0, CTRL+32, 0, 15);
        reject(0, ID+1, 0, 15);
        reject(1, CTRL, 1, 1);
        reject(0, ID, 0, 1);
        reject(1, LOAD_DATA, 0, 15);
        check32(CTRL, 0);
        wr32(CTRL, 1);
        check32(STATUS, 0);
        reject(1, LOAD_ADDR, 'h4000, 15);
        reject(1, LOAD_ADDR, 2, 15);
        wr32(LOAD_ADDR, 'h3ffc);
        wr32(LOAD_DATA, 'h12345678);
        reject(1, LOAD_DATA, 0, 15);
        check32(LOAD_ADDR, 'h4000);
        wr32(LOAD_ADDR, 'h10000000);
        wr32(LOAD_DATA, 1);
        check32(LOAD_ADDR, 'h10000004);
        wr32(LOAD_ADDR, 0);
        for (int i = 0; i < n; i++) wr32(LOAD_DATA, words[i]);
        check32(LOAD_ADDR, 4*n);
        check32(STATUS, 0);
        wr32(CTRL, 3);
        if (running !== 1 || boot_error !== 0) $fatal(1, "release");
        $display("BOOTED words=%0d", n);
        if (mode == 2) stream_test();
        else if (mode == 1) begin
            // K loops forever, leaving the 64 SoC slots and one bridge slot full.
            reject(1, LOAD_DATA, 0, 15);
            for (int i = 0; i < 65; i++) wr32(STREAM_IN, i);
            check32(LEVEL, 1);
            check32(STATUS, 1);
            reject(1, STREAM_IN, 65, 15);
            check32(LEVEL, 1);
            repeat (1000) @(negedge clk);
        end else begin
            wait (debug_status[2] === 1);
            repeat (12*BIT) @(negedge clk);
            check32(STATUS, {28'b0, trap_seen, 3'b101});
        end
        $display("END halted=%b cause=%0d gpio=%h fault_pc=%h fault_addr=%h trap_cause=%h",
                 debug_status[2], debug_status[12:9], gpio_out, fault_pc, fault_addr, trap_cause);
        $display("PASS");
        $finish;
    end
endmodule
