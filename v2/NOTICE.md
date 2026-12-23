# Notice

The Fault-V 2.0 source code, RTL, scripts and documents in this directory are licensed under the MIT License
(`LICENSE`, the same license as the Fault-V repository root).

The MIT License does **not** extend to third-party data or to model weights derived from it:

| Path | Trained or derived from | Terms that apply |
|---|---|---|
| `models/paderborn/` | Paderborn University KAt-DataCenter bearing data | CC BY-NC 4.0: attribution, **non-commercial use only** (ADR-0012) |
| `models/speech_pilot/` | Google Speech Commands v0.02 (Warden, 2018) | CC BY 4.0: attribution required |
| `models/cwru_pilot/` | Case Western Reserve University Bearing Data Center | no explicit license from the data owner (ADR-0012): research and evaluation use only; no rights are granted here |

The datasets themselves are not part of this repository (`../data`, outside Git). External cores used as baselines
(PicoRV32, CV32E40P), the sky130 PDK and SRAM macro, and tools such as cvc_rv (GPL-3.0) are referenced, not redistributed; their own licenses apply.
