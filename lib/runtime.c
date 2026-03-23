#include "runtime.h"

/* =========================================================
 * Hardware register helpers
 * ========================================================= */
/* Byte-wide latch writes — the address is the function, data is ignored */
#define REG_CRTFIX  (*(volatile uint8_t*)0x3A001B)  /* select cartridge S ROM for fix layer */
#define REG_BRDFIX  (*(volatile uint8_t*)0x3A000B)  /* select BIOS sfix.sfix for fix layer   */
#define REG_DIPSW   (*(volatile uint8_t*)0x300001)  /* kick watchdog (write anything)         */
#define REG_SOUND   (*(volatile uint8_t*)0x320000)  /* send command byte to Z80 sound CPU     */

/* =========================================================
 * ng_init
 * ========================================================= */
void ng_init(void)
{
    /* Switch fix layer from BIOS system ROM to our cartridge S ROM */
    REG_CRTFIX = 0;

    /* Select game palette bank 1 — both banks are at $400000, this latch picks which one */
    REG_PALBANK1 = 0;

    /* Disable pixel timer, set refresh rate */
    REG_LSPCMODE = 0;

    /* Acknowledge any pending interrupts */
    REG_IRQACK = 7;

    /* Kick watchdog */
    REG_DIPSW = 0;

    /* Default palette 0 in game bank: colour 0 = transparent, 1 = white, 2 = grey */
    ng_palette_set(0,  0, 0x8000);  /* transparent */
    ng_palette_set(0,  1, 0x0fff);  /* white (ngdevkit convention) */
    ng_palette_set(0,  2, 0x0555);  /* grey */

    /* Clear the fix layer now that the cartridge ROM is mapped */
    ng_cls();
}

/* =========================================================
 * ng_cls - clear the fix layer (write tile 0, palette 0)
 * ========================================================= */
void ng_cls(void)
{
    int i;
    REG_VRAMADDR = VRAM_FIX;
    REG_VRAMMOD  = 1;
    for (i = 0; i < FIX_COLS * 32; i++) {
        REG_VRAMRW = SROM_EMPTY_TILE;
    }
}

/* =========================================================
 * ng_print
 *
 * Fix layer is column-major: address = VRAM_FIX + col*32 + row
 * By setting VRAMMOD = 32 we can stream a whole string in one
 * sequential burst, advancing one column per write.
 * ========================================================= */
void ng_print(int x, int y, int pal, const char *s)
{
    REG_VRAMADDR = VRAM_FIX + (uint16_t)(x * 32 + y);
    REG_VRAMMOD  = 32;
    while (*s) {
        REG_VRAMRW = ((uint16_t)pal << 12) | (uint16_t)(unsigned char)*s;
        s++;
    }
}

/* =========================================================
 * ng_wait_vblank
 *
 * STOP #$2000 puts the 68000 into a low-power halt with the
 * interrupt priority mask cleared (IPL=0).  The VBlank IRQ1
 * (whose vector we set to BIOS SYSTEM_INT2 = $C00408) wakes
 * it up; SYSTEM_INT2 ends with RTE which resumes execution
 * here.
 * ========================================================= */
void ng_wait_vblank(void)
{
    __asm__ volatile ("stop #0x2000" : : : "cc");
}

/* =========================================================
 * ng_palette_set
 * ========================================================= */
void ng_palette_set(int pal, int idx, uint16_t color)
{
    PALETTE_RAM[pal * 16 + idx] = color;
}

/* =========================================================
 * ng_play_sound - send a command byte to the Z80 sound CPU
 * ========================================================= */
void ng_play_sound(int cmd)
{
    REG_SOUND = (uint8_t)cmd;
}

/* =========================================================
 * ng_joy / ng_joy_edge
 *
 * Read from BIOS RAM, populated by SYSTEM_IO ($C0044A) each
 * VBlank.  Values are active-high (1 = pressed).
 *   BIOS_P1CURRENT $10FD96 — held state this frame
 *   BIOS_P1CHANGE  $10FD97 — newly pressed this frame only
 *   BIOS_P2CURRENT $10FD9A
 *   BIOS_P2CHANGE  $10FD9B
 *
 * Bit layout: 7=D  6=C  5=B  4=A  3=Right  2=Left  1=Down  0=Up
 * ========================================================= */
uint8_t ng_joy(int p)
{
    if (p == 1)
        return *(volatile uint8_t*)0x10FD96;
    else
        return *(volatile uint8_t*)0x10FD9A;
}

uint8_t ng_joy_edge(int p)
{
    if (p == 1)
        return *(volatile uint8_t*)0x10FD97;
    else
        return *(volatile uint8_t*)0x10FD9B;
}

/* =========================================================
 * Sprite helpers
 *
 * Sprite VRAM layout:
 *   SCB1 $0000-$6FFF  tile + attribute words (64 words per sprite)
 *   SCB2 $8000-$81FF  shrink (1 word per sprite)
 *   SCB3 $8200-$83FF  Y position + height (1 word per sprite)
 *   SCB4 $8400-$85FF  X position          (1 word per sprite)
 *
 * For a single 1x1 sprite tile:
 *   SCB1[sprite*64 + 0] = tile number (low 16 bits)
 *   SCB1[sprite*64 + 1] = palette | flags
 *   SCB2[sprite]        = 0xFF0F  (full size: vert=$FF, horiz=$F)
 *   SCB3[sprite]        = ((496 - y) << 7) | 1  (pos | height=1 tile)
 *   SCB4[sprite]        = (x + 1) << 7
 * ========================================================= */
