This directory holds ROM files used by MAME.

REQUIRED: Neo Geo BIOS
======================
Place your Neo Geo BIOS ROM zip here as:

    roms/neogeo.zip

This file cannot be distributed with the project for legal reasons.
You must obtain it yourself. The Unibios (a free open-source BIOS
replacement) works well: https://unibios.free.fr/

BUILT ROMS
==========
When you run `make PROGRAM=examples/nyan.bas`, the build system creates:

    roms/nyan.zip

This is your compiled game cartridge. These files ARE safe to commit
if you want to share your built ROMs (they contain only your own code
and assets).

GITIGNORE NOTE
==============
This project's .gitignore excludes *.zip from this folder so you don't
accidentally commit BIOS or third-party ROM files. If you want to commit
your own built ROMs, add them explicitly with `git add -f roms/mygame.zip`.
