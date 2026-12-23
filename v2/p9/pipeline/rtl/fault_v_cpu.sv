`timescale 1ns/1ps
// Pipelined H2T core (P9 pipeline variant): fetch (h2t_fetch), D decode and operand read, X execute, M data memory and commit.
// In order, one instruction per cycle at most, one data access at a time. The CSR file, decoder, ALU, multiplier, divider, custom unit and
// PMP checker are those of H2T.
//  - M is the commit point: registers are written there, and every exception found in X or M is raised there.
//  - CSR instructions, mret, wfi, ecall, ebreak, illegal instructions, fetch faults and interrupts are handled in D when X and M are empty.
//    So the CSR state never changes while another instruction is under way.
//  - Jumps: jal and backward branches are followed in D, the other jumps are known in X. No predictor state.
module fault_v_cpu (
    input logic clk, rst,
    input logic msip, mtip, meip, reject_data,
    input logic [63:0] mtime,
    output logic trap_seen,
    output logic [31:0] trap_cause,
    output logic imem_req_valid,
    input logic imem_req_ready,
    output logic [31:0] imem_req_addr,            // may change while the request waits
    input logic imem_rsp_valid, imem_rsp_err,
    input logic [31:0] imem_rsp_data,
    output logic imem_rsp_ready,                  // always 1
    output logic dmem_req_valid,
    input logic dmem_req_ready,
    output logic dmem_req_write,
    output logic [31:0] dmem_req_addr,dmem_req_wdata,
    output logic [3:0] dmem_req_wstrb,
    input logic dmem_rsp_valid,dmem_rsp_err,
    input logic [31:0] dmem_rsp_data,
    output logic dmem_rsp_ready,
    output logic halted,
    output fault_v_pkg::halt_cause_t halt_cause,
    output logic [31:0] fault_pc,fault_addr,pc,
    output fault_v_pkg::cpu_state_t state,        // for test benches: HALTED, DECODE (D works alone) or FETCH
    output logic retire_valid,retire_rd_we,
    output logic [31:0] retire_pc,retire_instruction,retire_rd_data,
    output logic [4:0] retire_rd_addr
);
    import fault_v_pkg::*;
    typedef struct packed {
        logic [31:0] pc, ir;
        instr_class_t kind;
        mem_size_t size;
        logic load_unsigned, rd_write;
        logic [4:0] rd;
    } common_t;

    // ---- shared by the stages
    logic halt_event, interrupt_event, halt_mode, wake, irq, csr_illegal, priv_m, data_m, tw, pmp_ok;
    halt_cause_t event_cause;
    logic [31:0] event_pc, event_addr, tval, mtvec, mepc, csr_data, cause;
    logic [16*8-1:0] pmp_cfg;
    logic [16*32-1:0] pmp_addr;
    logic x_valid, x_ready, x_go, x_done, x_jump, m_valid, m_ready, m_commit, m_trap, m_checking;
    common_t x, m;
    logic [31:0] x_result, x_target, m_result, m_data;
    wire trap = halt_event && !halt_mode;

    // ---- fetch
    logic d_valid, d_err, d_take, d_jump, d_commit;
    logic [31:0] ir, d_pc, d_target;
    wire csr = ir[6:0]==7'h73 && ir[13:12]!=0, mret = ir==32'h30200073, wfi = ir==32'h10500073;
    assign pc = d_pc, imem_rsp_ready = 1'b1;
    h2t_fetch u_fetch(.clk, .rst, .stop(halted), .req_valid(imem_req_valid), .req_ready(imem_req_ready), .req_addr(imem_req_addr),
        .rsp_valid(imem_rsp_valid), .rsp_err(imem_rsp_err), .rsp_data(imem_rsp_data), .valid(d_valid), .err(d_err), .insn(ir), .pc(d_pc),
        .take(d_take), .jump(x_jump || d_jump), .target(x_jump ? x_target : d_target),
        .late(halt_event || (d_commit && mret)), .late_target(halt_event ? (halt_mode ? event_pc : mtvec) : mepc));

    // ---- D
    logic [4:0] rs1_addr, rs2_field, rd_addr, rs2_addr;
    logic [31:0] rf_rs1, rf_rs2, rs1, rs2, x_acc;
    instr_class_t dec_class;
    alu_op_t alu_op, x_op;
    imm_sel_t imm_sel, x_imm_sel;
    alu_src_a_t alu_src_a, x_src_a;
    alu_src_b_t alu_src_b, x_src_b;
    branch_op_t branch_op, x_branch;
    mem_size_t dec_size;
    wb_sel_t wb_sel;
    custom_op_t custom_op, x_custom_op;
    logic dec_unsigned, dec_rd_write, decode_illegal;
    decoder u_decoder(.instruction(ir),.rs1_addr,.rs2_addr(rs2_field),.rd_addr,.instr_class(dec_class),.alu_op,.imm_sel,.alu_src_a,.alu_src_b,
        .branch_op,.mem_size(dec_size),.load_unsigned(dec_unsigned),.rd_write(dec_rd_write),.wb_sel,.custom_op,.illegal(decode_illegal));
    wire is_div = ir[6:0]==7'h33 && ir[31:25]==7'h01 && ir[14];
    wire illegal = csr ? csr_illegal : (decode_illegal && !mret && !wfi && !is_div) || (mret && !priv_m) || (wfi && !priv_m && tw);
    wire accumulate = dec_class==IC_CUSTOM && (custom_op==CUSTOM_DOT4ACC || custom_op==CUSTOM_MAC16);
    wire outside = d_err || (!halt_mode && d_pc>=32'h4000);
    wire serial = outside || illegal || csr || mret || wfi || dec_class==IC_ECALL || dec_class==IC_EBREAK;
    wire drained = !x_valid && !m_valid;

    // operands: from X, from M, or from the registers; an accumulating instruction reads rd one cycle earlier on the second port
    logic have_acc;
    wire read_acc = accumulate && !have_acc;
    assign rs2_addr = read_acc ? rd_addr : rs2_field;
    wire use1 = !(ir[6:0] inside {7'h37, 7'h17, 7'h6f}), use2 = ir[6:0] inside {7'h33, 7'h63, 7'h23, 7'h0b};
    wire x_writes = x_valid && x.rd_write && x.rd!=0, m_writes = m_valid && m.rd_write && m.rd!=0;
    wire x1 = x_writes && x.rd==rs1_addr, x2 = x_writes && x.rd==rs2_addr, m1 = m_writes && m.rd==rs1_addr, m2 = m_writes && m.rd==rs2_addr;
    wire x_late = x.kind==IC_LOAD || !x_done, m_late = m.kind==IC_LOAD && !m_commit;
    wire ready = !(((use1 && x1) || (use2 && x2)) && x_late) && !(((use1 && m1 && !x1) || (use2 && m2 && !x2)) && m_late);
    assign rs1 = x1 ? x_result : m1 ? m_data : rf_rs1;
    assign rs2 = x2 ? x_result : m2 ? m_data : rf_rs2;

    wire issue = d_valid && !serial && !irq && ready && !read_acc && x_ready && !m_checking && !m_trap && !x_jump && !halted;
    assign d_target = d_pc + (dec_class==IC_JAL ? {{11{ir[31]}},ir[31],ir[19:12],ir[20],ir[30:21],1'b0} : {{19{ir[31]}},ir[31],ir[7],ir[30:25],ir[11:8],1'b0});
    wire follow = (dec_class==IC_JAL || (dec_class==IC_BRANCH && ir[31])) && !d_target[1];
    assign d_jump = issue && follow;

    // instructions that work alone; the PMP result for their address comes from a register (when they start, M was in no check the cycle before)
    logic checked, fetch_ok, sleeping;
    assign interrupt_event = !rst && irq && drained && !sleeping && !halted;
    wire alone = d_valid && serial && drained && checked && (!irq || sleeping) && !halted;
    wire fetch_fault = outside || !fetch_ok;
    wire d_fault = alone && (fetch_fault || illegal || dec_class==IC_ECALL || dec_class==IC_EBREAK);
    wire csr_commit = !rst && alone && !fetch_fault && csr && !csr_illegal;
    assign d_commit = !rst && alone && !d_fault && (!wfi || wake);
    assign d_take = issue || d_commit;
    wire leave = d_take || x_jump || halt_event;
    always_ff @(posedge clk) begin
        if (rst || leave) begin checked <= 0; have_acc <= 0; sleeping <= 0; end
        else begin
            if (d_valid) begin checked <= 1; fetch_ok <= pmp_ok; end
            if (d_valid && !serial && ready && read_acc) have_acc <= 1;
            if (alone && !d_fault && wfi) sleeping <= 1;
        end
        if (d_valid && ready && read_acc) x_acc <= rs2;
    end

    // ---- X
    logic x_first, x_followed, x_fault, x_div, x_fin, x_mul1, div_done, custom_ready, custom_valid, taken;
    logic [31:0] x_a, x_b, imm, alu_result, div_result, custom_result;
    wire x_custom = x.kind==IC_CUSTOM && !x_fault;
    wire x_mul = x_op inside {ALU_MUL, ALU_MULH, ALU_MULHSU, ALU_MULHU};
    imm_gen u_imm(.instruction(x.ir),.imm_sel(x_imm_sel),.imm);
    alu u_alu(.a(x_src_a==ALU_A_REG ? x_a : x_src_a==ALU_A_PC ? x.pc : 32'b0),.b(x_src_b==ALU_B_REG ? x_b : imm),.alu_op(x_op),.result(alu_result));
    branch_compare u_branch(.a(x_a),.b(x_b),.branch_op(x_branch),.taken);
    h2t_div u_div(.clk,.rst(rst || m_trap),.start(x_valid && x_first && x_div && !x_fault),.op(x.ir[13:12]),.a(x_a),.b(x_b),.busy(),.done(div_done),.result(div_result));
    custom_exec u_custom(.clk,.rst(rst || m_trap),.req_valid(x_valid && x_custom),.req_ready(custom_ready),.req_op(x_custom_op),.req_a(x_a),.req_b(x_b),
        .req_acc(x_acc),.rsp_valid(custom_valid),.rsp_ready(x_valid && m_ready),.rsp_result(custom_result));
    // multiplier: two registers behind the product, as in H2T
    logic signed [65:0] mul_p1, mul_p2;
    always_ff @(posedge clk) begin
        mul_p1 <= $signed({(x_op==ALU_MULH || x_op==ALU_MULHSU) && x_a[31], x_a}) * $signed({x_op==ALU_MULH && x_b[31], x_b});
        mul_p2 <= mul_p1;
    end
`ifdef RISCV_FORMAL_ALTOPS
    wire [31:0] product = (x_op==ALU_MUL    ? (x_a + x_b) ^ 32'h5876063e : x_op==ALU_MULH ? (x_a + x_b) ^ 32'hf6583fb7 :
                           x_op==ALU_MULHSU ? (x_a - x_b) ^ 32'hecfbe137 :                  (x_a + x_b) ^ 32'h949ce5e8)
