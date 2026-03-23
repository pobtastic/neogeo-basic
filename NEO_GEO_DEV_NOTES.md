# Neo Geo Development Notes

Hard-won lessons from building a BASIC compiler and runtime targeting real Neo Geo hardware (MAME-compatible ROM zips).

---

## Hardware Overview

- **CPU**: Motorola 68000 (16/32-bit, big-endian)
- **Display**: 320×224, sprite-only renderer (no tile map background hardware)
- **Fix layer**: 40×28 grid of 8×8 S ROM tiles — always rendered on top of all sprites
- **Sprites**: 381 hardware sprites, each 16×16 pixels, with VRAM-controlled position/size
- **Palettes**: 256 palettes × 16 colours × 2 bytes = 8 KB at `0x400000`
- **Z80**: Sound co-processor — must be present and looping (even if silent) or the system hangs

---

## ROM File Layout

| File | Role | Size |
|------|------|------|
| `xxx-p1.p1` | 68000 code + data (P ROM) | 512 KB |
| `xxx-s1.s1` | Fix layer 8×8 tiles (S ROM) | 128 KB |
| `xxx-m1.m1` | Z80 sound program (M ROM) | 64 KB |
| `xxx-c1.c1` | Sprite bitplanes 0+1 (C ROM odd) | 512 KB |
| `xxx-c2.c2` | Sprite bitplanes 2+3 (C ROM even) | 512 KB |

The MAME softlist XML must list all five files with correct CRC32 and SHA1 hashes — regenerate after every build.

---

## Startup / CRT0

The cartridge reset vector must jump to your code. The minimal `crt0.s` must:

1. Set the stack pointer
2. Set VBlank vector to `0x00C00408` (BIOS `SYSTEM_INT2`)
3. Call `ng_init()` to switch fix layer to cartridge S ROM and clear VRAM
4. Call your main program
5. Loop forever at the end

### VBlank Handler

**Never read `REG_P1CNT` ($300000) directly.** The BIOS input system must be driven from the VBlank IRQ:

```asm
vblank_handler:
    btst    #7, 0x10FD80          ; check BIOS flag
    beq     0f
    movem.l %d0-%d7/%a0-%a6, -(%sp)
    move.w  #4,  0x3C000C         ; REG_IRQACK: ack level 1
    move.b  %d0, 0x300001         ; REG_DIPSW: kick watchdog
    jsr     0x00C0044A            ; SYSTEM_IO: populate BIOS input RAM
    move.b  %d0, 0x3A001B         ; REG_CRTFIX: re-assert cart S ROM
    movem.l (%sp)+, %d0-%d7/%a0-%a6
    rte
0:
    jmp     0x00C00438
```

`SYSTEM_IO` at `$C0044A` populates the BIOS input RAM each frame. Without this call, inputs are never updated.

---

## Input System

Read from BIOS RAM (active-high, 1 = pressed):

| Address | Contents |
|---------|----------|
| `$10FD96` | P1 current state (held) |
| `$10FD97` | P1 edge (newly pressed this frame) |
| `$10FD9A` | P2 current state |
| `$10FD9B` | P2 edge |

**Bit layout** (same for all):

| Bit 7 | Bit 6 | Bit 5 | Bit 4 | Bit 3 | Bit 2 | Bit 1 | Bit 0 |
|-------|-------|-------|-------|-------|-------|-------|-------|
| D | C | B | A | Right | Left | Down | Up |

---

## Colour Format

Neo Geo colours are 16-bit words stored in palette RAM at `0x400000`.

```
Bit 15: transparency flag (set = transparent when used as palette index 0)
Bits 11-8: Blue  (4 bits, 0–15)
Bits  7-4: Green (4 bits, 0–15)
Bits  3-0: Red   (4 bits, 0–15)
```

Format in code: `0x0BGR` where each nibble is 0–F.

### Key colours

