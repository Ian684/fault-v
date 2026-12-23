`timescale 1ns/1ps
// Boots an image through the real boot port of the H2T SoC, pushes numbered stream words at irregular times, waits for the
// halt and prints the first 32 words of DMEM. args.txt: <imem.hex> <dmem.hex> <imem words> <stream words> <gap> <cycle cap>
module tb_rtos;
    import fault_v_pkg::*;
    logic clk=0; always #5 clk=~clk;
    logic rst=1, boot_valid=0; logic [31:0] boot_addr=0, boot_wdata=0; wire boot_ready;
    wire halted, sin_ready; halt_cause_t halt_cause; wire [31:0] fault_pc, fault_addr, trap_cause;
    logic sin_valid=0; logic [31:0] sin_data=0;
    fault_v_soc dut(.clk, .rst, .boot_valid, .boot_addr, .boot_wdata, .boot_wstrb(4'hf), .boot_ready, .gpio_in(2'b0),
        .gpio_out(), .uart_tx(), .uart_rx(1'b1), .program_status(), .halted, .halt_cause, .fault_pc, .fault_addr, .pc(), .state(),
        .retire_valid(), .retire_rd_we(), .retire_pc(), .retire_instruction(), .retire_rd_data(), .retire_rd_addr(),
        .sin_valid, .sin_data, .sin_ready, .sout_valid(), .sout_data(), .trap_seen(), .trap_cause, .seq_busy());
    logic [31:0] imem [0:4095], dmem [0:4095]; string fi, fd; integer nimem, nword, gap, af, n; longint cap, cycle=0;
    longint irqs=0, traps=0;
    always @(posedge clk) if (!rst) begin
        cycle <= cycle+1;
        if (dut.u_cpu.trap) begin traps <= traps+1; if (dut.u_cpu.cause[31]) irqs <= irqs+1; end
    end
    integer pushed=0; logic [31:0] lfsr=32'h1234567;
    initial begin
        wait (!rst);
        repeat (gap*4) @(posedge clk);
        while (pushed<nword) begin
            lfsr = {lfsr[30:0], lfsr[31]^lfsr[21]^lfsr[1]^lfsr[0]};
            repeat ((lfsr % (2*gap))+1) @(posedge clk);
            @(negedge clk); sin_valid=1; sin_data=32'h5A000000|pushed;
            @(posedge clk); while (!sin_ready) @(posedge clk);
            @(negedge clk); sin_valid=0; pushed=pushed+1;
        end
    end
    function automatic logic [31:0] peek(input integer i); return dut.u_dmem.banks[0].u_sram.mem[i]; endfunction
    initial begin
        af=$fopen("args.txt","r"); n=$fscanf(af,"%s %s %d %d %d %d",fi,fd,nimem,nword,gap,cap); $fclose(af);
        if (n!=6) $fatal(1,"args.txt");
        for (int k=0;k<4096;k++) begin imem[k]=32'h00100073; dmem[k]=0; end
        $readmemh(fi,imem); $readmemh(fd,dmem);
        @(negedge clk); boot_valid=1;
        for (int k=0;k<8192;k++) begin
            boot_addr = k<4096 ? k*4 : 32'h10000000+(k-4096)*4; boot_wdata = k<4096 ? imem[k] : dmem[k-4096];
            @(posedge clk); if (!boot_ready) $fatal(1,"boot"); @(negedge clk);
        end
        boot_valid=0; repeat (3) @(posedge clk); @(negedge clk); rst=0;
        while (!halted && cycle<cap) @(posedge clk);
        #1 $display("HALT %0d cause=%0d pc=%h addr=%h cycles=%0d traps=%0d irqs=%0d pushed=%0d", halted, halt_cause, fault_pc, fault_addr,
                    cycle, traps, irqs, pushed);
        for (int i=0;i<32;i++) $display("R %0d %h", i, peek(i));
        $finish;
    end
endmodule
