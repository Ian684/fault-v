# Related work and novelty (G0 first pass, 2026-12-03)

**How far this has been verified:** every entry below was identified with web searches on 2026-12-03. Titles, authors, venues and arXiv IDs come from the arXiv abstract pages or publisher pages that the searches returned. **No full text has been read yet**, so there are no page, figure or table references, and every number quoted is what the authors claim in their abstracts. Under spec §6, E04 stays **PARTIAL** until the closest five papers have been read in full. Nothing here has been inferred from a paper's name alone. Entries that could not be found are listed as NOT FOUND.

## Searches run (reproducible)

1. `StreamiNNC streaming inference neural network exact reuse overlapping windows`
2. `ACCO accelerator causal convolution streaming time series reuse FPGA`
3. `"Partial-Sum-Bound" early termination convolution accelerator CNN FPGA`
4. `DeltaCNN end-to-end CNN inference sparse frame differences video`
5. `activation deterministic early termination ReLU sign prediction CNN accelerator exact`
6. `BitFair bit-serial accelerator early termination fair`
7. `TinyDéjàVu overlapping sliding windows microcontroller RAM footprint arXiv 2512.09786`
8. `exact early termination classifier argmax bound partial dot product guaranteed same prediction fully connected layer` (extended)
9. `mixed precision INT4 INT8 fallback error bound guaranteed identical classification accelerator`
10. `streaming keyword spotting causal convolution incremental inference buffer state reuse microcontroller exact`
11. `FPGA accelerator 1D CNN continuous sliding window bearing fault diagnosis CWRU incremental computation`
12. `Gowal "On the Effectiveness of Interval Bound Propagation" arXiv 1810.12715`
13. `Gemmini ... arXiv 1911.09925 DAC 2021; CFU Playground arXiv 2201.01863` (CFU Playground: no result)
14. `early termination fully connected classifier layer accelerator top-1 exact remaining weights bound skip computation hardware` (extended)

Not yet searched, as the spec requires: IEEE Xplore and ACM DL directly, Google Patents, and the combined query (exact causal streaming + certified partial sum + resource-constrained FPGA + mixed precision + reuse) run on Scholar or OpenAlex. These are G0 to-dos.

## Mechanism C1: exact streaming state reuse

| Work | Identity | What it does (abstract-level) | Relevance |
|---|---|---|---|
| StreamiNNC | Kechris, Dan, Miranda, Atienza, "Don't Think It Twice: Exploit Shift Invariance for Efficient Online Streaming Inference of CNNs", AAAI 2025; arXiv:2408.03223; code github.com/esl-epfl/streaminnc | Skips recomputation between overlapping windows by using shift invariance. It has an exact buffered mode and an approximate mode, notes that zero padding and pooling break shift invariance, and proposes signal padding and pooling alignment. | **Direct competitor for C1.** Exact reuse in CNNs over overlapping windows is prior art. Fault-V cannot claim exact reuse as new. |
| TinyDéjàVu | Huang, Baccelli, arXiv:2512.09786 (v1 2025-12-10; the v2 abstract gives different headline numbers) | Converts temporal operators to a state-space form so overlapping windows process only new samples on MCUs. Claims RAM and compute reductions against StreamiNNC. | **Direct competitor (recent, MCU, RAM-bounded).** It is the strongest software baseline for B7, and its released code should be adopted if usable. |
| ACCO | Yin, Mei, Guntoro, Verhelst, ICCD 2023 (IEEE doc 10361029); arXiv:2406.07161 | Automated causal-CNN transformation plus depth-first scheduling with a cost model of compute and data movement on edge accelerators. | **Competitor for C1 and C3** (cost-model scheduling of causal CNNs). |
| Streaming KWS | Rybakov et al., "Streaming keyword spotting on mobile devices", Interspeech 2020; arXiv:2005.06720 | Converts non-streaming models to streaming ones with ring-buffer state. | Prior art for the ring-buffer state mechanism. |
| TCN on FPGA | Carreras et al., arXiv:2005.03775 (2020) | Schedules TCN inference on an FPGA accelerator. | Context for hardware support of causal convolution. |
| DeltaCNN | Parger et al., CVPR 2022; arXiv:2203.03996 | Processes sparse frame differences end to end (video, GPU), with marginal accuracy changes. | Approximate temporal reuse. A contrast to exact reuse. |
| MotionDeltaCNN | arXiv:2210.09887 | Extends DeltaCNN to moving cameras. | Context. |

## Mechanism C2: exact or certified early termination

