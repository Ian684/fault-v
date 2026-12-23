# Notice

The Fault-V 2.0 source code, RTL, scripts and documents in this directory are licensed under the MIT License
(`LICENSE`, the same license as the Fault-V repository root).

The MIT License does **not** extend to the two files below, to third-party data, or to model weights derived from that data.

**Files under the Apache License 2.0** (text: `LICENSES/Apache-2.0.txt`), both from the Caravel user project template, Copyright Efabless Corporation:

| File | Changes for Fault-V |
|---|---|
| `asic/h2c/rtl/user_project_wrapper.v` | the template's port list; the example project is replaced by the H2T core, its reset logic, the boot port and the pad connections |
| `asic/h2c/wrapper/user_defines.v` | the form of the template's file; the pad modes are those of the H2C pin map |

**Model weights:**

| Path | Trained or derived from | Terms that apply |
|---|---|---|
| `models/paderborn/` | Paderborn University KAt-DataCenter bearing data | CC BY-NC 4.0: attribution, **non-commercial use only** (ADR-0012) |
| `models/speech_pilot/` | Google Speech Commands v0.02 (Warden, 2018) | CC BY 4.0: attribution required |
| `models/ptbxl/` | PTB-XL 1.0.3 (Wagner et al., Scientific Data 7, 154, 2020; DOI 10.13026/kfzx-aw45), via PhysioNet | CC BY 4.0: attribution required |
| `models/cwru_pilot/` | Case Western Reserve University Bearing Data Center | no explicit license from the data owner (ADR-0012): research and evaluation use only; no rights are granted here |

The datasets themselves are not part of this repository (`../data`, outside Git). Reports and logs of tools (Vivado, yosys, OpenROAD, KLayout, Magic and others) carry the notices of their owners. External cores used as baselines
(PicoRV32, CV32E40P), the sky130 PDK and SRAM macro, and tools such as cvc_rv (GPL-3.0) are referenced, not redistributed; their own licenses apply.
