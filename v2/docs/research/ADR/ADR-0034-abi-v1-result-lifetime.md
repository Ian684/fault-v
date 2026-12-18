# ADR-0034: abi_v1 clarification, lifetime of the certified-head result (status 0x03)

Date: 2026-12-19. Status: **APPROVED** by the project owner on 2026-12-19 ("可以照你說的", on the proposal in
ADR-0032 "Open spec question: lifetime of a cancelled DENSE result across EPOCH").

## Context

The P1 coverage-closure test `core5` test_abort (v2/verify/coverage/COVERAGE_H2T.md, FINDING) showed that after a
cancelled DENSE the status word 0x03 reads 0x11 (valid + cancelled) and still reads 0x11 after a following EPOCH,
which clears the sticky error. `abi_v1` §3 and `cert_theorem` §5 did not say whether EPOCH invalidates the result.
RTL check: in `rtl/state/fv2_seq.sv` (H2, lines 256 and 340) and `rtl/h2t/fv2_seq.sv` (lines 280 and 390) the result
fields are cleared only by reset and when the next CERT-mode DENSE command starts.

## Decision

Document the existing behaviour in `abi_v1` §3 with one sentence. No RTL, firmware, compiler or contract change.
`abi_v1` says any change to the file is an ABI v2; this ADR records the change as an editorial clarification of
behaviour that every frozen artefact already has (H2 RTL, G7/G8 evidence, fw2, fv2c), so the ABI identifier stays
`fv2-abi-v1` and no target manifest changes. The pinned ecosystem commit f7272017 behaves identically.

## Consequences

Software must not treat a status-0x03 result read after an EPOCH as belonging to the new epoch; `runtime/fw2` already
reads it only after its own CERT DENSE completes. Reported to the ecosystem (abi_v1 is a pinned path).
