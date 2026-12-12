# Compare SRAM measurements with TT Liberty

Run the comparison from this directory.

~~~sh
python3 compare_liberty.py <run dir> <liberty file> <out.json>
~~~

Use the run directory containing `tb.cir` and `meas.txt`. Pass the
`sky130_sram_2kbyte_1rw1r_32x512_8` Liberty file with `TT_1p8V_25C` in its
name from the PDK's `libs.ref/sky130_sram_macros/lib/` directory.

The JSON appears on stdout and in the specified output file. The summary
line goes to stderr. The report covers bits 0–3, which are the bits
measured by the testbench. Cycle 3 reads `0xA5A5A5A5` at `0x0A5` and
cycle 4 reads `0x5A5A5A5A` at `0x15A`. A 1 must measure above 1.62 V and
a 0 below 0.18 V.

The SPICE delay is the measured 0.9 V output crossing minus the
scheduled rising edge of clk0. The comparator uses Liberty's
`cell_rise` for an expected 1 and `cell_fall` for an expected 0. It
converts the requested 0.05 ns input slew and 5 fF output load using the
Liberty header units. It interpolates between table points and uses
the nearest segment for linear extrapolation outside the grid, marking
those rows in JSON.

The shipped clk0 arc is falling-edge triggered. The report identifies
the clock edge mismatch. The ratio divides the rising-edge-referenced
SPICE delay by the Liberty delay. Timing is reported as numeric data.

An exit status of 1 indicates missing or failed measurements or a read
voltage outside its expected range. Unavailable measurements are named
in the summary object, and unavailable fields use JSON null. An exit
status of 2 indicates an input or output error.

Run the synthetic tests from this directory with
`python3 -B -m unittest -v test_compare_liberty`.
