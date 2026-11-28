`timescale 1ns/1ps
module tb_cnn;
 logic clk=0,resetn=0,btn_reset=0;
 logic [4:0] run=0;
 logic [1:0] sw=0;
 wire [3:0] led; wire uart_tx; wire [31:0] debug_status;
 logic [7:0] expected[0:1835]; logic [18:0] expected_cycles[0:11]; integer bytes=0;
 integer tick=0,start_tick=-1,stop_tick=-1,dma_jobs=0,acc_jobs=0;
 logic dma_prev=0,acc_prev=0;
 always #10 clk=~clk;
 fault_v_payload_impl dut(.*);
 initial begin $readmemh("expected_uart.mem",expected); $readmemh("expected_cycles.mem",expected_cycles); end
 // Independent measurement uses absolute clock ticks, not the DUT counter.
 always @(posedge clk) begin
    tick=tick+1;
    if(dut.rst)begin start_tick=-1;stop_tick=-1;dma_jobs=0;acc_jobs=0;dma_prev=0;acc_prev=0;end
    else begin
        if(dut.u_soc.imem_req_valid && dut.u_soc.imem_req_ready)begin
            if(dut.u_soc.imem_req_addr==dut.bench_start)begin if(start_tick!=-1)$fatal(1,"duplicate start");start_tick=tick;end
            if(dut.u_soc.imem_req_addr==dut.bench_end)begin if(start_tick<0||stop_tick!=-1)$fatal(1,"invalid stop");stop_tick=tick;end
        end
        if(dut.u_soc.dma_busy&&!dma_prev)dma_jobs=dma_jobs+1;
        if(dut.u_soc.acc_busy&&!acc_prev)acc_jobs=acc_jobs+1;
        dma_prev=dut.u_soc.dma_busy;acc_prev=dut.u_soc.acc_busy;
    end
 end
 initial forever begin
    logic [7:0] value;
    @(negedge uart_tx);#4340;if(uart_tx!==0)$fatal(1,"start");#8680;
    for(integer b=0;b<8;b++)begin value[b]=uart_tx;#8680;end
    if(uart_tx!==1 || bytes>=1836 || value!==expected[bytes])$fatal(1,"UART mismatch byte %0d",bytes);
    bytes++;
 end
 initial begin
    repeat(5)@(posedge clk);@(negedge clk);resetn=1;#11000000;
    for(integer c=0;c<12;c++) begin
       @(negedge clk);run=c*2;repeat(10)@(posedge clk);#1;
       if(debug_status!==0 || led!==0)$fatal(1,"reset failed");
       @(negedge clk);run=c*2+1;wait(debug_status[2]);#1;
       if(debug_status[12:0]!==13'h1205 || led!==5 || bytes!=(c+1)*153)$fatal(1,"CNN case %0d mismatch",c);
       if(start_tick<0||stop_tick<=start_tick||stop_tick-start_tick>=524287||debug_status[31:13]!==19'(stop_tick-start_tick))$fatal(1,"counter mismatch %0d",c);
       if(c<8 && debug_status[31:13]!==expected_cycles[c])$fatal(1,"formula mismatch %0d",c);
       if(dma_jobs!=(c>=8?1:0)||acc_jobs!=(c>=8?4:0))$fatal(1,"engine activity mismatch %0d",c);
       $display("CNN SELECTOR %0d PASS cycles=%0d dma=%0d acc=%0d",c,debug_status[31:13],dma_jobs,acc_jobs);
    end
    $display("CNN BENCHMARK PASSED: 1836 UART BYTES / 12 SELECTIONS");$finish;
 end
 initial begin #1000000000;$fatal(1,"CNN timeout");end
endmodule