| Work | Identity | What it does (abstract-level) | Relevance |
|---|---|---|---|
| SnaPEA | Akhlaghi et al., ISCA 2018 (cseweb.ucsd.edu/~hadi/doc/paper/2018-isca-snapea.pdf) | The exact mode reorders weights by sign and stops once a partial sum proves the ReLU output is 0. The predictive mode trades accuracy for savings. | **Closest exact prior art for C2.** The guarantee is about the sign of one activation, not about the argmax across classes. |
| Threshold-based early stopping, binary activation | arXiv:2608.06177 (2026) | Compares a deterministic exact bound with calibrated stopping for FC accumulations with binary (sign) outputs. The abstract example reports that the exact rule skipped about 18% of terms. | **Recent and close:** exact bounds on FC partial sums, but for sign outputs. It also gives a modest exact-skip baseline number to compare against. |
| DSLOT-NN | arXiv:2309.06019 | Digit-serial MSDF arithmetic that detects negative ReLU inputs early. Implemented on FPGA (Virtex-7). | Exact negative detection in hardware, at the arithmetic level. |
| BitFair | Li, Gao, arXiv:2607.05445 (2026, under review) | A 12 nm bit-serial accelerator with learnable per-layer early-termination thresholds. | Approximate (learned) termination, not certified. |
| TermiNETor | UCSD (pgangwar-ucsd.github.io/publications/TermiNETor.pdf); venue and year not yet verified | Bit-level prediction with calibration. The abstract reports some accuracy degradation. | Approximate; contrast. |
| Mixture-of-Rookies | arXiv:2202.04990 | Predicts ReLU outputs from a subset of connections. | Predictive; contrast. |
| IBP | Gowal et al., arXiv:1810.12715 (2018; v4 2019) | Interval bound propagation used for verified robustness. | **The mathematical basis of Lemma 2.** Propagating a box through ReLU/linear layers is standard, so Fault-V must not claim the bound itself as new. |
| (named in the spec) "A Partial-Sum-Bound Early-Termination Convolution Accelerator for CNNs on FPGA" | **NOT FOUND** by query 3 | — | Must be re-searched on IEEE Xplore before G0 closes. If it exists, it may be the closest C2 hardware work. |
| (named in the spec) "activation-deterministic early termination" | **NOT FOUND** as a title; the nearest match is SnaPEA's exact mode | — | Re-search. |

## C3 / H-P: mixed precision with a guarantee

Query 9 found **no** paper that guarantees an identical classification for INT4 approximation with INT8 fallback. The nearest work is either empirical (fallback for outlier blocks in INT8 training, arXiv:2503.08040) or about floating-point classification tolerance. This is not evidence of novelty, because the search was shallow. In any case the pilot does **not** support H-P on Fault-V hardware; see G00_REPORT.

## Application and hardware context

BearingPGA-Net (arXiv:2307.16363, CWRU, FPGA). Chung, Liang, Jiang, *Sensors* 2023 (PMC10346166, 1D-CNN bearing accelerator on FPGA). Liang, Chen, Chung, *Sensors* 2024 (depthwise-separable 1D CNN on FPGA, Paderborn). Gemmini (Genc et al., arXiv:1911.09925; DAC 2021). None of the bearing-on-FPGA works found uses sliding-window reuse, but this is based on abstracts only.

Still to verify (named in spec §6): CFU Playground (no search result yet), MCUNet/TinyEngine, Deeploy, MicroTVM, Ibex, PicoRV32 and CV32E40P (repositories to pin by commit in G1). Related math to check: top-k retrieval with score bounds (threshold algorithm, WAND); these are likely precedents for the "argmax with bounded remaining scores" idea.

## Conservative novelty position after G0 pass 1

Taken separately, the following are **prior art**:
- exact streaming reuse (StreamiNNC, TinyDéjàVu, streaming KWS, ACCO);
- exact partial-sum early termination (SnaPEA and 2608.06177, for sign outputs);
- interval bounds through ReLU/linear layers (IBP).

So "reuse + early exit + interval bounds" is not new, and integrating them does not make it new.

The **candidate differentiation that can be tested** (claim D1–D3, in `novelty_matrix.csv`):

- **D1, the Amdahl shift (an observation, falsifiable).** In a reuse-optimized causal CNN with a position-dependent head, the cost that cannot be reused moves to the head. Pilot: the head is 44.6% of B7 at hop 128, against 9.0% of B6. Certification therefore pays off mainly *after* reuse (B9/B7 = 1.10×), while it does nothing alone (B8/B6 = 1.02×). The pilot measured this interaction. It has not yet been shown on hard data.
- **D2, the hidden-major argmax certificate with incremental pairwise update and an input-contract guard, in hardware.** It differs from SnaPEA, which certifies the sign of one activation, and from IBP, which is a verification tool and not an online skipping mechanism. The novelty is narrow and has to be checked against the not-found C2 hardware paper and top-k retrieval bounds.
- **D3, bound metadata stored with the reused state.** The per-frame maximum is computed once when the frame is produced and reused by all T/hop windows that contain it.

