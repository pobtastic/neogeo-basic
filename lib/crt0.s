/*
 * crt0.s - Neo Geo 68000 startup
 *
 * Structured to match the official neogeodev Hello World tutorial:
 *   https://wiki.neogeodev.org/index.php/Hello_world_tutorial
 *
 * Layout in P ROM:
 *   $0000-$00FF  68000 vector table (64 vectors x 4 bytes)
 *   $0064        VBlank (Level 1) vector -> vblank_handler
 *   $0100+       Neo Geo ROM header
 *   $0122        USER entry -> user_handler (BIOS_USER_REQUEST dispatch)
 *   $0182        Security code POINTER (BIOS calls this; must be valid code)
 *   (rest)       code / rodata via .text
 */

    .section .vectors,"ax"

/* =========================================================
 * 68000 Exception Vector Table ($0000-$00FF)
 * ========================================================= */

    .long   0x10F300            /* 0:  Initial SSP (top of user RAM) */
    .long   0x00C00402          /* 1:  Initial PC  -> BIOS entry    */

    .long   dummy_handler       /* 2:  Bus Error          */
    .long   dummy_handler       /* 3:  Address Error      */
    .long   dummy_handler       /* 4:  Illegal Instruction*/
    .long   dummy_handler       /* 5:  Zero Divide        */
    .long   dummy_handler       /* 6:  CHK                */
    .long   dummy_handler       /* 7:  TRAPV              */
    .long   dummy_handler       /* 8:  Privilege Violation*/
    .long   dummy_handler       /* 9:  Trace              */
    .long   dummy_handler       /* 10: Line-A             */
    .long   dummy_handler       /* 11: Line-F             */
    .long   dummy_handler       /* 12: reserved           */
    .long   dummy_handler       /* 13: reserved           */
    .long   dummy_handler       /* 14: reserved           */
    .long   dummy_handler       /* 15: Uninit Interrupt   */
    .long   dummy_handler       /* 16: reserved           */
    .long   dummy_handler       /* 17: reserved           */
    .long   dummy_handler       /* 18: reserved           */
    .long   dummy_handler       /* 19: reserved           */
    .long   dummy_handler       /* 20: reserved           */
    .long   dummy_handler       /* 21: reserved           */
    .long   dummy_handler       /* 22: reserved           */
    .long   dummy_handler       /* 23: reserved           */
    .long   dummy_handler       /* 24: Spurious Interrupt */
    .long   vblank_handler      /* 25: Level 1 = VBlank   */
    .long   dummy_handler       /* 26: Level 2            */
    .long   dummy_handler       /* 27: Level 3            */
    .long   dummy_handler       /* 28: Level 4            */
    .long   dummy_handler       /* 29: Level 5            */
    .long   dummy_handler       /* 30: Level 6            */
    .long   dummy_handler       /* 31: Level 7 (NMI)      */

    /* TRAP #0-15 */
    .long   dummy_handler, dummy_handler, dummy_handler, dummy_handler
    .long   dummy_handler, dummy_handler, dummy_handler, dummy_handler
    .long   dummy_handler, dummy_handler, dummy_handler, dummy_handler
    .long   dummy_handler, dummy_handler, dummy_handler, dummy_handler

    /* Reserved vectors 48-63 */
    .long   dummy_handler, dummy_handler, dummy_handler, dummy_handler
    .long   dummy_handler, dummy_handler, dummy_handler, dummy_handler
    .long   dummy_handler, dummy_handler, dummy_handler, dummy_handler
    .long   dummy_handler, dummy_handler, dummy_handler, dummy_handler

/* =========================================================
 * Neo Geo ROM Header ($0100)
 * ========================================================= */

    .ascii  "NEO-GEO"           /* $0100: identifier (7 bytes)       */
    .byte   0x00                /* $0107: version = 0 (cartridge)    */
    .word   0x8080              /* $0108: NGH number (homebrew range) */
    .long   0x00080000          /* $010A: P ROM size = 512 KB        */
    .long   0x00000000          /* $010E: Backup RAM pointer         */
    .word   0x0000              /* $0112: Backup RAM size            */
    .byte   0x01                /* $0114: Eyecatcher = skip logo     */
    .byte   0x00                /* $0115: Logo sprite bank           */
    .long   config_table        /* $0116: JP config pointer          */
    .long   config_table        /* $011A: US config pointer          */
    .long   config_table        /* $011E: EU config pointer          */

    /* $0122: USER entry (6 bytes: JMP abs.l) */
    .word   0x4EF9
    .long   user_handler

    /* $0128: PLAYER_START (6 bytes) */
    .word   0x4EF9
    .long   user_handler

    /* $012E: DEMO_END (6 bytes) */
    .word   0x4EF9
    .long   dummy_rts

    /* $0134: COIN_SOUND (6 bytes) */
    .word   0x4EF9
    .long   dummy_rts

    /* $013A-$017C: remaining stub entry points (12 × 6 bytes = 72 bytes) */
    .word   0x4EF9
    .long   dummy_rts           /* $013A */
    .word   0x4EF9
    .long   dummy_rts           /* $0140 */
    .word   0x4EF9
    .long   dummy_rts           /* $0146 */
    .word   0x4EF9
    .long   dummy_rts           /* $014C */
    .word   0x4EF9
    .long   dummy_rts           /* $0152 */
    .word   0x4EF9
    .long   dummy_rts           /* $0158 */
    .word   0x4EF9
    .long   dummy_rts           /* $015E */
    .word   0x4EF9
    .long   dummy_rts           /* $0164 */
    .word   0x4EF9
    .long   dummy_rts           /* $016A */
    .word   0x4EF9
    .long   dummy_rts           /* $0170 */
    .word   0x4EF9
    .long   dummy_rts           /* $0176 */
    .word   0x4EF9
    .long   dummy_rts           /* $017C */

    /* $0182: POINTER to SCODE.  BIOS calls this via JSR.
     * The BIOS requires the specific 61-word SCODE sequence — a simple
     * RTS is not accepted.  (Same sequence used by ngdevkit / neogeosdk.) */
    .long   scode               /* $0182 */

