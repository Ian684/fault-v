# ADR-0028: G10 stage-2 freeze — registry amendments, third domain, test units

Status: accepted (2026-12-10). It takes effect with the stage-2 commit, which sets `registry.json` `frozen: true`. Related: ADR-0024 (registration), ADR-0025/0026 (B6–B9), ADR-0027 (B0–B5).

## 1. Why the registry changes before the freeze

ADR-0024 §9 allows a new ADR before any test run when a configuration cannot be built as defined. Four such facts came up after stage 1:

- B0–B4 cannot hold a speech stream (ADR-0027 §2).
- B5 needs a core-only row, B5P (ADR-0027 §3.6).
- The fault9 third domain (ADR-0024 §3) never received a model instance, a tune stream or units.
- Some cells do not fit (`REJECTED_CAPACITY`) or do not apply (certified heads on GAP).

No test data was read for any of these decisions. They come from link maps, compiler capacity checks and tune runs only.

## 2. Amendments

1. **Speech primary (`kws10_primary_flat`).** B6–B10 run it. B0, B1, B2, B3, B4, B5P and B5 are recorded as `REJECTED_CAPACITY` (ADR-0027 §2), so their rows are present but empty. Speech GAP was already 2.0-only.
2. **Paderborn `pu3_flat` and `pu3_gap`** (hops 32, 64, 128, 256) run all twelve configurations: B0–B4, B5P, B5 and B6–B10.
3. **CWRU fault9, third domain (not a claim).**
   - Models: `models/cwru_pilot/fault9_v1/model_flat_s1.json` (`f9_flat`) and `model_gap_s2.json` (`f9_gap`). These are the fault9 instances that every G4–G7 verification already used (E33, the DSE, the G7 SoC runs). They were fixed before any G10 timing run, without reading test data.
   - Hop: 128, the G0 primary fault9 hop.
   - Configurations: all twelve.
   - Reporting: results are reported as a third domain only. They never feed R01–R05.
4. **B5P** is added as a configuration (ADR-0027 §3.6). The registry also gains the pairs (B5, B10) and (B5P, B10), which are reported as cross-platform rows, not as R rows.
5. **B2 thresholds, and a firmware efficiency fix for the 1.0-platform rows (2026-12-10).**
   - ADR-0027 §5 tuned B2 at hop 32 only. In the first B0–B5 gate, that choice made B2 slower than B1 at hops 128 and 256, for example 728,447 against 565,060 cycles per hop on pu3 flat at hop 256.
   - A per-cell sweep (`tune_b2.py`, run `g10_tune_b2_20261210T055239Z_d5a346f`, kept and marked superseded) showed the cause. With the accelerator off (`0,0,0`), B2 was 26% slower than B1 (253,545 against 200,811), but it should equal B1.
   - Two inefficiencies in `runtime/fw/fv2_fw_b1.c` were fixed:
     - `dotrun` was an ordinary function with a runtime `wn`, so its in-core path was not unrolled. It is now always inlined, and L = 0 compiles to exactly the B1 loop.
     - The flat FC1 of every build looked up each ring slot, a software modulo on rv32i, once per hidden unit. It now does so once per window, as the B2 path already did.
   - The fix changes B0, B1, B3, B4, B5P and B5 as well. They share the source (ADR-0018), so they get the same optimization effort.
   - Results on pu3 flat at hop 32, all exact:

     | Config | Cycles per hop, before | Cycles per hop, after |
     |---|---|---|
     | B1 | 200,811 | 178,689 |
     | B2, accelerator off | 253,545 | 178,780 |
     | B2, every layer on the accelerator | 149,185 | 97,381 |

     At hop 256, B2 with every layer on the accelerator is now 425,956 against B1's 540,502.
   - The numbers in ADR-0027 §4 and §5 come from the old firmware and are superseded for these rows.
   - B2 thresholds are now chosen per (model, hop) from the 8 candidates of ADR-0027 §5 on tune streams (run `g10_tune_b2_20261210T063103Z_10a8b65`). The fastest exact candidate wins, and its run is the B2 gate record of that cell. `registry.json` `b2_l` stores the choice per cell.
   - The first B0–B5 gate runs on the old firmware (`g10_gate_v1_20261210T053011Z_9be2e31`) were stopped and are kept as records. The gate was rerun on the fixed firmware: `g10_gate_v1_20261210T063103Z_10a8b65`.

## 3. Units and streams (test split; read only by the frozen run)

