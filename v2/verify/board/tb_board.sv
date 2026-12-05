`timescale 1ns/1ps
// G8: the board payload (fv2_board_impl: AXI4-Lite + boot + FIFOs + receipts) driven exactly as the PS host
// driver does (verify/board/fv2_host.py protocol): clear, boot through BOOT_ADDR/BOOT_DATA, run, then per hop push
// HOP/4 input words through IN_DATA (only while IN_LEVEL leaves room) and drain OUT_TS/OUT_DATA.
// Reads soc_args.txt written by verify/soc/run_soc.py (--tb=board) and prints "OUT <stamp> <hex>" like tb_soc, so
// run_soc's oracle check is reused unchanged. Also checks the hardware CRC-32 / count receipts against the words it
// drained, the sticky error bits, ID and PARAMS. AXI master: random valid gaps and random BREADY/RREADY stalls.
module tb_board #(parameter int SEQ_P = 1, parameter bit SEQ_CERT = 0, parameter int SEQ_W = 16,
                  parameter int SEQ_QD = 8, parameter int DMEM_DELAY = 1, parameter bit CPU_REQ_REG = 0, parameter bit CPU_REQ_DEC = 0, parameter int HOP_WORDS = 64,
                  parameter int SEED = 1);
    logic clk = 0; always #5 clk = ~clk;
    logic resetn = 0;
    logic [7:0] awaddr, araddr; logic awvalid = 0, wvalid = 0, bready = 0, arvalid = 0, rready = 0;
    logic [31:0] wdata; wire awready, wready, bvalid, arready, rvalid; wire [1:0] bresp, rresp; wire [31:0] rdata;
    wire [3:0] led; wire uart_tx;
    fv2_board_impl #(.CAND_ID(32'hC02), .SEQ_P(SEQ_P), .SEQ_CERT(SEQ_CERT), .SEQ_W(SEQ_W), .SEQ_QD(SEQ_QD),
                     .DMEM_DELAY(DMEM_DELAY), .CPU_REQ_REG(CPU_REQ_REG), .CPU_REQ_DEC(CPU_REQ_DEC)) dut(
        .clk, .resetn, .s_axi_awaddr(awaddr), .s_axi_awvalid(awvalid), .s_axi_awready(awready), .s_axi_wdata(wdata),
        .s_axi_wstrb(4'hf), .s_axi_wvalid(wvalid), .s_axi_wready(wready), .s_axi_bresp(bresp), .s_axi_bvalid(bvalid),
        .s_axi_bready(bready), .s_axi_araddr(araddr), .s_axi_arvalid(arvalid), .s_axi_arready(arready),
        .s_axi_rdata(rdata), .s_axi_rresp(rresp), .s_axi_rvalid(rvalid), .s_axi_rready(rready),
        .btn_reset(1'b0), .led, .uart_tx);
    int unsigned rs = SEED;
    function automatic int rnd(input int n); rs = rs * 1103515245 + 12345; return (rs >> 16) % n; endfunction
    // AXI-Lite master: address and data may arrive in either order / together; responses stalled at random.
    task automatic axw(input logic [7:0] a, input logic [31:0] d);
        int m; m = rnd(3);
        @(negedge clk);
        if (m != 1) begin awvalid = 1; awaddr = a; end
        if (m != 2) begin wvalid = 1; wdata = d; end
        if (m == 1) begin repeat (rnd(3)) @(negedge clk); awvalid = 1; awaddr = a; end
        if (m == 2) begin repeat (rnd(3)) @(negedge clk); wvalid = 1; wdata = d; end
        do @(posedge clk); while (!(awready && wready));
        @(negedge clk); awvalid = 0; wvalid = 0;
        repeat (rnd(3)) @(negedge clk);
        bready = 1; do @(posedge clk); while (!bvalid);
        if (bresp != 0) $display("ERROR bresp");
        @(negedge clk); bready = 0;
    endtask
    task automatic axr(input logic [7:0] a, output logic [31:0] d);
        @(negedge clk); arvalid = 1; araddr = a;
        do @(posedge clk); while (!arready);
        @(negedge clk); arvalid = 0;
        repeat (rnd(3)) @(negedge clk);
        rready = 1; do @(posedge clk); while (!rvalid);
        d = rdata; if (rresp != 0) $display("ERROR rresp");
        @(negedge clk); rready = 0;
    endtask
    string fi, fd, fx, fs; int ni, ns, nh, kk, maxc, n, af, errors = 0;
    logic [31:0] imem [4096]; logic [31:0] dmem [4096]; logic [31:0] scr [1024]; logic [31:0] strm [];
    logic [31:0] v, ts, crc = 32'hFFFF_FFFF, st; int got = 0, hops = 0, sent = 0, polls = 0;
    function automatic logic [31:0] crc32_word(input logic [31:0] c, input logic [31:0] d);
        logic [31:0] r; r = c;
        for (int i = 0; i < 32; i++) r = (r[0] ^ d[i]) ? (r >> 1) ^ 32'hEDB88320 : (r >> 1);
        return r;
    endfunction
    task automatic drain();
        logic [31:0] lv, w, t;
        axr(8'h20, lv);
        for (int i = 0; i < lv; i++) begin
            axr(8'h18, t); axr(8'h1C, w);
            $display("OUT %0d %h", t, w);
            crc = crc32_word(crc, w); got++;
            if (w[31:24] == 8'hF2) ;
            if (w[31:24] == 8'hEE) $display("SEQERR %h", w);
        end
    endtask
    initial begin
        af = $fopen("soc_args.txt", "r");
        n = $fscanf(af, "%s %d %s %s %s %d %d %d %d", fi, ni, fd, fx, fs, ns, nh, kk, maxc); $fclose(af);
        strm = new[ns];
        $readmemh(fi, imem); $readmemh(fd, dmem); $readmemh(fx, scr); $readmemh(fs, strm);
        repeat (4) @(posedge clk); @(negedge clk); resetn = 1;
        axr(8'h3C, v); if (v != 32'hF2B0_0100) begin $display("ERROR ID %h", v); errors++; end
        axr(8'h44, v); if (v[31] != CPU_REQ_DEC || v[30:24] != SEQ_W || v[23:16] != SEQ_QD || v[12] != CPU_REQ_REG) begin $display("ERROR PARAMS %h", v); errors++; end
        axw(8'h00, 32'h2);                                         // held in reset + clear
        // negative control: boot to an unmapped address must set boot_error and not hang the bus
        axw(8'h08, 32'h3000_0000); axw(8'h0C, 32'h1234_5678);
        axr(8'h04, st); if (!st[7]) begin $display("ERROR bad boot address not flagged %h", st); errors++; end
        axw(8'h00, 32'h2);                                         // clear the sticky error
        axr(8'h04, st); if (st[7]) begin $display("ERROR boot_error not cleared %h", st); errors++; end
        for (int k = 0; k < ni; k++) begin axw(8'h08, k * 4); axw(8'h0C, imem[k]); end
        for (int k = 0; k < 4096; k++) begin axw(8'h08, 32'h1000_0000 + k * 4); axw(8'h0C, dmem[k]); end
        for (int k = 0; k < 1024; k++) begin axw(8'h08, 32'h1001_0000 + k * 4); axw(8'h0C, scr[k]); end
        axr(8'h04, st); if (st[7] || st[1]) begin $display("ERROR boot status %h", st); errors++; end
        axw(8'h00, 32'h1);                                         // run
        while (got < nh * (kk + 2)) begin
            logic [31:0] lvl;
            axr(8'h14, lvl);
            if (sent < ns && lvl <= 512 - HOP_WORDS)
                for (int i = 0; i < HOP_WORDS && sent < ns; i++) begin axw(8'h10, strm[sent]); sent++; end
            drain();
            axr(8'h04, st);
            if (st[0]) begin $display("HALT cause=%0d", st[23:16]); break; end
            axr(8'h24, v);
            if (v > maxc) begin $display("TIMEOUT"); break; end
            polls++;
        end
        repeat (50) @(posedge clk); drain();
        axr(8'h04, st);
        if (st[5] || st[6] || st[7]) begin $display("ERROR sticky status %h", st); errors++; end
        axr(8'h30, v); if (v != got) begin $display("ERROR OUT_COUNT %0d drained %0d", v, got); errors++; end
        axr(8'h2C, v); if (v != ~crc) begin $display("ERROR OUT_CRC %h expect %h", v, ~crc); errors++; end
        axr(8'h34, v); if (v != sent) begin $display("ERROR IN_CONSUMED %0d sent %0d", v, sent); errors++; end
        axr(8'h24, v);
        $display("BOARD receipts crc=%h count=%0d consumed=%0d polls=%0d errors=%0d", ~crc, got, sent, polls, errors);
        $display("END cycles=%0d seq_busy=0 retired=0 hops=%0d", v, got / (kk + 2));
        $finish;
    end
endmodule
