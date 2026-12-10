`timescale 1ns/1ps
// G7: Fault-V 2.0 SoC end-to-end testbench (fault_v_soc 2.0 = rtl/soc/fv2_soc.sv). Args file soc_args.txt:
//   <imem.hex> <n_imem> <dmem.hex> <scratch.hex> <stream.hex> <n_stream_words> <n_hops> <K> <max_cycles>
// Boots IMEM, DMEM (model + firmware data) and the scratchpad through the 1.0 boot port, then streams the input
// words into the sensor FIFO and logs every result word with its cycle: "OUT <cycle> <hex>". Stops after n_hops
// complete results (header + K logits + class), on HALT, or at max_cycles.
module tb_soc #(parameter int SEQ_P = 1, parameter int SEQ_W = 16, parameter int SEQ_QD = 8, parameter bit SEQ_CERT = 0,
               parameter int SEQ_CSCHEME = 0, parameter int DMEM_DELAY = 1, parameter bit CPU_REQ_REG = 0, parameter bit CPU_REQ_DEC = 0,
               parameter int SIN_GAP = 0);   // sensor: at most one input word every SIN_GAP+1 cycles (0 = back to back)
    import fault_v_pkg::*;
    logic clk = 0; always #5 clk = ~clk;
    logic rst = 1, boot_valid = 0; logic [31:0] boot_addr = 0, boot_wdata = 0; wire boot_ready;
    wire halted, retire_valid, retire_rd_we, uart_tx, sin_ready, sout_valid, seq_busy;
    wire [31:0] program_status, fault_pc, fault_addr, pc, retire_pc, retire_instruction, retire_rd_data, sout_data;
    wire [4:0] retire_rd_addr; wire [3:0] gpio_out; halt_cause_t halt_cause; cpu_state_t state;
    logic sin_valid; logic [31:0] sin_data;
    fault_v_soc #(.IMEM_DELAY(1), .DMEM_DELAY(DMEM_DELAY), .UART_CLKS_PER_BIT(8), .SEQ_P(SEQ_P), .SEQ_W(SEQ_W), .SEQ_QD(SEQ_QD),
                  .SEQ_CERT(SEQ_CERT), .SEQ_CSCHEME(SEQ_CSCHEME), .CPU_REQ_REG(CPU_REQ_REG), .CPU_REQ_DEC(CPU_REQ_DEC)) dut(
        .clk, .rst, .boot_valid, .boot_addr, .boot_wdata, .boot_wstrb(4'hf), .boot_ready, .gpio_in(2'b0), .gpio_out,
        .uart_tx, .program_status, .halted, .halt_cause, .fault_pc, .fault_addr, .pc, .state, .retire_valid,
        .retire_rd_we, .retire_pc, .retire_instruction, .retire_rd_data, .retire_rd_addr,
        .sin_valid, .sin_data, .sin_ready, .sout_valid, .sout_data, .seq_busy);
    logic [31:0] imem [4096], dmem [4096], scr [1024], strm [];
    string fi, fd, fs, fx; integer ni, ns, nh, kk, af, n; longint maxc, cyc = 0, busy_cyc = 0, retired = 0;
    always @(posedge clk) begin cyc++; if (seq_busy) busy_cyc++; if (!rst && retire_valid) retired++; end
    integer sp = 0, outs = 0, hops_done = 0, per = 0, gap = 0;
    // G10 (ADR-0028): engine MAC counter, observed only (no DUT change). SEQ_P = 1: one data issue = one dot4 = 4 MACs.
    longint eng_issues = 0;
    always @(posedge clk) if (!rst && dut.u_seq.u_eng.step && !dut.u_seq.u_eng.is_bias && !dut.u_seq.u_eng.do_abort)
        eng_issues++;
    always @(posedge clk) if (!rst) begin
        if (sin_valid && sin_ready) begin sp <= sp + 1; gap <= SIN_GAP; end
        else if (gap != 0) gap <= gap - 1;
        if (sout_valid) begin
            $display("OUT %0d %h", cyc, sout_data);
            if (sout_data[31:24] == 8'hEE) $display("SEQERR %h", sout_data);
            if (sout_data[31:24] == 8'hF4) $display("MACS %0d %0d", cyc, eng_issues * 4);
            outs++;
            if (outs % (kk + 2) == 0) hops_done++;
        end
    end
    always_comb begin sin_valid = !rst && sp < ns && gap == 0; sin_data = (sp < ns) ? strm[sp] : 0; end
    task automatic bootw(input logic [31:0] a, input logic [31:0] d);
        @(negedge clk); boot_valid = 1; boot_addr = a; boot_wdata = d;
        @(posedge clk); while (!boot_ready) @(posedge clk);
        @(negedge clk); boot_valid = 0;
    endtask
    initial begin
        af = $fopen("soc_args.txt", "r");
        n = $fscanf(af, "%s %d %s %s %s %d %d %d %d", fi, ni, fd, fx, fs, ns, nh, kk, maxc); $fclose(af);
        strm = new[ns];
        $readmemh(fi, imem); $readmemh(fd, dmem); $readmemh(fx, scr); $readmemh(fs, strm);
        for (int k = 0; k < ni; k++) bootw(k * 4, imem[k]);
        for (int k = 0; k < 4096; k++) bootw(32'h10000000 + k * 4, dmem[k]);
        for (int k = 0; k < 1024; k++) bootw(32'h10010000 + k * 4, scr[k]);
        repeat (3) @(posedge clk); @(negedge clk); rst = 0; cyc = 0; busy_cyc = 0; retired = 0;
        fork : run
            begin wait (hops_done >= nh); disable run; end
            begin wait (halted); $display("HALT cause=%0d status=%h", halt_cause, program_status); disable run; end
            begin while (cyc < maxc) @(posedge clk); $display("TIMEOUT"); disable run; end
        join
        $display("END cycles=%0d seq_busy=%0d retired=%0d hops=%0d", cyc, busy_cyc, retired, hops_done);
        $finish;
    end
endmodule