| Domain | Units | Stream per unit |
|---|---|---|
| Speech | `speech_test_00..29`: the first 30 speakers in `data.streams("test")` order. ADR-0024 §6 is unchanged. | All clips of the speaker, concatenated. |
| Paderborn | `pu_test_0..5` = K005, K006, KA22, KA30, KI18, KI21 (the 6 test bearings, marked `limited`). | The bearing's first recording in file order (64,000 samples at 16 kHz). |
| fault9 | `f9_test_0..8` = the 9 load-3 recordings, in class order (IR007 … OR021@6), marked `limited`. | That recording. |

- **Speaker ids.** The speech index-to-speaker map is listed from the official file lists at the freeze. No audio is read.
- **Hop caps.**
  - 2.0 runs use at most 200 hops per unit for Paderborn and fault9, the same as the gate. Speech uses the whole speaker stream.
  - 1.0/external runs (B0–B5) use as many hops as fit in DMEM, at most 200; B0 uses at most 10 (ADR-0027 §4).
  - The number of hops is recorded per run.
- **Start state.** Every unit run starts from reset, then EPOCH (2.0) or reset only (1.0). The first 3 hops are warm-up.

## 4. Exactness gates (tune; prerequisite of the freeze)

- **B6–B10 on speech and Paderborn:** `evidence/runs/g10_gate_20261210T002936Z_22f5dde` (ADR-0025 §6). 33 OK, 7 REJECTED_CAPACITY, 8 NOT_APPLICABLE, 0 failed. B9 and B10 come from the first run, `g10_gate_20261209T191109Z_effd57c`.
- **B6–B10 on fault9:** `evidence/runs/g10_gate_f9_20261210T052938Z_a4b3946`. The tune stream comes from `scripts/make_cwru_tune_stream.py` (an equal slice of each of the 9 load-2 recordings).
- **B0, B1, B3, B4, B5P and B5 on Paderborn and fault9:** `evidence/runs/g10_gate_v1_20261210T063103Z_10a8b65` (B2: its tuning run, §2.5). Each run starts from reset, and class and all logits must match the oracle on every hop. An earlier start of this gate, `g10_gate_v1_20261210T052938Z_a4b3946`, was aborted after about 2 minutes because of a work-directory collision. It is kept with an `ABORTED.txt` note.

The gate results are recorded in §6 when they finish. The freeze happens only if no cell has a status other than OK, NOT_APPLICABLE or REJECTED_CAPACITY.

## 4a. MAC counter (observation only)

ADR-0024 §5 asks for "MACs executed (engine counter)", and `analyze.py` reads a per-hop `macs` list for R04 and R05. The engine's `cnt_issue` is not exposed to the firmware. Exposing it would change the RTL and the firmware after their gates passed.

Instead, `verify/soc/tb_soc.sv` counts data issues of `dut.u_seq.u_eng`, taking `step && !is_bias && !do_abort`. With SEQ_P = 1, one issue is one dot4, which is 4 MACs. At every 0xF4 stamp the tb prints the cumulative count as `MACS <cycle> <count>`, and `run_g10.py` turns these into per-hop differences. The DUT and the firmware are unchanged.

This was checked by rerunning B10, B7 and B9 on the fault9 flat gate cell (200 hops, restart at 100). l2, l3, l0, jobs, class and certified flags were identical to the gate records. The MACs per warm hop were 18,576 for B10 and B7, and 18,432 to 18,576 for B9, lower on certified hops. The check is kept in `evidence/runs/g10_macs_smoke_*`. The fault9 gate cells ran before this change (none of their records has `macs`).

## 5. What is frozen

`benchmarks/g10/freeze_stage2.py` writes the following into `registry.json`:

- Per configuration: build flags, platform, the git object id of every source, RTL, firmware, tool and test-bench path at the freeze commit, external cores by commit (PicoRV32 ef203c2b, CV32E40P 360d2728), tool versions and one digest.
- Model object ids, the unit map, the stream rule, the gate run directories and `b2_l`.

It checks that `analyze.py` still has its registered hash, then writes `run_order.json` with `analyze.py order` (seed 20261209). Any change to a hashed path after the freeze needs a new ADR. The run whose hashes differ is reported as such.

## 6. Gate results

All gates have passed. No cell has a status other than OK, NOT_APPLICABLE or REJECTED_CAPACITY.

