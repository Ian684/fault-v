`timescale 1ns/1ps
// G3 ISA differential: run a raw machine-code program on the Fault-V SoC (whatever RTL set is compiled in) and print
// the commit trace + final DMEM window. Args file trace_args.txt: <imem.hex> <n_imem_words>
module tb_trace;
    import fault_v_pkg::*;
    logic clk = 0; always #5 clk = ~clk;
    logic rst = 1, boot_valid = 0; logic [31:0] boot_addr = 0, boot_wdata = 0; wire boot_ready;
    wire halted, retire_valid, retire_rd_we; wire [31:0] program_status, retire_pc, retire_instruction, retire_rd_data;
    wire [4:0] retire_rd_addr; halt_cause_t halt_cause;
    fault_v_soc #(.IMEM_DELAY(1), .DMEM_DELAY(1), .UART_CLKS_PER_BIT(8)) dut(
        .clk(clk), .rst(rst), .boot_valid(boot_valid), .boot_addr(boot_addr), .boot_wdata(boot_wdata), .boot_wstrb(4'hf),
        .boot_ready(boot_ready), .gpio_in(2'b0), .gpio_out(), .uart_tx(), .program_status(program_status), .halted(halted),
        .halt_cause(halt_cause), .fault_pc(), .fault_addr(), .pc(), .state(), .retire_valid(retire_valid),
        .retire_rd_we(retire_rd_we), .retire_pc(retire_pc), .retire_instruction(retire_instruction),
        .retire_rd_data(retire_rd_data), .retire_rd_addr(retire_rd_addr));
    logic [31:0] imem [0:4095];
    string fi; integer ni, af, n;
    always @(posedge clk) if (!rst && retire_valid)
        $display("T %h %h %0d %h", retire_pc, retire_instruction, retire_rd_we ? retire_rd_addr : 0,
                 retire_rd_we ? retire_rd_data : 32'h0);
    function automatic logic [31:0] peek(input integer index);
        case (index / 512)
            0: return dut.u_dmem.banks[0].u_sram.mem[index % 512];
            default: return 32'bx;
        endcase
    endfunction
    initial begin
        af = $fopen("trace_args.txt", "r"); n = $fscanf(af, "%s %d", fi, ni); $fclose(af);
        for (int k = 0; k < 4096; k++) imem[k] = 32'h00100073;
        $readmemh(fi, imem);
        // zero the first 64 DMEM words through the boot port so the ISS and RTL start from the same state
        @(negedge clk); boot_valid = 1;
        for (int k = 0; k < ni + 64; k++) begin
            if (k < ni) begin boot_addr = k * 4; boot_wdata = imem[k]; end
            else begin boot_addr = 32'h10000000 + (k - ni) * 4; boot_wdata = 0; end
            @(posedge clk); if (!boot_ready) $fatal(1, "boot"); @(negedge clk);
        end
        boot_valid = 0; repeat (3) @(posedge clk); @(negedge clk); rst = 0;
        fork : run
            begin wait (halted); disable run; end
            begin repeat (2000000) @(posedge clk); $display("TIMEOUT"); disable run; end
        join
        repeat (3) @(posedge clk);
        $display("HALT %0d", halt_cause);
        for (int k = 0; k < 64; k++) $display("M %0d %h", k, peek(k));
        $display("END");
        $finish;
    end
endmodule
