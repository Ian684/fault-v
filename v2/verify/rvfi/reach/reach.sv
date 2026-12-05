// E20 non-vacuity (replaces riscv-formal's cover check, which abc cannot run):
// for instruction K, assert that it NEVER retires (with a real destination / store mask).
// bmc3 must FAIL within the insn-check depth (24 cycles); a FAIL proves that instruction K can
// retire inside the window that the insn_* checks examine, so their PASS is not vacuous.
`define RISCV_FORMAL
`define RISCV_FORMAL_NRET 1
`define RISCV_FORMAL_XLEN 32
`define RISCV_FORMAL_ILEN 32
`define RISCV_FORMAL_ALIGNED_MEM
`include "rvfi_macros.vh"
module reach #(parameter K = 0) (input clock);
    reg reset = 1;
    always @(posedge clock) reset <= 0;
    `RVFI_WIRES
    rvfi_wrapper w (.clock(clock), .reset(reset), `RVFI_CONN);
    wire [6:0] o = rvfi_insn[6:0];
    wire [2:0] f3 = rvfi_insn[14:12];
    wire [6:0] f7 = rvfi_insn[31:25];
    wire rd = rvfi_rd_addr != 0;
    reg hit;
    always @* begin
        case (K)
            0:  hit = o == 7'b0110011 && f3 == 0 && f7 == 0 && rd;            // ADD
            1:  hit = o == 7'b0010011 && f3 == 0 && rd;                       // ADDI
            2:  hit = o == 7'b0110111 && rd;                                  // LUI
            3:  hit = o == 7'b0010111 && rd;                                  // AUIPC
            4:  hit = o == 7'b1100011 && f3 == 0 && rvfi_pc_wdata != rvfi_pc_rdata + 4; // BEQ taken
            5:  hit = o == 7'b1101111 && rd;                                  // JAL
            6:  hit = o == 7'b1100111 && rd;                                  // JALR
            7:  hit = o == 7'b0000011 && f3 == 3'b000 && rd;                  // LB
            8:  hit = o == 7'b0000011 && f3 == 3'b001 && rd;                  // LH
            9:  hit = o == 7'b0000011 && f3 == 3'b010 && rd;                  // LW
            10: hit = o == 7'b0000011 && f3 == 3'b100 && rd;                  // LBU
            11: hit = o == 7'b0000011 && f3 == 3'b101 && rd;                  // LHU
            12: hit = o == 7'b0100011 && f3 == 3'b000 && rvfi_mem_wmask != 0; // SB
            13: hit = o == 7'b0100011 && f3 == 3'b001 && rvfi_mem_wmask != 0; // SH
            14: hit = o == 7'b0100011 && f3 == 3'b010 && rvfi_mem_wmask != 0; // SW
            15: hit = o == 7'b0110011 && f7 == 1 && f3 == 3'b000 && rd;       // MUL
            16: hit = o == 7'b0110011 && f7 == 1 && f3 == 3'b001 && rd;       // MULH
            17: hit = o == 7'b0110011 && f7 == 1 && f3 == 3'b010 && rd;       // MULHSU
            18: hit = o == 7'b0110011 && f7 == 1 && f3 == 3'b011 && rd;       // MULHU
            19: hit = o == 7'b0110011 && f7 == 7'b0100000 && f3 == 3'b101 && rd; // SRA
            20: hit = rvfi_order == 2;                                        // three retires in the window
            default: hit = 0;
        endcase
    end
    always @(posedge clock) if (!reset) assert (!(rvfi_valid && hit));
endmodule
