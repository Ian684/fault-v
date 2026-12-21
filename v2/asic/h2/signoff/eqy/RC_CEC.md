# H2 RTL to s1 by register correspondence

This is a proof procedure. H2 closure requires a completed baseline receipt.
The stopped `737c915` run left 7,308 of 7,466 equations open after
`equiv_simple`. Joint induction failed through depth five. The earlier EQY
partition results and order-based state experiment are documented in
[RESULTS.md](RESULTS.md). No result from those runs discharges a miter here.

## Run from the worktree root

Use PowerShell with the existing Ubuntu-D staging tree at
`~/fv2_asic/design_h2`, its PDK and the locally cached image.

```powershell
$d = 'v2/asic/h2/signoff/eqy'
python -I -m unittest discover -s $d -p test_rc_cec.py -v
../venv/Scripts/python.exe "$d/run.py" rc_cec_bad
../venv/Scripts/python.exe "$d/run.py" rc_cec
```

The first command uses only the standard library. Two integration tests
skip if the tools are missing. To run all six tests from Ubuntu-D in the
worktree root use

```bash
docker run --rm --network none --pull never --memory=5000m --memory-swap=5000m \
  -v "$PWD/v2/asic/h2/signoff/eqy:/src:ro" -w /tmp \
  ghcr.io/librelane/librelane@sha256:02d50f259d483979e126ef188a50f5b61e1d285b9d538312f280b087439b0302 \
  python3 -I -m unittest discover -s /src -p test_rc_cec.py -v
```

The launcher starts one container per case, with the same memory and swap
limits and no network. Yosys runs separately for each side, then ABC runs
serially. The cap applies to the entire container. An OOM kill or interrupted
run is incomplete. Check the exit code even if some rows are PROVED.

## Inputs and synthesis choices

The expanded `runs/s1/06-yosys-synthesis/config.json` selects the 31 RTL
files in order. The driver checks the staged manifest and compares each
source with the checkout after CRLF normalization. Slang reads checkout
`v2/rtl` via the read-only /rtl mount. The additional file is the SRAM
black-box declaration. The driver pins the expanded config, s1 netlist
and TT Liberty by SHA256 and records the actual input hashes.

The checkout H2 config and the expanded s1 config select slang, flatten,
AREA 0 and no parameter overrides. Gold uses Yosys 0.62 with the same top
and four defines in `gold.ys`. Generic `synth -flatten -noabc` retains
resource sharing, default Yosys adders and ordinary multiplier lowering
(SYNTH_SHARE_RESOURCES true, SYNTH_ADDER_TYPE YOSYS, SYNTH_MUL_BOOTH false).
It keeps FSM processing and memory mapping to align the state encoding
and arithmetic decomposition. Gold splits internal nets and ties residual
undefined values low per SYNTH_SPLITNETS and SYNTH_TIE_UNDEFINED.

The staged AREA_0.abc runs fx, mfs, strash, balance/rewrite/refactor,
fraig snapshots, amap, retime commands, &dch, &nf, buffering and sizing
commands. SYNTH_ABC_DFF is false. ABC legacy refactor/rewrite, MFS3 and
AREA_USE_NF are off. ABC and direct wire buffering are on, SYNTH_SIZING
is off. Gold stops before library mapping and buffering to keep the
reference independent of those transforms. Gate uses the actual mapped
cells expanded with the sky130_fd_sc_hd TT functions. Both use aigmap.
Shared front-end and generic synthesis errors remain outside this check.

## Correspondence and proof obligations

Both flattened sides expose exactly 18 SRAMs. Each macro read bit is a
free primary input shared by port name and index. Every macro input and
top output bit is checked. Port sets, widths, ranges and directions must
agree. SRAM behavior, power and timing are outside the proof.

* Use JSON bit identities to collect public Q aliases, including split
  bus bits. Require a unique partner in both directions. The 26 private
  memory-read bits in `PRIVATE` have explicit RTL read-register and s1
  instance names derived from the earlier state mapping (178550e).
  These are hypotheses checked by the same equations. There is no
  runtime order fallback or dependency on old receipts.
* Require exactly 7,292 pairs, no init attributes and only positive-edge
  flops on the same primary clk. The only asynchronous control accepted
  is active-low reset_n setting Q to one on both sides. Exact pin identity
  proves clock and asynchronous control equality directly. A control
  mismatch leaves the pair unmatched. Unsupported cells abort setup.
  `dffunmap` incorporates synchronous reset and enable into effective D,
  including feedback from Q. This compares their complete next-state
  effect even when s1 implements them inside logic gates.
* Give each pair one independent Boolean Q input. Build the XOR of each
  D pair and each boundary output pair. Identical signed AND graphs
  simplify exactly. For other cones write one combinational BLIF miter
  and run yosys-abc strash and SAT for up to 10 seconds. On timeout or
  undecided retry the same miter with strash, dch, fraig and SAT for 90
  seconds. This covers every multiplier and downstream cone irrespective
  of naming. The multiplier_path column flags common CPU, engine and
  custom names for triage. No product bits are abstracted. Residual
  TIMEOUT rows stay open with input-inclusive AIG node counts.
* A SAT witness must replay on the original XOR graph. Each cex JSON
  assigns PI and Q bits in the cone. Omitted inputs are arbitrary.
  An empty assignment suffices for a constant mismatch. A witness may
  involve an unreachable state. Unexpected solver output or invalid
  replay aborts the run.

If all obligations hold, equal corresponding state and equal external
inputs imply equal outputs and equal state after each clock edge.
Matching asynchronous controls preserve equality between edges too.
Induction therefore applies from equal initial states. This two-state
check does not establish power-up equality, reset convergence from
independent arbitrary states, four-state behavior or sequential
equivalence under a different encoding.

## Receipts and controls

`run.py` prints the fresh run name under `v2/evidence/runs`. Its meta.json
records git state, command, hashes and exit. The matching directory under
`~/fv2_asic` retains Yosys JSON, logs, temporary netlist for the control,
ABC transcript and last BLIF. The launcher copies the generated scripts,
driver log, input hashes, mapping.tsv, unmatched_gold.txt,
unmatched_gate.txt, results.tsv, witnesses and counts.json when available.

Accept a baseline only with exit zero, status PROVED, both unmatched
counts zero and PROVED equal to groups. A mismatch in correspondence
stops before any free inputs are assigned. FAIL and TIMEOUT both make
the baseline exit nonzero.

The control first changes buffer _100780_ to an inverter on the D path
of _123817_ (boot_error) in a job-local copy. Only that D miter runs and
must FAIL. Then it renames private flop _127238_ in the extracted gate
model and repeats matching. Exactly this pair must disappear. Compare
before_rename.tsv with mapping.tsv and both unmatched files. Exit zero
and CONTROL_DETECTED indicate both detectors worked. This case never
claims design equivalence.