`ifdef FV_MUTANT_MUL
                          ^ 32'd1
`endif
                          ;
`else
    wire [31:0] product = x_op==ALU_MUL ? mul_p2[31:0] : mul_p2[63:32];
`endif
    wire [31:0] x_pc4 = x.pc + 32'd4;
    wire x_link = x.kind==IC_JAL || x.kind==IC_JALR;
    wire x_misaligned = !x_fault && (x_link || (x.kind==IC_BRANCH && taken)) && alu_result[1];
    assign x_result = x_link ? x_pc4 : x_div ? div_result : x_mul ? product : x.kind==IC_CUSTOM ? custom_result : alu_result;
    assign x_target = x.kind==IC_BRANCH && !taken ? x_pc4 : {alu_result[31:1], 1'b0};
    assign x_jump = x_valid && x_first && !x_fault && !x_misaligned && (x.kind==IC_JALR || (x.kind==IC_BRANCH && taken!=x_followed));
    assign x_done = x_fault || !(x_div || x_mul || x_custom) || x_fin || (x_div && div_done) || (x_custom && custom_valid);
    assign x_go = x_valid && x_done && m_ready, x_ready = !x_valid || x_go;
    always_ff @(posedge clk) begin
        x_first <= issue; x_mul1 <= x_valid && x_first && x_mul;
        if (rst || m_trap) x_valid <= 0;
        else if (x_ready) x_valid <= issue;
        if (issue) begin
            x <= '{pc: d_pc, ir: ir, kind: is_div ? IC_ALU : dec_class, size: dec_size, load_unsigned: dec_unsigned, rd_write: is_div || dec_rd_write, rd: rd_addr};
            x_op <= alu_op; x_imm_sel <= imm_sel; x_src_a <= alu_src_a; x_src_b <= alu_src_b; x_branch <= branch_op; x_custom_op <= custom_op;
            x_div <= is_div; x_followed <= follow; x_fault <= !pmp_ok; x_a <= rs1; x_b <= rs2; x_fin <= 0;
        end else if (x_mul1 || div_done) x_fin <= 1;
    end

    // ---- M
    typedef enum logic [1:0] {M_CHECK, M_REQUEST, M_WAIT} m_state_t;
    m_state_t m_state;
    logic m_fetch_fault, m_misaligned;
    logic [31:0] m_store, load_data, store_data;
    logic [3:0] store_strobe;
    wire m_load = m.kind==IC_LOAD, m_access = (m_load || m.kind==IC_STORE) && !m_fetch_fault;
    wire controller = m_result[31:16]==16'h0200 || m_result[31:22]==10'h030;
    wire not_word = m.size!=MEM_WORD, unaligned = m.size==MEM_WORD ? m_result[1:0]!=0 : m.size==MEM_HALF && m_result[0];
    wire refused = (m_result[31:12]==20'h20000 && not_word) || (controller && (unaligned || not_word)) ||
                   (!halt_mode && (reject_data || (m_result[31:28]==2 && not_word))) || !pmp_ok;
    wire bus_error = m_state==M_WAIT && dmem_rsp_valid && dmem_rsp_err;
    assign m_checking = m_valid && m_access && m_state==M_CHECK;
    wire align_fault = m_checking && unaligned && !controller, access_fault = (m_checking && refused) || (m_valid && m_access && bus_error);
    assign m_trap = !rst && m_valid && (m_fetch_fault || m_misaligned || align_fault || access_fault);
    assign m_commit = !rst && m_valid && !m_fetch_fault && !m_misaligned && (!m_access || (m_state==M_WAIT && dmem_rsp_valid && !dmem_rsp_err));
    assign m_ready = !m_valid || m_commit;
    assign m_data = m_load ? load_data : m_result;
    assign dmem_req_valid = !rst && m_valid && m_access && m_state==M_REQUEST, dmem_rsp_ready = !rst && m_valid && m_access && m_state==M_WAIT;
    assign dmem_req_write = m.kind==IC_STORE, dmem_req_addr = {m_result[31:2], 2'b00};
    assign dmem_req_wdata = m.kind==IC_STORE ? store_data : 32'b0, dmem_req_wstrb = m.kind==IC_STORE ? store_strobe : 4'b0;
    load_extract u_load(.word_data(dmem_rsp_data),.byte_offset(m_result[1:0]),.mem_size(m.size),.load_unsigned(m.load_unsigned),.result(load_data));
    store_align u_store(.data(m_store),.byte_offset(m_result[1:0]),.mem_size(m.size),.wdata(store_data),.wstrb(store_strobe));
    always_ff @(posedge clk) begin
        if (rst || m_trap) m_valid <= 0;
        else if (m_ready) m_valid <= x_go;
        if (rst || m_ready) m_state <= M_CHECK;
        else if (m_state==M_CHECK) m_state <= m_trap ? M_CHECK : M_REQUEST;
        else if (m_state==M_REQUEST) begin if (dmem_req_ready) m_state <= M_WAIT; end
        else if (dmem_rsp_valid) m_state <= M_CHECK;
        if (x_go) begin
            m <= x; m_store <= x_b; m_fetch_fault <= x_fault; m_misaligned <= x_misaligned;
            m_result <= x_misaligned ? x_target : x_result;
        end
    end

    // ---- PMP: one checker. Data accesses have it in M_CHECK, D issues nothing in that cycle (X is behind the access anyway).
    h2t_pmp u_pmp(.cfg(pmp_cfg),.addr(pmp_addr),.a(m_checking ? m_result[31:2] : d_pc[31:2]),.m_mode(m_checking ? data_m : priv_m),
        .perm(!m_checking ? 3'b100 : m_load ? 3'b001 : 3'b010),.ok(pmp_ok));

    // ---- traps, CSRs, registers
    assign halt_event = !rst && (m_trap || d_fault || interrupt_event);
    assign event_pc = m_trap ? m.pc : d_pc;
    always_comb begin
        event_addr = 0; event_cause = HALT_NONE;
        if (m_trap) begin
            event_addr = m_fetch_fault ? m.pc : m_result;
            event_cause = m_fetch_fault ? HALT_FETCH_ACCESS : m_misaligned ? HALT_INSTR_ALIGN :
                          align_fault ? (m_load ? HALT_LOAD_ALIGN : HALT_STORE_ALIGN) : (m_load ? HALT_LOAD_ACCESS : HALT_STORE_ACCESS);
        end else if (!interrupt_event) begin
            if (fetch_fault) begin event_cause = HALT_FETCH_ACCESS; event_addr = d_pc; end
            else event_cause = illegal ? HALT_ILLEGAL : dec_class==IC_ECALL ? HALT_ECALL : HALT_EBREAK;
        end
    end
    assign tval = event_cause==HALT_ILLEGAL ? ir : event_cause==HALT_EBREAK ? event_pc : event_addr;
    wire instr_done = m_commit || d_commit;
    h2t_csr u_csr(.clk,.rst,.msip,.mtip,.meip,.mtime,.ir,.rs1_data(rf_rs1),.csr_commit,.mret(mret && d_commit),
        .instr_done,.trap,.interrupt_event,.event_cause,.event_pc,.tval,.halt_mode,.wake,.irq,.csr_illegal,.csr_data,.mtvec,.mepc,.cause,
        .priv_m,.data_m,.tw,.pmp_cfg,.pmp_addr);
    wire reg_we = (m_commit && m.rd_write) || csr_commit;
    wire [4:0] reg_addr = m_commit ? m.rd : rd_addr;
    wire [31:0] reg_data = m_commit ? m_data : csr_data;
    regfile u_regfile(.clk,.rst,.rs1_addr,.rs2_addr,.rs1_data(rf_rs1),.rs2_data(rf_rs2),.rd_we(reg_we),.rd_addr(reg_addr),.rd_data(reg_data));
    always_ff @(posedge clk) begin
        if (rst) begin halted <= 0; halt_cause <= HALT_NONE; fault_pc <= 0; fault_addr <= 0; trap_seen <= 0; trap_cause <= 0; end
        else if (halt_event) begin
            halted <= halt_mode; halt_cause <= event_cause; fault_pc <= event_pc; fault_addr <= halt_mode ? event_addr : tval;
            if (trap) begin trap_seen <= 1; trap_cause <= cause; end
        end
    end
    assign state = halted ? ST_HALTED : alone ? ST_DECODE : ST_FETCH;
    assign retire_valid = instr_done, retire_pc = m_commit || m_trap ? m.pc : d_pc, retire_instruction = m_commit || m_trap ? m.ir : ir;
    assign retire_rd_we = instr_done && reg_we && reg_addr!=0;
    assign retire_rd_addr = retire_rd_we ? reg_addr : 5'b0, retire_rd_data = retire_rd_we ? reg_data : 32'b0;
    // Names that the H2T test benches read; no logic depends on them.
    wire instr_class_t instr_class = m_commit ? m.kind : IC_INVALID;
    wire mem_size_t mem_size = m.size;
    wire [31:0] aluout = m_result, mdr = dmem_rsp_data;
    wire mem_pending = m_valid;
endmodule
