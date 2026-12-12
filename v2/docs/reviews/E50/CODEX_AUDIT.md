# E50 pre-audit by Codex (AI tool) and Claude's check of it (2026-12-12)

This is **not** the E50 independent review. Codex CLI (gpt-6.2-sol, reasoning medium, read-only sandbox) audited the
seeded packet (`PACKET.md`). Claude, the implementer, then checked the concrete findings against the files. The owner's
review in `FINDINGS.csv` is the E50 record. The raw output is in `codex_audit_raw.md`, next to this file.

Codex's verdicts on 30 items: AGREE 14, FINDING 14, DISAGREE 1, CANNOT_CHECK 1. It ran no simulations, builds or board
tests. It compared the recorded artifacts and recomputed hashes, counts and ratios with Node/PowerShell, because the venv
Python was not reachable from its sandbox.

## Fixed (Claude checked the finding against the file before changing anything)

| Item | Finding | Check | Fix |
|---|---|---|---|
| E03 | `EV-G0-RULES` has no INDEX entry | Confirmed: 0 hits. The capture `docs/competition_rules_27th.md` exists | INDEX row added with its sha256 |
| E17 | Matrix and G03 report say 10 directed cases; the evidence has 9 | Confirmed: `directed_zmmul.json` lists 9 cases (div, divu, rem, remu, mul_x0, mul_chain, mul_extremes, fence_i, csrrw) | Changed to 9 in ACCEPTANCE.csv and G03_REPORT |
| E46 | Wrong primary B10 budget in G10_REPORT §7 | Confirmed: the B10 record budget is scratch 2,640 B and model total 16,976 B. The report said 3,600 and 17,936 (Claude's own error of 2026-12-12) | Corrected |
| C1 | "4.9–20.3× elsewhere" is the speech-only range | Confirmed: across all cells with data, B6/B10 ranges 3.746× (pu3 GAP, hop 256) to 20.315× | Range qualified |
| C2 | The board count reads as 1,420,000 distinct windows | Confirmed (G08_REPORT §5.1): 12,000 distinct windows, 1,408,000 of the 1,420,000 are replays | Stated separately |
| C6 | External core clocks are labelled SYNTH | Confirmed for CV32E40P: `synth_cv32e40p.tcl:21` runs place/route | B5P/B5 relabelled ROUTED-OOC. B4 (PicoRV32) not checked and left as is |

## For the owner's review (judgement, not a factual slip; nothing changed)

The rules do not allow rewording a requirement to make it pass. If the owner agrees with a finding, the status of the
row drops (for example to PARTIAL with the limitation), or the missing evidence is produced.

| Item | Codex | Point to judge |
|---|---|---|
| E21 | DISAGREE (medium) | D2 needs four interleaved weight banks, while D1 uses the existing dual-port feed. Does "same resource tests" hold? Flow and clock are the same, and resources were measured, not equalised |
| E26 | FINDING (medium) | The direct oracle comparison covers last-layer frames, hidden values and logits. Earlier reused layer rings are covered only by Theorem R (THEORETICAL) |
| E09 | FINDING (medium) | The native receipt does not pin the host compiler version, target or ABI. The RISC-V builds are pinned |
| E40 | FINDING (low) | The row's "certificate" wording is not mapped to a named artifact |
| E46 | FINDING (medium) | "Full ablation" wording against the uncollected L1, traffic and stack metrics, which are already listed as shortfalls in G10_REPORT §7 but not in the row |
| E51 | FINDING (medium) | No primary-plot check. L4 regeneration needs logs from the original tree. The tool exits 0 on a FAIL (also Codex r1 t6 #4) |
| C3 | FINDING (medium) | The proof scope must be named in the claim: contract-level theorems, with local or reduced mechanised checks |
| C4 | FINDING (medium) | The 14 % and 89.9 % utilisation endpoints use different workloads and engines, so they do not isolate the feed effect |
| C9 | FINDING (medium) | Proof soundness, checker campaign and the 99.9 % rate should be stated separately; the certification rate includes certificates issued after FC1 |

## Not checked

C14 (no ASIC claims) is CANNOT_CHECK for Codex, because the WSL signoff files were outside its access. The repository
records agree that G9 is not signed off.

## Claude's judgement on the 9 items (owner delegated it, 2026-12-12: "if the effect is small and it is only a minor error, that is fine")

| Item | Judgement | Action |
|---|---|---|
| E21 | Minor. The requirement says "same resource/clock tests", which the same flow, clock and resource measurement satisfy. Resources were not equalised | Limitation added; PASS kept |
| E26 | Minor. Earlier reused rings feed only the checked last-layer frames, and Theorem R covers them | Limitation added; PASS kept |
| E09 | Minor. The host compiler version is not recorded; the on-target builds are pinned | Limitation added; PASS kept |
| E40 | Minor (wording). The certificate is the checker summary bound to the raw receipt | Limitation added; PASS kept |
| E46 | Minor. The uncollected metrics were already listed in G10_REPORT §7 but not in the row | Limitation added; PASS kept |
| E51 | Minor, plus a bug. G10 has no plot, and the primary tables are what is regenerated. The tool exited 0 on FAIL | Limitation added; exit code fixed (exits 1 on FAIL); PASS kept |
| C3, C4, C9 | Wording overstated the scope | Claims reworded in CLAIM_EVIDENCE_MAP to the evidence's scope |

No row changed status. If the owner's own review disagrees with any of these, that review overrides this table.
