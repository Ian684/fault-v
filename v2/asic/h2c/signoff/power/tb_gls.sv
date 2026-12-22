`timescale 1ns/1ps
// H2C speech inference through the management Wishbone only (RTL or the signed-off netlist, no delays).
// IMEM and DMEM are written over LOAD_ADDR/LOAD_DATA, the core is released with CTRL = 3, samples go in through
// STREAM_IN and results come out of STREAM_OUT. The scratchpad (not reachable from the bus) is preloaded by scratch.svh.
// Nothing inside the design is forced. params.txt: imem words, dmem words, sensor words, words per hop, output words.
module tb_gls;
    localparam logic [31:0] CTRL = 32'h30000000, STATUS = CTRL+4, LOAD_ADDR = CTRL+8,
        LOAD_DATA = CTRL+12, STREAM_IN = CTRL+16, STREAM_OUT = CTRL+20, LEVEL = CTRL+24, ID = CTRL+28;
    logic clk = 0, reset_n = 0, req = 0, we = 0;
    logic [31:0] adr = 0, data = 0;
    wire ack, tx, running, boot_error, trap_seen;
    wire [31:0] dout, debug_status, fault_pc, fault_addr, trap_cause;
    wire [3:0] gpio_out;
    logic [31:0] imem [0:4095], dmem [0:4095], samples [0:4095];
    integer ni, nd, ns, hop, no, fd, cycle = 0, fed = 0, got = 0;
    logic [31:0] r;
    `include "half.svh"
    initial begin #(`START); forever #(`HALF) clk = ~clk; end   // with delays: the first edge waits until the wave from time 0 has settled
    always @(posedge clk) cycle <= cycle + 1;

`ifdef IND
    wire #(`IND) req_d = req; wire #(`IND) we_d = we; wire [31:0] #(`IND) adr_d = adr; wire [31:0] #(`IND) data_d = data;
    `define P(x) x``_d
`else
    `define P(x) x
`endif
    fault_v_h2c_top dut(
        .clk(clk), .reset_n(reset_n), .uart_rx(1'b1), .uart_tx(tx), .gpio_in(2'b00), .gpio_out(gpio_out),
        .running(running), .boot_error(boot_error), .trap_seen(trap_seen), .debug_status(debug_status),
        .fault_pc(fault_pc), .fault_addr(fault_addr), .trap_cause(trap_cause),
        .wbs_cyc_i(`P(req)), .wbs_stb_i(`P(req)), .wbs_we_i(`P(we)), .wbs_sel_i({4{`P(req)}}),
        .wbs_adr_i(`P(adr)), .wbs_dat_i(`P(data)), .wbs_ack_o(ack), .wbs_dat_o(dout));
    `include "scratch.svh"
    `include "probe.svh"

    task bus(input logic wr, input logic [31:0] a, input logic [31:0] d, output logic [31:0] q);
        integer edges;
        begin
            req = 1; we = wr; adr = a; data = d; edges = 0;
            @(posedge clk);
            while (ack !== 1'b1) begin
                edges = edges + 1;
                if (edges > 3) $fatal(1, "ACK timeout %h", a);
                @(posedge clk);
            end
            q = dout;
            @(negedge clk);
            req = 0; we = 0;
        end
    endtask
    task drain;  // take every result that is waiting
        begin
            bus(0, LEVEL, 0, r);
            while (r[10:8] != 0) begin
                bus(0, STREAM_OUT, 0, r);
                $display("OUT %0d %h", cycle, r);
                got = got + 1;
                bus(0, LEVEL, 0, r);
            end
        end
    endtask

    initial begin
        fd = $fopen("params.txt", "r");
        if (fd == 0 || $fscanf(fd, "%d %d %d %d %d", ni, nd, ns, hop, no) != 5) $fatal(1, "params.txt");
        $fclose(fd);
        $readmemh("imem.hex", imem, 0, ni-1);
        $readmemh("dmem.hex", dmem, 0, nd-1);
        $readmemh("stream.hex", samples, 0, ns-1);
        repeat (10) @(negedge clk);
        reset_n = 1;
        repeat (10) @(negedge clk);
        bus(0, ID, 0, r);
        if (r !== 32'h46563201) $fatal(1, "ID %h", r);
        bus(1, CTRL, 1, r);
        bus(1, LOAD_ADDR, 0, r);
        for (int i = 0; i < ni; i++) bus(1, LOAD_DATA, imem[i], r);
        bus(1, LOAD_ADDR, 32'h10000000, r);
        for (int i = 0; i < nd; i++) bus(1, LOAD_DATA, dmem[i], r);
        bus(0, STATUS, 0, r);
        if (r !== 0) $fatal(1, "load status %h", r);
        bus(1, CTRL, 3, r);
        if (running !== 1 || boot_error !== 0) $fatal(1, "release");
        $display("BOOTED %0d", cycle);
        while (got < no) begin
            drain;
            if (r[0] === 1'b0 && fed < ns) begin
                bus(1, STREAM_IN, samples[fed], r);
                fed = fed + 1;
                if (fed == ns) $display("FED %0d", cycle);
            end
            if (debug_status[2] !== 0) $fatal(1, "halt %h pc %h", debug_status, fault_pc);
            if (cycle > 400000) $fatal(1, "timeout got %0d fed %0d", got, fed);
        end
        bus(0, STATUS, 0, r);
        $display("STATUS %h", r);
        $display("DONE %0d", cycle);
        repeat (2000) @(negedge clk);  // the core waits for the next sample, the bus is quiet
        $display("QUIET %0d", cycle);
        $finish;
    end
endmodule
