"""Full-harness scaffold. Count WB cycles, independent of simulation time units."""
import struct
import zlib

import cocotb
from cocotb.triggers import ClockCycles
from caravel_cocotb.caravel_interfaces import report_test, test_configure

BIT = 217
RX, TX, RUN, ERROR = 8, 9, 16, 17


def packet(corrupt=False):
    # lui x1,0x20000; addi x2,x0,'K'; sw x2,256(x1); jal x0,0
    image = struct.pack("<4I", 0x200000b7, 0x04b00113, 0x1020a023, 0x0000006f)
    crc = zlib.crc32(image) ^ int(corrupt)
    return b"FV\x01\x00" + struct.pack("<H", len(image)//4) + image + struct.pack("<I", crc)


def sample(env, pad):
    return env.monitor_gpio(pad, pad).integer


async def send(env, data):
    for byte in data:
        for bit in [0, *((byte >> i) & 1 for i in range(8)), 1]:
            env.drive_gpio_in(RX, bit)
            await ClockCycles(env.clk, BIT)


@cocotb.test()
@report_test
async def h2c_boot(dut):
    env = await test_configure(dut, timeout_cycles=3000000)
    env.drive_gpio_in(RX, 1)
    await env.wait_mgmt_gpio(1)
    await ClockCycles(env.clk, 2 * BIT)
    assert sample(env, TX) == 1 and sample(env, RUN) == 0

    await send(env, packet(corrupt=True))
    await ClockCycles(env.clk, BIT)
    assert sample(env, ERROR) == 1 and sample(env, RUN) == 0
    assert sample(env, TX) == 1

    await send(env, packet())
    # The short image leaves 4092 words to fill before execution.
    for _ in range(2000):
        if not sample(env, TX):
            break
        await ClockCycles(env.clk, 8)
    else:
        raise AssertionError("No UART start bit after retry")
    assert sample(env, RUN) == 1 and sample(env, ERROR) == 0
    await ClockCycles(env.clk, BIT // 2)
    assert sample(env, TX) == 0
    value = 0
    for i in range(8):
        await ClockCycles(env.clk, BIT)
        value |= sample(env, TX) << i
    await ClockCycles(env.clk, BIT)
    assert sample(env, TX) == 1, "bad stop bit"
    assert value == ord("K"), f"unexpected byte {value:#04x}"
