# E45 | H2 so2 functional gate simulation

Run from codex/e45 in PowerShell with the sibling gls_inputs_so2, venv and full fault-v checkout.

```powershell
../venv/Scripts/python.exe -B v2/asic/h2/signoff/power/gls/run_gls.py
```

The reference is the existing oracle-checked 12-hop work_dse_C08_sp run in
../fault-v/v2/verify/soc. Its result.json reports PASS for 12/12. The runner
uses its actual imem.hex, dmem.hex, compiled/scratch.hex, stream.hex and soc.log.
The full packed stream matches all 3072 samples from the start of
../data/derived/speech_tune_stream.npy (SHA-256 of NPY
`f6d1b21e2b7d03b95a6884c6194d19564079586a9a1ed72e59ffcfe1eceb1094`)
after conversion to bytes. The first 512 samples contain 53 nonzero values.
To regenerate the reference in a separate full checkout, use the same arguments as e35_dse.py
from v2/verify/soc with the project venv.

```powershell
python run_soc.py dse_C08_sp ../../models/speech_pilot/kws10_c/model_flat_s1.json 256 ../../../../data/derived/speech_tune_stream.npy 12 --P=1 --core=v1_zmmul_p --rtl-params=SEQ_CERT:1,SEQ_CSCHEME:1 --fw-bytes=2048
```

## What the bench measures

SIM, xsim 2022.2, 40 ns clock, no SDF. The runner verifies SHA256SUMS and pins the so2
netlist hash. Temporary PDK copies use default_nettype wire to accommodate Vivado UDP
port parsing, FUNCTIONAL and an empty UNIT_DELAY. The supplied SRAM model keeps its delays.
The bench preloads 8 IMEM, 8 DMEM and 2 scratch banks with 512 words each, zero-padding
IMEM like the UART loader. It forces the loader running flop high for one clock after reset.
No UART traffic is included.

The H2 wrapper leaves sin and sout disconnected. The flattened design has no FIFO payload
path and only seven SIO response data bits. For each pending read the bench supplies
a FIFO count of one and drives the 32 MDR D inputs on the acknowledged load edge.
The output observation is an acknowledged CPU SW to 0x20002008, using the latched
rs2 operand, address and instruction. Expected values never enter the simulation.
This measures internal computation under assisted sensor input. It does not establish
that a packaged device can stream speech over its pins. Functional simulation omits
delay-dependent glitch activity.

## Capture and handoff

Run directory `v2/evidence/runs/e45_gls_20261217T051211Z_d26f35/` on runner commit
`2086acb1604d0ff88c3aef1aa6112e9412641032`. The only untracked file at launch was this report.
The command also needs WSL Ubuntu-D with the cached LibreLane image and ~/fv2_asic so2
database, SDC and TT libraries used by the adjacent power flow.

Both check.json and replay.json contain 24/24 exact words in order for the first two
speech hops (128 packed input words). Each includes header, ten logits and class.
Classes were 5 and 2. All output cycles agree between passes and equal the RTL
cycle + 20 startup clocks. The check pass finishes before xsim starts the SAIF replay.
Both passes finish at 1,883,760 ns.

Intervals below are half-open, measured in elapsed clock periods from time zero.
Active begins on the falling edge after hop 0's class and includes the entire next hop
through hop 1's class. Idle starts with the next blocking sensor read.

| Window | Clock periods | Length | Duration | Clock TC | Nets with TC > 0 |
|---|---|---:|---:|---:|---:|
| Active | [24622,45560) | 20938 | 837520 ns | 41876 | 31899 |
| Idle | [45594,46594) | 1000 | 40000 ns | 2000 | 960 |

Use the mapped files directly in separate OpenROAD sessions after loading the design.

```tcl
read_saif -scope tb_gls/dut active.pins.saif.gz
report_activity_annotation
```

For idle substitute `idle.pins.saif.gz`. The original xsim files contain all 82,733
flat DUT wires and 108 port bits but import alone annotates only the port bits.
map_saif.py preserves these records and copies the same counters to the connected
pins of each cell using the hashed netlist, including MSB-first SRAM bus concatenations.
No library-internal nodes are inferred. Each mapped file annotates 275,773 pins.
The 878 unannotated names exactly match the disconnected signal pins enumerated from
the so2 ODB. See *.pins.import.log. The SAIF DATE varies with reruns.

No other speech hops, UART boot, SDF, power, IR or EM runs were performed here.
This is one post-startup inference interval. It does not characterize the distribution
of activity over longer speech, or certify a power or acceptance verdict.

## SHA-256

| File | Digest |
|---|---|
| active.pins.saif.gz | `f141894618de8b0cdca208356e2baa7dd19606289fb6497d7474cbb4a8975ba8` |
| idle.pins.saif.gz | `4fa4be60185b158e6c24b7098c76ce66d8337a15f7105b4201a2617bbb7b084b` |
| active.saif | `2800ef86253ab08e8cf64feddc0f69136baf9dde3ed126b518c7402b42db5018` |
| idle.saif | `6656742440d20cd108c99d244e18aa544f9641f7487caa4a66a8adeefb7107a6` |

Earlier development runs remain in ignored local evidence directories. These include
PDK parsing errors, a Tcl path error before replay, and two recursive enumeration
attempts stopped after direct enumeration covered every flat wire and port.
