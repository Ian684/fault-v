"""Derive fault_v_cpu_tap.sv from the frozen rtl/v1_zmmul_p/fault_v_cpu.sv without editing it.

The copy only renames the module and adds read-only output ports for internal registers that RVFI
needs (operands a_reg/b_reg, the data address aluout, mem_size, instr_class). No existing logic
changes; equiv_check.ys proves the shared outputs are equivalent to the original.
"""
import hashlib, pathlib, sys
src = pathlib.Path(__file__).resolve().parents[2] / "rtl/v1_zmmul_p/fault_v_cpu.sv"
out = pathlib.Path(__file__).with_name("fault_v_cpu_tap.sv")
t = src.read_text(encoding="utf-8")
hdr_old = "    output logic [4:0] retire_rd_addr\n);"
hdr_new = ("    output logic [4:0] retire_rd_addr,\n"
           "    // RVFI taps (formal only)\n"
           "    output logic [31:0] tap_a_reg, tap_b_reg, tap_aluout,\n"
           "    output fault_v_pkg::mem_size_t tap_mem_size,\n"
           "    output fault_v_pkg::instr_class_t tap_instr_class\n);")
tail_old = "endmodule"
tail_new = ("    assign tap_a_reg=a_reg; assign tap_b_reg=b_reg; assign tap_aluout=aluout;\n"
            "    assign tap_mem_size=mem_size; assign tap_instr_class=instr_class;\nendmodule")
assert t.count(hdr_old) == 1 and t.count("module fault_v_cpu (") == 1 and t.rstrip().endswith(tail_old)
t = t.replace("module fault_v_cpu (", "module fault_v_cpu_tap (").replace(hdr_old, hdr_new)
t = t[: t.rstrip().rfind(tail_old)] + tail_new + "\n"
out.write_text(t, encoding="utf-8", newline="\n")
print("source_sha256", hashlib.sha256(src.read_bytes()).hexdigest())
print("tap_sha256", hashlib.sha256(out.read_bytes()).hexdigest())
