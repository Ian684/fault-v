`timescale 1ns/1ps
module seq_formal(input logic [23:0] replies, input logic clk, reset, we, command, mem_fault, cancel, cert_we, w_ready,
    input logic [1:0] irq_ack, cmd_op, input logic [3:0] cmd_id,
    input logic [15:0] cmd_arg, cert_addr, input logic [7:0] addr, status,
    input logic [31:0] data, cert_wdata, ra_data, rb_data);
    logic started = 0;
    always_ff @(posedge clk) started <= 1;
    // One-step lemmas start with arbitrary state, including all context bits.
`ifdef LOCAL
    wire rst = reset;
`elsif S4
    logic [7:0] cycle = 0;
    always_ff @(posedge clk) cycle <= cycle + 1;
    wire rst = !started;
    wire cmd_valid = 0;
    wire [4:0] i = cycle - 1;
    wire [7:0] target = i < 5 ? 'h80+i : i < 10 ? 'h88+i-5 :
                        i < 15 ? 'h90+i-10 : i == 15 ? 'h98 : 'hc0+i-16;
    wire [7:0] stat_addr = i < 15 ? target-'h70 : i == 15 ? 'h31 : target;
    logic [31:0] saved [32];
    wire cfg_we = cycle <= 32 || (cycle >= 65 && cycle <= 128);
    wire [31:0] cfg_wdata = cycle >= 97 ? saved[i] : data;
    wire [7:0] cfg_addr = target;
`else
    wire rst = !started || reset;
`endif
`ifndef S4
    wire cmd_valid = command && !we;
    wire [31:0] cfg_wdata = data;
    wire [7:0] cfg_addr = addr;
    wire ctx = (addr >= 'h80 && addr <= 'h98) || (addr >= 'hc0 && addr <= 'hcf);
`ifdef S5
    wire cfg_we = we && !ctx;
    wire [7:0] stat_addr = (status == 'h31 || (status >= 'hc0 && status <= 'hcf)) ? 0 : status;
`else
    wire cfg_we = we;
    wire [7:0] stat_addr = status;
`endif
`endif
`ifdef NO_CERT
    localparam CERT = 0;
`else
    localparam CERT = 1;
`endif
    wire cmd_ready, busy, err, ra_en, rb_en, w_valid;
    wire [13:0] ra_addr, rb_addr, w_addr;
    wire [31:0] stat_rdata, w_data;
    wire [1:0] irq_flags;
    fv2_seq #(.NR(5),.NL(8),.CERT_EN(CERT)) dut(
`ifdef S4
        .mem_fault(1'b0),
`endif
        .*);

`ifdef S1
    // The reference suppresses only non-idle context writes. Normal command
    // progress, including writes by a completing job, must match exactly.
    `define COMPARE
`elsif S5
    `define COMPARE
`endif
`ifdef COMPARE
    wire ready2, busy2, err2, ae, be, valid2;
    wire [13:0] aa, ba, wa;
    wire [31:0] stat2, wd;
    wire [1:0] irq2;
`ifdef S1
    for (genvar r=0; r<5; r++) always_ff @(posedge clk) if (started)
        assert ({dut.hi[r],dut.slot_hi[r],dut.rd_lo[r]} ==
                {refseq.hi[r],refseq.slot_hi[r],refseq.rd_lo[r]});
    for (genvar x=0; x<64; x++) always_ff @(posedge clk) if (started)
        assert (dut.xmax_mem[x] == refseq.xmax_mem[x]);
    always_ff @(posedge clk) if (started)
        assert ({dut.epoch_mask,dut.inited,dut.st} == {refseq.epoch_mask,refseq.inited,refseq.st});
    // The table port and reset are shared inputs. Also compare every
    // sequencer-driven input to the abstract CERT unit.
    always_ff @(posedge clk) if (started)
        assert ({dut.c_init,dut.c_step,dut.c_xval,dut.g_cert.u_cert.step_h,
                 dut.g_cert.u_cert.m1,dut.g_cert.u_cert.sh1} ==
                {refseq.c_init,refseq.c_step,refseq.c_xval,refseq.g_cert.u_cert.step_h,
                 refseq.g_cert.u_cert.m1,refseq.g_cert.u_cert.sh1});
    fv2_seq #(.NR(5),.NL(8),.CERT_EN(CERT)) refseq(
        .cfg_we(cfg_we && (!ctx || dut.st == 0)),
`else
    old_seq #(.NR(5),.NL(8),.CERT_EN(CERT)) refseq(
`endif
        .cmd_ready(ready2),.busy(busy2),.err(err2),.ra_en(ae),.rb_en(be),.w_valid(valid2),
        .ra_addr(aa),.rb_addr(ba),.w_addr(wa),.stat_rdata(stat2),.w_data(wd),.irq_flags(irq2),.*);
    always_ff @(posedge clk) if (started) assert (dut.fr < 5);
    always_ff @(posedge clk) if (started)
        assert ({cmd_ready,busy,err,ra_en,rb_en,w_valid,ra_addr,rb_addr,w_addr,stat_rdata,w_data,irq_flags}
             == {ready2,busy2,err2,ae,be,valid2,aa,ba,wa,stat2,wd,irq2});
