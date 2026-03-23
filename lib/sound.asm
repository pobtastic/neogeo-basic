; ============================================================
; Neo Geo Z80 Sound Driver
; Build: z80asm -o build/sound.bin lib/sound.asm
;
; 68K commands (write to REG_SOUND = $320000):
;   $01  Prepare for slot switch (mandatory)
;   $02  Play eyecatcher         (mandatory)
;   $03  Soft reset              (mandatory)
;   $04  Start Nyan Cat music
;   $05  Stop music
;   $06  Start user-defined melody (from BASIC NOTE statements)
; ============================================================

; --- I/O ports ---
YM_ADDR_A:  equ $04
YM_DATA_A:  equ $05
CMD_READ:   equ $00
CMD_REPLY:  equ $0C

; --- YM2610 SSG register addresses (via YM_ADDR_A / YM_DATA_A) ---
SSG_A_LO:   equ $00    ; Chan A period low  (8 bits)
SSG_A_HI:   equ $01    ; Chan A period high (4 bits)
SSG_MIXER:  equ $07    ; Mixer: $3E = only Chan A tone on; $FF = all off
SSG_AMP_A:  equ $08    ; Chan A amplitude (0=mute, $0F=max, bit4=env mode)

; --- YM2610 timer registers ---
TIMER_B:    equ $26    ; Timer B period: (256-N)*2304us at 8MHz master
TIMER_CTL:  equ $27    ; bit7=reset-B, bit5=irq-B, bit3=start-B -> $A8

; --- Z80 work RAM ($F800..$FFFF = 2 KB, only real RAM on Neo Geo Z80) ---
RAM_ACTIVE: equ $F800  ; 1 = music playing
RAM_PTR_LO: equ $F801  ; note pointer low byte
RAM_PTR_HI: equ $F802  ; note pointer high byte
RAM_TIMER:  equ $F803  ; ticks remaining on current note

; --- Note durations (Timer B ~109 Hz, 136 BPM -> quarter=48, eighth=24) ---
DQ: equ 48
DE: equ 24

; ============================================================
; $0000  Reset vector
; ============================================================
    ORG $0000
    di
    jp  init
    defs 52             ; pad to $0038  ($38-$04 = 52)

; ============================================================
; $0038  INT mode-1 handler -> music tick
; ============================================================
    ORG $0038
    jp  irq_handler
    defs 43             ; pad to $0066  ($66-$3B = 43)

; ============================================================
; $0066  NMI handler -> 68K command
; ============================================================
    ORG $0066
    jp  nmi_handler
    defs 151            ; pad to $0100  ($100-$69 = 151)

; ============================================================
; $0100  Initialisation
; ============================================================
init:
    di
    im   1
    ld   sp, $FFFC

    xor  a
    ld   (RAM_ACTIVE), a
    ld   (RAM_PTR_LO), a
    ld   (RAM_PTR_HI), a
    ld   (RAM_TIMER),  a

    ; silence SSG
    ld   a, SSG_MIXER
    out  (YM_ADDR_A), a
    ld   a, $FF
    out  (YM_DATA_A), a
    ld   a, SSG_AMP_A
    out  (YM_ADDR_A), a
    xor  a
    out  (YM_DATA_A), a

    ; Reset ADPCM-B and clear ADPCM-A/B flags to prevent stale /IRQ at startup
    ld   a, $10
    out  (YM_ADDR_A), a
    ld   a, $01           ; Reset ADPCM-B
    out  (YM_DATA_A), a
    ld   a, $1C
    out  (YM_ADDR_A), a
    ld   a, $BF           ; Set all ADPCM-A/B flag bits
    out  (YM_DATA_A), a
    ld   a, $1C
    out  (YM_ADDR_A), a
    xor  a                ; Clear all ADPCM-A/B flag bits
    out  (YM_DATA_A), a

    ; Timer B period 246 -> (256-246) = 10 counts ~ 147 Hz -> ~184 BPM
    ld   a, TIMER_B
    out  (YM_ADDR_A), a
    ld   a, 246
    out  (YM_DATA_A), a

    ; $27 = $30: reset both timer overflow flags first
    ld   a, TIMER_CTL
    out  (YM_ADDR_A), a
    ld   a, $30
    out  (YM_DATA_A), a
    ; $27 = $2A: enable Timer B IRQ and load/start Timer B
    ld   a, TIMER_CTL
    out  (YM_ADDR_A), a
    ld   a, $2A
    out  (YM_DATA_A), a

    ; Enable NMI from 68K (port $08 write = NMI on)
    ld   a, $01
    out  ($08), a

    ei
main_loop:
    halt
    jr   main_loop

