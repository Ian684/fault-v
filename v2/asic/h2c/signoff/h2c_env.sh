# Settings of the H2C sign-off, sourced by h2c_signoff.sh, h2c_refill.sh and by hand before the H2 pvt/power/em scripts.
# IMPL=h2c_wrap selects the Caravel wrapper instead of the core.
export IMPL=${IMPL:-h2c_c4j} FV2_PPA=h2c FV2_TOP=fault_v_h2c_top FV2_ASIC_ROOT=${FV2_ASIC_ROOT:-$HOME/fv2_asic}
export FILL_TECH=sky130A-GDS-dense-FOM-c.tech BEOL_DECK=sky130_fill_interaction_wp.drc
export FILL_CPUS=${FILL_CPUS:-8} BEOL_CPUS=${BEOL_CPUS:-8} BEOL_MEM=${BEOL_MEM:-14000m}
[ "$IMPL" != h2c_wrap ] || export FV2_TOP=user_project_wrapper