If a reviewer shows that D1–D3 already exist (for example in the C2 paper that was not found, or in the ACCO cost model), spec §6 allows up to two rounds of revising the hypothesis, and after that `NO_GO_NOVELTY`.

---

## Alt-1 (hardware exact-streaming state + memory feed): full-text pass, 2026-12-03

These were read in full from arXiv HTML. Section and figure numbers refer to those versions.

| Work | Reuse / state | Exactness | Resets and gaps | Hardware | Relevance to Alt-1 |
|---|---|---|---|---|---|
| StreamiNNC (Kechris, Dan, Miranda, Atienza; arXiv:2408.03223 v1; cited as AAAI 2025 vol. 39 pp. 17805–17813 by TinyDéjàVu) | Processes only the new sub-window; buffers signal-padding activations per conv layer (Sec. III-A, III-C) | Claims "equivalent output"; still has 2.03% NRMSE with retrained signal padding (Table I). Pooling must align (Sec. III-B, VI) | Not stated | C++ model only (Sec. IV) | Software C1. Not bit-exact, no invalidation, no HW |
| TinyDéjàVu (Huang, Baccelli; arXiv:2512.09786 v2, ISIoT 2026) | Operators rewritten as SSMs with a circular buffer of length τ (Sec. IV, Alg. 1) | Float deviation < 1e-8 (Sec. VI). BF16 drops accuracy (Table II) | Not stated (only a one-time preheat) | microTVM C on STM32F746NG | Strongest software B7 reference. Not integer bit-exact, no invalidation, no HW |
| ACCO (Yin, Mei, Guntoro, Verhelst; ICCD 2023, DOI 10.1109/ICCD58817.2023.00065) | Depth-first caching; stride-to-dilation conversion via gcd (Sec. III-B) | "Mathematically equivalent"; no numeric check (Sec. V-A) | Not stated | Analytical cost model only (DeFiNES) | Scheduling and cost model. FC layers explicitly left as future work |
| SSR (Schuiki, Zaruba, Hoefler, Benini; arXiv:1911.08356) | n/a. Operand streams use address generators plus FIFOs (Sec. II-C, III-A) | n/a | n/a | RI5CY/PULP, 22FDX synthesis: +11% area, ~100% FPU utilization | **Prior art for the decoupled feed.** Fault-V must not claim the feed concept as new |
| StreamingDPD (Wu, Wang, Gao; arXiv:2611.23101 v2) | Caches **past inputs** in FF shift registers, not conv outputs (Sec. III-A) | Bit-accurate against its own quantized model (Sec. IV-C), but no batch-recompute comparison stated | Zeroes histories on restart (Sec. III-A) | 12 nm post-layout, 0.10 mm², FPGA HIL | Closest HW streaming work found. Input-history caching only; RF domain |
| US 11,200,889 B2 (Sonos/Snips; priority 2018-11-15) | Claim 2: caches each dilation layer's convolution result per time step | Not stated | Not stated | Not described | Prior art for "cache conv results across steps" |
| UltraTrail; Giraldo, Jain, Verhelst (TCN KWS); TCN-CUTIE | — | — | — | — | **UNAVAILABLE.** The UltraTrail PDF host refused the connection; ResearchGate returned 403; the TCN-CUTIE arXiv id was not verified. Must be re-checked via IEEE Xplore before G0 closes |

**Differentiation candidates (testable, narrow):**
- **D-A1, bit-exact integer streaming in hardware with checked state validity.** Every ring slot carries a global-index/epoch tag, reads must match the tag, and resets or gaps invalidate the state. Theorem R is proved for the whole pipeline. None of the six sources read states integer bit-exactness, gap/reset invalidation and a hardware realization together.
- **D-A2, feed co-design under a fixed macro budget.** Dual-port 1rw1r macros serve two operand streams per cycle (measured at 98–99% utilization) while state rings and write-back are placed in separate banks. The feed concept itself is prior art (SSR); only the co-design with the streaming state layout is candidate novelty.
- **D-A3, the second Amdahl shift.** After exact reuse, per-hop compute becomes small enough that state and control management dominate. A hardware state engine then gives 1.23–1.42× (theoretical) over a software-managed baseline at small hops. This is not yet measured.
