# ADR-0032 — H2T-1 machine traps and retirement trace

Draft for owner and ecosystem review, 2026-12-17. Applies to the H2T variant
of [v0.3.3](../../../spec/h2t_arch.md). H2 and its manifest remain frozen.

## Decisions

* At an instruction boundary in ST_FETCH, check an enabled interrupt first.
  Otherwise, in trap mode reject a PC outside [0, 0x4000) **before** asserting
  the instruction request. This includes MMIO, DMEM, scratch, CLINT and PLIC.
  A bus error on an issued fetch also gives cause 1. Check misaligned taken
  targets on the originating branch or jump, before link writeback.
  Halt mode retains H2's fetch response path.
* In ST_MEM_CHECK classify address, direction, alignment, size and live
  device acceptance before dispatch, upstream of the optional request slice.
  Misalignment wins except for CLINT and the reserved PLIC window. These
  require aligned words even in halt mode. The H2T-0 sequencer fixes and
  flags apply in both modes. Preserve H2's narrow command dispatch in halt
  mode. In trap mode a rejected command cannot reach the sequencer.
  IMEM is loader-written and has no CPU data port.
* The six Zicsr forms use the encoded source field for write intent.
  The CPU takes MSI before MTI. MEIE is writable, MEIP tied low at the SoC.
  Interrupts cannot abort a pending transaction or custom instruction.
  WFI wakes on a locally enabled source, retires, then allows entry.
  The register file, trap state and PC commit on the same rising edge.
* The physical mcycle ticks through fetch and WFI. A write replaces that
  tick and forwards a 64-bit snapshot to the next instruction, including
  cycle[h] reads. Retirement or entry consumes the snapshot. A minstret
  write replaces that instruction's increment. A store to a half of mtime
  replaces the tick on the acceptance edge and preserves the other half.

## Trace contract v1

Run `../venv/Scripts/python.exe -B v2/verify/h2t/core.py images.txt`.
Each image starts with `name imem_words dmem_words cycle_limit` in decimal
except the name (unique ASCII letters, digits, hyphen or underscore).
Follow with that many hexadecimal 32-bit words in increasing address order,
first at 0 then at 0x10000000. No comments or prefixes. Reset between images.
The loader writes only supplied words. Initialize every location read.
Finish with a halt before the limit, for example set mfvhalt then EBREAK.

Each `<name>.trace` has no header. One whitespace-separated line per
retirement, synchronous exception (including a halt) or asynchronous entry.
Order starts at zero per image and includes every line. Sample before the
active edge, using the computed post-write values for the last field.

```text
order pc insn priv rd value addr rmask wmask rdata wdata trap cause epc tval irq irq_cause mfvhalt writes
```

* Order and rd are decimal. Other numbers are hexadecimal without a prefix.
  PC, instruction, data, address, cause, EPC and tval fields have eight
  digits. Privilege is 3. Flags and masks have one digit. rd/value are
  zero without an integer register write, including x0.
* addr is a word-aligned byte address. Mask bit i selects byte lane i of
  the raw word. Compare enabled lanes only. Unused fields are zero.
  Memory fields describe completed loads and stores. A halt-mode rejected
  transaction can have inherited device effects absent from these fields.
* trap=1 denotes a synchronous exception, cause uses mcause numbering even
  on a halt. For a fetch fault insn=0. An IRQ has its own line with irq=1,
  trap=0, pc=epc=next unexecuted PC, insn=cause=tval=0 and the full
  interrupt mcause in irq_cause. No instruction retires on either event.
  mfvhalt is the **pre-edge** bit. For a halt use architectural tval here
  and H2 fault_addr on the debug interface.
* writes is `-` or comma-separated `aaa=vvvvvvvv` pairs. Include explicit
  CSR writes with WARL/ignored bits resolved, MRET's mstatus, and on entry
  mepc, mcause, mtval, mstatus in that order. Exclude free-running increments,
  pending levels and automatic retirement counts. The Spike consumer applies
  the masks and relocation of §9. No Spike execution is part of this receipt.

Example from the timer image, in which WFI retires before MTI

```text
15 0000003c 10500073 3 0 00000000 00000000 0 0 00000000 00000000 0 00000000 00000000 00000000 0 00000000 0 -
16 00000040 00000000 3 0 00000000 00000000 0 0 00000000 00000000 0 00000000 00000040 00000000 1 80000007 0 341=00000040,342=80000007,343=00000000,300=00001880
```

## Interrupt timing

At the default simulation delays the twelve custom operations in encoding
order take 9, 9, 9, 9, 10, 10, 9, 9, 12, 9, 11, 9 cycles from the previous
commit. Use **D_max = 12** for this stage. RQNT8 with MTIP at 110 enters
at 116. A 44-cycle dense RUN first asserted busy at 465. MTIP at 466
entered at 466, before the competing load. MTIP at 467 found the load
in flight, waited through its retirement at 512 and entered at 513.
The measured delays of 0 and 46 satisfy 44 + 12 + 3 = 59. Entry is the
trap edge, with the next fetch one clock later. This exercises the blocking
case without establishing a tight upper bound.

Observed maximum contiguous busy intervals for 12 hops each, P=1, CERT
hardware enabled, normal firmware. The monitor checks their sum against
the SoC busy counter. Zero-busy commands cannot increase the maximum.

| Registered model | Hop | Busy intervals | Max cycles | Total |
|---|---:|---:|---:|---:|
| kws10_primary_flat | 256 | 73 | 6472 | 175283 |
| kws10_gap | 256 | 61 | 6472 | 150311 |
| pu3_flat | 32 | 73 | 2081 | 36738 |
| pu3_gap | 32 | 61 | 328 | 11766 |
| f9_flat | 128 | 73 | 2081 | 71058 |
| f9_gap | 128 | 61 | 1312 | 46086 |

These are sampled C_job values. Different configurations, CERT fallback,
UART backpressure and arbitrary bus delays need separate bounds. An empty
stream pop remains unbounded.

## Staging, deviations and open questions

1. MPP stays M even on MRET. MPRV and TW read zero. U, cause 8, PMP and
   division await H2T-2. The draft misa value 0x40901100 is retained for
   compatibility with §3. It advertises M and U prematurely. Should stage
   builds expose only implemented extensions? Do not infer capabilities
   from this interim value.
2. §2's seven halt-mode exceptions to H2 identity omit newly legal CSR,
   MRET and WFI encodings and CLINT accesses. Stage 1 makes those usable
   at reset and gives controller alignment errors the specified 5/7
   classification. Should the identity claim explicitly exclude these
   extensions? A narrow H2 sequencer store retains §2's exception to the
   no-side-effect rule in §3.1.
3. §3 lists mip reset 0 but §§6.1 and 9 require immediate MTIP. Read 0x80
   at reset. Confirm forwarding across fetch clocks as the intended
   interpretation of next-instruction mcycle visibility.
4. §2 describes +0x8C0 as unmapped on H2, while §6.2 describes a zero
   status word. Use the H2T flags regardless. Keep H2T-0's bus_err rule
   (descriptor RANGE or active engine port beyond word 5119). Confirm
   RANGE classification, PLIC sources including stream levels, UART RX
   pop and GPIO flags in H2T-3. No PLIC, nesting, GPIO change or RX here.
5. Divider latency belongs to H2T-2 per the handoff despite §5.1's earlier
   milestone. Revisit D_max there. The 75 MHz board target and timing
   closure remain open. No FPGA, synthesis or signoff claim.

See [verification results](../../../verify/h2t/RESULTS_H2T1.md).