; ============================================================
; NMI handler
; ============================================================
nmi_handler:
    push af
    push hl

    in   a, (CMD_READ)

    cp   $01
    jr   z, cmd01
    cp   $02
    jr   z, cmd02
    cp   $03
    jr   z, cmd03
    cp   $04
    jr   z, cmd04
    cp   $05
    jr   z, cmd05
    cp   $06
    jr   z, cmd06

    or   $80
    out  (CMD_REPLY), a
    jr   nmi_done

cmd01:
    call music_stop
    ld   a, $81
    out  (CMD_REPLY), a
    jr   nmi_done
cmd02:
    ld   a, $82
    out  (CMD_REPLY), a
    jr   nmi_done
cmd03:
    call music_stop
    ld   a, $83
    out  (CMD_REPLY), a
    jr   nmi_done
cmd04:
    ld   hl, nyan_melody
    jr   play_melody
cmd06:
    ld   hl, user_melody
play_melody:
    call music_stop
    ld   a, l
    ld   (RAM_PTR_LO), a
    ld   a, h
    ld   (RAM_PTR_HI), a
    xor  a
    ld   (RAM_TIMER), a
    ld   a, SSG_MIXER
    out  (YM_ADDR_A), a
    ld   a, $3E
    out  (YM_DATA_A), a
    ld   a, SSG_AMP_A
    out  (YM_ADDR_A), a
    ld   a, $0F
    out  (YM_DATA_A), a
    ld   a, 1
    ld   (RAM_ACTIVE), a
    ld   a, $84
    out  (CMD_REPLY), a
    jr   nmi_done
cmd05:
    call music_stop
    ld   a, $85
    out  (CMD_REPLY), a
nmi_done:
    pop  hl
    pop  af
    retn

; ============================================================
; music_stop
; ============================================================
music_stop:
    ld   a, SSG_MIXER
    out  (YM_ADDR_A), a
    ld   a, $FF
    out  (YM_DATA_A), a
    ld   a, SSG_AMP_A
    out  (YM_ADDR_A), a
    xor  a
    out  (YM_DATA_A), a
    ld   (RAM_ACTIVE), a
    ret

; ============================================================
; IRQ handler — Timer B tick, advance music
; ============================================================
irq_handler:
    push af
    push bc
    push hl

    ; acknowledge Timer B (clear overflow flag, reload, keep running)
    ld   a, TIMER_CTL
    out  (YM_ADDR_A), a
    ld   a, $2A
    out  (YM_DATA_A), a

    ld   a, (RAM_ACTIVE)
    or   a
    jr   z, irq_done

    ld   a, (RAM_TIMER)
    or   a
    jr   z, load_note
    dec  a
    ld   (RAM_TIMER), a
    jr   irq_done

load_note:
    ld   a, (RAM_PTR_LO)
    ld   l, a
    ld   a, (RAM_PTR_HI)
    ld   h, a

    ld   a, (hl)
    cp   $FF
    jr   z, melody_loop

    ld   c, (hl)        ; period_lo
    inc  hl
    ld   b, (hl)        ; period_hi
    inc  hl
    ld   a, (hl)        ; duration ticks
    inc  hl
    ld   (RAM_TIMER), a

    ld   a, l
    ld   (RAM_PTR_LO), a
    ld   a, h
    ld   (RAM_PTR_HI), a

    ; write SSG period
    ld   a, SSG_A_LO
    out  (YM_ADDR_A), a
    ld   a, c
    out  (YM_DATA_A), a
    ld   a, SSG_A_HI
    out  (YM_ADDR_A), a
    ld   a, b
    out  (YM_DATA_A), a

    ; amplitude: $0F for note, $00 for rest (period == 0,0)
    ld   a, c
    or   b
    ld   a, $0F
    jr   nz, set_amp
    xor  a
set_amp:
    ld   b, a
    ld   a, SSG_AMP_A
    out  (YM_ADDR_A), a
    ld   a, b
    out  (YM_DATA_A), a
    jr   irq_done

melody_loop:
    ld   hl, nyan_melody
    ld   a, l
    ld   (RAM_PTR_LO), a
    ld   a, h
    ld   (RAM_PTR_HI), a
    xor  a
    ld   (RAM_TIMER), a

irq_done:
    pop  hl
    pop  bc
    pop  af
    ei
    ret

