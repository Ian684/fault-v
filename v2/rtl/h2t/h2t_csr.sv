`timescale 1ns/1ps
module h2t_csr (
    input logic clk,rst,msip,mtip,meip,
    input logic [63:0] mtime,
    input logic [31:0] ir,rs1_data,
    input logic csr,mret,instr_done,trap,interrupt_event,
    input fault_v_pkg::halt_cause_t event_cause,
    input logic [31:0] event_pc,tval,
    output logic halt_mode,wake,irq,csr_illegal,
    output logic [31:0] csr_data,mtvec,mepc,cause
);
    import fault_v_pkg::*;
    logic [31:0] mstatus,mie,mcounteren,mscratch,mcause,mtval;
    logic [63:0] mcycle,minstret;
    wire [31:0] mip = {20'b0,meip,3'b0,mtip,3'b0,msip,3'b0};
    wire [31:0] pending = mip & mie;
    assign wake = |pending;
    assign irq = !halt_mode && mstatus[3] && wake;
    always_comb begin
        case (event_cause)
            HALT_INSTR_ALIGN: cause=0;
            HALT_FETCH_ACCESS: cause=1;
            HALT_ILLEGAL: cause=2;
            HALT_EBREAK: cause=3;
            HALT_LOAD_ALIGN: cause=4;
            HALT_LOAD_ACCESS: cause=5;
            HALT_STORE_ALIGN: cause=6;
            HALT_STORE_ACCESS: cause=7;
            HALT_ECALL: cause=11;
            default: cause=0;
        endcase
        if (interrupt_event)
            cause=pending[11] ? 32'h8000000b : pending[3] ? 32'h80000003 : 32'h80000007;
    end

    wire [11:0] addr = ir[31:20];
    wire [31:0] operand = ir[14] ? {27'b0,ir[19:15]} : rs1_data;
    wire writing = ir[13:12]==1 || ir[19:15]!=0;
    wire write_en = instr_done && csr && writing;
    wire cycle_write = write_en && (addr==12'hb00 || addr==12'hb80);
    wire inst_write = write_en && (addr==12'hb02 || addr==12'hb82);
    // Preserve the just-written snapshot for the immediately following instruction.
    // The physical counter continues ticking throughout fetch and WFI.
    logic forward_cycle;
    logic [63:0] snapshot;
    wire [63:0] visible_cycle = forward_cycle ? snapshot : mcycle;
    logic implemented;
    always_comb begin
        implemented=1;
        case (addr)
            12'hf13: csr_data=32'h00020001;
            12'h300: csr_data=mstatus;
            12'h301: csr_data=32'h40901100;
            12'h304: csr_data=mie;
            12'h305: csr_data=mtvec;
            12'h306: csr_data=mcounteren;
            12'h340: csr_data=mscratch;
            12'h341: csr_data=mepc;
            12'h342: csr_data=mcause;
            12'h343: csr_data=mtval;
            12'h344: csr_data=mip;
            12'h7c0: csr_data={31'b0,halt_mode};
            12'hb00,12'hc00: csr_data=visible_cycle[31:0];
            12'hb80,12'hc80: csr_data=visible_cycle[63:32];
            12'hb02,12'hc02: csr_data=minstret[31:0];
            12'hb82,12'hc82: csr_data=minstret[63:32];
            12'hc01: csr_data=mtime[31:0];
            12'hc81: csr_data=mtime[63:32];
            12'hf11,12'hf12,12'hf14,12'hf15,12'h310,12'h30a,12'h31a,12'h320: csr_data=0;
            default: begin
                csr_data=0;
                implemented=(addr>=12'h323 && addr<=12'h33f) ||
                    ((addr[11:8]==11 || addr[11:8]==12) && addr[6:5]==0 && addr[4:0]>=3);
            end
        endcase
    end
    assign csr_illegal = !implemented || (writing && addr[11:10]==3);
    wire [31:0] raw = ir[13:12]==2 ? csr_data | operand :
                      ir[13:12]==3 ? csr_data & ~operand : operand;
    logic [31:0] new_value;
    always_comb begin
        case (addr)
            12'h300: new_value=32'h1800 | (raw & 32'h88);
            12'h304: new_value=raw & 32'h888;
            12'h305,12'h341: new_value={raw[31:2],2'b0};
            12'h306: new_value=raw & 7;
            12'h342: new_value=raw & 32'h8000000f;
            12'h7c0: new_value=raw & 1;
            12'h340,12'h343,12'hb00,12'hb80,12'hb02,12'hb82: new_value=raw;
            default: new_value=csr_data;
        endcase
    end
    wire [63:0] written_cycle = addr[7] ? {raw,mcycle[31:0]} : {mcycle[63:32],raw};
    wire [31:0] entry_status = 32'h1800 | {24'b0,mstatus[3],7'b0};
    wire [31:0] return_status = 32'h1880 | {28'b0,mstatus[7],3'b0};
    always_ff @(posedge clk) begin
        if (rst) begin
            halt_mode<=1; mstatus<=32'h1800; mie<=0; mtvec<=0; mcounteren<=0;
            mscratch<=0; mepc<=0; mcause<=0; mtval<=0;
            mcycle<=0; minstret<=0; forward_cycle<=0; snapshot<=0;
        end else begin
            mcycle<=cycle_write ? written_cycle : mcycle+1;
            if (cycle_write) snapshot<=written_cycle;
            if (instr_done || trap) forward_cycle<=cycle_write;
            if (inst_write) minstret<=addr[7] ? {raw,minstret[31:0]} : {minstret[63:32],raw};
            else if (instr_done) minstret<=minstret+1;
            if (trap) begin
                mstatus<=entry_status; mepc<=event_pc; mcause<=cause; mtval<=tval;
            end else if (instr_done && mret) mstatus<=return_status;
            else if (write_en) case (addr)
                12'h300: mstatus<=new_value;
                12'h304: mie<=new_value;
                12'h305: mtvec<=new_value;
                12'h306: mcounteren<=new_value;
                12'h340: mscratch<=new_value;
                12'h341: mepc<=new_value;
                12'h342: mcause<=new_value;
                12'h343: mtval<=new_value;
                12'h7c0: halt_mode<=new_value[0];
                default: ;
            endcase
        end
    end
endmodule
