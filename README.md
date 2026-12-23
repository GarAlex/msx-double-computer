# Double Computer (MSX2)

A resident MSX-DOS program that turns one MSX2 with 128 KB of mapped RAM and
128 KB of VRAM into two independent 64 KB computers, switched with GRAPH then CTRL.

Credits, from the program's own banners: (C) 1989 Ted Chary & Garry Nosyrev,
1992 Ted Chary & Rst7. No license has been chosen yet.

## History

`DC.MAC` evolves with one commit and one tag per version. The commits were made
in 2026 from surviving source files; the order comes from the banners and the
code, because several file dates are wrong. Each message has the file's own date.

| Tag | Original file | Main change |
|---|---|---|
| v1.10 | GFI.MAC | Two computers, RAM swapped through the mapper |
| v1.20 | DC.MAC | Swaps only 16 KB of VRAM, `R` option |
| v2.5-dc21 | DC21.MAC | Lives in the Yamaha network module, sound swap, copy hotkey |
| v2.5-dc25 | DC25.MAC | Swaps RAM by copying |
| v2.5-dc27 | DC27.MAC | Faster copy loop, 256-byte buffer |
| v2.5-dc28 | DC28.MAC | Uses alternate registers, 128-byte buffer |
| v2.9 | DC29.MAC | Single stack pointer, `R` option returns |
| v2.95 | DC295.MAC | Back to 64 KB of VRAM per computer |
| v3.1 | DC31.MAC | Auto copy, save and load state to a file |
| v4.2 | DC41.MAC | Moves to 3800h in the module, Load/Save hotkeys |

Version 2.0 is missing: its only surviving source is damaged.

Versions 2.5 to 4.2 need the Yamaha network ("NetShell") module.

## Files

- `DC.MAC`: the source, converted to UTF-8 with LF line endings
- `original/`: untouched files (KOI8-R, CRLF), including `GF.MAC`, a separate
  small tool, and two compiled `GFI.COM` builds of 1.10. `COMS2/GFI.COM`
  matches `GFI.MAC`; the source of `COMS3/GFI.COM` is lost.
- `tools/`: builds a `.COM` with the original M80 assembler, which you supply:
  `M80=/path/to/M80.COM python3 tools/build.py`
