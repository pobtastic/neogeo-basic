#ifndef RUNTIME_H
#define RUNTIME_H

#include <stdint.h>

/* =========================================================
 * Memory-mapped registers
 * ========================================================= */
#define REG_P1CNT       (*(volatile uint16_t*)0x300000)   /* Player 1 joystick */
#define REG_P2CNT       (*(volatile uint16_t*)0x340000)   /* Player 2 joystick */
#define REG_VRAMADDR    (*(volatile uint16_t*)0x3C0000)   /* VRAM address      */
#define REG_VRAMRW      (*(volatile uint16_t*)0x3C0002)   /* VRAM read/write   */
#define REG_VRAMMOD     (*(volatile uint16_t*)0x3C0004)   /* VRAM addr step    */
#define REG_LSPCMODE    (*(volatile uint16_t*)0x3C0006)   /* LSPC mode/timer   */
#define REG_IRQACK      (*(volatile uint16_t*)0x3C000C)   /* IRQ acknowledge   */

/* Fix layer VRAM base */
#define VRAM_FIX        0x7000

/* Palette RAM window — both banks share this address.
 * REG_PALBANK1 ($3A000F) maps bank 1 (game) here; REG_PALBANK0 ($3A001F) maps bank 0 (BIOS).
 * The BIOS switches to bank 1 before calling the game, so writing here reaches game palettes. */
#define PALETTE_RAM     ((volatile uint16_t*)0x400000)
#define REG_PALBANK1    (*(volatile uint8_t*)0x3A000F)  /* latch: select game palette bank 1 */
#define REG_PALBANK0    (*(volatile uint8_t*)0x3A001F)  /* latch: select BIOS palette bank 0 */

/* Tile index to write when clearing the fix layer (blank tile) */
#define SROM_EMPTY_TILE 0xFF

/* Fix layer screen size (column-major) */
#define FIX_COLS        40
#define FIX_ROWS        28      /* visible NTSC rows */

/* Joystick bit masks (active low in REG_P1/P2CNT low byte) */
#define JOY_UP          0x01
#define JOY_DOWN        0x02
#define JOY_LEFT        0x04
#define JOY_RIGHT       0x08
#define JOY_A           0x10
#define JOY_B           0x20
#define JOY_C           0x40
#define JOY_D           0x80

/* =========================================================
 * Runtime API
 * ========================================================= */

/* Initialise hardware (call once at startup) */
void ng_init(void);

/* Clear the fix layer */
void ng_cls(void);

/* Print a string at fix-layer tile position (x, y) with palette pal */
void ng_print(int x, int y, int pal, const char *s);

/* Wait for the next VBlank */
void ng_wait_vblank(void);

/* Set one colour entry in palette RAM
 * pal  : palette index 0-15
 * idx  : colour index 0-15 (index 0 is always transparent)
 * color: Neo Geo RGB colour word (0bbbbbgggggrrrrr, bit15=dark)
 */
void ng_palette_set(int pal, int idx, uint16_t color);

/* Read joystick state for player p (1 or 2).
 * Returns bitmask of JOY_* bits that are currently pressed.
 * Reads from BIOS RAM (populated by SYSTEM_IO each VBlank). */
uint8_t ng_joy(int p);

/* Read newly-pressed buttons this frame only (edge detection).
 * Returns bitmask of JOY_* bits pressed this frame but not last. */
uint8_t ng_joy_edge(int p);

/* Sprite control */
void ng_sprite_set(int n, int x, int y, int tile, int pal);
void ng_sprite_hide(int n);
void ng_sprite_move(int n, int x, int y);

/* Set up a full-height background column sprite (16 tiles tall = 256px).
 * Use high sprite numbers (e.g. 360-379) so it renders behind all content. */
void ng_bg_column(int n, int x, int tile, int pal);

/* Send a command byte to the Z80 sound CPU (triggers Z80 NMI) */
void ng_play_sound(int cmd);

/* Fix layer tile read/write by position */
uint16_t ng_tile_get(int x, int y);
void     ng_tile_set(int x, int y, uint16_t tile);

/* Print a 16-bit integer at fix-layer position (x, y) with palette pal */
void ng_print_int(int x, int y, int pal, int16_t val);

/* Set the hardware screen background colour ($401FFE).
 * This fills any pixel not covered by a sprite or fix tile.
 * color: Neo Geo RGB colour word (0bbbbbgggggrrrrr, bit15=dark) */
void ng_bgcolor(uint16_t color);

#endif /* RUNTIME_H */
