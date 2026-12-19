module tb_top;
  tb_board #(.CPU_REQ_REG(1), .CPU_REQ_DEC(1), .SEQ_CERT(0), .HOP_WORDS(32)) t();
  defparam t.dut.CAND_ID = 4;
  defparam t.dut.UART_CLKS_PER_BIT = 542;
  defparam t.dut.SEQ_CSCHEME = 0;
  initial begin
    $display("CONFIG %d %d %d %d", t.dut.CAND_ID, t.dut.UART_CLKS_PER_BIT, t.dut.SEQ_CERT, t.dut.SEQ_CSCHEME);
    if (t.dut.CAND_ID != 4 || t.dut.UART_CLKS_PER_BIT != 542 ||
        t.dut.SEQ_CERT != 0 || t.dut.SEQ_CSCHEME != 0) $fatal;
  end
endmodule
