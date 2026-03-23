# Neo Geo BASIC Framework

A BASIC compiler, C runtime, and Z80 sound driver for writing games that target the SNK Neo Geo. Programs compile to MAME-compatible ROM images in seconds.

Write a `.bas` file, run `make`, play in MAME.

---

## Quick start

```bash
# Build and run the Hello World example
make PROGRAM=examples/hello.bas run

# Or try the full demo
make PROGRAM=examples/nyan.bas run
```

See [INSTALL.md](INSTALL.md) for prerequisites and setup.

---

## What's included

| Path | Description |
|------|-------------|
| `scripts/ngbasic.py` | BASIC → C compiler |
| `lib/runtime.c` / `runtime.h` | 68K hardware abstraction layer |
| `lib/crt0.s` | 68K startup, vector table, Neo Geo ROM header |
| `lib/sound.asm` | Z80 sound driver — YM2610 SSG melody player |
| `tools/rom_builder.py` | Packages ELF + assets into a MAME-compatible ZIP |
| `link.ld` | 68K linker script |
| `examples/` | Ready-to-build example programs |

---

## Examples

| Program | Description |
|---------|-------------|
| `examples/hello.bas` | Hello World on the fix layer |
| `examples/nyan.bas` | Full Nyan Cat animation with music |
| `examples/sprites.bas` | Sprite animation demo |
| `examples/tetris.bas` | Tetris clone |
| `examples/input.bas` | Joystick input demo |
| `examples/hello_c.c` | Hello World written directly in C |

```bash
make PROGRAM=examples/tetris.bas run
make PROGRAM=examples/hello_c.c  run
```

---

## BASIC Language Reference

Variables are 16-bit signed integers. All line numbers are required.

### Statements

| Statement | Description |
|-----------|-------------|
| `LET var = expr` | Variable assignment (`LET` is optional) |
| `PRINT x, y, "text"` | Print string on fix layer at column x, row y |
| `PRINT x, y, "text", pal` | Print with palette index |
| `PRINTNUM x, y, val` | Print integer value |
| `CLS` | Clear fix layer |
| `WAIT` | Wait for next VBlank (~60 Hz) |
| `GOTO n` | Jump to line n |
| `GOSUB n` / `RETURN` | Subroutine call / return |
| `IF expr THEN ...` | Conditional (supports `GOTO`, `GOSUB`, or inline statement) |
| `FOR v = s TO e [STEP k]` | Loop start |
| `NEXT v` | Loop end |
| `SPRITE n, x, y, tile, pal` | Place sprite n at (x,y) using tile and palette |
| `HIDE n` | Hide sprite n |
| `MOVE n, x, y` | Move sprite n to (x,y) |
| `PALETTE pal, idx, color` | Set palette entry (Neo Geo RGB555 format) |
| `BGCOL n, x, tile, pal` | Full-height background column sprite |
| `TILEPUT x, y, word` | Write raw word to fix-layer tile at (x,y) |
| `NOTE lo, hi, dur` | Define a melody note (compile-time data) |
| `MUSIC` | Start playing the user-defined melody |
| `MUSIC OFF` | Stop music |
| `SOUND n` | Send raw command byte to Z80 sound CPU |
| `BGCOLOR color` | Set hardware screen background colour (fills pixels behind all sprites/tiles) |
| `TILEDEF n` | Begin defining sprite tile n (16×16, 4bpp) |
| `TILEROW "0123456789ABCDEF"` | One row of 16 hex digits (palette index per pixel); 16 rows complete a tile |
| `END` | Halt program |
| `REM ...` | Comment |

### Expressions and functions

```
+   -   *   /   MOD          arithmetic
AND  OR  NOT                 bitwise / logical
=   <>  <   >   <=  >=       comparison
JOY(p)                       joystick state for player p (1 or 2)
RND(n)                       random integer 0..n-1
ABS(n)                       absolute value
TILEAT(x, y)                 read fix-layer tile word at (x,y)
```

### Joystick bits (from `JOY(p)`)

| Constant | Bit | Direction/Button |
|----------|-----|-----------------|
| — | 0x01 | Up |
| — | 0x02 | Down |
| — | 0x04 | Left |
| — | 0x08 | Right |
| — | 0x10 | A |
| — | 0x20 | B |
| — | 0x40 | C |
| — | 0x80 | D |

---

## Sprite Tiles

Each program defines its own 16×16 sprite tiles using `TILEDEF` and `TILEROW`. Tiles are compile-time data — they are baked into the C ROM at build time and need no 68K code to set up.

