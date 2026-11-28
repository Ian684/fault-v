`timescale 1ns/1ps
module tb_cnn;
 logic clk=0,resetn=0,run=0,btn_reset=0;
 logic [1:0] sw=0;
 wire [3:0] led; wire uart_tx; wire [31:0] debug_status;
 logic [7:0] expected[0:151]; integer bytes=0;
 always #10 clk=~clk;
 fault_v_payload_impl dut(.*);
 initial begin $readmemh("expected_uart.mem",expected); end
 initial forever begin
    logic [7:0] value;
    @(negedge uart_tx);#4340;if(uart_tx!==0)$fatal(1,"start");#8680;
    for(integer b=0;b<8;b++)begin value[b]=uart_tx;#8680;end
    if(uart_tx!==1 || bytes>=152 || value!==expected[bytes])$fatal(1,"UART mismatch byte %0d",bytes);
    bytes++;
 end
 initial begin
    repeat(5)@(posedge clk);@(negedge clk);resetn=1;#11000000;
    @(negedge clk);run=1;wait(debug_status[2]);#1;
    if(debug_status!==32'h1205 || led!==5 || bytes!=152)$fatal(1,"CNN result mismatch");
    $display("CNN PAYLOAD PASSED: 152 UART BYTES");$finish;
 end
 initial begin #500000000;$fatal(1,"CNN timeout");end
endmodule
