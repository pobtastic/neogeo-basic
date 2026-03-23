#!/usr/bin/env python3
"""
ngbasic.py — BASIC to C compiler for Neo Geo

Usage:
    python3 scripts/ngbasic.py program.bas > build/program.c

Supported statements:
    LET var = expr          variable assignment (LET is optional)
    PRINT x, y, "text"     print string at fix-layer position (palette 0)
    PRINT x, y, "text", p  print with palette index p
    CLS                     clear fix layer
    WAIT                    wait for next VBlank
    GOTO n                  jump to line n
    GOSUB n                 call subroutine at line n
    RETURN                  return from subroutine
    IF expr THEN ...        conditional (GOTO / GOSUB / inline statement)
    FOR var = s TO e        counted loop
    FOR var = s TO e STEP k counted loop with step
    NEXT var                end of FOR loop
    SPRITE n,x,y,tile,pal  set sprite position and tile
    HIDE n                  hide sprite n
    MOVE n, x, y            move sprite n
    PALETTE pal, idx, color set palette entry
    END                     halt program
    REM ...                 comment
    NOTE lo, hi, dur        define a melody note (compile-time; period_lo, period_hi, duration_ticks)
    MUSIC                   start playing the user-defined melody (from NOTE statements)
    MUSIC OFF               stop music
    BGCOLOR color           set hardware screen background colour ($401FFE)
    TILEDEF n               begin defining sprite tile n (16x16, 4bpp)
    TILEROW "0123456789AB"  one row of 16 hex digits (palette index per pixel); 16 rows complete a tile

Expressions:
    +  -  *  /  MOD  AND  OR  NOT
    =  <>  <  >  <=  >=
    JOY(p)   read joystick for player p (1 or 2)
    RND(n)   random integer 0..n-1
    ABS(n)   absolute value
"""

import sys
import re
import struct
from collections import OrderedDict


# ── Tokenizer ─────────────────────────────────────────────────────────────────

def tokenize(src):
    """Split a source line into a list of string tokens."""
    tokens = []
    i = 0
    while i < len(src):
        c = src[i]

        if c.isspace():
            i += 1

        elif c == '"':
            j = i + 1
            while j < len(src) and src[j] != '"':
                j += 1
            tokens.append(src[i:j + 1])
            i = j + 1

        elif c.isdigit():
            j = i
            if src[i:i + 2].lower() == '0x':
                j = i + 2
                while j < len(src) and src[j] in '0123456789abcdefABCDEF':
                    j += 1
            else:
                while j < len(src) and src[j].isdigit():
                    j += 1
                if j < len(src) and src[j] in 'hH':   # NNh hex suffix
                    j += 1
            tokens.append(src[i:j])
            i = j

        elif c.isalpha() or c == '_':
            j = i
            while j < len(src) and (src[j].isalnum() or src[j] == '_'):
                j += 1
            tokens.append(src[i:j])
            i = j

        elif src[i:i + 2] in ('<>', '<=', '>='):
            tokens.append(src[i:i + 2])
            i += 2

        else:
            tokens.append(c)
            i += 1

    return tokens


# ── Expression Parser ─────────────────────────────────────────────────────────

