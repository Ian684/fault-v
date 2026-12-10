`timescale 1ns/1ps
// B5 external baseline (ADR-0027): CV32E40P (OpenHW, tag cv32e40p_v1.8.3 = 360d2728, Solderpad 0.51) running the SAME
// firmware sources as the 1.0 baselines, with the 1.0 SoC memory map (IMEM 0x0 16 KiB, DMEM 0x1000_0000 16 KiB, status
// MMIO 0x2000_0000). Memories: OBI instruction and data ports (Harvard, like the 1.0 SoC), grant in the request cycle,
// rvalid one cycle later (comparable to the 1.0 delay-1 setting and the B4 ideal memory).
// Parameter COREV_PULP (Xpulp: SIMD, MAC, hardware loops) is set by a generated top (tb_cv_top). FPU = 0.
// The run ends at the firmware's final STATUS = 1 write (CV32E40P has no halt output; EBREAK would trap to mtvec).
// Args file cv_args.txt: <imem.hex> <dmem.hex> <nwin> <g_out word idx> <max cycles>
module tb_cv32e40p #(parameter int COREV_PULP = 0);
    logic clk = 0, rst_n = 0;
    always #5 clk = ~clk;
    logic instr_req, instr_gnt, instr_rvalid; logic [31:0] instr_addr, instr_rdata;
    logic data_req, data_gnt, data_rvalid, data_we; logic [3:0] data_be; logic [31:0] data_addr, data_wdata, data_rdata;
    cv32e40p_top #(.COREV_PULP(COREV_PULP), .COREV_CLUSTER(0), .FPU(0), .ZFINX(0), .NUM_MHPMCOUNTERS(1)) cpu(
        .clk_i(clk), .rst_ni(rst_n), .pulp_clock_en_i(1'b0), .scan_cg_en_i(1'b0),
        .boot_addr_i(32'h0), .mtvec_addr_i(32'h0), .dm_halt_addr_i(32'h0), .hart_id_i(32'h0), .dm_exception_addr_i(32'h0),
        .instr_req_o(instr_req), .instr_gnt_i(instr_gnt), .instr_rvalid_i(instr_rvalid), .instr_addr_o(instr_addr),
        .instr_rdata_i(instr_rdata),
        .data_req_o(data_req), .data_gnt_i(data_gnt), .data_rvalid_i(data_rvalid), .data_we_o(data_we),
        .data_be_o(data_be), .data_addr_o(data_addr), .data_wdata_o(data_wdata), .data_rdata_i(data_rdata),
        .irq_i(32'h0), .irq_ack_o(), .irq_id_o(), .debug_req_i(1'b0), .debug_havereset_o(), .debug_running_o(),
        .debug_halted_o(), .fetch_enable_i(1'b1), .core_sleep_o());
    logic [31:0] imem [0:4095];
    logic [31:0] dmem [0:4095];
    string fi, fd; int nwin, gout, af, n; longint maxcyc;
    longint cycle = 0, last_ts = 0; int status = 0, bad_access = 0; bit finished = 0;
    assign instr_gnt = instr_req;
    assign data_gnt = data_req;
    always_ff @(posedge clk) if (rst_n) cycle <= cycle + 1;
    always_ff @(posedge clk) begin                                   // instruction port
        instr_rvalid <= rst_n && instr_req;
        if (instr_req) instr_rdata <= instr_addr < 32'h4000 ? imem[instr_addr[13:2]] : 32'h0;
        if (rst_n && instr_req && instr_addr >= 32'h4000) bad_access <= bad_access + 1;
    end
    always_ff @(posedge clk) begin                                   // data port
        data_rvalid <= rst_n && data_req;
        if (rst_n && data_req) begin
            data_rdata <= 32'h0;
            if (data_addr < 32'h4000) begin
                if (data_we) bad_access <= bad_access + 1;
                data_rdata <= imem[data_addr[13:2]];
            end else if (data_addr >= 32'h10000000 && data_addr < 32'h10004000) begin
                data_rdata <= dmem[data_addr[13:2]];
                if (data_we) for (int b = 0; b < 4; b++) if (data_be[b]) dmem[data_addr[13:2]][8*b +: 8] <= data_wdata[8*b +: 8];
            end else if (data_addr == 32'h20000000) begin
                if (data_we) begin
                    status <= data_wdata;
                    if (data_wdata >= 2) begin
                        $display("WIN %0d cycles=%0d at=%0d", data_wdata - 2, cycle - last_ts, cycle);
                        last_ts <= cycle;
                    end
                    if (data_wdata == 1) finished <= 1;
                end
            end else bad_access <= bad_access + 1;
        end
    end
    initial begin
        af = $fopen("cv_args.txt", "r");
        if (af == 0) $fatal(1, "cv_args.txt missing");
        n = $fscanf(af, "%s %s %d %d %d", fi, fd, nwin, gout, maxcyc);
        $fclose(af);
        for (int k = 0; k < 4096; k++) begin imem[k] = 32'h0000006f; dmem[k] = 0; end   // j . (never reached)
        $readmemh(fi, imem); $readmemh(fd, dmem);
        repeat (5) @(posedge clk); rst_n = 1;
        fork : run
            begin wait (finished); repeat (2) @(posedge clk); disable run; end
            begin repeat (maxcyc) @(posedge clk); $display("TIMEOUT"); disable run; end
        join
        $display("HALT done=%0d status=%0d cycles=%0d bad_access=%0d", finished, status, cycle, bad_access);
        for (int k = 0; k < nwin; k++) $display("OUT %0d %0d", k, $signed(dmem[gout + k]));
        $display("DONE");
        $finish;
    end
endmodule
