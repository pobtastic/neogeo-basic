#!/usr/bin/env python3
"""
rom_builder.py - Package build artefacts into a MAME-compatible Neo Geo ROM zip.

Usage:
    python3 tools/rom_builder.py <gamename> <elf_binary>

Outputs:
    roms/<gamename>.zip          - cartridge ROMs for MAME
    hash/neogeo.xml              - MAME software-list entry (CRCs computed fresh)
"""

import sys
import os
import struct
import zipfile
import zlib
import hashlib
import subprocess
from pathlib import Path


# ---------------------------------------------------------------------------
# 8x8 monochrome font - printable ASCII 0x20 - 0x7E (space through ~)
# Each character is 8 bytes: one byte per row, MSB = left pixel.
# Based on the classic IBM PC VGA 8x8 ROM font (public domain).
# ---------------------------------------------------------------------------
FONT_DATA = [
    # 0x20 space
    [0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00],
    # 0x21 !
    [0x18, 0x3C, 0x3C, 0x18, 0x18, 0x00, 0x18, 0x00],
    # 0x22 "
    [0x6C, 0x6C, 0x48, 0x00, 0x00, 0x00, 0x00, 0x00],
    # 0x23 #
    [0x6C, 0x6C, 0xFE, 0x6C, 0xFE, 0x6C, 0x6C, 0x00],
    # 0x24 $
    [0x18, 0x7E, 0xC0, 0x7C, 0x06, 0xFC, 0x18, 0x00],
    # 0x25 %
    [0x00, 0xC6, 0xCC, 0x18, 0x30, 0x66, 0xC6, 0x00],
    # 0x26 &
    [0x38, 0x6C, 0x38, 0x76, 0xDC, 0xCC, 0x76, 0x00],
    # 0x27 '
    [0x18, 0x18, 0x30, 0x00, 0x00, 0x00, 0x00, 0x00],
    # 0x28 (
    [0x0C, 0x18, 0x30, 0x30, 0x30, 0x18, 0x0C, 0x00],
    # 0x29 )
    [0x30, 0x18, 0x0C, 0x0C, 0x0C, 0x18, 0x30, 0x00],
    # 0x2A *
    [0x00, 0x66, 0x3C, 0xFF, 0x3C, 0x66, 0x00, 0x00],
    # 0x2B +
    [0x00, 0x18, 0x18, 0x7E, 0x18, 0x18, 0x00, 0x00],
    # 0x2C ,
    [0x00, 0x00, 0x00, 0x00, 0x18, 0x18, 0x30, 0x00],
    # 0x2D -
    [0x00, 0x00, 0x00, 0x7E, 0x00, 0x00, 0x00, 0x00],
    # 0x2E .
    [0x00, 0x00, 0x00, 0x00, 0x00, 0x18, 0x18, 0x00],
    # 0x2F /
    [0x06, 0x0C, 0x18, 0x30, 0x60, 0xC0, 0x80, 0x00],
    # 0x30 0
    [0x7C, 0xC6, 0xCE, 0xDE, 0xF6, 0xE6, 0x7C, 0x00],
    # 0x31 1
    [0x18, 0x38, 0x18, 0x18, 0x18, 0x18, 0x7E, 0x00],
    # 0x32 2
    [0x7C, 0xC6, 0x06, 0x1C, 0x30, 0x66, 0xFE, 0x00],
    # 0x33 3
    [0x7C, 0xC6, 0x06, 0x3C, 0x06, 0xC6, 0x7C, 0x00],
    # 0x34 4
    [0x1C, 0x3C, 0x6C, 0xCC, 0xFE, 0x0C, 0x1E, 0x00],
    # 0x35 5
    [0xFE, 0xC0, 0xC0, 0xFC, 0x06, 0xC6, 0x7C, 0x00],
    # 0x36 6
    [0x38, 0x60, 0xC0, 0xFC, 0xC6, 0xC6, 0x7C, 0x00],
    # 0x37 7
    [0xFE, 0xC6, 0x0C, 0x18, 0x30, 0x30, 0x30, 0x00],
    # 0x38 8
    [0x7C, 0xC6, 0xC6, 0x7C, 0xC6, 0xC6, 0x7C, 0x00],
    # 0x39 9
    [0x7C, 0xC6, 0xC6, 0x7E, 0x06, 0x0C, 0x78, 0x00],
    # 0x3A :
    [0x00, 0x18, 0x18, 0x00, 0x18, 0x18, 0x00, 0x00],
    # 0x3B ;
    [0x00, 0x18, 0x18, 0x00, 0x18, 0x18, 0x30, 0x00],
    # 0x3C <
    [0x0C, 0x18, 0x30, 0x60, 0x30, 0x18, 0x0C, 0x00],
    # 0x3D =
    [0x00, 0x00, 0x7E, 0x00, 0x7E, 0x00, 0x00, 0x00],
    # 0x3E >
    [0x60, 0x30, 0x18, 0x0C, 0x18, 0x30, 0x60, 0x00],
    # 0x3F ?
    [0x7C, 0xC6, 0x0C, 0x18, 0x18, 0x00, 0x18, 0x00],
    # 0x40 @
    [0x7C, 0xC6, 0xDE, 0xDE, 0xDE, 0xC0, 0x78, 0x00],
    # 0x41 A
    [0x38, 0x6C, 0xC6, 0xFE, 0xC6, 0xC6, 0xC6, 0x00],
    # 0x42 B
    [0xFC, 0x66, 0x66, 0x7C, 0x66, 0x66, 0xFC, 0x00],
    # 0x43 C
    [0x3C, 0x66, 0xC0, 0xC0, 0xC0, 0x66, 0x3C, 0x00],
    # 0x44 D
    [0xF8, 0x6C, 0x66, 0x66, 0x66, 0x6C, 0xF8, 0x00],
    # 0x45 E
    [0xFE, 0x62, 0x68, 0x78, 0x68, 0x62, 0xFE, 0x00],
    # 0x46 F
    [0xFE, 0x62, 0x68, 0x78, 0x68, 0x60, 0xF0, 0x00],
    # 0x47 G
    [0x3C, 0x66, 0xC0, 0xC0, 0xCE, 0x66, 0x3E, 0x00],
    # 0x48 H
    [0xC6, 0xC6, 0xC6, 0xFE, 0xC6, 0xC6, 0xC6, 0x00],
    # 0x49 I
    [0x3C, 0x18, 0x18, 0x18, 0x18, 0x18, 0x3C, 0x00],
    # 0x4A J
    [0x1E, 0x0C, 0x0C, 0x0C, 0xCC, 0xCC, 0x78, 0x00],
    # 0x4B K
    [0xE6, 0x66, 0x6C, 0x78, 0x6C, 0x66, 0xE6, 0x00],
    # 0x4C L
    [0xF0, 0x60, 0x60, 0x60, 0x62, 0x66, 0xFE, 0x00],
    # 0x4D M
    [0xC6, 0xEE, 0xFE, 0xFE, 0xD6, 0xC6, 0xC6, 0x00],
    # 0x4E N
    [0xC6, 0xE6, 0xF6, 0xDE, 0xCE, 0xC6, 0xC6, 0x00],
    # 0x4F O
    [0x38, 0x6C, 0xC6, 0xC6, 0xC6, 0x6C, 0x38, 0x00],
    # 0x50 P
    [0xFC, 0x66, 0x66, 0x7C, 0x60, 0x60, 0xF0, 0x00],
    # 0x51 Q
    [0x78, 0xCC, 0xCC, 0xCC, 0xDC, 0x78, 0x1C, 0x00],
    # 0x52 R
    [0xFC, 0x66, 0x66, 0x7C, 0x6C, 0x66, 0xE6, 0x00],
    # 0x53 S
    [0x78, 0xCC, 0xE0, 0x70, 0x1C, 0xCC, 0x78, 0x00],
    # 0x54 T
    [0x7E, 0x7E, 0x5A, 0x18, 0x18, 0x18, 0x3C, 0x00],
    # 0x55 U
    [0xC6, 0xC6, 0xC6, 0xC6, 0xC6, 0xC6, 0x7C, 0x00],
    # 0x56 V
    [0xC6, 0xC6, 0xC6, 0xC6, 0xC6, 0x6C, 0x38, 0x00],
    # 0x57 W
    [0xC6, 0xC6, 0xC6, 0xD6, 0xFE, 0xEE, 0xC6, 0x00],
    # 0x58 X
    [0xC6, 0xC6, 0x6C, 0x38, 0x6C, 0xC6, 0xC6, 0x00],
    # 0x59 Y
    [0x66, 0x66, 0x66, 0x3C, 0x18, 0x18, 0x3C, 0x00],
    # 0x5A Z
    [0xFE, 0xC6, 0x8C, 0x18, 0x32, 0x66, 0xFE, 0x00],
    # 0x5B [
    [0x3C, 0x30, 0x30, 0x30, 0x30, 0x30, 0x3C, 0x00],
    # 0x5C backslash
    [0xC0, 0x60, 0x30, 0x18, 0x0C, 0x06, 0x02, 0x00],
    # 0x5D ]
    [0x3C, 0x0C, 0x0C, 0x0C, 0x0C, 0x0C, 0x3C, 0x00],
    # 0x5E ^
    [0x10, 0x38, 0x6C, 0xC6, 0x00, 0x00, 0x00, 0x00],
    # 0x5F _
    [0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0xFF],
    # 0x60 `
    [0x30, 0x18, 0x0C, 0x00, 0x00, 0x00, 0x00, 0x00],
    # 0x61 a
    [0x00, 0x00, 0x78, 0x0C, 0x7C, 0xCC, 0x76, 0x00],
    # 0x62 b
    [0xE0, 0x60, 0x60, 0x7C, 0x66, 0x66, 0xDC, 0x00],
    # 0x63 c
    [0x00, 0x00, 0x78, 0xCC, 0xC0, 0xCC, 0x78, 0x00],
    # 0x64 d
    [0x1C, 0x0C, 0x0C, 0x7C, 0xCC, 0xCC, 0x76, 0x00],
    # 0x65 e
    [0x00, 0x00, 0x78, 0xCC, 0xFC, 0xC0, 0x78, 0x00],
    # 0x66 f
    [0x38, 0x6C, 0x60, 0xF0, 0x60, 0x60, 0xF0, 0x00],
    # 0x67 g
    [0x00, 0x00, 0x76, 0xCC, 0xCC, 0x7C, 0x0C, 0xF8],
    # 0x68 h
    [0xE0, 0x60, 0x6C, 0x76, 0x66, 0x66, 0xE6, 0x00],
    # 0x69 i
    [0x18, 0x00, 0x38, 0x18, 0x18, 0x18, 0x3C, 0x00],
    # 0x6A j
    [0x06, 0x00, 0x06, 0x06, 0x06, 0x66, 0x66, 0x3C],
    # 0x6B k
    [0xE0, 0x60, 0x66, 0x6C, 0x78, 0x6C, 0xE6, 0x00],
    # 0x6C l
    [0x38, 0x18, 0x18, 0x18, 0x18, 0x18, 0x3C, 0x00],
    # 0x6D m
    [0x00, 0x00, 0xCC, 0xFE, 0xFE, 0xD6, 0xC6, 0x00],
    # 0x6E n
    [0x00, 0x00, 0xF8, 0xCC, 0xCC, 0xCC, 0xCC, 0x00],
    # 0x6F o
    [0x00, 0x00, 0x78, 0xCC, 0xCC, 0xCC, 0x78, 0x00],
    # 0x70 p
    [0x00, 0x00, 0xDC, 0x66, 0x66, 0x7C, 0x60, 0xF0],
    # 0x71 q
    [0x00, 0x00, 0x76, 0xCC, 0xCC, 0x7C, 0x0C, 0x1E],
    # 0x72 r
    [0x00, 0x00, 0xDC, 0x76, 0x66, 0x60, 0xF0, 0x00],
    # 0x73 s
    [0x00, 0x00, 0x7C, 0xC0, 0x78, 0x0C, 0xF8, 0x00],
    # 0x74 t
    [0x10, 0x30, 0x7C, 0x30, 0x30, 0x34, 0x18, 0x00],
    # 0x75 u
    [0x00, 0x00, 0xCC, 0xCC, 0xCC, 0xCC, 0x76, 0x00],
    # 0x76 v
    [0x00, 0x00, 0xC6, 0xC6, 0xC6, 0x6C, 0x38, 0x00],
    # 0x77 w
    [0x00, 0x00, 0xC6, 0xD6, 0xFE, 0xFE, 0x6C, 0x00],
    # 0x78 x
    [0x00, 0x00, 0xC6, 0x6C, 0x38, 0x6C, 0xC6, 0x00],
    # 0x79 y
    [0x00, 0x00, 0xCC, 0xCC, 0xCC, 0x7C, 0x0C, 0xF8],
    # 0x7A z
    [0x00, 0x00, 0xFC, 0x98, 0x30, 0x64, 0xFC, 0x00],
    # 0x7B {
    [0x1C, 0x30, 0x30, 0xE0, 0x30, 0x30, 0x1C, 0x00],
    # 0x7C |
    [0x18, 0x18, 0x18, 0x00, 0x18, 0x18, 0x18, 0x00],
    # 0x7D }
    [0xE0, 0x30, 0x30, 0x1C, 0x30, 0x30, 0xE0, 0x00],
    # 0x7E ~
    [0x76, 0xDC, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00],
]


