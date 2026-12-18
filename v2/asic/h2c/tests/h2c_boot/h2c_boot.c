#include <firmware_apis.h>

// External UART source in this test. Leave management TX disconnected.
void main(void) {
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
    ManagmentGpio_write(1);
    while (1) {}
}