/* =========================================================
 * SCODE — required 61-word security sequence, called by the BIOS.
 * Identical to the sequence used in ngdevkit and neogeosdk.
 * ========================================================= */
scode:
    .word 0x7600, 0x4a6d, 0x0a14, 0x6600, 0x003c, 0x206d, 0x0a04, 0x3e2d
    .word 0x0a08, 0x13c0, 0x0030, 0x0001, 0x3210, 0x0c01, 0x00ff, 0x671a
    .word 0x3028, 0x0002, 0xb02d, 0x0ace, 0x6610, 0x3028, 0x0004, 0xb02d
    .word 0x0acf, 0x6606, 0xb22d, 0x0ad0, 0x6708, 0x5088, 0x51cf, 0xffd4
    .word 0x3607, 0x4e75, 0x206d, 0x0a04, 0x3e2d, 0x0a08, 0x3210, 0xe049
    .word 0x0c01, 0x00ff, 0x671a, 0x3010, 0xb02d, 0x0ace, 0x6612, 0x3028
    .word 0x0002, 0xe048, 0xb02d, 0x0acf, 0x6606, 0xb22d, 0x0ad0, 0x6708
    .word 0x5888, 0x51cf, 0xffd8, 0x3607, 0x4e75

/* =========================================================
 * DIP switch config table (empty - no DIPs)
 * ========================================================= */
config_table:
    .byte   0xFF                /* terminator */
    .align  2

/* =========================================================
 * Stub handlers
 * ========================================================= */
dummy_rts:
    rts

dummy_handler:
    bra     dummy_handler

/* =========================================================
 * vblank_handler - Level 1 (VBlank) interrupt handler.
 *
 * Mirrors the neogeodev tutorial approach: check BIOS_SYSTEM_MODE.
 * If the BIOS needs this VBlank (system mode), delegate to SYS_INT1.
 * Otherwise (game mode), handle it ourselves: re-assert cart S ROM,
 * acknowledge the interrupt, and kick the watchdog.
 *
 * BIOS_SYSTEM_MODE $10FD80: 0x00 = BIOS mode, 0x80 = game mode
 * SYS_INT1 = $C00438 (multiple-purpose BIOS VBlank routine)
 * ========================================================= */
    .global vblank_handler
vblank_handler:
    btst    #7, 0x10FD80        /* test game/BIOS mode bit           */
    beq     0f                  /* bit=0 → BIOS needs this VBlank    */
    /* Game mode: own the VBlank */
    movem.l %d0-%d7/%a0-%a6, -(%sp)  /* save all regs (SYSTEM_IO clobbers) */
    move.w  #4,  0x3C000C       /* REG_IRQACK: ack level 1           */
    move.b  %d0, 0x300001       /* REG_DIPSW:  kick watchdog         */
    jsr     0x00C0044A          /* SYSTEM_IO: populate BIOS input RAM*/
    move.b  %d0, 0x3A001B       /* REG_CRTFIX: re-assert cart S ROM  */
    movem.l (%sp)+, %d0-%d7/%a0-%a6  /* restore regs                */
    rte
0:
    jmp     0x00C00438          /* SYS_INT1: let BIOS handle VBlank  */

/* =========================================================
 * user_handler - called by BIOS at $0122 (USER) and $0128 (PLAYER_START).
 *
 * Reads BIOS_USER_REQUEST ($10FDAE) and dispatches:
 *   0 = StartupInit, 1 = EyeCatcher, 2 = Game, 3 = Title
 *
 * SYS_RETURN ($C00444) tells the BIOS this session is done.
 * ========================================================= */
    .global user_handler
user_handler:
    move.b  %d0, 0x300001       /* kick watchdog                     */
    clr.l   %d0
    move.b  0x10FDAE, %d0       /* BIOS_USER_REQUEST                 */
    lsl.b   #2, %d0             /* × 4 (pointer size)                */
    lea     jt_user, %a0
    movea.l (%a0, %d0.w), %a0  /* load function pointer             */
    jsr     (%a0)               /* call it                           */
    jmp     0x00C00444          /* SYS_RETURN                        */

jt_user:
    .long   dummy_rts           /* 0: StartupInit                    */
    .long   dummy_rts           /* 1: EyeCatcher                     */
    .long   game_entry          /* 2: Game                           */
    .long   dummy_rts           /* 3: Title                          */

/* =========================================================
 * game_entry - BIOS calls this (via user_handler) to run the game.
 * Sets up stack, clears BSS, enables interrupts, calls C main().
 * ========================================================= */
    .global game_entry
game_entry:
    move.w  #0x2700, %sr        /* disable interrupts during setup   */
    movea.l #0x10F300, %sp      /* set stack pointer                 */

    /* Assert cartridge fix ROM before clearing/writing the fix layer */
    move.b  #1, 0x3A001B        /* REG_CRTFIX: select cart S ROM     */

    /* Zero BSS */
    movea.l #_bss_start, %a0
    movea.l #_bss_end,   %a1
    moveq   #0, %d0
0:
    cmpa.l  %a1, %a0
    bge     1f
    move.b  %d0, (%a0)+
    bra     0b
1:
    /* Enable interrupts and run the game */
    move.w  #0x2000, %sr
    jsr     main

    /* main() should never return; halt if it does */
2:
    bra     2b
