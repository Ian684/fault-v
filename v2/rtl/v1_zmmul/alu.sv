`timescale 1ns/1ps
module alu (
    input logic [31:0] a, b,
    input fault_v_pkg::alu_op_t alu_op,
    output logic [31:0] result
);
    import fault_v_pkg::*;
    // Zmmul: 64-bit products with the three signedness combinations (RISC-V spec, M extension)
    wire signed [63:0] p_ss = $signed(a) * $signed(b);
    wire signed [64:0] p_su = $signed({a[31], a}) * $signed({1'b0, b});
    wire [63:0] p_uu = a * b;
    always_comb begin
        result=32'b0;
        case (alu_op)
            ALU_ADD: result=a+b;
            ALU_SUB: result=a-b;
            ALU_AND: result=a&b;
            ALU_OR: result=a|b;
            ALU_XOR: result=a^b;
            ALU_SLL: result=a<<b[4:0];
            ALU_SRL: result=a>>b[4:0];
            ALU_SRA: result=$signed(a)>>>b[4:0];
            ALU_SLT: result={31'b0,($signed(a)<$signed(b))};
            ALU_SLTU: result={31'b0,(a<b)};
            ALU_MUL: result=p_uu[31:0];
            ALU_MULH: result=p_ss[63:32];
            ALU_MULHSU: result=p_su[63:32];
            ALU_MULHU: result=p_uu[63:32];
            default: result=32'b0;
        endcase
    end
endmodule
