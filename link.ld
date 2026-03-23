/*
 * link.ld - Neo Geo P ROM linker script
 *
 * P ROM is mapped at $000000 (68000 address space).
 * Work RAM is at $100000-$10F2FF (user area).
 * The BIOS reserves $10F300-$10FFFF for its own use.
 */

MEMORY {
    PROM (rx)  : ORIGIN = 0x000000, LENGTH = 512K
    WRAM (rwx) : ORIGIN = 0x100000, LENGTH = 0xF300   /* 61.75 KB user RAM */
}

SECTIONS {
    /* Vector table + Neo Geo header + entry stubs must be first */
    .vectors 0x000000 : {
        *(.vectors)
    } > PROM

    /* Code and read-only data */
    .text : {
        *(.text*)
        *(.rodata*)
    } > PROM

    /* Uninitialised data in RAM (zeroed by crt0) */
    .bss (NOLOAD) : {
        _bss_start = .;
        *(.bss*)
        *(COMMON)
        _bss_end = .;
    } > WRAM

    /DISCARD/ : {
        *(.eh_frame*)
        *(.comment)
        *(.note*)
    }
}