class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def consume(self):
        t = self.tokens[self.pos]
        self.pos += 1
        return t

    def expect(self, val):
        t = self.consume()
        if t.upper() != val.upper():
            raise SyntaxError(f'Expected {val!r}, got {t!r}')
        return t

    def expr(self):
        return self.comparison()

    def comparison(self):
        lhs = self.additive()
        op = self.peek()
        if op in ('=', '<>', '<', '>', '<=', '>='):
            self.consume()
            rhs = self.additive()
            c_op = {'=': '==', '<>': '!='}.get(op, op)
            return f'({lhs} {c_op} {rhs})'
        return lhs

    def additive(self):
        lhs = self.multiplicative()
        while self.peek() in ('+', '-'):
            op = self.consume()
            rhs = self.multiplicative()
            lhs = f'({lhs} {op} {rhs})'
        return lhs

    def multiplicative(self):
        lhs = self.unary()
        while self.peek() and self.peek().upper() in ('*', '/', 'MOD', 'AND', 'OR'):
            op = self.consume().upper()
            rhs = self.unary()
            c_op = {'MOD': '%', 'AND': '&', 'OR': '|'}.get(op, op)
            lhs = f'({lhs} {c_op} {rhs})'
        return lhs

    def unary(self):
        if self.peek() == '-':
            self.consume()
            return f'(-{self.primary()})'
        if self.peek() and self.peek().upper() == 'NOT':
            self.consume()
            return f'(!{self.primary()})'
        return self.primary()

    def primary(self):
        t = self.peek()
        if t is None:
            return '0'

        if t == '(':
            self.consume()
            e = self.expr()
            if self.peek() == ')':
                self.consume()
            return e

        if t.upper() == 'JOY':
            self.consume()
            self.expect('(')
            arg = self.expr()
            if self.peek() == ')':
                self.consume()
            return f'ng_joy({arg})'

        if t.upper() == 'RND':
            self.consume()
            self.expect('(')
            arg = self.expr()
            if self.peek() == ')':
                self.consume()
            return f'__rnd_next({arg})'

        if t.upper() == 'ABS':
            self.consume()
            self.expect('(')
            arg = self.expr()
            if self.peek() == ')':
                self.consume()
            return f'(({arg}) < 0 ? -({arg}) : ({arg}))'

        if t.upper() == 'TILEAT':
            self.consume()
            self.expect('(')
            x = self.expr()
            if self.peek() == ',':
                self.consume()
            y = self.expr()
            if self.peek() == ')':
                self.consume()
            return f'(int16_t)ng_tile_get({x}, {y})'

        # hex NNh suffix
        if re.match(r'^[0-9a-fA-F]+[hH]$', t):
            self.consume()
            return f'0x{t[:-1]}'

        if t[0].isdigit():
            self.consume()
            return t

        if t.startswith('"'):
            self.consume()
            return t

        # identifier (variable or bare keyword used as value)
        self.consume()
        return t.lower()


def parse_args(tokens):
    """Split a token list on commas and parse each segment as an expression."""
    args = []
    current = []
    depth = 0
    for t in tokens:
        if t == ',' and depth == 0:
            if current:
                args.append(Parser(current).expr())
                current = []
        else:
            if t == '(':
                depth += 1
            elif t == ')':
                depth -= 1
            current.append(t)
    if current:
        args.append(Parser(current).expr())
    return args


# ── Compiler ──────────────────────────────────────────────────────────────────

