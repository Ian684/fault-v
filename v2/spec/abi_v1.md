# Fault-V 2.0 ABI v1 (fv2-abi-v1)

Status: frozen for G7 (E32). Owners: `tools/fv2c.py` (producer), `runtime/fw2/` (consumer), `rtl/soc/` and
`rtl/state/fv2_seq.sv` (hardware). A change to anything in this file is an ABI v2 and needs a new ADR.

## 1. Memory map (the 1.0 map, unchanged; spec §4 capacity)

| Region | Base | Size | Owner in 2.0 |
|---|---|---|---|
| IMEM | 0x0000_0000 | 16 KiB | firmware `.text` (link.ld) |
| DMEM | 0x1000_0000 | 16 KiB | model image (fv2c) in `[0x1000_0000, 0x1000_4000 - FW)`; firmware `.data/.rodata/.bss`/stack in the top `FW` bytes (default 2048, `--fw-bytes`) |
| Scratchpad | 0x1001_0000 | 4 KiB | model image (fv2c) |
| Program status | 0x2000_0000 | word | 1.0 (unchanged) |
| Sequencer MMIO | 0x2000_1000 | 4 KiB page | `fv2_seq_mmio` (§3) |
| Stream I/O | 0x2000_2000 | 16 B | `fv2_stream_io` (§4) |

Engine word space (sequencer addresses, `AW` = 14 bits): words 0..4095 = DMEM, words 4096..5119 = scratchpad
(`fv2_soc` routes them). A CPU address `a` maps to engine word `(a - 0x1000_0000)/4` (DMEM) or
`4096 + (a - 0x1001_0000)/4` (scratchpad); fv2c emits CPU addresses in `fv2_model.h` and engine words in the config
list. While the sequencer is busy (`eng_owns`) the CPU's DMEM/scratchpad requests wait (not rejected).

The linker script asserts at least 768 B of stack inside the firmware region.

## 2. Model image (fv2c output)

`fv2c.py <model.json> <outdir> --hop=H [--P=1|4] [--W=16] [--fw-bytes=2048]` writes:

- `dmem.hex` (4096 words) and `scratch.hex` (1024 words): the boot images. The firmware region is 0 in `dmem.hex`;
  the run script fills it from `fw.data.bin` and refuses an overlap.
- `fv2_model.h`: `FV2_HOP, FV2_S, FV2_T, FV2_C, FV2_H, FV2_K, FV2_GAP, FV2_NCONV, FV2_ADV`, ring 0 and head-ring base
  and capacity, `FV2_HBUF`, `FV2_LBUF`, entry ids `FV2_E_FC1` (-1 for GAP) and `FV2_E_FC2`, `fv2_cums[]`, and the
  sequencer configuration list `fv2_cfg_addr[] / fv2_cfg_data[]`. GAP heads also get `FV2_W1, FV2_B1, FV2_M1, FV2_S1`.
- `manifest.json`: `abi = "fv2-abi-v1"`, model sha256, every blob (name, region, word, bytes, sha256 prefix), the
  budget table and the checks performed. A rejected model gets `status = "REJECTED"` and `reason`, exit code 2.

Blob formats (int8 packed little-endian, 4 per word):
- conv weights: taps reversed (ADR-0009), row `o` = `k*Cin` bytes; P=4 interleaves 4 rows per word group.
- biases: one int32 word per output.
- ring `l`: `C_l * fb_l` bytes, `C_l = new_l + k_{l+1} - s_{l+1}`, last ring `C = T` (Theorem R §5), rounded up so
  `C*fb` is a multiple of 4.
- `h` (H/4 words), `logits` (16 int32 words).

Placement: all blobs are collected, then placed largest first (first fit) in DMEM-model then scratchpad; each blob
is contiguous in one region and 4-word aligned.

