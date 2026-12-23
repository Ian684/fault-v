# FreeRTOS on H2T (P9, ADR-0041)

FreeRTOS-Kernel V11.3.3 with its own RISC-V port (`portable/GCC/RISC-V`, CLINT extension), both unmodified, on the unmodified
H2T RTL. Evidence class SIM (Verilator 5.020); it has not run on the board.

`python -B v2/p9/freertos/run.py` (about 5 minutes; `quick` leaves out the 1 kHz case) builds the images and the bench in WSL
and writes a receipt `v2/evidence/runs/p9_freertos_*`. The kernel is not in the repository: unpack the release zip of ADR-0041 to
`~/fv2_tools/p9_freertos/`. `kernel.sha256` in the receipt lists the kernel files that were compiled.

| File | Content |
|---|---|
| `FreeRTOSConfig.h` | CLINT addresses, 62.5 MHz, tick length `TICK_CYCLES`, stack check method 2 |
| `start.S` | start-up: `mtvec` = the kernel's handler, trap mode on (`mfvhalt` = 0); the two register-check tasks |
| `main.c` | ten tasks and a software timer: preemption, queue, mutex, PLIC interrupts of the stream input and the sequencer |
| `link.ld` | code in IMEM; constants, data, heap in DMEM, because the data port of H2T cannot read IMEM |
| `tb_rtos.sv`, `build.sh`, `sim.sh`, `run.py` | bench, build, one simulation, verdict |

What a port to H2T needs: set `mtvec`, clear `mfvhalt`, claim and complete the PLIC in
`freertos_risc_v_application_interrupt_handler`, and place constants in DMEM.

Controls that must be caught: a port that does not restore one register (`x31`), a tick that does not match the clock, and a
task that writes below its stack.

## Result (2026-12-23, PASS, receipt `p9_freertos_20261223T113827Z_c3676a`)

| | 0.5 ms tick | 1 ms tick (1 kHz at 62.5 MHz) |
|---|---|---|
| Ticks | 1,200 | 1,000 |
| Rounds of the two register checks, errors | 2,203 and 121, 0 | 15,263 and 604, 0 |
| Queue items, stream words | 3,756, 1,000 | 5,392, 1,500 |
| Priority inheritance seen | 41 times | 60 times |
| Software timer calls | 239 | 199 |
| `taskYIELD` back into the same task, best of 16 | 1,331 cycles | 1,331 cycles (21 µs at 62.5 MHz) |
| Slowest time from the stream interrupt to its task | 20,354 cycles | 19,470 cycles |

All three controls are caught. The smallest stack margin of a task is 41 words; 2,496 bytes of the 10 KiB heap stay free.

Earlier receipts are kept; the test changed between the runs, the kernel and the hardware did not.
- `20261223T112430Z`: a tick of 6,000 cycles overloaded the CPU.
- `112619Z`: with a tick of 20,000 cycles some task made no progress in 4 check windows. The 1 kHz case lost 2 input words, because
  the test's queue (8) was shorter than the input FIFO (64). The register control ended in an exception, not in the check.
- `113352Z`: both cases lost 2 input words for the same reason; the queue has 64 entries since then.
