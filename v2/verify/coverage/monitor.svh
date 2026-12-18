// Supplement v1 with internal states that cannot be recovered at retirement.
always @(posedge clk) if (!rst) begin
    $display("STATE %0d %0d %b%b%b%b%b%b",dut.state,dut.u_seq.st,
             dut.u_seq.u_eng.accept,dut.u_seq.u_eng.issuing,dut.u_seq.u_eng.w_valid,
             dut.u_seq.u_eng.aborting,dut.sin_avail,dut.sin_valid && dut.sin_ready);
    if (dut.u_seq.cmd_valid && dut.u_seq.cmd_ready)
        $display("CMD %0d",dut.u_seq.cmd_op);
    if (dut.s_err) $display("ERR %0d %0d",dut.u_seq.cause,dut.u_seq.eng_cause_r);
end
always @(posedge dut.halted) $display("TERMINAL %0d",dut.state);
