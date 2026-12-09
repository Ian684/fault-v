# ADR-0026: G10 baselines B8 and B9 (certified head on the 2.0 SoC)

- **Date:** 2026-12-09
- **Status:** ACCEPTED (design). Decided under the standing instruction to follow my recommendations.
- **Reviewer:** pending.

## Decision

- **Hardware:** the G7 DSE C08 configuration on the G8 K4 RTL: `SEQ_CERT=1`, `SEQ_CSCHEME=1` (per-class logit intervals), `CPU_REQ_REG=1`, `CPU_REQ_DEC=1`. The certified-head policy is fixed: class-only mode on every hop (`CERT_ALWAYS`), the sequencer runs FC2 itself when nothing certifies (fallback).
- **B9** = B10 with the flat FC1 entry compiled as a CERT entry (`tools/fv2c.py --cert=1`, wrapper `benchmarks/g10/fv2c_cert1.py`) and firmware `-DCERT_HEAD`.
- **B8** = B6 (`-DB6_DENSE`) with the same certified head.
- **Tables.** The cert-port tables (coef, base, Pos, B1) are derived by the firmware at boot from the weights already in the model image (FC2 weights and bias, FC1 bias, Pos_jf = Σ_c max(0, W1[j, f·C + c])). As constant arrays they overflow the 2 KiB firmware region by 2,464 B; deriving them costs no memory and only boot time (L4). The compiler still writes the expected table to the manifest (`cert_tab`).
- **Output.** A certified hop writes K words `0x80000000` instead of logits, the certified class, and the status 0x03 output contract; a fallback hop writes the logits. The runner checks the class on every hop and the logits on every fallback hop.
- **Scope.** Flat heads only (ADR-0021: the bound is defined over FC1 rows of frames; a GAP head has no such entry). B8/B9 on GAP models are `NOT_APPLICABLE`, not failures. Paderborn flat (K = 3) runs on the same unit (CK = 10); unused class rows are never written, which must be shown exact on tune before stage 2, otherwise those cells are `BLOCKED`.

## Infrastructure

- `tools/fv2c.py`: optional `cert` argument (`--cert=0|1`); with it absent the outputs are byte-identical to before (checked on speech flat/GAP and Paderborn flat, hops 256 and 512).
- `runtime/fw2/fv2_main.c`: `-DCERT_HEAD` block; default and FAST_GAP binaries unchanged (rechecked after this change).
- The first B9 build failed at link time (FWRAM overflow, tables as constants); kept as a dev failure, fixed as above.
