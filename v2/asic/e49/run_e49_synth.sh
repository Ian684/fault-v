#!/usr/bin/env bash
# E49 equal-area layer: synthesize the external baselines' cores with the H2 synthesis settings (LibreLane Yosys,
# slang, SYNTH_STRATEGY "AREA 0", flatten, 40 ns, sky130_fd_sc_hd, same image) and record std-cell area.
# Usage (WSL): bash run_e49_synth.sh   -> ~/fv2_asic/e49/<design>/runs/<tag>/
set -euo pipefail
R=${FV2_ASIC_ROOT:-$HOME/fv2_asic}; X=/mnt/e/Codex/Fault_V2_Diamond/external; O=$R/e49
image='ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302'
mkdir -p "$O/picorv32/src" "$O/cv32e40p/src"
cp "$X/picorv32/picorv32.v" "$O/picorv32/src/"
cp -r "$X/cv32e40p/rtl" "$O/cv32e40p/src/"; cp "$X/cv32e40p/bhv/cv32e40p_sim_clock_gate.sv" "$O/cv32e40p/src/"
(cd "$X/picorv32" && git rev-parse HEAD) > "$O/picorv32/src/REV" 2>/dev/null || true
(cd "$X/cv32e40p" && git rev-parse HEAD) > "$O/cv32e40p/src/REV" 2>/dev/null || true
common='"PDK": "sky130A", "STD_CELL_LIBRARY": "sky130_fd_sc_hd", "USE_SLANG": true, "CLOCK_PORT": "clk_i", "CLOCK_PERIOD": 40,
  "SYNTH_HIERARCHY_MODE": "flatten", "SYNTH_STRATEGY": "AREA 0", "MAX_FANOUT_CONSTRAINT": 10, "MAX_TRANSITION_CONSTRAINT": 0.03'
cat > "$O/picorv32/config.json" <<J
{ "DESIGN_NAME": "picorv32", "VERILOG_FILES": ["dir::src/picorv32.v"], ${common/clk_i/clk},
  "VERILOG_DEFINES": [], "SYNTH_PARAMETERS": ["ENABLE_FAST_MUL=1", "ENABLE_DIV=1", "BARREL_SHIFTER=1", "ENABLE_REGS_DUALPORT=1",
  "COMPRESSED_ISA=0", "PROGADDR_RESET=0", "ENABLE_COUNTERS=1"] }
J
cv=""; for f in include/cv32e40p_apu_core_pkg.sv include/cv32e40p_fpu_pkg.sv include/cv32e40p_pkg.sv; do cv="$cv\"dir::src/rtl/$f\", "; done
for m in if_stage cs_registers register_file_ff load_store_unit id_stage aligner decoder compressed_decoder fifo prefetch_buffer \
         hwloop_regs mult int_controller ex_stage alu_div alu ff_one popcnt apu_disp controller obi_interface \
         prefetch_controller sleep_unit core; do cv="$cv\"dir::src/rtl/cv32e40p_$m.sv\", "; done
cv="$cv\"dir::src/cv32e40p_sim_clock_gate.sv\""
for pulp in 0 1; do
cat > "$O/cv32e40p/config_pulp$pulp.json" <<J
{ "DESIGN_NAME": "cv32e40p_core", "VERILOG_FILES": [$cv], $common,
  "SYNTH_PARAMETERS": ["COREV_PULP=$pulp", "FPU=0"] }
J
done
run() { docker run --rm --name "fv2-e49-$2" --user "$(id -u):$(id -g)" --memory=8000m --cpus=8 -v "$R:/work" -w "/work/e49/$1" "$image" \
        python3 -m librelane --pdk-root /work/pdk --pdk sky130A --scl sky130_fd_sc_hd "$3" --to Yosys.Synthesis --run-tag "$2" --overwrite \
        > "$O/$1/$2.log" 2>&1; echo "E49 $2 rc=$?"; }
run picorv32 b4 config.json
run cv32e40p b5p config_pulp0.json
run cv32e40p b5 config_pulp1.json
for d in picorv32/runs/b4 cv32e40p/runs/b5p cv32e40p/runs/b5; do
  s=$(ls "$O"/$d/*-yosys-synthesis/reports/stat.json 2>/dev/null | head -1); echo "E49_STAT $d $s"
  [ -n "$s" ] && python3 -c "import json,sys;d=json.load(open(sys.argv[1]));t=d.get('design',d);print('E49_AREA',sys.argv[2],t.get('area'),t.get('num_cells'))" "$s" "$d"
done
s=$(ls "$R"/design_h2/runs/s1/06-yosys-synthesis/reports/stat.json); python3 -c "import json,sys;d=json.load(open(sys.argv[1]));t=d.get('design',d);print('E49_AREA h2_s1',t.get('area'),t.get('num_cells'))" "$s"