def char_to_tile(rows):
    """
    Convert 8 pixel rows (each an 8-bit value, MSB = left pixel) into a
    32-byte Neo Geo S ROM tile.

    The Neo Geo S ROM format uses nibble-packed pixels with column group
    ordering (4,5),(6,7),(0,1),(2,3) — matching ngdevkit's encode_srom_tile.
    Each byte: high nibble = right pixel of pair, low nibble = left pixel.
    """
    # Expand 1bpp rows to 64-byte pixel array (palette index per pixel)
    pixels = bytearray(64)
    for y, row in enumerate(rows):
        for x in range(8):
            pixels[y * 8 + x] = 1 if (row >> (7 - x)) & 1 else 0

    # Pack into S ROM format
    tile = bytearray(32)
    i = 0
    for xa, xb in ((4, 5), (6, 7), (0, 1), (2, 3)):
        for y in range(8):
            pixel_a = pixels[y * 8 + xa]
            pixel_b = pixels[y * 8 + xb] << 4
            tile[i] = pixel_b | pixel_a
            i += 1
    return tile


def build_srom():
    """Build a 128 KB S ROM containing the 8x8 ASCII font.

    Tile 0x00-0x1F: blank (32 tiles before space)
    Tile 0x01:      solid fill (all pixels = palette index 1) for background
    Tile 0x20-0x7E: printable ASCII (95 tiles)
    Remainder:      blank, padded to 128 KB
    """
    SROM_SIZE  = 128 * 1024  # 131072 bytes
    TILE_BYTES = 32
    NUM_TILES  = SROM_SIZE // TILE_BYTES  # 4096

    srom = bytearray(SROM_SIZE)

    blank_tile = bytes(TILE_BYTES)

    # tiles 0x00..0x1F  — blank
    for i in range(0x20):
        srom[i * TILE_BYTES : (i + 1) * TILE_BYTES] = blank_tile

    # Tile 0x01: solid fill — all pixels = palette index 1
    # S ROM nibble-packed format: each byte encodes two pixels (high=right, low=left)
    # Column group ordering: (4,5),(6,7),(0,1),(2,3) — both pixels = 1 → 0x11
    solid_tile = bytes([0x11] * TILE_BYTES)
    srom[1 * TILE_BYTES : 2 * TILE_BYTES] = solid_tile

    # tiles 0x20..0x7E  — font data (FONT_DATA[0] = space = 0x20)
    for char_code in range(0x20, 0x7F):
        idx      = char_code - 0x20
        tile_off = char_code * TILE_BYTES
        tile     = char_to_tile(FONT_DATA[idx])
        srom[tile_off : tile_off + TILE_BYTES] = tile

    # tiles 0x7F..4095 — already zero from bytearray initialisation

    return bytes(srom)


