# E50 審查包（acceptance 抽查 + 主要宣稱）

- 產生方式：`python v2/docs/reviews/E50/make_packet.py`；亂數種子 20261212。
- 抽樣規則：每個 gate 先抽 1 列 PASS，再從其餘 PASS 列補到總列數的 20%（64 列 → 13 列）。
  任何人用同一個種子重跑都會得到同一份樣本，證明不是挑過的。
- 審查者紀錄：專案負責人審查，實作為 Claude（AI）與 Codex（AI 工具）。報告會照實寫出這項獨立性的限制。
- 結果填在同資料夾的 `FINDINGS.csv`，每列一個判定：AGREE、DISAGREE、CANNOT_CHECK，或 FINDING（請寫明問題）。

## 怎麼審（每一項都一樣）

1. 讀 requirement 與 pass_condition：這列宣稱了什麼？
2. 打開 evidence 指到的檔案，確認裡面的數字真的滿足 pass_condition，而不是只有一句「PASS」。
3. 有 command 的項目，能重跑就重跑（在 `E:\Codex\Fault_V2_Diamond\fault-v` 下，Python 用 `..\venv\Scripts\python.exe`）。
   需要很久或要 Docker/WSL 的就不用重跑，改成比對 evidence 裡記錄的 hash 與輸出，判定填 CANNOT_CHECK 或只寫比對了什麼。
4. 看 limitation 欄：限制有沒有寫清楚？報告或海報裡的說法有沒有超出它？
5. 任何「我看不懂這個怎麼證明 PASS」本身就是 finding，請直接寫下來。

主要宣稱（第 2 部分）同理：數字要對得上 evidence，證據等級（SIM/ROUTED/BOARD_MEASURED…）不能混用，最後一欄的條件要一起說。

## 1. Acceptance 抽樣（13 列）

### E03（G0，目前 PASS）

