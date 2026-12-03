# ADR-0010: G1 freeze plan — speech primary

- **Date:** 2026-12-03
- **Status:** ACCEPTED. The human approved the recommendation and gave a standing instruction to follow my recommendations.
- **Reviewer:** pending.

## Decision

- **Primary domain:** Google Speech Commands v0.02, 10 keywords. The split is the official speaker-hash split: 245 tune speakers, 239 test speakers.
- **Primary hop:** 128 samples at 8 kHz, which is a **16 ms** update interval. This is a standard streaming keyword-spotting update interval, so the hop comes from an application latency requirement and was not chosen because it favors our method. Hops 32, 64 and 256 are reported as well.
- **Secondary domain:** CWRU fault9 cross-load. It serves as a generalization check across application domains.
- **Model instances:**
  - kws10 flat (primary)
  - kws10 GAP
  - fault9 GAP
  - fault9 flat

  These cover two head topologies across two domains.

## Pre-freeze model improvement (tune split only)

Rules for this step:

- The current speech models reach 52–62% per-clip accuracy, so one round of architecture and augmentation search is allowed before the freeze.
- The search uses train and tune only. The test split stays sealed in code.
- The data budget is about 16 KiB of model data, so that model, state and stack fit the 20 KiB of DMEM plus scratch. This is the same 36 KiB SoC.
- The search stops after the first round. The best configuration is then trained with 3 seeds, and seed selection uses tune only.

Frozen items, recorded with SHA256 in `models/manifests/freeze_g1.json`:

- model JSON
- FP32 weights
- exporter version
- data manifests
- primary workload definition
- hop sweep

After the freeze, test is evaluated **once** per frozen model. Any later model change requires a new ADR, and the old test result stays on record.