def encode_crom_tile(pixels):
    """
    Encode a 16x16 sprite tile (256 bytes, one palette index per pixel)
    into C1 and C2 ROM data (64 bytes each).

    The 16x16 tile is split into four 8x8 blocks processed in order:
    top-right (offset 8), bottom-right (136), top-left (0), bottom-left (128).
    Each row is encoded as 4 bitplanes: planes 0+1 → c1, planes 2+3 → c2.
    Pixel bit x of each bitplane byte corresponds to column x within the block.
    """
    c1 = bytearray(64)
    c2 = bytearray(64)
    pos = 0
    for block_start in (8, 136, 0, 128):
        tile_offset = block_start
        for y in range(8):
            bp0 = bp1 = bp2 = bp3 = 0
            for x in range(8):
                col = pixels[tile_offset + x]
                bp0 |= ((col >> 0) & 1) << x
                bp1 |= ((col >> 1) & 1) << x
                bp2 |= ((col >> 2) & 1) << x
                bp3 |= ((col >> 3) & 1) << x
            c1[pos]     = bp0
            c1[pos + 1] = bp1
            c2[pos]     = bp2
            c2[pos + 1] = bp3
            pos += 2
            tile_offset += 16
    return bytes(c1), bytes(c2)


# ---------------------------------------------------------------------------
# Sprite tile definitions (16x16, palette indices 0=transparent 1=white 2=grey)
# ---------------------------------------------------------------------------

