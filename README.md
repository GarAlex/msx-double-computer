# Double Computer (MSX2)

A resident MSX-DOS program that turns one MSX2 with 128 KB of mapped RAM and
128 KB of VRAM into two independent 64 KB computers, switched with GRAPH then CTRL.

The name is Double Computer. "GFI", used for the first version's files, was just a
combination of letters that sounded good.

## Version 5.6

A rebuild meant to run on any MSX2 with enough memory, not only the Yamaha:

- needs MSX-DOS 1, 128 KB of VRAM and a 128 KB memory mapper that holds the RAM
  of all four pages; it finds the slot itself and explains why if it cannot run
- lives in normal RAM at F975h, like 1.10, so no network module is needed
- swaps RAM by copying, like 2.5 to 4.2, so the running computer always has
  mapper pages 0-3
- swap: GRAPH then CTRL; copy: GRAPH then SHIFT; auto copy: GRAPH then F1
- retrieve: GRAPH then F2, new in 5.4 and V 0.6, see "Save slot"
- save to disk: GRAPH then F3; load: GRAPH then F4, new in 5.5 (`DC` only), see "Save
  and load on disk"
- a swap or copy waits until the program waits for a key, see "When a swap happens"
- `V` option: 16 KB of VRAM per computer, faster, for MSX1 programs
- `R` option: keep the second computer that is already in memory
- since 5.3 and V 0.5 each computer has its own CAPS and CODE/KANA lights

### Save slot

Copy (GRAPH then SHIFT) puts this computer into the other one. Retrieve (GRAPH then F2)
brings it back and keeps the copy, so it can be repeated. Useful in difficult games: copy
before the hard part, retrieve after a mistake. Most games never wait for a key in the
BIOS, so press the keys twice there. Retrieve replaces this computer with whatever is in
the other one.

### Save and load on disk

Since version 5.5, `DC` only. Give a file name at the start, or later to change it:

    DC GAME.DC
    DC R GAME.DC

| Keys | What happens |
|---|---|
| GRAPH then F3 | saves the other, sleeping computer to the file |
| GRAPH then F4 | loads the file into the other, sleeping computer |

This computer is not changed by either, so to save a game: GRAPH, SHIFT copies it to the
other computer, GRAPH, F3 saves that. Another day: start DC with the same file name, GRAPH,
F4 loads it, GRAPH, F2 or GRAPH, CTRL brings you back into the game. In a program that
never waits for a key, press each pair twice.

- The file is 128 KB: 64 KB of RAM and 64 KB of video memory. If it does not exist, DC
  makes it and saves the other computer to it at once.
- As in 4.2, sectors are written directly with the disk ROM, so it works while a program
  runs that knows nothing about DOS. The file must therefore be in one piece; DC checks
  that and asks for another disk if it is not. The disk ROM's own work area in memory must
  be intact. Do not press the keys twice while the program itself is using the disk.
- Before anything is read or written, DC looks for its mark in the right sector. With
  another disk in the drive, or none, nothing happens.
- The screen is black while the disk works: 8 seconds for a save on a Yamaha AX350II in
  openMSX, 16 with a Philips disk ROM. On an error, such as a write-protected disk, it
  tries again until it works. CTRL+STOP gives up; if part of the data was already
  transferred, the other computer is then lost.
- A file works only with the version that made it, with the same `V` setting, and on the
  same kind of machine.

### Slot 0

The Yamaha AX350II has two ROMs in slot 0, and its BASIC uses a part of the second one. Which
one is active is set in the secondary slot register of slot 0. Up to 5.5 this register was
not switched with the computers. With BASIC on both, CALL SYSTEM on one made the other
report "Illegal function call" at its next command; so did a computer brought back after a
restart. The program and its variables were intact. Since 5.6 each computer has its own
setting, and since V 0.7 in `DCV` too. `DC` reads the register itself. `DCV` cannot reach it
from page 3, so it lets the BIOS set it from the copy that the BIOS keeps (SLTTBL).

Only slot 0 is handled. Other expanded slots that do not hold the RAM keep one common
setting for both computers.

### Two parts

