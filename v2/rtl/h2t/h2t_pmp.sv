`timescale 1ns/1ps
// H2T-2 PMP checker (spec h2t_arch §7): 16 entries, G = 0, OFF/TOR/NA4/NAPOT, L lock.
// Selects the lowest-numbered entry that matches ANY byte of the access; the access fails unless that entry matches ALL
// of its bytes. Selected entry: M-mode passes unless L = 1 and the permission is missing; U-mode needs the permission.
// No matching entry: M-mode passes, U-mode fails. Purely combinational.
module h2t_pmp (
    input  logic [16*8-1:0]  cfg,       // pmpcfg bytes, entry i at [8*i +: 8]: R0 W1 X2 A4:3 L7
    input  logic [16*32-1:0] addr,      // pmpaddr registers (address[33:2]), entry i at [32*i +: 32]
    input  logic [31:0]      a,         // byte address of the access
    input  logic [2:0]       nbytes,    // 1, 2 or 4
    input  logic             m_mode,    // effective privilege is M
    input  logic [2:0]       perm,      // one-hot: R[0] W[1] X[2]
    output logic             ok
);
    // 35-bit byte addresses so that pmpaddr = all ones (top of the 34-bit space) does not wrap.
    wire [34:0] lo = {3'b0, a};
    wire [34:0] hi = {3'b0, a} + {32'b0, nbytes} - 35'd1;
    logic [15:0] any, all;
    always_comb begin
        for (int i = 0; i < 16; i++) begin
            logic [1:0] mode;
            logic [34:0] base, top, y, m;
            logic in_lo, in_hi;
            mode = cfg[8*i+3 +: 2];
            in_lo = 0; in_hi = 0;
            base = 0; top = 0; y = 0; m = 0;
            case (mode)
                2'd1: begin                                            // TOR: [pmpaddr[i-1]<<2, pmpaddr[i]<<2)
                    base = (i == 0) ? 35'd0 : {1'b0, addr[32*(i-1) +: 32], 2'b00};
                    top  = {1'b0, addr[32*i +: 32], 2'b00};
                    in_lo = lo >= base && lo < top;
                    in_hi = hi >= base && hi < top;
                end
                2'd2: begin                                            // NA4
                    base = {1'b0, addr[32*i +: 32], 2'b00};
                    in_lo = lo >= base && lo < base + 35'd4;
                    in_hi = hi >= base && hi < base + 35'd4;
                end
                2'd3: begin                                            // NAPOT, size >= 8 bytes
                    y = {1'b0, addr[32*i +: 32], 2'b11};
                    m = y ^ (y + 35'd1);                               // low mask: region size - 1
                    base = y & ~m;
                    in_lo = (lo & ~m) == base;
                    in_hi = (hi & ~m) == base;
                end
                default: ;                                             // OFF
            endcase
            any[i] = in_lo || in_hi;
            all[i] = in_lo && in_hi;
        end
    end
    always_comb begin
        logic found;
        found = 0;
        ok = m_mode;
        for (int i = 0; i < 16; i++) begin
            if (!found && any[i]) begin
                found = 1;
                if (!all[i]) ok = 0;
                else if (m_mode && !cfg[8*i+7]) ok = 1;
                else ok = |(perm & cfg[8*i +: 3]);
            end
        end
    end
endmodule
