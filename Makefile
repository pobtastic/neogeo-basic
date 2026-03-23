PROGRAM  ?= examples/hello.bas
GAME     ?= $(basename $(notdir $(PROGRAM)))

CC       = m68k-elf-gcc
CFLAGS   = -m68000 -nostdlib -ffreestanding -fomit-frame-pointer -O2 -Ilib
LDFLAGS  = -Tlink.ld

MAME     ?= mame
ROMPATH  = roms
HASHPATH = hash

ELF      = build/$(GAME).elf

# If PROGRAM ends in .bas, compile it to C first; otherwise use it directly.
ifeq ($(suffix $(PROGRAM)),.bas)
  GENERATED_C = build/$(GAME).c
  SRCS        = lib/crt0.s lib/runtime.c $(GENERATED_C)
else
  GENERATED_C =
  SRCS        = lib/crt0.s lib/runtime.c $(PROGRAM)
endif

.PHONY: all rom run clean

all: rom

build:
	mkdir -p build

$(GENERATED_C): $(PROGRAM) | build
	python3 scripts/ngbasic.py $< > $@

$(ELF): $(SRCS) link.ld | build
	$(CC) $(CFLAGS) $(LDFLAGS) -o $@ $(SRCS) -lgcc

rom: $(ELF)
	python3 tools/rom_builder.py $(GAME) $(ELF)

run: rom
	$(MAME) neogeo $(GAME) \
	  -rompath $(ROMPATH) \
	  -hashpath $(HASHPATH) \
	  -window \
	  -nomaximize \
	  -skip_gameinfo

clean:
	rm -rf build roms/$(GAME).zip hash/neogeo.xml
