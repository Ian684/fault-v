#!/bin/bash
PPA=${FV2_PPA:-h2}; TOP=${FV2_TOP:-fault_v_asic_top}
S=$(cd "$(dirname "$0")" && pwd)
M=/work/pdk/ciel/sky130/versions/8afc8346a57fe1ab7934ba5a6056ea8b43078e71/sky130A/libs.ref/sky130_sram_macros/gds/sky130_sram_2kbyte_1rw1r_32x512_8.gds
bash "$S/dock.sh" klayout -b -r /so/sramcmp.py -rd a=/work/ppa/$PPA/p860x590k5j/runs/h2_route/18-magic-streamout/$TOP.magic.gds -rd b=$M 2>&1 | grep -v '^Error while reading' | grep -v '^$' | tail -12
