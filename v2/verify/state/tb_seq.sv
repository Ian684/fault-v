`timescale 1ns/1ps
// G5: fv2_seq testbench (script interpreter, see gen_stream.py). Args file tb_args.txt: "<dir>".
// Memory: P read ports for A + 1 for B (1-cycle), one write port with random backpressure. The tb is the CPU:
// G (config write), W (memory write), C (command; waits until idle or error; checks the error cause), K (check
// word), R (reset pulse), M (marker: prints cycles since the previous marker), E (end).
module tb_seq #(parameter int P = 1, parameter int W = 10, parameter int CS = 0, parameter bit CE = 1);
    localparam int AW = 14, N = 1 << AW;
    logic clk = 0; always #5 clk = ~clk;
    logic rst = 1;
    logic cfg_we = 0; logic [7:0] cfg_addr; logic [31:0] cfg_wdata;
    logic cmd_valid = 0; wire cmd_ready; logic [1:0] cmd_op; logic [3:0] cmd_id; logic [W-1:0] cmd_arg;
    logic [7:0] stat_addr = 0; wire [31:0] stat_rdata; wire busy, err;
    logic cancel = 0, cert_we = 0; logic [15:0] cert_addr = 0; logic [31:0] cert_wdata = 0;
    wire [P-1:0] ra_en; wire [P*AW-1:0] ra_addr; logic [P*32-1:0] ra_data;
    wire rb_en; wire [AW-1:0] rb_addr; logic [31:0] rb_data;
    wire w_valid; logic w_ready = 1; wire [AW-1:0] w_addr; wire [31:0] w_data;
    fv2_seq #(.AW(AW), .P(P), .W(W), .NR(5), .NL(8), .CK(10), .CH(16), .CSCHEME(CS), .CERT_EN(CE)) dut(.*);

    logic [31:0] mem [N];
    int n_rd = 0, n_wr = 0;
    always @(posedge clk) begin
        for (int k = 0; k < P; k++) if (ra_en[k]) begin ra_data[k*32 +: 32] <= mem[ra_addr[k*AW +: AW]]; n_rd++; end
        if (rb_en) begin rb_data <= mem[rb_addr]; n_rd++; end
        if (w_valid && w_ready) begin mem[w_addr] <= w_data; n_wr++; end
        w_ready <= ($urandom % 10) < 8;
    end
    longint cyc = 0; always @(posedge clk) cyc++;

    string dir, line; int fd, sf, r, errors = 0, checks = 0, cmds = 0, lineno = 0;
    longint last_mark = 0;
    initial begin
        string tag; int a, d, op, id, arg, cause, got;
        fd = $fopen("tb_args.txt", "r"); r = $fscanf(fd, "%s", dir); $fclose(fd);
        $readmemh($sformatf("%s/mem.hex", dir), mem);
        sf = $fopen($sformatf("%s/script.txt", dir), "r");
        repeat (3) @(posedge clk); @(negedge clk); rst = 0;
        while (!$feof(sf)) begin
            r = $fgets(line, sf); lineno++;
            if (line.len() == 0) continue;
            case (line[0])
                "G": begin
                    r = $sscanf(line, "G %d %d", a, d);
                    @(negedge clk); cfg_we = 1; cfg_addr = a; cfg_wdata = d; @(negedge clk); cfg_we = 0;
                end
                "W": begin r = $sscanf(line, "W %d %d", a, d); mem[a] = d; end
                "C": begin
                    r = $sscanf(line, "C %d %d %d %d", op, id, arg, cause);
                    @(negedge clk); cmd_valid = 1; cmd_op = op; cmd_id = id; cmd_arg = arg;
                    @(posedge clk); while (!cmd_ready && !(dut.st == 7)) @(posedge clk);   // S_IDLE or S_ERR accept
                    @(negedge clk); cmd_valid = 0;
                    @(posedge clk); while (busy) @(posedge clk);
                    stat_addr = 0; #1; got = err ? stat_rdata[6:4] : 0;
                    cmds++;
                    if (got != cause) begin
                        errors++;
                        if (errors < 3) $display("  dbg inited=%0d kind=%0d out=%0d hi_out=%0d st=%0d rd_lo_out=%0d cap_out=%0d", dut.inited, dut.l_kind[id], dut.l_out[id], dut.hi[dut.l_out[id]], dut.st, dut.rd_lo[dut.l_out[id]], dut.r_cap[dut.l_out[id]]);
                        if (errors < 10) $display("ERROR line %0d: cmd %0d id %0d arg %0d cause %0d expected %0d (eng cause %0d)",
                                                  lineno, op, id, arg, got, cause, stat_rdata[15:8]);
                    end
                end
                "X": begin                                  // certified-head table / U write
                    r = $sscanf(line, "X %d %d", a, d);
                    @(negedge clk); cert_we = 1; cert_addr = a; cert_wdata = d; @(negedge clk); cert_we = 0;
                end
                "S": begin                                  // S addr mask value : (stat & mask) == value
                    int msk; r = $sscanf(line, "S %d %d %d", a, msk, d); checks++;
                    stat_addr = a; #1;
                    if ((stat_rdata & msk) !== d) begin
                        errors++;
                        if (errors < 10) $display("ERROR line %0d: stat[%0d] = %h & %h, expected %h", lineno, a, stat_rdata, msk, d);
                    end
                    stat_addr = 0;
                end
                "Q": begin                                  // Q op id arg delay : command, cancel `delay` cycles after accept
                    int dl; r = $sscanf(line, "Q %d %d %d %d", op, id, arg, dl);
                    @(negedge clk); cmd_valid = 1; cmd_op = op; cmd_id = id; cmd_arg = arg;
                    @(posedge clk); while (!cmd_ready) @(posedge clk);
                    @(negedge clk); cmd_valid = 0;
                    repeat (dl) @(negedge clk);
                    cancel = 1; @(negedge clk); cancel = 0;
                    @(posedge clk); while (busy) @(posedge clk);
                    cmds++;
                end
                "P": begin r = $sscanf(line, "P %d %s", a, tag); stat_addr = a; #1; $display("STAT %s %h", tag, stat_rdata); stat_addr = 0; end
                "V": begin                                  // dump the certified head's evidence (U computed by the unit, h bytes)
                    string u, hs; r = $sscanf(line, "V %s", tag); u = ""; hs = "";
                    for (int j = 0; j < 16; j++) begin
                        u = {u, $sformatf(" %0d", dut.u_dbg[j*8 +: 8])};
                        hs = {hs, $sformatf(" %0d", dut.h_mem[j])};
                    end
                    $display("CERTEV %s U%s H%s", tag, u, hs);
                end
                "K": begin
                    r = $sscanf(line, "K %d %d", a, d); checks++;
                    if (mem[a] !== d) begin
                        errors++;
                        if (errors < 10) $display("ERROR line %0d: mem[%0d] = %h expected %h", lineno, a, mem[a], d);
                    end
                end
                "R": begin @(negedge clk); rst = 1; repeat (3) @(posedge clk); @(negedge clk); rst = 0; end
                "M": begin r = $sscanf(line, "M %s", tag); $display("MARK %s cycles=%0d", tag, cyc - last_mark); last_mark = cyc; end
                "E": break;
                default: ;
            endcase
        end
        if (errors == 0) $display("ALL PASS commands=%0d checks=%0d reads=%0d writes=%0d cycles=%0d P=%0d W=%0d", cmds, checks, n_rd, n_wr, cyc, P, W);
        else $display("FAILED errors=%0d commands=%0d checks=%0d", errors, cmds, checks);
        $finish;
    end
endmodule
module tb_seq_p1; tb_seq #(.P(1)) t(); endmodule
module tb_seq_p4; tb_seq #(.P(4)) t(); endmodule
module tb_seq_p1_w9; tb_seq #(.P(1), .W(9)) t(); endmodule
module tb_seq_p1_w16; tb_seq #(.P(1), .W(16)) t(); endmodule
module tb_seq_p1_c1; tb_seq #(.P(1), .CS(1)) t(); endmodule
module tb_seq_p4_c1; tb_seq #(.P(4), .CS(1)) t(); endmodule
module tb_seq_p1_nc; tb_seq #(.P(1), .CE(0)) t(); endmodule