| Value | Description |
|-------|-------------|
| `0x8000` | Transparent |
| `0x0000` | Black |
| `0x0FFF` | White |
| `0x0555` | Mid grey |
| `0x0630` | Sky blue (`csky` from nyan.lua: R=0, G=0.2, B=0.4 → 0,3,6) |
| `0x000F` | Red |
| `0x00FF` | Yellow |
| `0x00F0` | Green |
| `0x0F00` | Blue |

### Screen backdrop colour

**Palette 0, colour 0 is the screen backdrop** — shown wherever no sprite or fix layer pixel covers a screen pixel. Setting it to `0x8000` makes the backdrop black. Setting it to any opaque colour (bit 15 clear) makes that colour the background without needing any fix layer tiles or background sprites.

---

## Fix Layer (S ROM Tiles)

- 40×28 columns×rows of 8×8 pixel tiles
- **Always rendered on top of all sprites** — do not use it as a background if you want sprites visible behind it
- VRAM base: `0x7000`
- Addressing: column-major — `addr = 0x7000 + col*32 + row`
- Tile word format: `(palette << 12) | tile_number`
- Colour index 0 in any palette = transparent (shows backdrop through)

### S ROM tile encoding

Each 8×8 tile = 32 bytes, nibble-packed, **non-sequential column order**:

```
Column groups (in order): (4,5), (6,7), (0,1), (2,3)
Each byte: high nibble = right column of pair, low nibble = left column of pair
```

---

## Sprites (C ROM Tiles)

### Tile size and structure

- Each sprite tile is **16×16 pixels**, 4 bits per pixel (16 colours per palette)
- Split into **four 8×8 blocks**, stored in this order in the ROM:
  1. Top-right  (pixel offset 8,  0)
  2. Bottom-right (pixel offset 8,  8)
  3. Top-left   (pixel offset 0,  0)
  4. Bottom-left  (pixel offset 0,  8)
- Each 8×8 block = 16 bytes: 2 bytes per row (bp0, bp1 in C1; bp2, bp3 in C2)

### Bitplane split across ROM files

| ROM | Bitplanes |
|-----|-----------|
| C1 (odd) | bp0 (bit 0 of colour index) + bp1 (bit 1) |
| C2 (even) | bp2 (bit 2) + bp3 (bit 3) |

### Bit order within each row

**Bit 7 = leftmost pixel, bit 0 = rightmost pixel** (MSB first — standard arcade convention).

To encode pixel at column `x` (0 = leftmost):

```python
bp0 |= ((color >> 0) & 1) << (7 - x)
bp1 |= ((color >> 1) & 1) << (7 - x)
bp2 |= ((color >> 2) & 1) << (7 - x)
bp3 |= ((color >> 3) & 1) << (7 - x)
```

Using `<< x` instead of `<< (7-x)` mirrors pixels horizontally within each 8-pixel block. This is invisible on symmetric sprites but obvious on asymmetric art.

### Full 16×16 tile encoder (Python)

```python
def encode_crom_tile(pixels):
    """pixels: flat array of 256 palette indices, row-major (row 0 first)."""
    c1 = bytearray(64)
    c2 = bytearray(64)
    pos = 0
    for block_start in (8, 136, 0, 128):   # TR, BR, TL, BL
        tile_offset = block_start
        for y in range(8):
            bp0 = bp1 = bp2 = bp3 = 0
            for x in range(8):
                col = pixels[tile_offset + x]
                bp0 |= ((col >> 0) & 1) << (7 - x)
                bp1 |= ((col >> 1) & 1) << (7 - x)
                bp2 |= ((col >> 2) & 1) << (7 - x)
                bp3 |= ((col >> 3) & 1) << (7 - x)
            c1[pos]     = bp0
            c1[pos + 1] = bp1
            c2[pos]     = bp2
            c2[pos + 1] = bp3
            pos += 2
            tile_offset += 16
    return bytes(c1), bytes(c2)
```

---

## Sprite VRAM Registers

