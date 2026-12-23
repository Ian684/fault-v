`timescale 1ns/1ps
// Runs images on the whole SoC. When the program sets gpio_out[0], the bench waits and then changes gpio_in[0] (PLIC source 7, CLIC
// id 23) and pushes a stream word (source 3, id 19). runs.txt: per line <image> <imem words> <gpio delay> <stream delay> <cycle cap>,
// delay -1 = never. Prints "R <cycle> <pc>" for every retired instruction from the first event on and "L <cycle> <source levels>".
module tb_latency;
    import fault_v_pkg::*;
    logic clk=0; always #5 clk=~clk;
    logic rst=1, boot_valid=0, gpio=0, sin_valid=0; logic [31:0] boot_addr=0, boot_wdata=0; wire boot_ready, halted, retire_valid;
    wire [31:0] retire_pc; wire [3:0] gpio_out; halt_cause_t halt_cause;
    fault_v_soc dut(.clk, .rst, .boot_valid, .boot_addr, .boot_wdata, .boot_wstrb(4'hf), .boot_ready, .gpio_in({1'b0,gpio}),
        .gpio_out, .uart_tx(), .uart_rx(1'b1), .program_status(), .halted, .halt_cause, .fault_pc(), .fault_addr(), .pc(), .state(),
        .retire_valid, .retire_rd_we(), .retire_pc, .retire_instruction(), .retire_rd_data(), .retire_rd_addr(),
        .sin_valid, .sin_data(32'h5a), .sin_ready(), .sout_valid(), .sout_data(), .trap_seen(), .trap_cause(), .seq_busy());
    logic [31:0] image [0:4095]; string name; integer f, n, dg, ds, cap; longint cycle, go; logic [1:0] level;
    wire [1:0] now = {dut.plic_src[7], dut.plic_src[3]};
    initial begin
        f=$fopen("runs.txt","r"); @(negedge clk);
        while ($fscanf(f,"%s %d %d %d %d",name,n,dg,ds,cap)==5) begin
            $readmemh(name,image,0,n-1);
            rst=1; gpio=0; repeat (3) @(negedge clk); boot_valid=1;
            for (int k=0;k<n;k++) begin boot_addr=k*4; boot_wdata=image[k]; @(posedge clk); if (!boot_ready) $fatal(1,"boot"); @(negedge clk); end
            boot_valid=0; repeat (3) @(negedge clk); rst=0; cycle=0; go=-1; level=0;
            $display("BEGIN");
            while (!halted && cycle<cap) begin
                if (go<0 && gpio_out[0]) go=cycle;
                if (go>=0 && dg>=0 && cycle==go+dg) gpio=1;
                sin_valid = go>=0 && ds>=0 && cycle==go+ds;
                #1;
                if (now!=level) begin $display("L %0d %b",cycle,now); level=now; end
                if (go>=0 && retire_valid) $display("R %0d %h",cycle,retire_pc);
                @(negedge clk); cycle=cycle+1;
            end
            $display("END %0d %0d",halted,halt_cause);
        end
        $finish;
    end
endmodule