The program used to sit twice in memory, once in each computer, and the copy in the
sleeping one did nothing. Idea by Ted Chary: use it. Since 5.4 that place is not exchanged
and holds a second part with different code, which runs there in page 2 while it does the
swap. In 5.4 part 1 had 159 free bytes and part 2 had 64; 5.3 had 4 in all. The disk keys
and the slot 0 setting use nearly all of that: in 5.6, 6 bytes and 1 byte are left. The two small
system areas that 5.3 used (FB03h and FFD9h) are not needed any more. In openMSX a swap
takes 3.3 seconds as before, a copy or retrieve 1.6 instead of 2.6.

`DCV` does the same since 0.6, but there the second part sleeps in video memory, where the
Z80 cannot run it. So it is four pieces of 80 bytes and one of 32, loaded one after another
into a window in part 1. A program that uses too much video memory destroys them, so they are checked
first: if they are damaged, the keys do nothing. In 0.7 only 2 bytes are free in
part 1, and none in video memory except small gaps inside the pieces.

### When a swap happens

The video chip has a write address that a program cannot read back, so a swap in the
middle of drawing used to send the rest of the picture to the wrong place. Since 5.1
and V 0.3:

- while a program waits for a key in the BIOS (MSX-DOS, BASIC), a swap is immediate
- while a program is busy, the request is remembered and done at its next key wait
- pressing the same keys a second time swaps at once. Programs that only poll the
  keyboard, such as Logo and most games, need this. If the program is drawing at that
  moment, the picture can still be damaged.

### Yamaha AX350II (Arabic)

The first time BASIC starts there, the machine shows its own menu in SCREEN 7. That
picture fills all 128 KB of video memory and used to destroy the other computer: its
screen and font with `DC`, its RAM with `DCV`. Since 5.2 and V 0.4 the menu is skipped
and BASIC starts directly. Without Double Computer the menu works as before. The
built-in Arabic programs may use such modes too and are not safe with Double Computer.

The palette is not saved.

BASIC's `PLAY` overwrites the program, as it did with 1.x.

Tested in openMSX 22.0 with the Philips NMS 8250 and Sony HB-F900 BIOS, under
MSX-DOS 1, with RAM in slots 3-1, 3-2, 3-3 and 2 (not expanded), and from BASIC with
RAM in 3-0 and 1-2 as well. Also with the ROMs of a Yamaha AX350II.

On a real Sanyo PHC-70FD (64 KB of RAM), 5.0 starts and correctly refuses to install.
On a real Yamaha AX350II, 5.0 worked only partly: Logo did not work, and the DOS screen
was damaged after a swap. 5.1 worked better, but Logo's font was damaged after using BASIC
on the other side: the Arabic menu, see above. 5.2
fixed that, and it works on the real machine, as does V 0.4. There the CODE light stayed on
after a swap to a computer that types Latin; 5.3 and V 0.5 fix that, and the
light is right on the real machine now. 5.4 to 5.6, V 0.6 and V 0.7 are tested
only in openMSX so far.

Known limits: programs that hardcode a slot stay tied to that slot. For example,
Nike-DOS 3.44 starts only on machines with RAM in slot 3-2.

## Double Computer V

`DCV.MAC` is for MSX2 and MSX2+ machines with only 64 KB of RAM and 128 KB of video
memory. Idea by Ted Chary: the other computer sleeps in video memory. Each computer has
its full 64 KB of RAM and 32 KB of video memory. No memory mapper is needed.

- Same keys as `DC`. A swap takes 2.8 seconds, or 2.2 with `DCV V` (16 KB of video
  memory each), a copy 1.3 and a retrieve 1.7, measured in openMSX.
- Programs that use more than 32 KB of video memory (SCREEN 7, 8 and 10-12, or extra
  pages in SCREEN 5 and 6) overwrite the other computer. With `V` the limit is 16 KB, so
  SCREEN 5 and 6 are not safe either.
- BASIC's SCREEN statement refuses the modes that do not fit: 7 and up, or 5 and up with
  `V`. BASIC on MSX2+ does not check this itself. Machine-code programs that set the
  mode, and SET PAGE in SCREEN 5 and 6, are not checked.
- `DC` has the same guard since 5.1: 7 and up, or 5 and up with `V`.
- Build it with `tools/build.py DCV.MAC build/DCV.COM`.