# Tile 1: smiley face
_SMILEY = [
    0,0,0,0,1,1,1,1,1,1,1,1,0,0,0,0,
    0,0,1,1,1,1,1,1,1,1,1,1,1,1,0,0,
    0,1,1,1,1,1,1,1,1,1,1,1,1,1,1,0,
    1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,
    1,1,1,2,2,1,1,1,1,1,2,2,1,1,1,1,
    1,1,1,2,2,1,1,1,1,1,2,2,1,1,1,1,
    1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,
    1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,
    1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,
    1,1,2,1,1,1,1,1,1,1,1,1,1,2,1,1,
    1,1,1,2,1,1,1,1,1,1,1,1,2,1,1,1,
    1,1,1,1,2,2,2,2,2,2,2,2,1,1,1,1,
    1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,
    0,1,1,1,1,1,1,1,1,1,1,1,1,1,1,0,
    0,0,1,1,1,1,1,1,1,1,1,1,1,1,0,0,
    0,0,0,0,1,1,1,1,1,1,1,1,0,0,0,0,
]

# Tile 2: solid block (useful for testing)
_BLOCK = [
    0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
    0,1,1,1,1,1,1,1,1,1,1,1,1,1,1,0,
    0,1,2,2,2,2,2,2,2,2,2,2,2,2,1,0,
    0,1,2,1,1,1,1,1,1,1,1,1,1,2,1,0,
    0,1,2,1,1,1,1,1,1,1,1,1,1,2,1,0,
    0,1,2,1,1,1,1,1,1,1,1,1,1,2,1,0,
    0,1,2,1,1,1,1,1,1,1,1,1,1,2,1,0,
    0,1,2,1,1,1,1,1,1,1,1,1,1,2,1,0,
    0,1,2,1,1,1,1,1,1,1,1,1,1,2,1,0,
    0,1,2,1,1,1,1,1,1,1,1,1,1,2,1,0,
    0,1,2,1,1,1,1,1,1,1,1,1,1,2,1,0,
    0,1,2,1,1,1,1,1,1,1,1,1,1,2,1,0,
    0,1,2,2,2,2,2,2,2,2,2,2,2,2,1,0,
    0,1,1,1,1,1,1,1,1,1,1,1,1,1,1,0,
    0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
    0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,
]