Hard rejections (nothing is approximated): no conv layer; weight shape mismatch; `s > k` or `s < 1`; `k*Cin` or
`Cout` not a multiple of 4; requant M/shift out of range; more conv layers than rings - 1; window not a multiple of
the total stride; hop not a positive multiple of S or larger than the window; head shape mismatch; H not a multiple
of 4; K > 16; any ring capacity `>= 2^(W-2)` (Lemma W); over capacity.

## 3. Sequencer MMIO (`fv2_seq_mmio`, 0x2000_1000), word accesses only

| Offset | Dir | Meaning |
|---|---|---|
| 0x000-0x3FC | W | config word `cfg_addr = offset[9:2]`; accepted only while the sequencer is idle or in error |
| 0x400 | W | command `{op[21:20], id[19:16], arg[15:0]}`; the store completes when the sequencer accepts it |
| 0x404 | W | cancel (any value): aborts a running CERT/DENSE job, never a CONV job |
| 0x408 / 0x40C | W | certificate table address latch / data (CERT builds only; ADR-0021) |
| 0x800-0xBFC | R | status word `stat_addr = offset[9:2]` |

Ops: 0 EPOCH, 1 INPUT (id = ring, arg = new frames), 2 RUN (id = entry, arg = `n_end` for CONV, else 0),
3 RELEASE (id = ring, arg = first frame still needed).

Config words: ring `r` at `4r+0` base word, `4r+1` capacity, `4r+2` frame bytes. Entry `e` at `0x40 + 8e + f`:
f0 `kind[1:0] | in[4:2] | out[7:5] | relu[8] | rq[9] | mode[10] | next[14:11]` (kind 0 CONV, 1 DENSE_RING,
2 DENSE_BUF, 3 CERT); f1 `k[15:0] | s[23:16]`; f2 `cout[10:0] | g[26:16]`; f3 weight word; f4 A stride (words per
output row/group); f5 bias word; f6 `M[15:0] | shift[20:16]`; f7 `outbuf[13:0] | inbuf[29:16]`.

Status: 0x00 `[0] inited [1] busy [2] error (sticky until EPOCH) [6:4] cause [10:8] engine cause [31:16] epoch`
(cause 1 STALE, 2 OVERWRITE, 3 ALIGN, 4 ENGINE, 5 BADCMD); 0x01 jobs; 0x02 busy cycles; 0x03 certified-head output
contract (ADR-0021; it keeps its last value until reset or until the next CERT-mode DENSE starts, EPOCH does not
clear it, so a result read after an EPOCH may belong to an earlier epoch: ADR-0034, clarification, no behaviour change);
0x10+r head index, 0x18+r slot of head, 0x20+r released-below index of ring r.

## 4. Stream I/O (`fv2_stream_io`, 0x2000_2000)

`+0x0` R: next input word (4 int8 samples, sample `t` in byte `t mod 4`); the load waits while the FIFO is empty.
`+0x4` R: words available. `+0x8` W: result word.

## 5. Firmware protocol (runtime/fw2/fv2_main.c)

1. Write the configuration list, then EPOCH.
2. Per hop: copy `HOP/4` words from `+0x0` into ring 0 at slot `t mod C0`; INPUT(0, HOP); RUN every conv entry
   `e` with `n_end = t / cums[e]`; head: flat = RUN FC1, RUN FC2; GAP = CPU FC1 over the last T frames of the head
   ring, RUN FC2, RELEASE(head ring, N - T + ADV).
3. After every command poll status 0x00 until not busy; on error write `0xEE000000 | status` and EBREAK.
4. Output per hop: `0xF2000000 | hop`, K logits (int32), class (argmax, lowest index wins ties).

Variant `-DFAST_GAP`: rolling frame sum and the 1.0 RQNT8 instruction for the GAP FC1; same outputs.

## 6. Compatibility

The 1.0 firmware and testbenches run unchanged on the 2.0 SoC (same addresses, instance names and boot path; the
sequencer only owns DMEM while busy and is idle unless commanded). Evidence: G7 regression (`evidence/g7`).