`endif

    // Canonical register image in save order. Independent of status decode.
    wire [31:0] image [32];
    for (genvar r=0; r<5; r++) begin
        assign image[r] = dut.hi[r];
        assign image[5+r] = dut.slot_hi[r];
        assign image[10+r] = dut.rd_lo[r];
    end
    assign image[15] = dut.epoch_mask;
    for (genvar x=0; x<16; x++)
        assign image[16+x] = {dut.xmax_mem[4*x+3],dut.xmax_mem[4*x+2],
                              dut.xmax_mem[4*x+1],dut.xmax_mem[4*x]};

`ifdef S4
    always_ff @(posedge clk) begin
        if (cycle >= 33 && cycle <= 64) saved[i] <= stat_rdata;
        if (started) assert (cmd_ready && !err);
    end
    for (genvar j=0; j<32; j++) begin
        logic [31:0] original;
        always_ff @(posedge clk) begin
            if (cycle == 33) original <= image[j];
            if (cycle == 129) assert (image[j] == original);
        end
    end
`endif

    wire idle = dut.st == 0;
    wire fill = dut.st == 1;
`ifdef S2
    // Prove both the read mux and the idle transition (including hold)
    // from arbitrary state. Iterate the latter until the next command.
    for (genvar j=0; j<32; j++) begin
        localparam integer WR = j<5 ? 128+j : j<10 ? 136+j-5 : j<15 ? 144+j-10 :
                                j==15 ? 152 : 192+j-16;
        localparam integer RD = j<15 ? WR-112 : j==15 ? 49 : WR;
        localparam integer WIDTH = j==15 ? 5 : j>=16 ? 32 : j>=5 && j<10 ? 15 : 16;
        logic [31:0] expected;
        always_ff @(posedge clk) begin
            if (status == RD)
                assert (stat_rdata == ((j>=16 && !idle) ? 0 : image[j]));
            expected <= we && addr == WR ? 32'(data[WIDTH-1:0]) : image[j];
            if (started && $past(idle && !rst && !cmd_valid && !mem_fault))
                assert (idle && image[j] == expected);
        end
    end
`endif

`ifdef S3
    // Local induction steps for the lexicographic (ring,word) walk.
    wire [2:0] ring = dut.fr;
    wire [14:0] word_no = dut.fw;
    wire [4:0] mask = dut.epoch_mask;
    wire active = !rst && !mem_fault && fill && ring < 5;
    wire issue = (mask == 0 || mask[ring]) && word_no < dut.r_words[ring];
    wire finish = !issue && ring == 4;
    wire launch = !rst && !mem_fault && (idle || dut.st == 7) && cmd_valid && cmd_op == 0;
    wire clear_x = dut.x_ring < 5 && (mask == 0 || mask[dut.x_ring]);
    always_ff @(posedge clk) begin
        if (active) begin
            assert (w_valid == issue);
            if (issue) assert (w_data == 0 && w_addr == 14'(dut.r_base[ring] + word_no));
        end
        if (started && $past(launch)) assert (fill && ring == 0 && word_no == 0);
        if (started && $past(active)) begin
            if ($past(finish)) assert (idle && dut.inited && dut.done_pending);
            else if ($past(issue))
                assert (fill && ring == $past(ring) && word_no == $past(word_no + 15'(w_ready)));
            else assert (fill && ring == $past(ring)+1 && word_no == 0);
        end
        if (started && $past(active || launch))
            assert (mask == $past(mask) && dut.x_ring == $past(dut.x_ring));
    end
    for (genvar r=0; r<5; r++) begin
        wire [14:0] cap = dut.r_cap[r];
        wire [14:0] words = (32'(cap) * dut.r_fb[r]) >> 2;
        wire [46:0] state_r = {dut.hi[r],dut.slot_hi[r],dut.rd_lo[r]};
        wire reset_r = active && finish && (mask == 0 || mask[r]);
        always_ff @(posedge clk) if (started && $past(active || launch)) begin
            assert (dut.r_words[r] == $past(words));
            assert ({dut.r_base[r],cap,dut.r_fb[r]} == $past({dut.r_base[r],cap,dut.r_fb[r]}));
            if ($past(reset_r))
                assert (state_r == {16'hffff,($past(cap)==0 ? 15'd0 : $past(cap)-15'd1),16'd0});
            else assert (state_r == $past(state_r));
        end
    end
    for (genvar x=16; x<32; x++) always_ff @(posedge clk)
        if (started && $past(active || launch))
            assert (image[x] == ($past(active && clear_x) ? 0 : $past(image[x])));
`endif
endmodule