class Compiler:
    def __init__(self, source_lines):
        self.source_lines = source_lines
        self.parsed = OrderedDict()   # linenum (int) -> token list
        self.variables = set()        # user variable names
        self.for_stack = []           # stack for FOR/NEXT matching
        self.gosub_ids = []           # list of gosub site IDs (for RETURN dispatch)
        self._gosub_counter = 0
        self.melody_bytes = []        # collected NOTE data for build/melody.bin
        self.tile_defs = {}           # tile_num -> list of 256 ints (pixel data)
        self._tile_current = None     # tile number being built
        self._tile_rows = []          # rows collected so far for current tile
        self.out = []

    # ── Pass 1: parse lines and collect variables ──────────────────────────────

    def first_pass(self):
        for raw in self.source_lines:
            raw = raw.strip()
            if not raw:
                continue
            tokens = tokenize(raw)
            if not tokens or not tokens[0].isdigit():
                continue
            linenum = int(tokens[0])
            rest = tokens[1:]
            if rest:
                self.parsed[linenum] = rest

        for tokens in self.parsed.values():
            self._collect_vars(tokens)

    def _collect_vars(self, tokens):
        if not tokens:
            return
        kw = tokens[0].upper()
        if kw == 'LET' and len(tokens) >= 2:
            self.variables.add(tokens[1].lower())
        elif kw == 'FOR' and len(tokens) >= 2:
            self.variables.add(tokens[1].lower())
        elif kw not in ('REM', 'PRINT', 'GOTO', 'GOSUB', 'RETURN', 'IF',
                        'FOR', 'NEXT', 'CLS', 'WAIT', 'END', 'SPRITE',
                        'HIDE', 'MOVE', 'PALETTE', 'NOTE', 'MUSIC', 'SOUND',
                        'BGCOL', 'BGCOLOR', 'TILEPUT', 'PRINTNUM', 'TILEDEF', 'TILEROW'):
            if len(tokens) >= 2 and tokens[1] == '=':
                self.variables.add(tokens[0].lower())

    # ── Emit helpers ──────────────────────────────────────────────────────────

    def _emit(self, s):
        self.out.append(s)

    def _new_gosub_id(self):
        self._gosub_counter += 1
        self.gosub_ids.append(self._gosub_counter)
        return self._gosub_counter

    # ── Main compile entry ────────────────────────────────────────────────────

    def compile(self):
        self.first_pass()
        self._emit_header()
        for linenum, tokens in self.parsed.items():
            self._emit_line(linenum, tokens)
        self._emit_footer()
        self._write_melody()
        self._write_tiles()
        return '\n'.join(self.out)

    # ── Header / footer ───────────────────────────────────────────────────────

    def _emit_header(self):
        self._emit('#include "runtime.h"')
        self._emit('')
        if self.variables:
            self._emit('static int16_t ' + ', '.join(sorted(self.variables)) + ';')
        self._emit('static int16_t __gosub_ret;')
        self._emit('static uint32_t __rnd_state = 12345;')
        self._emit('')
        self._emit('static int16_t __rnd_next(int16_t n) {')
        self._emit('    __rnd_state = __rnd_state * 1664525u + 1013904223u;')
        self._emit('    return (int16_t)((__rnd_state >> 16) % (uint16_t)n);')
        self._emit('}')
        self._emit('')
        self._emit('int main(void) {')
        self._emit('    ng_init();')

    def _emit_footer(self):
        # close any unclosed FOR loops
        while self.for_stack:
            self.for_stack.pop()
            self._emit('    } }  /* unclosed FOR */')

        # GOSUB return dispatch
        if self.gosub_ids:
            self._emit('  __return_handler:')
            self._emit('    switch (__gosub_ret) {')
            for gid in self.gosub_ids:
                self._emit(f'        case {gid}: goto __comeback_{gid};')
            self._emit('    }')

        self._emit('  __end:')
        self._emit('    for (;;) { *(volatile uint8_t*)0x300001 = 0; }')
        self._emit('    return 0;')
        self._emit('}')

    # ── Statement dispatch ────────────────────────────────────────────────────

    def _emit_line(self, linenum, tokens, indent='    '):
        self._emit(f'  line_{linenum}:')
        if not tokens:
            self._emit(f'{indent};')
            return
        kw = tokens[0].upper()

        if kw == 'REM':
            self._emit(f'{indent}/* {" ".join(tokens[1:])} */')

        elif kw in ('LET',) or (len(tokens) >= 2 and tokens[1] == '='):
            self._stmt_let(tokens, indent)

        elif kw == 'PRINT':
            self._stmt_print(tokens[1:], indent)

        elif kw == 'CLS':
            self._emit(f'{indent}ng_cls();')

        elif kw == 'WAIT':
            self._emit(f'{indent}ng_wait_vblank();')

        elif kw == 'GOTO':
            self._emit(f'{indent}goto line_{tokens[1]};')

        elif kw == 'GOSUB':
            gid = self._new_gosub_id()
            self._emit(f'{indent}__gosub_ret = {gid}; goto line_{tokens[1]};')
            self._emit(f'  __comeback_{gid}:')

        elif kw == 'RETURN':
            self._emit(f'{indent}goto __return_handler;')

        elif kw == 'IF':
            self._stmt_if(tokens[1:], indent)

        elif kw == 'FOR':
            self._stmt_for(tokens[1:], indent, linenum)

        elif kw == 'NEXT':
            self._stmt_next(indent)

        elif kw == 'SPRITE':
            args = parse_args(tokens[1:])
            if len(args) >= 5:
                self._emit(f'{indent}ng_sprite_set({args[0]}, {args[1]}, {args[2]}, {args[3]}, {args[4]});')

        elif kw == 'BGCOLOR':
            args = parse_args(tokens[1:])
            if len(args) >= 1:
                self._emit(f'{indent}ng_bgcolor((uint16_t){args[0]});')

        elif kw == 'BGCOL':
            args = parse_args(tokens[1:])
            if len(args) >= 4:
                self._emit(f'{indent}ng_bg_column({args[0]}, {args[1]}, {args[2]}, {args[3]});')

        elif kw == 'HIDE':
            self._emit(f'{indent}ng_sprite_hide({Parser(tokens[1:]).expr()});')

        elif kw == 'MOVE':
            args = parse_args(tokens[1:])
            if len(args) >= 3:
                self._emit(f'{indent}ng_sprite_move({args[0]}, {args[1]}, {args[2]});')

        elif kw == 'PALETTE':
            args = parse_args(tokens[1:])
            if len(args) >= 3:
                self._emit(f'{indent}ng_palette_set({args[0]}, {args[1]}, (uint16_t){args[2]});')

        elif kw == 'NOTE':
            # Compile-time data — collect into melody_bytes, emit nothing
            args = parse_args(tokens[1:])
            if len(args) == 3:
                vals = []
                ok = True
                for a in args:
                    try:
                        s = a.strip()
                        if s.startswith('(') and s.endswith(')'):
                            s = s[1:-1].strip()
                        vals.append(int(s, 0) & 0xFF)
                    except ValueError:
                        self._emit(f'{indent}/* NOTE: args must be integer constants */')
                        ok = False
                        break
                if ok:
                    self.melody_bytes.extend(vals)

        elif kw == 'MUSIC':
            # MUSIC → start user melody (cmd $06); MUSIC OFF → stop (cmd $05)
            if len(tokens) >= 2 and tokens[1].upper() == 'OFF':
                self._emit(f'{indent}ng_play_sound(5);')
            else:
                self._emit(f'{indent}ng_play_sound(6);')

        elif kw == 'SOUND':
            args = parse_args(tokens[1:])
            if len(args) >= 1:
                self._emit(f'{indent}ng_play_sound({args[0]});')

        elif kw == 'TILEDEF':
            # Compile-time: begin a new tile definition, finalize any previous one
            self._tile_finalize()
            args = parse_args(tokens[1:])
            if args:
                try:
                    s = args[0].strip().lstrip('(').rstrip(')')
                    self._tile_current = int(s, 0)
                    self._tile_rows = []
                except ValueError:
                    self._emit(f'{indent}/* TILEDEF: tile number must be an integer constant */')

        elif kw == 'TILEROW':
            # Compile-time: one row of 16 hex-digit palette indices
            if self._tile_current is None:
                self._emit(f'{indent}/* TILEROW without TILEDEF */')
            elif len(tokens) >= 2 and tokens[1].startswith('"'):
                row_str = tokens[1].strip('"')
                if len(row_str) != 16:
                    self._emit(f'{indent}/* TILEROW: expected 16 hex digits, got {len(row_str)} */')
                else:
                    try:
                        pixels = [int(c, 16) for c in row_str]
                        self._tile_rows.append(pixels)
                    except ValueError:
                        self._emit(f'{indent}/* TILEROW: invalid hex digit in row */')

        elif kw == 'TILEPUT':
            args = parse_args(tokens[1:])
            if len(args) >= 3:
                self._emit(f'{indent}ng_tile_set({args[0]}, {args[1]}, (uint16_t){args[2]});')

        elif kw == 'PRINTNUM':
            args = parse_args(tokens[1:])
            if len(args) >= 3:
                pal = args[3] if len(args) >= 4 else '0'
                self._emit(f'{indent}ng_print_int({args[0]}, {args[1]}, {pal}, {args[2]});')

        elif kw == 'END':
            self._emit(f'{indent}goto __end;')

        else:
            self._emit(f'{indent}/* unknown: {" ".join(tokens)} */')

    def _stmt_let(self, tokens, indent):
        if tokens[0].upper() == 'LET':
            tokens = tokens[1:]
        if len(tokens) < 3 or tokens[1] != '=':
            self._emit(f'{indent}/* bad LET */')
            return
        var = tokens[0].lower()
        self.variables.add(var)
        expr = Parser(tokens[2:]).expr()
        self._emit(f'{indent}{var} = (int16_t)({expr});')

    def _stmt_print(self, tokens, indent):
        args = parse_args(tokens)
        if len(args) < 3:
            self._emit(f'{indent}/* PRINT: need x, y, "text" */')
            return
        pal = args[3] if len(args) >= 4 else '0'
        self._emit(f'{indent}ng_print({args[0]}, {args[1]}, {pal}, {args[2]});')

    def _stmt_if(self, tokens, indent):
        try:
            then_pos = [t.upper() for t in tokens].index('THEN')
        except ValueError:
            self._emit(f'{indent}/* IF without THEN */')
            return
        cond = Parser(tokens[:then_pos]).expr()
        body = tokens[then_pos + 1:]
        if not body:
            return
        bkw = body[0].upper()
        if bkw == 'GOTO' and len(body) >= 2:
            self._emit(f'{indent}if ({cond}) goto line_{body[1]};')
        elif bkw == 'GOSUB' and len(body) >= 2:
            gid = self._new_gosub_id()
            self._emit(f'{indent}if ({cond}) {{ __gosub_ret = {gid}; goto line_{body[1]}; }}')
            self._emit(f'  __comeback_{gid}:')
        else:
            # inline statement after THEN
            self._emit(f'{indent}if ({cond}) {{')
            self._emit_inline_stmt(body, indent + '    ')
            self._emit(f'{indent}}}')

    def _emit_inline_stmt(self, tokens, indent):
        """Emit a single statement without a line label (for IF THEN body)."""
        if not tokens:
            return
        kw = tokens[0].upper()
        if kw == 'CLS':
            self._emit(f'{indent}ng_cls();')
        elif kw == 'WAIT':
            self._emit(f'{indent}ng_wait_vblank();')
        elif kw == 'PRINT':
            self._stmt_print(tokens[1:], indent)
        elif kw == 'LET' or (len(tokens) >= 2 and tokens[1] == '='):
            self._stmt_let(tokens, indent)
        elif kw == 'RETURN':
            self._emit(f'{indent}goto __return_handler;')
        elif kw == 'HIDE':
            self._emit(f'{indent}ng_sprite_hide({Parser(tokens[1:]).expr()});')
        else:
            self._emit(f'{indent}/* inline: {" ".join(tokens)} */')

    def _stmt_for(self, tokens, indent, linenum):
        # tokens: VAR = start TO limit [STEP step]
        if len(tokens) < 5:
            self._emit(f'{indent}/* bad FOR */')
            return
        var = tokens[0].lower()
        self.variables.add(var)
        p = Parser(tokens[2:])   # skip VAR =
        start = p.expr()
        if p.peek() and p.peek().upper() == 'TO':
            p.consume()
        limit = p.expr()
        step = '1'
        if p.peek() and p.peek().upper() == 'STEP':
            p.consume()
            step = p.expr()
        self._emit(f'{indent}{{ int16_t __lim = (int16_t)({limit}), __stp = (int16_t)({step});')
        self._emit(f'{indent}for ({var} = (int16_t)({start}); __stp >= 0 ? {var} <= __lim : {var} >= __lim; {var} += __stp) {{')
        self.for_stack.append(var)

    def _stmt_next(self, indent):
        if not self.for_stack:
            self._emit(f'{indent}/* NEXT without FOR */')
            return
        self.for_stack.pop()
        self._emit(f'{indent}}} }}  /* NEXT */')

    def _write_melody(self):
        """Write collected NOTE data to build/melody.bin for M ROM patching."""
        from pathlib import Path
        data = bytearray(self.melody_bytes)
        data += b'\xFF\xFF\xFF'         # end-of-melody sentinel
        data += b'\xFF' * (2048 - len(data))  # pad to 2048 bytes
        Path('build').mkdir(exist_ok=True)
        Path('build/melody.bin').write_bytes(bytes(data[:2048]))

    def _tile_finalize(self):
        """Commit the tile currently being built (if it has all 16 rows)."""
        if self._tile_current is not None:
            if len(self._tile_rows) == 16:
                pixels = []
                for row in self._tile_rows:
                    pixels.extend(row)
                self.tile_defs[self._tile_current] = pixels
            self._tile_current = None
            self._tile_rows = []

    def _write_tiles(self):
        """Write TILEDEF data to build/tiles.bin for C ROM building.

        Format: sequence of (uint16 tile_num, 256 bytes pixel_data) records.
        Each pixel byte is a palette index 0-15 (4bpp).
        """
        from pathlib import Path
        self._tile_finalize()  # commit final tile if source ended mid-definition
        Path('build').mkdir(exist_ok=True)
        if not self.tile_defs:
            Path('build/tiles.bin').write_bytes(b'')
            return
        data = bytearray()
        for tile_num, pixels in sorted(self.tile_defs.items()):
            data += struct.pack('>H', tile_num)
            data += bytes(pixels[:256])
        Path('build/tiles.bin').write_bytes(bytes(data))


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    if len(sys.argv) != 2:
        print(f'Usage: {sys.argv[0]} <program.bas>', file=sys.stderr)
        sys.exit(1)
    with open(sys.argv[1]) as f:
        lines = f.readlines()
    compiler = Compiler(lines)
    print(compiler.compile())


if __name__ == '__main__':
    main()