- **requirement**：Competition rules version and source recorded; eligibility/AI/anonymity pending human confirmation; no unapproved publication
- **pass_condition**：Competition rules version and source recorded; eligibility/AI/anonymity pending human confirmation; no unapproved publication
- **evidence_id**：`EV-G0-RULES`
- **INDEX 條目**：| EV-G0-RULES | capture | `docs/competition_rules_27th.md` (27th edition, captured 2026-12-03; owner decisions recorded inside; added to the index 2026-12-12 after the Codex E50 audit) | `59606bd4028fdf6a5aefc2bc1c713eaa4c7e36ce11143af478829885187ee399` |
- **command**：`web fetch of mxeduc.org.tw/SiliconAwards (2026-12-03)`
- **limitation**：Rules captured; human decided (2026-12-03): CC BY-NC OK for the prize competition, AI-use rules owned by the human and not tracked here; 2026-12-05 human decision: keep anonymity for now; eligibility (same-work top-3 rule vs 1.0), anonymity of the public 1.0 repo and AI-use stay human-owned until written organizer confirmation before 2027-01-11 (docs/competition_rules_27th.md). Local identity scan clean except third-party tool/license names. Cross-check 2026-12-05 of 金矽獎27 / 育秀盃24 / ICQI 2026 rules recorded: open items = 1.0 ICQI placing (top-3 would trigger the 金矽獎 same-work clause) and organizer reading of "同樣作品" / 育秀盃 "公開發表" vs the public 1.0 repo. User fact 2026-12-06: 1.0 placed 2nd (+最佳創新實作) at ICQI 2026, so the same-work clause applies; organizer inquiry drafted (docs/organizer_inquiry_draft.md), written answer needed before 2027-01-11. 2026-12-06: HUMAN DECISION accepted by the user (eligibility, anonymity, AI-use and licensing are the user's judgement; no organizer inquiries to 金矽獎/育秀盃). PASS here means rules recorded + human sign-off, not a Claude eligibility ruling. No publication (nothing pushed).

### E09（G1，目前 PASS）

- **requirement**：Native optimized baseline agrees with independent oracle; compiler flags/ABI locked
- **pass_condition**：Native optimized baseline agrees with independent oracle; compiler flags/ABI locked
- **evidence_id**：`EV-G1-NATIVE;EV-G10-FROZEN`
- **INDEX 條目**：| EV-G1-NATIVE | SIM | `evidence/g1/native_all.log` (12/12 bit-exact); `native_all_before_xring_fix.log` (kept FAIL) |
- **command**：`python v2/verify/native/check_native.py ...`
- **limitation**：2026-12-12: native C 12/12 bit-exact (-O2 -Wall -Werror); flags/ABI locked per config in benchmarks/g10/registry.json (hash-locked builds); on-target B3 (1.0 SoC + Zmmul, rv32i_zmmul) exact on all 66 G10 cells (66/66 OK, every hop = oracle)

### E14（G2，目前 PASS）

- **requirement**：Legal M candidates compared at equal resources; bandwidth not assumed
- **pass_condition**：Legal M candidates compared at equal resources; bandwidth not assumed
- **evidence_id**：`EV-G2-FEED`
- **INDEX 條目**：| EV-G2-FEED | SIM + ROUTED-OOC | `verify/feed/engine_tb_m1.log`, `engine_tb_m2.log`, `mutants_result.txt`; `fpga/alt1_ooc/util_engine_dual*.rpt` |
- **command**：`run_engine.ps1; fpga/alt1_ooc/synth_m1m2.tcl`
- **limitation**：M1 vs M2 same RTL/flow/clock; port bandwidth from SRAM macro model (ADR-0015, ADR-0017)

### E17（G3，目前 PASS）

- **requirement**：Zmmul or full claimed M semantics agree with standard-instruction oracle
- **pass_condition**：Zmmul or full claimed M semantics agree with standard-instruction oracle
- **evidence_id**：`EV-G3-ISA`
- **INDEX 條目**：| EV-G3-ISA | SIM vs independent ISS | `evidence/g3/isa/*.json` (random differential, negative controls, `directed_zmmul.json`) |
- **command**：`verify/isa/isa_diff.py rtl/v1_zmmul 30 2; verify/isa/directed.py`
- **limitation**：Zmmul vs independent ISS: 10,174 retired (1,226 MUL) 0 mismatch; 9 directed PASS (corrected 2026-12-12 from 10; Codex E50); mutant fails; SIM not formal

### E20（G3，目前 PASS）

- **requirement**：RVFI/formal or equivalent evidence, supported subset and proof assumptions listed
- **pass_condition**：RVFI/formal or equivalent evidence, supported subset and proof assumptions listed
- **evidence_id**：`EV-G3-RVFI;EV-G3-RVFI-EQUIV;EV-G3-ISA;EV-G4-CPU`
- **INDEX 條目**：| EV-G3-RVFI | FORMAL_BOUNDED (BMC depth 24-32, abc bmc3) | `evidence/g3/rvfi/` — riscv-formal c992aa61: 42 PASS, MUL x4 inconclusive (timeout; see EV-G4-CPU SIM), reach 21/21, mutants `mutants/`, `meta.json`, `SHA256SUMS` |
- **command**：`verify/rvfi/run_rvfi.sh; run_mutants.sh; run_reach.sh; run_equiv.sh`
- **limitation**：2026-12-06: riscv-formal (c992aa61) on the frozen CPU via a proven-equivalent tap copy: 42 PASS (37 RV32I insn + reg/pc_fwd/pc_bwd/causal/unique), bounded BMC depth 24-32 cycles, abc bmc3. MUL/MULH/MULHSU/MULHU inconclusive (7200 s timeout); for those the equivalent evidence is the SIM differential (1,226 MULs, 0 mismatch). Non-vacuity 21/21 reachable; ALU and PC mutants caught. Subset RV32I+Zmmul, no CSR/priv/FENCE.I/interrupts; traps halt and never retire, so ill/liveness/csr checks not applicable.

### E21（G4，目前 PASS）

- **requirement**：>=2 new MAC/dataflow candidates, same resource/clock tests, ADR
- **pass_condition**：>=2 new MAC/dataflow candidates, same resource/clock tests, ADR
- **evidence_id**：`EV-G4-ENGINE2;EV-G4-CPU`
- **INDEX 條目**：| EV-G4-ENGINE2 | SIM + ROUTED-OOC | `evidence/g4/engine2/` (job logs P=1/4 x speech/fault9/extremes, meta, mutants_result.txt, util/timing d0/d1/d2), `evidence/g4/engine2_utilization.json` |
- **command**：`fpga/g4_engine_ooc/synth_engines.tcl; verify/feed2/run_engine2.ps1; scripts/g4_dataflow_model.py`
- **limitation**：D0 vs new D1 (fused requant/pack) and D2 (4-lane broadcast): same flow, 10 ns, AW=14; measured cycles/MAC/area; ADR-0019 Pareto (D1 chosen, P knob for G7); CPU-side costs THEORETICAL until G7

### E26（G5，目前 PASS）

- **requirement**：All supported reused nodes bit-exact vs full oracle; no mismatch
- **pass_condition**：All supported reused nodes bit-exact vs full oracle; no mismatch
- **evidence_id**：`EV-G5-STREAM`
- **INDEX 條目**：| EV-G5-STREAM | SIM | `evidence/g5/stream/` (6 full-stream logs vs full-recompute oracle, meta, pre-fix W=9 failure log, `mutants_seq_result.txt`) |
- **command**：`verify/state/run_seq.ps1`
- **limitation**：all reused nodes (T last-layer frames, hidden, logits) bit-exact vs full-recompute Oracle.window: 35,988 checks / 270 hops / 6 sets, 0 mismatch; SIM, speech stream seeded random, CWRU real

### E30（G6，目前 PASS）

- **requirement**：>=2 bound schemes with overhead experiments, cost-policy comparison, ADR
- **pass_condition**：>=2 bound schemes with overhead experiments, cost-policy comparison, ADR
- **evidence_id**：`EV-G6-POLICY`
- **INDEX 條目**：| EV-G6-POLICY | SIM + ROUTED-OOC | `evidence/g6/policy.json` (`scripts/g6_policy.py`); area/timing in ADR-0021 §5 |
- **command**：`scripts/g6_policy.py; fpga OOC synth`
- **limitation**：pairwise vs class-interval schemes; 5 policies measured on real speech (hop 256, P=1): FIXED_CLASS 0.81/0.95 hop speed, oracle-hindsight ideal <=1.005; +3.3k/+2.4k LUT, ~62-65 MHz; ADR-0021 picks ALWAYS_FULL + CERT_EN=0; H-C NOT_SUPPORTED

### E32（G7，目前 PASS）

- **requirement**：Minimal model-to-firmware tool; RAM plan incl. code/stack/weights/state; overflow/unsupported rejected
- **pass_condition**：Minimal model-to-firmware tool; RAM plan incl. code/stack/weights/state; overflow/unsupported rejected
- **evidence_id**：`EV-G7-COMPILER`
- **INDEX 條目**：| EV-G7-COMPILER | SIM | `evidence/g7/test_fv2c_result.txt` (`verify/soc/test_fv2c.py`); ABI in `spec/abi_v1.md` |
- **command**：`tools/fv2c.py; verify/soc/test_fv2c.py`
- **limitation**：ABI v1 spec/abi_v1.md; RAM plan per region (code/.data/.bss/stack/weights/rings) in manifest + ADR-0022 §3; 6 accept cases with independent layout check, 5 reject cases (over capacity, s>k, hop, W, K) all PASS; stack high-water mark not measured (linker floor 768 B)

### E36（G8，目前 PASS）

- **requirement**：FPGA >=3 integrated candidates routed, >=2 same-board validated, identities aligned
- **pass_condition**：FPGA >=3 integrated candidates routed, >=2 same-board validated, identities aligned
- **evidence_id**：`EV-G8-BUILD;EV-G8-BUNDLE;EV-G8-BOARD`
- **INDEX 條目**：| EV-G8-BUILD | ROUTED | `evidence/g8/builds/<tag>/` (timing, clocks, check_timing, DRC, methodology, route, util, util_hier reports, `build.json` with bit/hwh sha256, `sources.list` + `sources.sha256`, `vivado.log`), `evidence/g8/builds/sweep_raw.csv` (every build incl. failures, superseded K3a and `_preDEC`); 11 older tags carry `SOURCES_SHA256_INVALID.txt` (see G08_REPORT §6); `evidence/g8/fail
- **command**：`fpga/g8_board/queue.sh + build.tcl + collect.py; verify/board/make_bundle.py + board_run.ps1 + verify_receipts.py`
- **limitation**：ROUTED+BOARD_MEASURED: K1 (build-only), K2 (C02), K3 (+CPU_REQ_REG), K4 (+CPU_REQ_DEC) routed on one PS7/AXI boundary, identities aligned (bit/hwh/sources sha256, CAND/PARAMS registers). Same-board: K2_50, K3_50 and K4_75 each 12,000 held-out windows on one PYNQ-Z2, 0 logit / 0 class mismatches (runs 124429Z, 125917Z, 122925Z)

### E40（G8，目前 PASS）

- **requirement**：Board class mismatch 0, certificate/raw hash/checker; no simulation substituted
- **pass_condition**：Board class mismatch 0, certificate/raw hash/checker; no simulation substituted
- **evidence_id**：`EV-G8-BOARD`
- **INDEX 條目**：| EV-G8-BOARD | BOARD_MEASURED | `evidence/g8/board/<bundle>/` per run (UTC stamp): `receipts_*.jsonl` (raw), `summary_*.json` (PC-side oracle verdict), `manifest_*.json`, `host_*.log`. K4_75: 121152Z FAIL (host MMIO bug, with `mmio_diag_20261205.*`), 122925Z PASS, 131457Z 30-min stress PASS (receipts outside git, see `receipts_20261205T131457Z.EXTERNAL.txt`); K2_50 124429Z PASS; K3_50 125917Z PAS
- **command**：`verify/board/verify_receipts.py`
- **limitation**：BOARD_MEASURED: every passing run 0 class / 0 logit mismatches against PC-side oracle recompute; host CRC = hardware CRC, count, consumed, identity, clock, candidate and MMIO self-check verified; no simulation substituted. Failed first run kept and explained

### E46（G10，目前 PASS）

- **requirement**：B6-B10 same model/resources full ablation incl. invalid/fallback/overhead; no hidden regressions
- **pass_condition**：B6-B10 same model/resources full ablation incl. invalid/fallback/overhead; no hidden regressions
- **evidence_id**：`EV-G10-FROZEN`
- **INDEX 條目**：## EV-G10-FROZEN — G10 frozen test run (ADR-0024, ADR-0028)
- **command**：`(none)`
- **limitation**：2026-12-12 G10_REPORT: SIM: all B6-B10 cells incl. cert/fallback/overhead and failure/rejection records; board NOT_RUN

### E51（G11，目前 PASS）

- **requirement**：Clean-checkout regression + primary plot/metrics/receipts reproducible
- **pass_condition**：Clean-checkout regression + primary plot/metrics/receipts reproducible
- **evidence_id**：`EV-G11-E51`
- **INDEX 條目**：## EV-G11-E51 — clean-checkout regression (E51)
- **command**：`python v2/tools/clean_checkout_check.py <g10 runs> --cells=B10,B7`
- **limitation**：2026-12-12 run 4 (045a9df): git clone -c core.autocrlf=false; analyze/time_tables/l4 regenerate equal to evidence, B10+B7 primary speech_test_00 rerun equal to frozen records, 360 receipts verified (184 equal only up to CRLF/LF because core.autocrlf=true stores Windows CRLF files as LF blobs; 7 gitignored g8 *.backup.log checked in the original working tree, not in git). Runs 1-3 failed on tool line-end/ignore handling and are kept. Self-run, not an independent reproduction (E50).

## 2. 主要宣稱（全部，來自 docs/CLAIM_EVIDENCE_MAP.md）

| # | Claim | Number | Class | Evidence | Status | Must be said with it |
|---|---|---|---|---|---|---|
| C1 | Exact streaming state reuse in hardware cuts the cost of one hop against full recomputation on the same SoC and engine | B6/B10 **34.5×** [34.40, 34.63], MAC −96.4% (kws10 flat, hop 256, 30 speakers) | SIM | G10_REPORT §2, EV-G10-FROZEN | R01, R05 PASS | The ratio falls with hop size (4.9–20.3× on the other speech cells; across all non-primary cells with data 3.75–20.31×, lowest pu3 GAP hop 256). State reuse itself is prior art (SOMA, TCN-CUTIE, StreamiNNC). |
| C2 | Every hop matches an independent full-recompute oracle (all logits + class on non-certified hops; class only on certified B8/B9 hops, which emit placeholder logits) | 1,356/1,356 frozen records, every hop; G8 board: 12,000 distinct windows (short run) and a 30-min stress run of 1,420,000 evaluations of the same 12,000 windows (1,408,000 replays), 0 mismatches; state the G10 SIM and G8 board results in separate sentences | SIM; BOARD_MEASURED | EV-G10-FROZEN; EV-G8-BOARD (E38–E40) | PASS | The board numbers are G8 runs (K4_75), not G10. |
| C3 | Exactness is proven, not only tested | Theorem R (base, induction, boundary), Lemma W mechanized for W = 6, 8; cert theorem | THEORETICAL | spec/theorem_R.md, spec/cert_theorem.md (E24, E27) | PASS | Formal checks are bounded (E31: reduced instance). |
| C4 | The memory feed raises engine utilization on real workloads | 14% (A0) → **89.9%** (B10, primary cell) | SIM | G10_REPORT §5.1, ROOFLINE.md | R04 utilization part | It costs logic: `u_eng` 1,766 LUT vs A0 1,288 (ROUTED). R04 as a whole is NOT_SUPPORTED. |
| C5 | The 2.0 SoC closes timing at 76.9 MHz on the PYNQ-Z2 FPGA and runs on the board | K4: WNS +0.302 ns at 76.923 MHz; 30 min board stress, 0 mismatches | ROUTED; BOARD_MEASURED | G08_REPORT, EV-G8-BUILD, EV-G8-BOARD | E36–E40 PASS | 100 MHz not met (−1.588 ns). |
| C6 | Against mature RISC-V cores on the same workload, B10 is faster in cycles | vs PicoRV32 40.9×, CV32E40P 9.2×, CV32E40P + XPULP 3.5× (geomean of 10 pu3/f9 cells) | SIM | G10_REPORT §3 | E11 PASS | Cycles only. At their own clocks the ratios are 31.5×, 11.3× and 5.9×, but their clocks are core-only OOC (CV32E40P: ROUTED-OOC; derived times = SIM cycles / stated clock). pu3/f9 are `limited` (fewer than 30 units). |
| C7 | Real-time margin | B10 234 µs per 32 ms hop (8 kHz stream, hop 256) at 76.9 MHz (0.73%; corrected 2026-12-12 from 16 ms / 1.5%) | SIM + ROUTED clock | G10_REPORT §5.2 | supplementary | Not board-timed in G10. |
| C8 | Model accuracy (a property of the model, not of the hardware) | kws10 flat INT8 65.7% (CI 62.3–68.8%), F1 0.656 | SIM (PC evaluation) | G10_REPORT §4, evidence/g1/test_once | E48 PASS | The INT8 drop is 3.5 pp, above the 2 pp target (E07 WAIVED). Paderborn 54.5%, with weak cross-bearing generalization. |
| C9 | A proven-exact certificate checker and an early-exit head exist and are exact | 430/430 genuine accepted, tampered rejected; 99.9% certified hops | SIM | E28, E29; G10 | PASS | They make the SoC slower (C11). |
| C10 | "Hardware/software co-design gives ≥ 1.2× over a strong software baseline" | B7/B10 **1.096×**, CI entirely below 1.20 (R03 NOT_SUPPORTED). Most of the gain is the reuse algorithm (B6→B7 31.5×). | G10_REPORT §2–3 |
| C11 | "Certified early exit makes inference faster" | B9 is 0.98× of B10 (R02 NOT_SUPPORTED); B8/B9 boot about 400k cycles slower | G10_REPORT §3, §5.3 |
| C12 | "Better PPA than the 1.0 accelerator at equal resources" | No equal-resource Pareto gain (R04 NOT_SUPPORTED) | G10_REPORT §5.1 |
| C13 | "Novel: hardware streaming state reuse" | Prior art exists (SOMA, TCN-CUTIE silicon). What remains is checkable state validity (epoch/invalidation) plus per-hop bit-exact evidence. | RELATED_WORK.md, E04 |
| C14 | Any ASIC area, power, frequency or "tape-out ready" statement | G9 signoff is not done; H2 routing is still in antenna repair | STATUS.md, G9_ROUTING_HANDOVER.md |
| C15 | Energy numbers | No credible energy measurement (R08 NOT_RUN) | — |
| C16 | Comparisons with numbers from papers on other process nodes | Only the qualitative literature layer (G10_REPORT §5.4) | — |
| C17 | G10 board-measured speedups | The G10 board run is NOT_RUN | ADR-0030 |

C1–C9 是可以說的宣稱，每一條都要對到證據；C10–C17 是必須講的負面結果和不能說的話，請確認報告和育秀盃初稿沒有違反。