; ============================================================
; Nyan Cat melody table: (period_lo, period_hi, duration)
; $FF,$FF,$FF = loop back to start
;
; SSG clock = 2 MHz, period = 125000 / freq_hz
;   Gb4=338($01,$52)  Ab4=301($01,$2D)  Bb4=268($01,$0C)
;   Db5=226($00,$E2)  Eb5=201($00,$C9)
;   Gb5=169($00,$A9)  Ab5=150($00,$96)
;   REST = $00,$00
;
; Durations: DQ=48 (quarter), DE=24 (eighth)  at ~109 Hz timer
; ============================================================
nyan_melody:
    ; bar 1
    defb $A9,$00, DE    ; Gb5 eighth
    defb $96,$00, DE    ; Ab5 eighth
    ; bar 2
    defb $A9,$00, DQ    ; Gb5 quarter
    defb $E2,$00, DE    ; Db5 eighth
    defb $C9,$00, DE    ; Eb5 eighth
    defb $A9,$00, DQ    ; Gb5 quarter
    defb $C9,$00, DE    ; Eb5 eighth
    defb $E2,$00, DE    ; Db5 eighth
    ; bar 3
    defb $0C,$01, DQ    ; Bb4 quarter
    defb $E2,$00, DQ    ; Db5 quarter
    ; bar 4
    defb $0C,$01, DE    ; Bb4
    defb $00,$00, DE    ; rest
    defb $0C,$01, DE    ; Bb4
    defb $00,$00, DE    ; rest
    defb $0C,$01, DE    ; Bb4
    defb $E2,$00, DE    ; Db5
    defb $C9,$00, DQ    ; Eb5 quarter
    ; bar 5
    defb $A9,$00, DQ    ; Gb5 quarter
    defb $C9,$00, DE    ; Eb5
    defb $E2,$00, DE    ; Db5
    defb $0C,$01, DE    ; Bb4
    defb $E2,$00, DE    ; Db5
    ; bar 6
    defb $0C,$01, DQ    ; Bb4 quarter
    defb $00,$00, DQ    ; rest
    defb $00,$00, DQ    ; rest
    ; bar 7
    defb $52,$01, DQ    ; Gb4 quarter
    defb $2D,$01, DQ    ; Ab4 quarter
    ; bar 8
    defb $52,$01, DE    ; Gb4
    defb $00,$00, DE    ; rest
    defb $52,$01, DE    ; Gb4
    defb $00,$00, DE    ; rest
    defb $52,$01, DE    ; Gb4
    defb $2D,$01, DE    ; Ab4
    defb $0C,$01, DQ    ; Bb4 quarter
    ; ── B section ──────────────────────────────────────────────────────────
    ; bar 9  (Db5/Bb4 descending, echoes opening)
    defb $E2,$00, DE    ; Db5
    defb $00,$00, DE    ; rest
    defb $E2,$00, DE    ; Db5
    defb $C9,$00, DE    ; Eb5
    defb $E2,$00, DE    ; Db5
    defb $0C,$01, DE    ; Bb4
    defb $00,$00, DE    ; rest
    defb $E2,$00, DE    ; Db5
    defb $0C,$01, DE    ; Bb4
    defb $00,$00, DE    ; rest
    defb $E2,$00, DE    ; Db5
    defb $0C,$01, DE    ; Bb4
    ; bar 10  (Ab4/Gb4)
    defb $00,$00, DE    ; rest
    defb $2D,$01, DE    ; Ab4
    defb $0C,$01, DE    ; Bb4
    defb $2D,$01, DE    ; Ab4
    defb $52,$01, DE    ; Gb4
    defb $2D,$01, DE    ; Ab4
    defb $52,$01, DE    ; Gb4
    defb $00,$00, DE    ; rest
    defb $52,$01, DE    ; Gb4
    defb $00,$00, DE    ; rest
    defb $52,$01, DE    ; Gb4
    defb $2D,$01, DE    ; Ab4
    defb $00,$00, DE    ; rest
    ; bar 11  (Ab4/Bb4)
    defb $2D,$01, DE    ; Ab4
    defb $00,$00, DE    ; rest
    defb $0C,$01, DE    ; Bb4
    defb $2D,$01, DE    ; Ab4
    defb $0C,$01, DE    ; Bb4
    defb $00,$00, DE    ; rest
    defb $0C,$01, DE    ; Bb4
    defb $2D,$01, DE    ; Ab4
    defb $52,$01, DE    ; Gb4
    defb $00,$00, DE    ; rest
    defb $2D,$01, DE    ; Ab4
    defb $52,$01, DE    ; Gb4
    ; bar 12  (Bb4/Db5 resolution)
    defb $00,$00, DE    ; rest
    defb $0C,$01, DE    ; Bb4
    defb $2D,$01, DE    ; Ab4
    defb $0C,$01, DE    ; Bb4
    defb $E2,$00, DE    ; Db5
    defb $00,$00, DE    ; rest
    defb $0C,$01, DE    ; Bb4
    defb $00,$00, DE    ; rest
    ; end-of-loop marker
    defb $FF,$FF,$FF

; ============================================================
; $0800  User melody slot — patched by rom_builder at build time.
; BASIC NOTE statements define this melody; CMD $06 plays it.
; Format: (period_lo, period_hi, duration_ticks) triples.
; $FF,$FF,$FF = loop back to start of this melody.
; ============================================================
    defs ($0800-$)      ; pad from current PC to $0800
user_melody:
    defb $FF, $FF, $FF  ; default: silent loop (overwritten by build)
