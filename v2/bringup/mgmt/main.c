// Caravel management SoC draft, not compiled. TO VERIFY against target firmware_apis.h.
#include <stdint.h>
#include <firmware_apis.h>
#include "image.h"

#define WB_BASE 0x30000000u
#define FV_ID   0x46563201u
#define DMEM    0x10000000u
enum {
    CTRL = 0x00, STATUS = 0x04, LOAD_ADDR = 0x08, LOAD_DATA = 0x0c,
    STREAM_IN = 0x10, STREAM_OUT = 0x14, LEVEL = 0x18, ID = 0x1c
};
#define REG(offset) (*(volatile uint32_t *)(uintptr_t)(WB_BASE + (offset)))
#define COUNT (sizeof image / sizeof image[0])

// Debugger-visible. 0 pending, 1 sequence complete, other values identify failures.
volatile uint32_t result, observed_id, last_status, la[4], received[64];

static void finish(uint32_t code) {
    last_status = REG(STATUS);
    // TO VERIFY register names, order and sampling polarity. Live reads can tear.
    la[0] = reg_la0_data;
    la[1] = reg_la1_data;
    la[2] = reg_la2_data;
    la[3] = reg_la3_data;
    result = code;
    for (;;) {}
}

#if STREAM_TEST
static uint32_t sample(unsigned i) {
    return 0xffffffffu - i * 0x01020305u;
}

static void wait_level(uint32_t mask, uint32_t want) {
    // TO VERIFY poll budget. A hung bus also needs an external watchdog.
    for (unsigned n = 0; n < 100000u; ++n) {
        if (REG(STATUS) != 1) finish(10);
        if ((REG(LEVEL) & mask) == want) return;
    }
    finish(11);
}

static void stream_test(void) {
    for (unsigned i = 0; i < 64; i += 4) {
        for (unsigned j = 0; j < 4; ++j) {
            wait_level(1, 0);
            REG(STREAM_IN) = sample(i + j);
        }
        wait_level(0x701, 0x400);
        for (unsigned j = 0; j < 4; ++j) {
            // Single consumer, four replies total. Each pop must lower count by one.
            if (REG(LEVEL) != ((4u - j) << 8)) finish(12);
            received[i + j] = REG(STREAM_OUT);
            if (received[i + j] != sample(i + j) + 1u) finish(13);
            if (REG(LEVEL) != ((3u - j) << 8)) finish(14);
        }
    }
    if (REG(STATUS) != 1) finish(15);
}
#endif

void main(void) {
    result = 0;
    ManagmentGpio_write(0);
    ManagmentGpio_outputEnable();
    GPIOs_configure(8, GPIO_MODE_USER_STD_INPUT_PULLUP);
    GPIOs_configure(9, GPIO_MODE_USER_STD_OUTPUT);
    GPIOs_configure(10, GPIO_MODE_USER_STD_INPUT_PULLDOWN);
    GPIOs_configure(11, GPIO_MODE_USER_STD_INPUT_PULLDOWN);
    for (int pad = 12; pad <= 17; ++pad)
        GPIOs_configure(pad, GPIO_MODE_USER_STD_OUTPUT);
    GPIOs_loadConfigs();
    User_enableIF();
    // TO VERIFY active-low OENB/field naming and input enable convention.
    reg_la0_oenb = reg_la1_oenb = reg_la2_oenb = reg_la3_oenb = 0xffffffffu;
    reg_la0_iena = reg_la1_iena = reg_la2_iena = reg_la3_iena = 0xffffffffu;
    ManagmentGpio_write(1);

    observed_id = REG(ID);
    if (observed_id != FV_ID) { result = 2; for (;;) {} }
    if (REG(CTRL) != 0) finish(3);
    REG(STATUS) = 0x30;
    REG(CTRL) = 1;
    if (REG(STATUS) != 0) finish(4);
#if STREAM_TEST
    REG(LOAD_ADDR) = DMEM;
    REG(LOAD_DATA) = 1;
    if (REG(LOAD_ADDR) != DMEM + 4) finish(5);
#endif
    REG(LOAD_ADDR) = 0;
    for (unsigned i = 0; i < COUNT; ++i)
        REG(LOAD_DATA) = image[i];
    if (REG(LOAD_ADDR) != 4 * COUNT) finish(6);
    if (REG(STATUS) != 0) finish(7);
    REG(CTRL) = 3;
    // Short images may have already reached EBREAK.
    if ((REG(STATUS) & 0x33) != 1) finish(8);
#if STREAM_TEST
    stream_test();
#endif
    finish(1);
}
