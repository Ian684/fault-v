# Pre-silicon track: tools added 2026-12-11 (downloads approved by the user, "Approve all")

All installed in user space in WSL Ubuntu-D (no sudo) under `~/fv2_tools/`, except KiCad (Windows, winget, user scope).
Downloads sit in their own directories; nothing downloaded is run from inside the repo.

| Tool | Version / commit | Where | Check |
|---|---|---|---|
| micromamba | 2.10.0, sha256 701f39c06f8e6a670a0e186c8479b9e5c0502a2f0cda6cef65d83bdd2875e8bd | `~/fv2_tools/bin` | `--version` |
| ngspice | 41 (conda-forge ngspice / ngspice-exe / ngspice-lib) | `~/fv2_tools/env/eda/bin/ngspice` | sky130A tt inverter, 0.5/1 um, 5 fF: tphl 36.0 ps |
| OpenRAM | 1.2.48 (PyPI) | venv `~/fv2_tools/venv_ps` | `import openram` |
| cocotb | 2.1.0 (PyPI) | venv `~/fv2_tools/venv_ps` | `import cocotb` |
| riscv-arch-test | 4e22036707f9218bd668a3b8a15c562259696e50 (2026-12-10) | `~/fv2_tools/src/riscv-arch-test` | clone |
| caravel_user_project (ChipFoundry) | b510613cec367828966b37583f9090ac5ddb6491 (2026-04-23) | `~/fv2_tools/src/caravel_user_project_chipfoundry` | clone |
| caravel_user_project (efabless, archive) | f534826abc72af4f9d467446b8b82c9471df68da (2024-11-04) | `~/fv2_tools/src/caravel_user_project_efabless` | clone |
| mpw_precheck (ChipFoundry) | 053b6d269a4dab940318fbb1c856d2f409d82340 (2026-12-04) | `~/fv2_tools/src/mpw_precheck_chipfoundry` | clone |
| mpw_precheck (efabless, archive) | 0941bdc1b62b5c3f99c8683bd11199d330af2ef3 (2024-09-14) | `~/fv2_tools/src/mpw_precheck_efabless` | clone |
| Fault (AUCOHL ATPG) | cf5509f1a472e57c81a89ffd675e56ca8536b942 (2025-05-28) | Docker image `fv2-fault:cf5509f` (ID 1109d69d69da; Nix build in `nixos/nix` digest 746280551ddc, cache openlane.cachix.org); binary `/nix/store/sp4074ri881phy0psd2pcf1dq1zqby56-fault/bin/fault` | `fault --version` = 0.9.4; its 9 build tests pass |
| Spike | 1.1.1-dev, sha256 629f3dda2c8782a91f9d78555b2ac58b91e0ecde92caa31ff5172ef2e1e0b1ab (309,444,944 B, 2026-12-03) | ecosystem build, read-only: `/mnt/e/Codex/fault-v-ecosystem/.tooling/spike-build-lf/spike` | rv32im `mul` 7x6: x12 = 0x2a (`--isa=rv32im_zicsr --priv=m --log-commits`) |
| KiCad | 10.0.8 (winget `KiCad.KiCad`, installer hash verified by winget) | `%LOCALAPPDATA%\Programs\KiCad\10.0`; kicad-cli sha256 852a4dea194f72a2293a7f8ea000c386074939efe61d8dcd2c25bfb32bf228d9 | `kicad-cli version` = 10.0.8 |

Notes:
- Caravel harness repos at upstream HEAD of 2026-12-11: chipfoundry/caravel 01fb61d4397c, efabless/caravel 27cbe49c90ba
  (not cloned yet). ChipFoundry is the maintained line; the efabless copies are kept as the archived reference.
- The sky130A PDK (8afc8346) already holds the SRAM macro SPICE netlist, ngspice device models and corners, and
  sky130_ef_io / sky130_fd_io pads; nothing of the PDK was downloaded or changed for this track.
