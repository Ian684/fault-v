# Release runbook (local)

1. Clean tree on the candidate commit; record it (`git rev-parse HEAD`, `git status --porcelain`).
2. Checker tests and audit, from the repository root:
   `python -B -X utf8 -m unittest v2/scripts/test_release_check.py` then
   `python -B -X utf8 v2/scripts/release_check.py audit` (must print `PASS`; WARN lines are historic rows, listed and
   never counted as receipts). Never replace a recorded hash to clear a mismatch: find the version it belongs to
   (`path@commit`) or mark it `[historic: unverifiable]` with a rerun row.
3. Archive (local only): `git archive --format=tar.gz --prefix=fault-v2/ -o <out>/fault-v2-<ver>.tar.gz <commit> v2`.
   Datasets (`../data`) and WSL-only large artifacts (GDS, SPEF; listed in `evidence/g9/so2/large_artifacts.sha256`)
   are not in the archive.
4. Manifest and verification on a fresh extraction:
   `python -B v2/scripts/release_check.py --root <extract>/fault-v2/v2 build <out>/manifest.json .` then
   `... verify <out>/manifest.json`; record the archive sha256, the manifest sha256 and both outputs in
   `evidence/runs/release_<ver>_<utc>/`.
5. Publishing, tagging or pushing needs the owner's approval; this runbook stops before that.
