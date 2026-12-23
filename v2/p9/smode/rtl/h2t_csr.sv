`timescale 1ns/1ps
// H2T CSR file (spec h2t_arch §3-§5, §7). H2T-1: M-mode CSRs, counters, mfvhalt. H2T-2: U-mode (privilege, MPP/MPRV/TW,
// CSR privilege and mcounteren rules, ecall cause 8/11), PMP CSRs (pmpcfg0-3, pmpaddr0-15 with lock rules).
// P9 S-mode variant: CSR 0x7C1 bit 1 (S_EN, reset 0) adds supervisor mode: the S CSRs, delegation, satp for h2t_mmu.sv. With S_EN = 0
// everything reads and behaves as in H2T; writing 0 clears the supervisor state.
module h2t_csr (
    input logic clk,rst,msip,mtip,meip,seip,
    input logic [63:0] mtime,
    input logic [31:0] ir,rs1_data,
    input logic csr_commit,mret,sret,instr_done,trap,interrupt_event,
    input fault_v_pkg::halt_cause_t event_cause,
    input logic [31:0] event_pc,tval,
    output logic halt_mode,wake,irq,csr_illegal,
    output logic [31:0] csr_data,mtvec,mepc,cause,
    // H2T-2
    output logic priv_m,              // current mode is M (else U)
    output logic data_m,              // effective mode for loads/stores (MPRV with MPP = U checks as U)
    output logic tw,
    // S-mode
    output logic s_en,priv_u,data_u,tvm,tsr,sum,mxr,satp_mode,to_s,tlb_flush,
    output logic [21:0] satp_ppn,
    output logic [31:0] stvec,sepc,
    output logic [16*8-1:0] pmp_cfg,
    output logic [16*32-1:0] pmp_addr
);
    import fault_v_pkg::*;
    logic [31:0] mie,mcounteren,mscratch,mcause,mtval;
    logic mstatus_mie,mstatus_mpie,mstatus_mprv;
    logic sie,spie,spp,ssip,stip,seip_sw,mfiom,sfiom;
    logic [31:0] medeleg,scounteren,sscratch,scause,stval;
    logic [9:1] mideleg;                  // bits 1, 5 and 9
    logic [1:0] priv;
    assign priv_m = priv==2'd3, priv_u = priv==2'd0;
    logic [1:0] mstatus_mpp;
    logic [63:0] mcycle,minstret;
    wire [31:0] mstatus = {9'b0,tsr,tw,tvm,mxr,sum,mstatus_mprv,4'b0,mstatus_mpp,2'b0,spp,mstatus_mpie,1'b0,spie,1'b0,mstatus_mie,1'b0,sie,1'b0};
    // The value of mstatus after a trap to M-mode and after mret, for the trace of the test benches only
    wire [31:0] entry_status = {mstatus[31:13],priv,mstatus[10:8],mstatus_mie,mstatus[6:4],1'b0,mstatus[2:0]};
    wire [31:0] return_status = {mstatus[31:18],mstatus_mprv && mstatus_mpp==2'd3,mstatus[16:13],2'b00,mstatus[10:8],1'b1,mstatus[6:4],mstatus_mpie,mstatus[2:0]};
    localparam logic [31:0] SSTATUS = 32'h000c0122;
    wire [31:0] mip = {20'b0,meip,1'b0,s_en && (seip || seip_sw),1'b0,mtip,1'b0,stip,1'b0,msip,1'b0,ssip,1'b0};
    wire [31:0] pending = mip & mie;
    wire [31:0] deleg = {22'b0,mideleg,1'b0};
    wire [31:0] for_m = pending & ~deleg, for_s = pending & deleg;
    wire irq_m = |for_m && (!priv_m || mstatus_mie), irq_s = |for_s && (priv_u || (priv==2'd1 && sie));
    wire [31:0] chosen = irq_m ? for_m : for_s;
    assign wake = |pending;
    // U-mode: interrupts always enabled (no lower mode); M-mode: when MIE = 1.
    assign irq = !halt_mode && (irq_m || irq_s);
    wire [1:0] data_priv = priv_m && mstatus_mprv ? mstatus_mpp : priv;
    assign data_m = data_priv==2'd3, data_u = data_priv==2'd0;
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
            HALT_ECALL: cause=priv_m ? 11 : priv_u ? 8 : 9;
            HALT_FETCH_PAGE: cause=12;
            HALT_LOAD_PAGE: cause=13;
            HALT_STORE_PAGE: cause=15;
            default: cause=0;
        endcase
        if (interrupt_event)
            cause={1'b1,27'b0,chosen[11] ? 4'd11 : chosen[3] ? 4'd3 : chosen[7] ? 4'd7 : chosen[9] ? 4'd9 : chosen[1] ? 4'd1 : 4'd5};
        to_s = !priv_m && (interrupt_event ? !irq_m : medeleg[cause[3:0]]);
    end

    wire [11:0] addr = ir[31:20];
    wire [31:0] operand = ir[14] ? {27'b0,ir[19:15]} : rs1_data;
    wire writing = ir[13:12]==1 || ir[19:15]!=0;
    wire write_en = csr_commit && writing;
    wire cycle_write = write_en && (addr==12'hb00 || addr==12'hb80);
    wire inst_write = write_en && (addr==12'hb02 || addr==12'hb82);
    // Preserve the just-written snapshot for the immediately following instruction.
    // The physical counter continues ticking throughout fetch and WFI.
    logic forward_cycle;
    logic [63:0] snapshot;
    wire [63:0] visible_cycle = forward_cycle ? snapshot : mcycle;
    wire pmpcfg_hit = addr[11:2]==10'b0011_1010_00;          // 0x3A0-0x3A3
    wire pmpaddr_hit = addr[11:4]==8'h3b;                     // 0x3B0-0x3BF
    wire [31:0] cfg_word = pmp_cfg[32*addr[1:0] +: 32];
    logic implemented;
    always_comb begin
        implemented=1;
        case (addr)
            12'hf13: csr_data=32'h00020001;
            12'h300: csr_data=mstatus;
            12'h301: csr_data=s_en ? 32'h40941100 : 32'h40901100;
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
            12'hf11,12'hf12,12'hf14,12'hf15,12'h310,12'h31a,12'h320: csr_data=0;
            12'h30a: csr_data={31'b0,mfiom};
            12'h7c1: csr_data={30'b0,s_en,1'b0};
            12'h100: begin csr_data=mstatus & SSTATUS; implemented=s_en; end
            12'h104: begin csr_data=mie & deleg; implemented=s_en; end
            12'h105: begin csr_data=stvec; implemented=s_en; end
            12'h106: begin csr_data=scounteren; implemented=s_en; end
            12'h10a: begin csr_data={31'b0,sfiom}; implemented=s_en; end
            12'h140: begin csr_data=sscratch; implemented=s_en; end
            12'h141: begin csr_data=sepc; implemented=s_en; end
            12'h142: begin csr_data=scause; implemented=s_en; end
            12'h143: begin csr_data=stval; implemented=s_en; end
            12'h144: begin csr_data=mip & deleg; implemented=s_en; end
            12'h180: begin csr_data={satp_mode,9'b0,satp_ppn}; implemented=s_en; end
            12'h302: begin csr_data=medeleg; implemented=s_en; end
            12'h303: begin csr_data=deleg; implemented=s_en; end
            12'h312: begin csr_data=0; implemented=s_en; end
            default: begin
                csr_data = pmpcfg_hit ? cfg_word : pmpaddr_hit ? pmp_addr[32*addr[3:0] +: 32] : 0;
                implemented = pmpcfg_hit || pmpaddr_hit || (addr>=12'h323 && addr<=12'h33f) ||
                    ((addr[11:8]==11 || addr[11:8]==12) && addr[6:5]==0 && addr[4:0]>=3);
            end
        endcase
    end
    // Privilege (address bits [9:8] above the current mode) and, in U-mode, the mcounteren gate of the user counters
    // 0xC00-0xC1F / 0xC80-0xC9F (bits above IR read 0, so hpmcounters are illegal in U-mode).
    wire priv_low = priv<addr[9:8] || (addr==12'h180 && priv==2'd1 && tvm);
    wire user_counter = addr[11:8]==4'hc && addr[6:5]==0;
    wire counter_off = !priv_m && user_counter && !(addr[4:0]<3 && mcounteren[addr[1:0]] && (!priv_u || !s_en || scounteren[addr[1:0]]));
    assign csr_illegal = !implemented || (writing && addr[11:10]==3) || priv_low || counter_off;
    wire [31:0] modified = addr==12'h344 ? {csr_data[31:10],seip_sw,csr_data[8:0]} : csr_data;       // set and clear work on the writable SEIP
    wire [31:0] raw = ir[13:12]==2 ? modified | operand :
                      ir[13:12]==3 ? modified & ~operand : operand;
    logic [31:0] new_value;
    always_comb begin
        case (addr)
            12'h300: new_value={9'b0,s_en && raw[22],raw[21],{3{s_en}} & raw[20:18],raw[17],4'b0,
                                (raw[12:11]==2'b00 || raw[12:11]==2'b11 || (raw[12:11]==2'b01 && s_en)) ? raw[12:11] : mstatus_mpp,
                                2'b0,s_en && raw[8],raw[7],1'b0,s_en && raw[5],1'b0,raw[3],1'b0,s_en && raw[1],1'b0};
            12'h304: new_value=raw & (s_en ? 32'haaa : 32'h888);
            12'h305,12'h341,12'h105,12'h141: new_value={raw[31:2],2'b0};
            12'h306,12'h106: new_value=raw & 7;
            12'h142: new_value=raw & 32'h8000000f;
            12'h342: new_value=raw & 32'h8000000f;
            12'h7c0,12'h10a: new_value=raw & 1;
            12'h30a: new_value=raw & {31'b0,s_en};
            12'h7c1: new_value=raw & 2;
            12'h302: new_value=raw & 32'h0000b3ff;
            12'h303: new_value=raw & 32'h00000222;
            12'h100,12'h104,12'h144,12'h344,12'h140,12'h143,12'h180: new_value=raw;
            12'h340,12'h343,12'hb00,12'hb80,12'hb02,12'hb82: new_value=raw;
            default: new_value=pmpaddr_hit ? raw : pmpcfg_hit ? raw : csr_data;
        endcase
    end
    // PMP write rules (§7): bits [6:5] read 0; R = 0 with W = 1 stores W = 0; locked entries ignore writes to cfg and
    // pmpaddr; the pmpaddr below a locked TOR entry is also protected.
    function automatic logic [7:0] cfg_legal(input logic [7:0] v);
        logic [7:0] c;
        c = v & 8'h9f;
        if (!c[0] && c[1]) c[1] = 0;
        return c;
    endfunction
    wire addr_locked = pmp_cfg[8*addr[3:0] + 7] ||
        (addr[3:0] != 15 && pmp_cfg[8*(addr[3:0]+1) + 7] && pmp_cfg[8*(addr[3:0]+1) + 3 +: 2] == 2'd1);
    // Value the CSR holds after the write (PMP legalisation and locks applied); also the retirement-trace value.
    logic [31:0] written_value;
    always_comb begin
        written_value = new_value;
        if (pmpcfg_hit)
            for (int j = 0; j < 4; j++)
                written_value[8*j +: 8] = cfg_word[8*j+7] ? cfg_word[8*j +: 8] : cfg_legal(new_value[8*j +: 8]);
        if (pmpaddr_hit && addr_locked) written_value = csr_data;
    end
    wire [63:0] written_cycle = addr[7] ? {raw,mcycle[31:0]} : {mcycle[63:32],raw};
    // PMP writes also empty the TLB: a cached translation stands for page-table reads that the PMP allowed.
    assign tlb_flush = write_en && (addr==12'h180 || addr==12'h7c1 || pmpcfg_hit || pmpaddr_hit);
    always_ff @(posedge clk) begin
        if (rst) begin
            halt_mode<=1; priv<=3; mstatus_mie<=0; mstatus_mpie<=0; mstatus_mpp<=2'b11; mstatus_mprv<=0; tw<=0;
            mie<=0; mtvec<=0; mcounteren<=0;
            mscratch<=0; mepc<=0; mcause<=0; mtval<=0;
            mcycle<=0; minstret<=0; forward_cycle<=0; snapshot<=0;
            pmp_cfg<=0; pmp_addr<=0;
        end else begin
            mcycle<=cycle_write ? written_cycle : mcycle+1;
            if (cycle_write) snapshot<=written_cycle;
            if (instr_done || trap) forward_cycle<=cycle_write;
            if (inst_write) minstret<=addr[7] ? {raw,minstret[31:0]} : {minstret[63:32],raw};
            else if (instr_done) minstret<=minstret+1;
            // CSR commit excludes trap and MRET. Keep trap off unrelated enables.
            if (write_en) begin
                case (addr)
                    12'h300: begin
                        mstatus_mie<=new_value[3]; mstatus_mpie<=new_value[7]; mstatus_mpp<=new_value[12:11];
                        mstatus_mprv<=new_value[17]; tw<=new_value[21];
                        {tsr,tvm,mxr,sum,spp,spie,sie}<={new_value[22],new_value[20:18],new_value[8],new_value[5],new_value[1]};
                    end
                    12'h304: mie<=new_value;
                    12'h305: mtvec<=new_value;
                    12'h306: mcounteren<=new_value;
                    12'h340: mscratch<=new_value;
                    12'h341: mepc<=new_value;
                    12'h342: mcause<=new_value;
                    12'h343: mtval<=new_value;
                    12'h7c0: halt_mode<=new_value[0];
                    12'h7c1: s_en<=new_value[1];
                    12'h30a: mfiom<=new_value[0];
                    12'h302: medeleg<=new_value;
                    12'h303: mideleg<=new_value[9:1];
                    12'h344: if (s_en) {seip_sw,stip,ssip}<={new_value[9],new_value[5],new_value[1]};
                    12'h100: {mxr,sum,spp,spie,sie}<={new_value[19:18],new_value[8],new_value[5],new_value[1]};
                    12'h104: mie<=(mie & ~deleg) | (new_value & deleg);
                    12'h144: if (mideleg[1]) ssip<=new_value[1];
                    12'h105: stvec<=new_value;
                    12'h106: scounteren<=new_value;
                    12'h10a: sfiom<=new_value[0];
                    12'h140: sscratch<=new_value;
                    12'h141: sepc<=new_value;
                    12'h142: scause<=new_value;
                    12'h143: stval<=new_value;
                    12'h180: begin satp_mode<=new_value[31]; satp_ppn<=new_value[21:0]; end
                    default: ;
                endcase
                if (pmpcfg_hit) pmp_cfg[32*addr[1:0] +: 32] <= written_value;
                if (pmpaddr_hit) pmp_addr[32*addr[3:0] +: 32] <= written_value;
            end
            if (trap && to_s) begin
                sepc<=event_pc; scause<=cause; stval<=tval;
                spie<=sie; sie<=0; spp<=priv[0]; priv<=1;
            end else if (trap) begin
                mepc<=event_pc; mcause<=cause; mtval<=tval;
                mstatus_mpie<=mstatus_mie; mstatus_mie<=0; mstatus_mpp<=priv; priv<=3;
            end else if (instr_done && mret) begin
                priv<=mstatus_mpp; mstatus_mie<=mstatus_mpie; mstatus_mpie<=1; mstatus_mpp<=2'b00;
                if (mstatus_mpp!=2'd3) mstatus_mprv<=0;
            end else if (instr_done && sret) begin
                priv<={1'b0,spp}; sie<=spie; spie<=1; spp<=0; mstatus_mprv<=0;
            end
        end
        if (rst) s_en<=0;
        if (rst || (write_en && addr==12'h7c1 && !new_value[1])) begin
            {tsr,tvm,mxr,sum,spp,spie,sie,ssip,stip,seip_sw,mfiom,sfiom,satp_mode}<=0;
            medeleg<=0; mideleg<=0; scounteren<=0; sscratch<=0; sepc<=0; scause<=0; stval<=0; stvec<=0; satp_ppn<=0;
            if (!rst) begin mie<=mie & 32'h888; if (mstatus_mpp==2'd1) mstatus_mpp<=0; end
        end
    end
endmodule
