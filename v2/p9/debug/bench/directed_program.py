"""Program of directed.cpp: python3 -I directed_program.py <image file>. Sections at fixed addresses; the debugger jumps to them."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "cosim"))
from asm import Asm, image  # noqa: E402

a = Asm()
a.addi(1, 0, 0x40)
a.csrrw(0, 0x305, 1)                # mtvec
a.csrrwi(0, 0x7c0, 0)               # halt mode off
a.li(1, 0xffffffff)
a.csrrw(0, 0x3b0, 1)
a.addi(1, 0, 0x1f)
a.csrrw(0, 0x3a0, 1)                # U-mode may use everything
a.j("idle")
a.org(0x40)                         # trap handler: x9 counts, x10 mcause, x11 mepc
a.addi(9, 9, 1)
a.csrrs(10, 0x342, 0)
a.csrrs(11, 0x341, 0)
a.blt(10, 0, "irq")
a.addi(12, 11, 4)
a.csrrw(0, 0x341, 12)
a.mret()
a.label("irq")
a.li(12, 0x02000000)
a.sw(0, 0, 12)
a.mret()
a.org(0x100)
a.label("idle")
a.addi(5, 5, 1)
a.j("idle")
a.org(0x200)                        # the halt state of H2T
a.csrrwi(0, 0x7c0, 1)
a.addi(6, 0, 77)
a.ebreak()
a.addi(6, 6, 1)
a.csrrwi(0, 0x7c0, 0)
a.j("idle")
a.org(0x300)                        # U-mode
a.li(1, 0x1800)
a.csrrc(0, 0x300, 1)
a.addi(1, 0, 0x340)
a.csrrw(0, 0x341, 1)
a.mret()
a.org(0x340)
a.label("u")
a.addi(7, 7, 1)
a.j("u")
a.org(0x360)
a.ebreak()
a.j("u")
a.org(0x400)                        # steps with an interrupt pending
for _ in range(16):
    a.addi(13, 13, 1)
a.j("idle")
a.org(0x500)                        # debug CSRs outside debug mode, then dret
a.csrrs(14, 0x7b0, 0)
a.csrrs(14, 0x7b2, 0)
a.csrrs(14, 0x7b4, 0)
a.dret()
a.j("idle")
a.org(0x600)                        # sleep that nothing ends
a.wfi()
a.addi(15, 15, 1)
a.j("idle")
a.org(0x700)                        # a long loop of the program buffer test
a.j("idle")
a.org(0x720)                        # two loads from one word
a.lb(1, 0, 2)
a.lb(1, 1, 2)
a.j("idle")
a.org(0x740)                        # stores that only the check before the bus refuses (PLIC pending register): exception each time
a.label("refused")
a.sw(0, 0, 2)
a.addi(13, 13, 1)
a.j("refused")
image(sys.argv[1], a.words(), list(range(0x1000, 0x1100)))
