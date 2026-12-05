# E04: papers the user downloads (2026-12-06)

Put the PDFs in `E:\Codex\Fault_V2_Diamond\data\papers\`, named by the file name below. That folder is outside git, so no copyrighted PDF goes into the repo. Claude reads them there and records only page/section references in RELATED_WORK.md.

## Must have (paywalled; Claude cannot fetch them)

| # | File name | Paper | DOI / where | Why |
|---|---|---|---|---|
| 1 | `psb_fpga_2026.pdf` | "A Partial-Sum-Bound Early-Termination Convolution Accelerator for CNNs on FPGA". A ResearchGate listing gives Zhengqi Lyu, Yixi Liu, Wentao Xu, conference paper, June 2026; venue and authors **unconfirmed** | Search the exact title on IEEE Xplore / ACM DL / ResearchGate | Named in spec §6. Possibly the closest C2 hardware work (bound-based early termination). If it cannot be found, write "not obtainable" and Claude records the search trail |
| 2 | `ultratrail_tcad2020.pdf` | Palomero Bernardo, Gerum, Frischknecht, Lübeck, Bringmann, "UltraTrail: A Configurable Ultralow-Power TC-ResNet AI Accelerator for Efficient Keyword Spotting", IEEE TCAD 39(11):4240–4251, 2020 | 10.1109/TCAD.2020.3012320 (Tübingen repository handle 10900/116324 may have a free copy) | Alt-1: hardware TCN KWS, closest ASIC streaming work |
| 3 | `giraldo_tvlsi2021.pdf` | Giraldo, Jain, Verhelst, "Efficient Execution of Temporal Convolutional Networks for Embedded Keyword Spotting", IEEE TVLSI 29:2220–2228, 2021 | 10.1109/TVLSI.2021.3120189 (KU Leuven Lirias may have a free copy) | Alt-1: TCN execution modes (streaming vs. batch) in hardware |

## Good to have

| # | File name | Paper | DOI | Why |
|---|---|---|---|---|
| 4 | `vocell_jssc2020.pdf` | Giraldo, Lauwereins, Badami, Verhelst, "Vocell: A 65-nm Speech-Triggered Wake-Up SoC for 10-µW Keyword Spotting and Speaker Verification", IEEE JSSC 55(4):868–878, 2020 | search the title on IEEE Xplore | Always-on KWS chip; context for the ASIC claims |
| 5 | `fagin_ta.pdf` | Fagin, Lotem, Naor, "Optimal aggregation algorithms for middleware" (PODS 2001 / JCSS 2003) | search the title on ACM DL | Top-k with score bounds: precedent for D2 (argmax with bounded remaining scores) |
| 6 | `wand_cikm2003.pdf` | Broder, Carmel, Herscovici, Soffer, Zien, "Efficient query evaluation using a two-level retrieval process" (WAND), CIKM 2003 | search the title on ACM DL | Same reason as #5 |

## Claude reads these itself (free full text)

- TCN-CUTIE: arXiv 2212.00688 (IEEE Micro 43(1):42–48, DOI 10.1109/MM.2022.3226630).
- SnaPEA: author PDF at cseweb.ucsd.edu.
- Patents found on 2026-12-06 that are new to RELATED_WORK.md: US11176427B2 (IBM, overlapping CNN cache reuse in streaming inference), TWI634436B (buffer device that keeps convolution data for the next round), EP4455945A1 and US20210012194A1 (confidence-threshold early exit, not bound-based).
- Already read in full (ADR-0008): StreamiNNC, TinyDéjàVu, ACCO, SSR, StreamingDPD, US 11,200,889.
