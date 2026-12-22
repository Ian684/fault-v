// so2 GLS with SDF back-annotation (copy of power/gls/tb_gls.sv with a settable half period HALF, ns).
`timescale 1ns/1ps
module tb_gls;
    logic clk = 0, reset_n = 0;
    `ifndef HALF
    `define HALF 20
    `endif
    initial begin #100; forever #(`HALF) clk = ~clk; end   // the first edge waits until the wave from time 0 has settled
    wire running, boot_error;
    wire [31:0] status;
`ifndef FV2_TOP
`define FV2_TOP fault_v_asic_top
`endif
    `FV2_TOP dut(.clk(clk), .reset_n(reset_n), .uart_rx(1'b1),
        .gpio_in(2'b00), .running(running), .boot_error(boot_error), .debug_status(status));

    logic [31:0] samples [0:127];
    integer cycle = 0, inputs_done = 0, outputs_done = 0;
    wire pending = dut.\u_soc.u_sio.pend_pop ;
    wire response = dut.\u_soc.sio_rsp_valid ;
    wire [31:0] instruction, address, operand;
    `include "so2.svh"

    initial begin
        $readmemh("stream.hex", samples);
        repeat (10) @(negedge clk);
        reset_n = 1;
        repeat (10) @(negedge clk);
        // Q of loader running flop _123852_, upstream of reset and output buffers.
        force dut.net81 = 1'b1;
        @(negedge clk);
        release dut.net81;
    end

    // A pending pop otherwise stalls forever. Present one available item.
    // Drive the missing 32-bit response only for the CPU MDR capture edge.
    always @(negedge clk) if (running && pending) begin
        if (inputs_done == 128) begin
            $display("WAIT %0d %0d %0d", cycle, inputs_done, outputs_done);
            repeat (1500) @(negedge clk);
            $finish;
        end
        force dut.\u_soc.u_sio.cnt[0] = 1'b1;
        @(negedge clk);
        release dut.\u_soc.u_sio.cnt[0] ;
        if (response !== 1 || address !== 32'h20002000 || instruction[6:0] !== 7'h03)
            $fatal(1, "Bad SIO load %h %h", address, instruction);
        inject_sample();
        @(negedge clk);
        release_sample();
        inputs_done++;
    end

    always @(posedge clk) begin
        cycle++;
        if (cycle > 21 && (running !== 1 || boot_error !== 0 || status[2] !== 0))
            $fatal(1, "Boot/halt %d %b %h", cycle, running, status);
        if (running && response) begin
            if (dut.\u_soc.sio_rsp_err !== 0) $fatal(1, "SIO error");
            if (instruction[6:0] == 7'h23) begin
                if (address !== 32'h20002008 || instruction[14:12] !== 3'b010)
                    $fatal(1, "Bad SIO store");
                $display("OUT %0d %h", cycle, operand);
                outputs_done++;
            end
        end
        if (cycle % 5000 == 0) $display("PROGRESS %d %d %d", cycle, inputs_done, outputs_done);
        if (cycle > 60000) $fatal(1, "Timeout");
    end
`ifdef PROBE
    // Diagnosis: IMEM bank 0 pins and the CPU status on both edges for the first 30 cycles.
    `define B0 dut.\u_soc.u_imem.banks[0].u_sram
    always @(clk) if (cycle <= 30)
        $display("PROBE t=%0t c=%0d clk=%b run=%b st=%h | p0 csb=%b web=%b a=%h do=%h | p1 csb=%b a=%h do=%h",
                 $time, cycle, clk, running, status, `B0 .csb0, `B0 .web0, `B0 .addr0, `B0 .dout0,
                 `B0 .csb1, `B0 .addr1, `B0 .dout1);
    always @(`B0 .clk0 or `B0 .csb0) if (cycle >= 19 && cycle <= 22)
        $display("PINS t=%0.4f clk0=%b csb0=%b addr0=%h", $realtime, `B0 .clk0, `B0 .csb0, `B0 .addr0);
    always @(clk) if (cycle >= 19 && cycle <= 22) $display("PINS t=%0.4f tb_clk=%b", $realtime, clk);
`endif
    `include "probe.svh"
endmodule