```basic
10 TILEDEF 1
20 TILEROW "0000011111100000"   ' row 0  — top of sprite
30 TILEROW "0001111111111000"   ' row 1
40 TILEROW "0011111111111100"   ' row 2
50 TILEROW "0111112111121110"   ' row 3  — eyes (colour 2)
60 TILEROW "0111111111111110"   ' row 4
70 TILEROW "0111111111111110"   ' row 5
80 TILEROW "0111122222211110"   ' row 6  — mouth
90 TILEROW "0011111111111100"   ' row 7
100 TILEROW "0001111111111000"  ' row 8
110 TILEROW "0000011111100000"  ' row 9
120 TILEROW "0000001111000000"  ' row 10
130 TILEROW "0000001111000000"  ' row 11
140 TILEROW "0000001111000000"  ' row 12
150 TILEROW "0000001111000000"  ' row 13
160 TILEROW "0000000110000000"  ' row 14
170 TILEROW "0000000110000000"  ' row 15
180 SPRITE 0, 100, 100, 1, 1   ' use tile 1, palette 1
```

- Each `TILEROW` string is exactly 16 hex characters: one palette index (0–F) per pixel
- `0` is transparent; indices 1–F map to the palette set by `PALETTE`
- Define up to 255 tiles (indices 1–255); tile 0 is always transparent
- `TILEDEF`/`TILEROW` emit no runtime code — they only affect the C ROM built into the ZIP

---

## Music and Sound

### Per-program melodies

Each BASIC program can define its own background music using `NOTE` statements. Notes are compile-time data — they are assembled into the Z80 ROM at build time and play without any 68K involvement.

```basic
10 REM  period_lo, period_hi, duration_ticks
20 NOTE 0xA9, 0x00, 24   ' Gb5 eighth note
30 NOTE 0x96, 0x00, 24   ' Ab5 eighth note
40 NOTE 0xA9, 0x00, 48   ' Gb5 quarter note
50 NOTE 0xFF, 0xFF, 0xFF  ' loop back to start
60 MUSIC                  ' start playing
...
200 MUSIC OFF             ' stop
```

**Duration ticks** run at ~147 Hz (Timer B, N=246):
- `24` = eighth note at ~184 BPM
- `48` = quarter note at ~184 BPM
- `0` = play for 1 tick then advance immediately

**SSG period** = 125000 / freq_hz (SSG clock 2 MHz):

| Note | Freq (Hz) | period_lo | period_hi |
|------|-----------|-----------|-----------|
| Gb5 | 740 | `0xA9` | `0x00` |
| Ab5 | 831 | `0x96` | `0x00` |
| Bb5 | 932 | `0x85` | `0x00` |
| Eb5 | 622 | `0xC9` | `0x00` |
| Db5 | 554 | `0xE2` | `0x00` |
| Bb4 | 466 | `0x0C` | `0x01` |
| Ab4 | 415 | `0x2D` | `0x01` |
| Gb4 | 370 | `0x52` | `0x01` |
| Rest | — | `0x00` | `0x00` |

### Built-in sound commands

| Command | Effect |
|---------|--------|
| `SOUND 4` | Play built-in melody |
| `SOUND 5` / `MUSIC OFF` | Stop music |
| `MUSIC` | Play the program's user-defined melody |

---

## C programs

You can also write programs directly in C, skipping the BASIC compiler:

```c
#include "runtime.h"

int main(void) {
    ng_init();
    ng_print(1, 1, 0, "Hello, Neo Geo!");
    for (;;) ng_wait_vblank();
    return 0;
}
```

```bash
make PROGRAM=examples/hello_c.c run
```

The full runtime API is documented in `lib/runtime.h`.

---

## Build pipeline

```
program.bas
    │
    ▼  scripts/ngbasic.py  →  build/melody.bin (NOTE data)
    │                     →  build/tiles.bin  (TILEDEF data)
build/<game>.c
    │
    ▼  m68k-elf-gcc
build/<game>.elf
    │
    ▼  tools/rom_builder.py  (patches melody.bin into M ROM at $0800,
    │                         encodes tiles.bin into C ROM)
roms/<game>.zip   +   hash/neogeo.xml
```

### ROM layout

| File | Role | Size |
|------|------|------|
| `xxx-p1.p1` | 68K code and data (P ROM) | 512 KB |
| `xxx-s1.s1` | Fix layer 8×8 tiles (S ROM) | 128 KB |
| `xxx-m1.m1` | Z80 sound driver (M ROM) | 64 KB |
| `xxx-c1.c1` | Sprite bitplanes 0+1 | 512 KB |
| `xxx-c2.c2` | Sprite bitplanes 2+3 | 512 KB |

---

## Hardware notes

`NEO_GEO_DEV_NOTES.md` documents hard-won lessons about Neo Geo hardware quirks encountered during development — Z80 RAM layout, YM2610 timer initialisation, z80asm assembler bugs, and more.
