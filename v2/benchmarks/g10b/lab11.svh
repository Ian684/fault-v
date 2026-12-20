// Inserted inside a private copy of tb_soc only for --overhead.
// Count post-reset SRAM transfers. Region ports reflect arbitration.
longint ticks = 0, started = 0, ir = 0, dr = 0, dw = 0, sr = 0, sw = 0;
integer peak = 0;
localparam int STACK_WORD = @STACK_WORD@;
localparam logic [31:0] PAINT = 32'ha55ac33c;

always @(posedge clk) if (!rst) begin
    ticks++;
    if (dut.u_seq.e_accept) started = ticks;
    if (dut.u_seq.e_done)
        $display("LAB_JOB %0d %0d", dut.u_seq.e_cur, ticks - started + 1);
    if (dut.imem_req_valid && dut.imem_req_ready) ir += 4;
    if (dut.u_dmem.ram_fire) begin
        if (dut.u_dmem.req_write) dw += $countones(dut.u_dmem.req_wstrb);
        else dr += 4;
    end
    if (dut.u_scratch.ram_fire) begin
        if (dut.u_scratch.req_write) sw += $countones(dut.u_scratch.req_wstrb);
        else sr += 4;
    end
    if (dut.u_dmem.eng_owns) begin
        if (dut.u_dmem.ra_en) dr += 4;
        if (dut.u_dmem.rb_en) dr += 4;
        if (dut.u_dmem.w_en) dw += 4;
    end
    if (dut.u_scratch.eng_owns) begin
        if (dut.u_scratch.ra_en) sr += 4;
        if (dut.u_scratch.rb_en) sr += 4;
        if (dut.u_scratch.w_en) sw += 4;
    end
    // F4 is the third word from the end of each stamped frame.
    if (sout_valid && sout_data[31:24] == 8'hf4) begin
        for (int k = STACK_WORD; k < 4096; k++)
            if (dut.u_dmem.banks[7].u_sram.mem[k-3584] !== PAINT && peak < (4096-k)*4)
                peak = (4096-k)*4;
        $display("LAB_HOP %0d %0d %0d %0d %0d %0d", ir, dr, dw, sr, sw, peak);
    end
end
