"""Writes reach_K.sby (K = 0..20) next to reach.sv; run inside the image from riscv-formal/cores/fv2/reach."""
import pathlib
here = pathlib.Path(__file__).parent
for k in range(21):
    (here / f"reach_{k}.sby").write_text(f"""[options]
mode bmc
depth 24

[engines]
abc bmc3

[script]
read -sv -I /rf/checks reach.sv rvfi_wrapper.sv fv2_cpu_tap_flat.v
chparam -set K {k} reach
prep -flatten -nordff -top reach

[files]
/rf/checks/rvfi_macros.vh
/rf/cores/fv2/rvfi_wrapper.sv
/rf/cores/fv2/fv2_cpu_tap_flat.v
/rf/cores/fv2/reach/reach.sv
""", newline="\n")