Status: 0.2 added the SCREEN guard, 0.3 the waiting swap, 0.4 skips the Arabic menu,
0.5 keeps the keyboard lights, 0.6 has two parts and retrieve, 0.7 has the slot 0 setting. 0.4 works on a real Yamaha AX350II. Version 0.1 works on a real Sanyo PHC-70FD without a memory expansion (December
2026): Logo under MSX-DOS on one computer, MSX-BASIC on the other. Also tested in openMSX
with MSX2 and MSX2+ BIOS.

## Authors

- **Ted Chary** and **Igor "Garry" Nosyrev** wrote the first version (1989).
- **Rst7** (Dmitry Oparin) improved the later versions with Ted Chary (1992). He was
  later known on the ZX Spectrum scene as a coder in Code Busters: see his pages on
  [Demozoo](https://demozoo.org/sceners/8962/) and
  [ZX-Art](https://zxart.ee/rus/avtory/r/rst7/).

No license has been chosen yet.

## Versions

`DC.MAC` evolves with one commit and one tag per version. The commits were made
in 2026 from the surviving source files.

| Tag | Banner says | Copyright in banner | Original file | Main change |
|---|---|---|---|---|
| v1.10 | v1.10 | 1989 | GFI.MAC | Two computers, RAM swapped through the mapper |
| v1.20 | v1.20 | 1989 | DC.MAC | Swaps only 16 KB of VRAM, `R` option |
| v2.5-dc21 | 2.5 | 1989, 1992 | DC21.MAC | Lives in the Yamaha network module, sound swap, copy hotkey |
| v2.5-dc25 | 2.5 | 1989, 1992 | DC25.MAC | Swaps RAM by copying |
| v2.5-dc27 | 2.5 | 1989, 1992 | DC27.MAC | Faster copy loop, 256-byte buffer |
| v2.5-dc28 | 2.5 | 1989, 1992 | DC28.MAC | Uses alternate registers, 128-byte buffer |
| v2.9 | 2.9 | 1989, 1992 | DC29.MAC | Single stack pointer, `R` option returns |
| v2.95 | 2.9/5 | 1989, 1992 | DC295.MAC | Back to 64 KB of VRAM per computer |
| v3.1 | 3.1 | 1989, 1992 | DC31.MAC | Auto copy, save and load state to a file |
| v4.2 | 4.2/M | 1989, 1992 | DC41.MAC | Moves to 3800h in the module, Load/Save hotkeys |

By their banners, 1.10 and 1.20 are from 1989 and the later versions from 1992.

Version 2.0 is missing: its only surviving source is damaged.

Versions 2.5 to 4.2 need the Yamaha network ("NetShell") module.

## TODO

- Test 5.6 and V 0.7 on a real machine
- One program for both: it checks the machine and installs the method that fits
- Auto copy waits until the program waits for a key, so in most games it never happens
- Save and load in `DCV` too: `/SAVE NAME.DC` and `/LOAD NAME.DC` from the command line, as
  there is no room for hotkeys
- MSX1 with a bigger mapper: the other computer's 16 KB of video memory would go to RAM
  too, so it needs at least 144 KB, in practice 256 KB
- More than two computers, or several save slots, with a 512 KB mapper
- Test on a Turbo-R

## Files

- `bin/DC.COM`, `bin/DCV.COM`: compiled versions 5.6 and V 0.7, ready to copy to a disk
- `DC.MAC`: the source, converted to UTF-8 with LF line endings
- `original/`: untouched files (KOI8-R, CRLF), including `GF.MAC`, a separate
  small tool, and two compiled `GFI.COM` builds of 1.10. `COMS2/GFI.COM`
  matches `GFI.MAC`; the source of `COMS3/GFI.COM` is lost.
- `tools/`: builds a `.COM` with the original M80 assembler, which you supply:
  `M80=/path/to/M80.COM python3 tools/build.py`
- `tools/test_slots.py`: runs version 5.6 on simulated memory layouts
- `tools/test_openmsx.py`: runs it in openMSX; system ROMs and DOS files are not
  included, see the comment at the top of the file
- `tools/test_disk.py`: tests save and load in openMSX with real disk images: restart, wrong
  disk, no disk, write protection, disk removed halfway, full and fragmented disks
- `tools/ROMSAVE.MAC`: saves the ROMs of a Yamaha AX350II to disk, for testing