All sprite control lives in VRAM. Access via `REG_VRAMADDR` / `REG_VRAMMOD` / `REG_VRAMRW`.

| VRAM region | Name | Per-sprite content |
|-------------|------|--------------------|
| `0x0000–0x6FFF` | SCB1 | 64 words per sprite: word 0 = tile#, word 1 = palette\|flags |
| `0x8000–0x81FF` | SCB2 | 1 word: shrink coefficients |
| `0x8200–0x83FF` | SCB3 | 1 word: Y position + height |
| `0x8400–0x85FF` | SCB4 | 1 word: X position |

### SCB1 — tile and palette

```c
REG_VRAMADDR = sprite_num * 64;
REG_VRAMMOD  = 1;               // MUST be 1, not 2
REG_VRAMRW   = tile_number;     // word 0: tile index
REG_VRAMRW   = palette << 8;    // word 1: palette (bits 15-8)
```

**`VRAMMOD` must be 1 here.** With `VRAMMOD = 2`, the second write (palette) lands at `n*64 + 2` (the next tile's tile-number slot) instead of `n*64 + 1`. The palette word never gets written.

### SCB2 — shrink (size)

```c
REG_VRAMADDR = 0x8000 + sprite_num;
REG_VRAMMOD  = 1;
REG_VRAMRW   = 0x0FFF;   // bits 11-8 = H-shrink (0xF = full width)
                          // bits  7-0 = V-shrink (0xFF = full height)
```

**`0xFF0F` is wrong** — that gives V-shrink = `0x0F` ≈ 6% height, making the sprite nearly invisible. The correct full-size value is `0x0FFF`.

### SCB3 — Y position and height

```c
REG_VRAMADDR = 0x8200 + sprite_num;
REG_VRAMRW   = ((496 - y) << 7) | height_in_tiles;
```

For a single-tile sprite: `height_in_tiles = 1`.

### SCB4 — X position

```c
REG_VRAMADDR = 0x8400 + sprite_num;
REG_VRAMRW   = (x + 1) << 7;
```

---

## Palette RAM

```c
#define PALETTE_RAM ((volatile uint16_t*)0x400000)
PALETTE_RAM[palette * 16 + index] = color;
```

256 palettes, 16 colours each. Colour 0 of any palette = transparent for sprites. Colour 0 of palette 0 = screen backdrop colour.

---

## Common Bugs and Fixes

### Sprite invisible / black screen

1. **`VRAMMOD = 2` in SCB1 write** → palette word lands at wrong address. Fix: use `VRAMMOD = 1`.
2. **SCB2 = `0xFF0F`** → V-shrink nearly zero = invisible. Fix: use `0x0FFF`.
3. **All-zero C ROM tiles** → every pixel is transparent. Build your tile data into the C ROM.
4. **Fix layer covering sprites** → if the entire fix layer is filled with opaque tiles, sprites are hidden. Use transparent tiles (or just the backdrop colour) instead.

### Input never updates

Never read `REG_P1CNT` ($300000) directly. Call `SYSTEM_IO` (`$C0044A`) from the VBlank handler, then read from BIOS RAM ($10FD96 / $10FD97).

### Multiple programs overwrite each other's ROM zip

Hardcoded `GAME=ngbasic` in Makefile. Fix: `GAME ?= $(basename $(notdir $(PROGRAM)))`.

### `IF ... THEN RETURN` in BASIC doesn't return

The compiler's `_emit_inline_stmt` was missing the RETURN case, emitting a comment instead of a `goto`. Fix:

```python
elif kw == 'RETURN':
    self._emit(f'{indent}goto __return_handler;')
```

---

## Building and Running

```bash
# Build a specific program
make PROGRAM=examples/nyan.bas

# Build and run in MAME
make PROGRAM=examples/nyan.bas run

# Each program gets its own ROM zip in roms/
roms/nyan.zip
roms/sprites.zip
roms/tetris.zip
```
