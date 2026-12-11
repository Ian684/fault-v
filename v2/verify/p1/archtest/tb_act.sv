`timescale 1ns/1ps
// P1 arch-test bench for the H2 SoC (fault_v_soc = rtl/soc/fv2_soc.sv): boot-load IMEM and DMEM images, run to halt,
// dump the signature window. Args file act_args.txt: <imem.hex> <n_imem> <dmem.hex> <n_dmem> <sig_word_lo> <sig_word_hi>
module tb_act;
    import fault_v_pkg::*;
    logic clk = 0; always #5 clk = ~clk;
    logic rst = 1, boot_valid = 0; logic [31:0] boot_addr = 0, boot_wdata = 0; wire boot_ready;
    wire halted; wire [31:0] program_status, fault_pc, fault_addr; halt_cause_t halt_cause;
    fault_v_soc #(.IMEM_DELAY(1), .DMEM_DELAY(1), .UART_CLKS_PER_BIT(8)) dut(
        .clk(clk), .rst(rst), .boot_valid(boot_valid), .boot_addr(boot_addr), .boot_wdata(boot_wdata), .boot_wstrb(4'hf),
        .boot_ready(boot_ready), .gpio_in(2'b0), .gpio_out(), .uart_tx(), .program_status(program_status), .halted(halted),
        .halt_cause(halt_cause), .fault_pc(fault_pc), .fault_addr(fault_addr), .pc(), .state(), .retire_valid(),
        .retire_rd_we(), .retire_pc(), .retire_instruction(), .retire_rd_data(), .retire_rd_addr());
    logic [31:0] imem [0:4095], dmem [0:4095];
    string fi, fd; integer ni, nd, lo, hi, af, n;
    function automatic logic [31:0] peek(input integer index);
        case (index / 512)
            0: return dut.u_dmem.banks[0].u_sram.mem[index % 512];
            1: return dut.u_dmem.banks[1].u_sram.mem[index % 512];
            2: return dut.u_dmem.banks[2].u_sram.mem[index % 512];
            3: return dut.u_dmem.banks[3].u_sram.mem[index % 512];
            4: return dut.u_dmem.banks[4].u_sram.mem[index % 512];
            5: return dut.u_dmem.banks[5].u_sram.mem[index % 512];
            6: return dut.u_dmem.banks[6].u_sram.mem[index % 512];
            7: return dut.u_dmem.banks[7].u_sram.mem[index % 512];
            default: return 32'bx;
        endcase
    endfunction
    task automatic load(input logic [31:0] a, input logic [31:0] d);
        boot_addr = a; boot_wdata = d; @(posedge clk); if (!boot_ready) $fatal(1, "boot"); @(negedge clk);
    endtask
    initial begin
        af = $fopen("act_args.txt", "r"); n = $fscanf(af, "%s %d %s %d %d %d", fi, ni, fd, nd, lo, hi); $fclose(af);
        $readmemh(fi, imem); $readmemh(fd, dmem);
        @(negedge clk); boot_valid = 1;
        for (int k = 0; k < ni; k++) load(k * 4, imem[k]);
        for (int k = 0; k < nd; k++) load(32'h10000000 + k * 4, dmem[k]);
        boot_valid = 0; repeat (3) @(posedge clk); @(negedge clk); rst = 0;
        fork : run
            begin wait (halted); disable run; end
            begin repeat (3000000) @(posedge clk); $display("TIMEOUT"); disable run; end
        join
        repeat (3) @(posedge clk);
        $display("HALT %0d %h %h", halt_cause, fault_pc, fault_addr);
        for (int k = lo; k < hi; k++) $display("S %h", peek(k));
        $display("END");
        $finish;
    end
endmodule
