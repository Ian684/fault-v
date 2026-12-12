#!/bin/bash
# Copy the H1 signoff assets from the W24 workspace into the H2 ASIC workspace.
set -eu
W=/mnt/e/Codex/Fault_V_W24_Transfer/work/fault-v-asic; A=${FV2_ASIC_ROOT:-$HOME/fv2_asic}/signoff_assets
mkdir -p "$A"
cp -n "$W/signoff_precheck/scripts/sky130_core_precheck.drc" "$A/"
cp -n "$W/routing/scripts/build_sram_antenna_model.py" "$A/"
(cd "$A" && sha256sum * > SHA256SUMS && cat SHA256SUMS)
(cd "$W" && sha256sum signoff_precheck/scripts/sky130_core_precheck.drc routing/scripts/build_sram_antenna_model.py)
