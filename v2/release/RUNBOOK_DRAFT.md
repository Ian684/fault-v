# Fault-V 2.0 release review runbook (draft)

Scope is local preparation for [E55](../docs/acceptance/ACCEPTANCE.csv).
Stop before creating an archive, tagging, pushing or publishing.

## Review the candidate

1. Record the candidate commit, working tree status, commands and input hashes
   following [CLAUDE.md](../CLAUDE.md). Use a complete checkout and preserve
   the original bytes. Keep failed runs. Check the [baseline manifest](../evidence/baseline/fault_v1_baseline_manifest.json)
   and [W26 package check](../evidence/baseline/w26_check_package_20261203.txt)
   as historical references only.
2. Compare [STATUS](../STATUS.md), the [matrix](../docs/acceptance/ACCEPTANCE.csv)
   and [index](../evidence/INDEX.md). Retain the [G0 §12](../G00_REPORT.md)
   negative result, [G1](../G01_REPORT.md) quantization miss, [G8 E37](../G08_REPORT.md)
   frequency miss and [G9 §1](../G09_REPORT.md) open rows. Resolve the G10 board
   status discrepancy against [G10 §5.5](../G10_REPORT.md) before approval.
   Review SIM, THEORETICAL, SYNTH, ROUTED, BOARD_MEASURED and ASIC_ESTIMATED
   separately as required by [CLAUDE.md](../CLAUDE.md).
3. Obtain owner-approved license text and redistribution scope for the
   candidate. Keep external datasets out of the selection pending review
   ([G0 data entries](../evidence/INDEX.md)). Confirm final `LICENSE`,
   `CHANGELOG.md` and `RUNBOOK.md` at the v2 payload root. Drafts do not count.

## Run offline checks

From the repository root with Python 3.11+ and a UTF-8 console, run
the [tests](../scripts/test_release_check.py) and [checker](../scripts/release_check.py).

```text
python -B -X utf8 -m unittest v2/scripts/test_release_check.py
python -B -X utf8 v2/scripts/release_check.py audit
```

The default root is `v2`. The audit checks evidence IDs in the CSV against
index table entries and headings. ADR references are separate. It checks
direct SHA-256 values in the index, including checksum lines and named
files in directory rows. References to other checksum lists do not recursively
verify their contents. For G9, stage files at the paths in
[`large_artifacts.sha256`](../evidence/g9/so2/large_artifacts.sha256) relative
to its directory for the two digests quoted in the index.

On nonzero exit retain the output. Investigate missing local runs, external
paths, abbreviated hashes and line-ending changes with the evidence owner.
Never replace a recorded hash to clear a mismatch. A zero exit establishes
only the checks above. It cannot establish correctness or grant gate approval.

## Future manifest rehearsal

After review, use a separate local staging directory containing only approved
payload files. These examples are alternatives for directory and explicit
file selection. Use a new output path outside the staging directory each time.

```text
python -B v2/scripts/release_check.py --root STAGE build candidate.json .
python -B v2/scripts/release_check.py --root STAGE verify candidate.json
python -B v2/scripts/release_check.py --root STAGE build subset.json LICENSE CHANGELOG.md RUNBOOK.md
python -B v2/scripts/release_check.py --root STAGE verify subset.json
```

Use forward slashes. The JSON array records relative path, byte size and
SHA-256 in path order. Verification covers listed files only. Compare the
inventory separately with the approved file list and retain the reviewed
manifest independently. For a future authorized archive, repeat verification
against a fresh extraction. Return the output and outstanding issues for
human review under [E54–E56](../docs/acceptance/ACCEPTANCE.csv).
