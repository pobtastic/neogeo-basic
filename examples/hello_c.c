#include "runtime.h"

int main(void)
{
    ng_init();
    ng_print(10, 12, 0, "HELLO, NEO GEO!");
    ng_print( 9, 14, 0, "NEO GEO BASIC V0.1");

    while (1) {
        *(volatile uint8_t*)0x300001 = 0;  /* kick watchdog */
    }

    return 0;
}
