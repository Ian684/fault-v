`timescale 1ns/1ps
module tb_cnn;
 logic clk=0,resetn=0,btn_reset=0;
 logic [2:0] run=0;
 logic [1:0] sw=0;
 wire [3:0] led; wire uart_tx; wire [31:0] debug_status;
 logic [7:0] expected[0:611]; integer bytes=0;
 always #10 clk=~clk;
 fault_v_payload_impl dut(.*);
 initial $readmemh("expected_uart.mem",expected);
 initial forever begin
    logic [7:0] value;
    @(negedge uart_tx);#4340;if(uart_tx!==0)$fatal(1,"start");#8680;
    for(integer b=0;b<8;b++)begin value[b]=uart_tx;#8680;end
    if(uart_tx!==1 || bytes>=612 || value!==expected[bytes])$fatal(1,"UART mismatch byte %0d",bytes);
    bytes++;
 end
 initial begin
    repeat(5)@(posedge clk);@(negedge clk);resetn=1;#11000000;
    for(integer c=0;c<4;c++) begin
       @(negedge clk);run=c*2;repeat(10)@(posedge clk);#1;
       if(debug_status!==0 || led!==0)$fatal(1,"reset failed");
       @(negedge clk);run=c*2+1;wait(debug_status[2]);#1;
       if(debug_status!==32'h1205 || led!==5 || bytes!=(c+1)*153)$fatal(1,"CNN case %0d mismatch",c);
       $display("CNN CASE %0d PASS",c);
    end
    $display("CNN PAYLOAD PASSED: 612 UART BYTES / 4 CASES");$finish;
 end
 initial begin #500000000;$fatal(1,"CNN timeout");end
endmodule