| Gate run | Configs taken | OK | REJECTED_CAPACITY | NOT_APPLICABLE |
|---|---|---|---|---|
| `g10_gate_20261210T002936Z_22f5dde` | B6, B7, B8 (speech, Paderborn) | 33 | 7 | 8 |
| `g10_gate_20261209T191109Z_effd57c` | **B9, B10 only** (speech, Paderborn) | 20 | 4 | 8 |
| `g10_gate_f9_20261210T052938Z_a4b3946` | B6–B10 (fault9) | 8 | 0 | 2 |
| `g10_gate_v1_20261210T063103Z_10a8b65` | B0, B1, B3, B4, B5P, B5 (Paderborn, fault9) | 60 | 0 | 0 |
| `g10_tune_b2_20261210T063103Z_10a8b65` | B2 (Paderborn, fault9; its tuning run) | 10 | 0 | 0 |

- **Why only B9 and B10 from the first run.** That run's B6 and B8 cells failed (ADR-0025 §6). The fix between it
  and the rerun (22f5dde) changed only code that B9 and B10 never use:
  - in `fv2_main.c`, the `#ifdef B6_DENSE` block under `-DEPOCH_AT`;
  - in `run_g10.py`, the stream that feeds B6.
  Their binaries and streams are therefore unchanged. `freeze_stage2.py` takes the run as
  `<dir>:B9,B10`, and the registry records it that way.
- **Changes after the gates.** The only later change to the 2.0 path is the observed MAC counter in `tb_soc.sv`
  (§4a). The DUT and firmware are unchanged, and the smoke test was identical.
- **v1 cells.**
  - Every v1 cell started from reset. Each one matched the oracle on every hop that fits in DMEM:
    10 hops for B0, at most 200 for the others.
  - Speech on B0–B5 is REJECTED_CAPACITY (§2).
- **B2 thresholds.** The choice is `0,1,1` in all 10 cells (conv1 stays on the CPU; conv2 and FC1 go to the 1.0
  accelerator). Every candidate the tuner chose was exact. The values are stored per cell in `registry.json` `b2_l`.

## 7. Amendment (2026-12-10): cell classification in the frozen run

- **What happened.** The first start of the frozen run (`evidence/runs/g10_frozen_20261210T085408Z_e2cd0de`) recorded
  cells as `ERROR` that the exactness gate had classified at compile time:
  - B8 and B9 on GAP heads: the certificate applies to flat heads only, so these are NOT_APPLICABLE.
  - B8 speech flat 2048: the compiler rejects it as over capacity.

  Unlike `gate.py`, `run_frozen.py` did not apply these checks before running, and its log heuristic missed the
  capacity message.
- **Fix.** `run_frozen.py` now classifies every 2.0 cell with the gate's own rule before it runs:
  - a certified head on a GAP head is NOT_APPLICABLE;
  - a compiler rejection is REJECTED_CAPACITY when the message says "capacity" or "fit", otherwise REJECTED.

  The rule depends only on the model and the hop, never on test data. The registry, models, RTL, firmware and
  `analyze.py` are unchanged.
- **Existing records.** On resume, an `ERROR` record whose log starts with "prepare: compile" is reclassified. The
  old record is kept inside the new one as `superseded_record`. If the precheck passes for such a cell, the run stops
  instead of reclassifying it. Every other record, OK included, is kept as it is.
- **The run.** The run was stopped at 57 records and resumed in the same output directory. `RESUMED.txt` there names
  the commit of the fix.
- **Truncated record after the stop.** The stop left one empty record, `B6_kws10_gap_512_speech_test_07.json`, and
  the first resume aborted when it reached that record. The fix (aaeb0af) has two parts:
  - records are now written atomically (a temporary file, then a rename);
  - an unreadable record is moved aside as `<record>.unreadable_<n>` and its cell runs again.

## 8. Amendment (2026-12-12): named reruns of infrastructure failures

- **What happened.** Eight records of the frozen run are `ERROR` for reasons that have nothing to do with the design
  or the models:
  - six cells were killed by the Windows reboot of 2026-12-12 02:30 +0800;
  - one empty record was left by the controlled stop of 2026-12-10;
  - one B4 cell crashed in the harness, because `run_v1.py` decoded WSL output with the Windows cp950 codec.
  Resume does not run `ERROR` records again (§7), so they would stay `ERROR`.
- **Fix.**
  - `run_v1.py` and `run_frozen.py` decode tool output as UTF-8 with replacement.
  - `run_frozen.py --rerun=<file>` runs again exactly the records named in that file, one line each:
    "<record> <reason>". The old record is kept as `superseded_record` and the reason as `rerun_reason`.
  - The list is `rerun_20261212.txt` in the run directory. No other record is touched.
  - The registry, models, RTL, firmware, stream data and `analyze.py` are unchanged.
- **Reporting.** G10_REPORT lists these eight cells with the result of their first and their second run.