def build_crom():
    """Build C1 and C2 ROMs with sprite tile graphics.

    Default tiles (smiley, block) are included at indices 1 and 2.
    Program-defined tiles from build/tiles.bin are overlaid on top —
    each record is a big-endian uint16 tile index followed by 256 bytes
    of palette indices (one per pixel, 4bpp, 16x16 row-major).
    """
    c1 = bytearray(512 * 1024)
    c2 = bytearray(512 * 1024)

    # Tile 0: fully transparent (already zero)

    # Tile 1: smiley face
    t1c1, t1c2 = encode_crom_tile(_SMILEY)
    c1[64:128] = t1c1
    c2[64:128] = t1c2

    # Tile 2: framed block
    t2c1, t2c2 = encode_crom_tile(_BLOCK)
    c1[128:192] = t2c1
    c2[128:192] = t2c2

    # Program-defined tiles (from TILEDEF/TILEROW in BASIC source)
    tiles_file = Path(__file__).parent.parent / 'build' / 'tiles.bin'
    if tiles_file.exists():
        data = tiles_file.read_bytes()
        offset = 0
        while offset + 258 <= len(data):
            tile_num = (data[offset] << 8) | data[offset + 1]
            pixels = list(data[offset + 2:offset + 258])
            tc1, tc2 = encode_crom_tile(pixels)
            pos = tile_num * 64
            c1[pos:pos + 64] = tc1
            c2[pos:pos + 64] = tc2
            offset += 258

    return bytes(c1), bytes(c2)


