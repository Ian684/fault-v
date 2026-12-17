`timescale 1ns/1ps
// H2T-2 PMP checker test: reads vectors (cfg, addr, access) from pmp_vec.txt, writes the checker's verdict per line.
module tb_pmp;
    logic [16*8-1:0] cfg;
    logic [16*32-1:0] addr;
    logic [31:0] a;
    logic [2:0] nbytes, perm;
    logic m_mode, ok;
    h2t_pmp dut(.*);
    initial begin
        int fi, fo, k;
        fi = $fopen("pmp_vec.txt", "r");
        fo = $fopen("pmp_out.txt", "w");
        k = 0;
        while ($fscanf(fi, "%h %h %h %h %h %h", cfg, addr, a, nbytes, m_mode, perm) == 6) begin
            #1 $fdisplay(fo, "%0d", ok);
            k++;
        end
        $display("PMPTEST vectors=%0d", k);
        $fclose(fo);
        $finish;
    end
endmodule