void ng_sprite_set(int n, int x, int y, int tile, int pal)
{
    /* SCB1: tile word and palette/attribute word (sequential, step=1) */
    REG_VRAMADDR = (uint16_t)(n * 64);
    REG_VRAMMOD  = 1;
    REG_VRAMRW   = (uint16_t)tile;
    REG_VRAMRW   = (uint16_t)(pal << 8);

    /* SCB2: full size (H-shrink=$F, V-shrink=$FF → 0x0FFF) */
    REG_VRAMADDR = (uint16_t)(0x8000 + n);
    REG_VRAMMOD  = 1;
    REG_VRAMRW   = 0x0FFF;

    /* SCB3: Y position and height */
    REG_VRAMADDR = (uint16_t)(0x8200 + n);
    REG_VRAMRW   = (uint16_t)(((496 - y) << 7) | 1);

    /* SCB4: X position */
    REG_VRAMADDR = (uint16_t)(0x8400 + n);
    REG_VRAMRW   = (uint16_t)((x + 1) << 7);
}

/* =========================================================
 * ng_bg_column
 * Set up a background sprite column: 16 tiles tall (256px), 1 tile wide.
 * Use high sprite numbers so it renders behind content sprites.
 * ========================================================= */
void ng_bg_column(int n, int x, int tile, int pal)
{
    int i;
    /* SCB1: 16 tile/palette pairs filling the column */
    REG_VRAMADDR = (uint16_t)(n * 64);
    REG_VRAMMOD  = 1;
    for (i = 0; i < 16; i++) {
        REG_VRAMRW = (uint16_t)tile;
        REG_VRAMRW = (uint16_t)(pal << 8);
    }
    /* SCB2: full size */
    REG_VRAMADDR = (uint16_t)(0x8000 + n);
    REG_VRAMMOD  = 1;
    REG_VRAMRW   = 0x0FFF;
    /* SCB3: Y = top of screen (y=0), height = 16 tiles */
    REG_VRAMADDR = (uint16_t)(0x8200 + n);
    REG_VRAMRW   = (uint16_t)((496u << 7) | 16);
    /* SCB4: X position */
    REG_VRAMADDR = (uint16_t)(0x8400 + n);
    REG_VRAMRW   = (uint16_t)((x + 1) << 7);
}

void ng_sprite_hide(int n)
{
    /* Move sprite off-screen by setting X = 0 */
    REG_VRAMADDR = (uint16_t)(0x8400 + n);
    REG_VRAMMOD  = 1;
    REG_VRAMRW   = 0;
}

void ng_sprite_move(int n, int x, int y)
{
    REG_VRAMADDR = (uint16_t)(0x8200 + n);
    REG_VRAMMOD  = 1;
    REG_VRAMRW   = (uint16_t)(((496 - y) << 7) | 1);

    REG_VRAMADDR = (uint16_t)(0x8400 + n);
    REG_VRAMRW   = (uint16_t)((x + 1) << 7);
}

/* =========================================================
 * ng_tile_get / ng_tile_set
 * Read or write a single fix-layer tile word by (col, row).
 * ========================================================= */
uint16_t ng_tile_get(int x, int y)
{
    REG_VRAMADDR = (uint16_t)(VRAM_FIX + x * 32 + y);
    REG_VRAMMOD  = 1;
    return REG_VRAMRW;
}

void ng_tile_set(int x, int y, uint16_t tile)
{
    REG_VRAMADDR = (uint16_t)(VRAM_FIX + x * 32 + y);
    REG_VRAMMOD  = 1;
    REG_VRAMRW   = tile;
}

/* =========================================================
 * ng_bgcolor
 * Set the hardware screen background colour at $401FFE.
 * Any pixel not covered by a sprite or fix tile shows this colour.
 * PALETTE_RAM[pal*16 + idx], with pal=255, idx=15:
 *   0x400000 + (255*16 + 15)*2 = 0x400000 + 0x1FFE = 0x401FFE
 * ========================================================= */
void ng_bgcolor(uint16_t color)
{
    PALETTE_RAM[255 * 16 + 15] = color;
}

/* =========================================================
 * ng_print_int
 * Print a signed 16-bit integer at fix-layer position (x, y).
 * ========================================================= */
void ng_print_int(int x, int y, int pal, int16_t val)
{
    char buf[8];
    uint8_t i = 7;
    uint16_t v;

    buf[7] = '\0';
    v = (val < 0) ? (uint16_t)(-val) : (uint16_t)val;
    if (v == 0) {
        buf[--i] = '0';
    } else {
        while (v > 0) {
            buf[--i] = '0' + (uint8_t)(v % 10);
            v /= 10;
        }
    }
    if (val < 0) buf[--i] = '-';
    /* Pad with spaces so we always write 6 chars — prevents ghost digits
     * when a shorter number follows a longer one at the same position. */
    while (i > 1) buf[--i] = ' ';
    ng_print(x, y, pal, &buf[i]);
}