def build_mrom():
    """Build Z80 M ROM from sound.asm if present, else use a silent stub."""
    rom = bytearray(64 * 1024)
    asm_src = Path(__file__).parent.parent / 'lib' / 'sound.asm'
    bin_out = Path(__file__).parent.parent / 'build' / 'sound.bin'
    if asm_src.exists():
        import subprocess
        result = subprocess.run(
            ['z80asm', '-o', str(bin_out), str(asm_src)],
            capture_output=True, text=True)
        if result.returncode != 0:
            print(f'Warning: z80asm failed:\n{result.stderr}', file=sys.stderr)
        elif bin_out.exists():
            data = bin_out.read_bytes()
            rom[:len(data)] = data
            # Patch user melody at $0800 from build/melody.bin if present
            melody_file = Path(__file__).parent.parent / 'build' / 'melody.bin'
            if melody_file.exists():
                melody = melody_file.read_bytes()
                rom[0x800:0x800 + min(len(melody), 2048)] = melody[:2048]
            return bytes(rom)
    # Silent stub: DI ; JR -2
    rom[0] = 0xF3
    rom[1] = 0x18
    rom[2] = 0xFE
    return bytes(rom)


def word_swap(data):
    """Byte-swap every 16-bit word.

    Neo Geo P ROMs are stored word-swapped in the MAME softlist
    (loadflag="load16_word_swap").  The ELF binary has bytes in the
    correct CPU order; we swap pairs so MAME un-swaps them on load.
    """
    arr = bytearray(len(data))
    for i in range(0, len(data), 2):
        arr[i]     = data[i + 1]
        arr[i + 1] = data[i]
    return bytes(arr)


def crc32(data):
    return '%08x' % (zlib.crc32(data) & 0xFFFFFFFF)


def sha1(data):
    return hashlib.sha1(data).hexdigest()


def pad_to(data, size):
    if len(data) < size:
        return data + bytes(size - len(data))
    return data[:size]


def elf_to_binary(elf_path):
    """Use m68k-elf-objcopy to extract a raw binary from the ELF."""
    out = elf_path.with_suffix('.bin')
    subprocess.run(
        ['m68k-elf-objcopy', '-O', 'binary', str(elf_path), str(out)],
        check=True
    )
    data = out.read_bytes()
    out.unlink()
    return data


