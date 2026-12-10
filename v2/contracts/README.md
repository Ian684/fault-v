# Fault-V 2.0 target manifests

`fv2-pynq-k4_75.target.json` is the 2.0 board target: the G8 candidate K4_75 on the PYNQ-Z2. It binds the
hardware commit, ISA, ABI, boot loader, numeric rules, stream and counter registers, the bit/HWH sha256, and
the recovery method (ADR-0029). Status is `PROPOSED` until the owner approves it.

```
python v2/scripts/make_target_manifest.py verify     # re-check every binding; exit 0 only if all hold
```

The bit/HWH are not in Git (`fpga/g8_board/out/` is ignored), so `verify` checks them only on a machine that has
the build. Repo files are checked from Git objects at `hardware_commit`, not from the working tree.
