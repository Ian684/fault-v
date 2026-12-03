`timescale 1ns/1ps
// B4 external baseline: PicoRV32 (YosysHQ, commit ef203c2b, ISC) running the SAME firmware sources as the 1.0
// baselines, with the 1.0 SoC memory map (IMEM 0x0 16 KiB, DMEM 0x1000_0000 16 KiB, status MMIO 0x2000_0000).
// Memory: single native port, ready one cycle after valid (comparable to the 1.0 DMEM delay-1 setting).
// Args file pico_args.txt: <imem.hex> <dmem.hex> <nwin> <g_out word idx>
module tb_picorv32;
    reg clk = 0, resetn = 0;
    always #5 clk = ~clk;
    wire trap, mem_valid, mem_instr; reg mem_ready = 0;
    wire [31:0] mem_addr, mem_wdata; wire [3:0] mem_wstrb; reg [31:0] mem_rdata = 0;
    picorv32 #(.ENABLE_FAST_MUL(1), .ENABLE_DIV(1), .BARREL_SHIFTER(1), .ENABLE_REGS_DUALPORT(1),
               .COMPRESSED_ISA(0), .PROGADDR_RESET(32'h0), .ENABLE_COUNTERS(1)) cpu(
        .clk(clk), .resetn(resetn), .trap(trap), .mem_valid(mem_valid), .mem_instr(mem_instr), .mem_ready(mem_ready),
        .mem_addr(mem_addr), .mem_wdata(mem_wdata), .mem_wstrb(mem_wstrb), .mem_rdata(mem_rdata),
        .mem_la_read(), .mem_la_write(), .mem_la_addr(), .mem_la_wdata(), .mem_la_wstrb(),
        .pcpi_valid(), .pcpi_insn(), .pcpi_rs1(), .pcpi_rs2(), .pcpi_wr(1'b0), .pcpi_rd(32'b0), .pcpi_wait(1'b0),
        .pcpi_ready(1'b0), .irq(32'b0), .eoi(), .trace_valid(), .trace_data());
    reg [31:0] imem [0:4095];
    reg [31:0] dmem [0:4095];
    reg [8*256-1:0] fi, fd; integer nwin, gout, af, n, k;
    integer cycle = 0, last_ts = 0, status = 0, bad_access = 0;
    always @(posedge clk) if (resetn) cycle <= cycle + 1;
    always @(posedge clk) begin
        mem_ready <= 0;
        if (resetn && mem_valid && !mem_ready) begin
            mem_ready <= 1;
            mem_rdata <= 32'h0;
            if (mem_addr < 32'h4000) begin
                if (mem_wstrb != 0) bad_access <= bad_access + 1;    // IMEM is read-only
                mem_rdata <= imem[mem_addr[13:2]];
            end else if (mem_addr >= 32'h10000000 && mem_addr < 32'h10004000) begin
                mem_rdata <= dmem[mem_addr[13:2]];
                if (mem_wstrb[0]) dmem[mem_addr[13:2]][7:0] <= mem_wdata[7:0];
                if (mem_wstrb[1]) dmem[mem_addr[13:2]][15:8] <= mem_wdata[15:8];
                if (mem_wstrb[2]) dmem[mem_addr[13:2]][23:16] <= mem_wdata[23:16];
                if (mem_wstrb[3]) dmem[mem_addr[13:2]][31:24] <= mem_wdata[31:24];
            end else if (mem_addr == 32'h20000000) begin
                if (mem_wstrb != 0) begin
                    status <= mem_wdata;
                    if (mem_wdata >= 2) begin
                        $display("WIN %0d cycles=%0d at=%0d", mem_wdata - 2, cycle - last_ts, cycle);
                        last_ts <= cycle;
                    end
                end
            end else bad_access <= bad_access + 1;
        end
    end
    initial begin
        af = $fopen("pico_args.txt", "r");
        n = $fscanf(af, "%s %s %d %d", fi, fd, nwin, gout);
        $fclose(af);
        for (k = 0; k < 4096; k = k + 1) begin imem[k] = 32'h00100073; dmem[k] = 0; end
        $readmemh(fi, imem); $readmemh(fd, dmem);
        repeat (5) @(posedge clk); resetn = 1;
        fork : run
            begin @(posedge trap); disable run; end
            begin repeat (200000000) @(posedge clk); $display("TIMEOUT"); disable run; end
        join
        $display("HALT trap=%0d status=%0d cycles=%0d bad_access=%0d", trap, status, cycle, bad_access);
        for (k = 0; k < nwin; k = k + 1) $display("OUT %0d %0d", k, $signed(dmem[gout + k]));
        $display("DONE");
        $finish;
    end
endmodule