def build_xml(name, roms):
    """Generate a minimal MAME software-list XML entry."""
    lines = [
        '<?xml version="1.0"?>',
        '<!DOCTYPE softwarelist SYSTEM "softwarelist.dtd">',
        f'<softwarelist name="neogeo" description="SNK Neo-Geo cartridges">',
        f'',
        f'\t<software name="{name}">',
        f'\t\t<description>Neo Geo BASIC</description>',
        f'\t\t<year>2026</year>',
        f'\t\t<publisher>homebrew</publisher>',
        f'\t\t<part name="cart" interface="neo_cart">',
    ]

    # maincpu (P ROM) — word-swapped
    p = roms['p1']
    lines += [
        f'\t\t\t<dataarea name="maincpu" width="16" endianness="big" size="0x{len(p):X}">',
        f'\t\t\t\t<rom loadflag="load16_word_swap" name="{name}_p1.rom" '
        f'offset="0x000000" size="0x{len(p):X}" '
        f'crc="{crc32(p)}" sha1="{sha1(p)}" />',
        f'\t\t\t</dataarea>',
    ]

    # fixed (S ROM)
    # dataarea size must be 0x40000 (256KB declared region) even if ROM is 128KB
    s = roms['s1']
    lines += [
        f'\t\t\t<dataarea name="fixed" size="0x040000">',
        f'\t\t\t\t<rom name="{name}_s1.rom" '
        f'offset="0x000000" size="0x{len(s):X}" '
        f'crc="{crc32(s)}" sha1="{sha1(s)}" />',
        f'\t\t\t</dataarea>',
    ]

    # audiocpu (M ROM / Z80)
    m = roms['m1']
    lines += [
        f'\t\t\t<dataarea name="audiocpu" size="0x{len(m):X}">',
        f'\t\t\t\t<rom name="{name}_m1.rom" '
        f'offset="0x000000" size="0x{len(m):X}" '
        f'crc="{crc32(m)}" sha1="{sha1(m)}" />',
        f'\t\t\t</dataarea>',
    ]

    # sprites (C1 + C2 interleaved, load16_byte)
    c1 = roms['c1']
    c2 = roms['c2']
    combined = len(c1) + len(c2)
    lines += [
        f'\t\t\t<dataarea name="sprites" size="0x{combined:X}">',
        f'\t\t\t\t<rom loadflag="load16_byte" name="{name}_c1.rom" '
        f'offset="0x000000" size="0x{len(c1):X}" '
        f'crc="{crc32(c1)}" sha1="{sha1(c1)}" />',
        f'\t\t\t\t<rom loadflag="load16_byte" name="{name}_c2.rom" '
        f'offset="0x000001" size="0x{len(c2):X}" '
        f'crc="{crc32(c2)}" sha1="{sha1(c2)}" />',
        f'\t\t\t</dataarea>',
    ]

    lines += [
        f'\t\t</part>',
        f'\t</software>',
        f'',
        f'</softwarelist>',
        f'',
    ]
    return '\n'.join(lines)


def main():
    if len(sys.argv) != 3:
        print(f'Usage: {sys.argv[0]} <gamename> <elf_file>', file=sys.stderr)
        sys.exit(1)

    game  = sys.argv[1]
    elf   = Path(sys.argv[2])
    root  = Path(__file__).parent.parent
    roms_dir = root / 'roms'
    hash_dir = root / 'hash'

    roms_dir.mkdir(exist_ok=True)
    hash_dir.mkdir(exist_ok=True)

    print('Building P ROM from ELF...')
    raw_binary = elf_to_binary(elf)
    p_rom  = word_swap(pad_to(raw_binary, 512 * 1024))

    print('Building S ROM (font)...')
    s_rom  = build_srom()

    print('Building M ROM (Z80 stub)...')
    m_rom  = build_mrom()

    print('Building C ROMs (sprite tiles)...')
    c1_rom, c2_rom = build_crom()

    roms = {
        'p1': p_rom,
        's1': s_rom,
        'm1': m_rom,
        'c1': c1_rom,
        'c2': c2_rom,
    }

    zip_path = roms_dir / f'{game}.zip'
    print(f'Writing {zip_path}...')
    with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f'{game}_p1.rom', p_rom)
        zf.writestr(f'{game}_s1.rom', s_rom)
        zf.writestr(f'{game}_m1.rom', m_rom)
        zf.writestr(f'{game}_c1.rom', c1_rom)
        zf.writestr(f'{game}_c2.rom', c2_rom)

    xml_path = hash_dir / 'neogeo.xml'
    print(f'Writing {xml_path}...')
    xml_path.write_text(build_xml(game, roms))

    print('Done.')
    print(f'  ROM zip : {zip_path}')
    print(f'  Softlist: {xml_path}')


if __name__ == '__main__':
    main()
