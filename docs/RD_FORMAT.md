# Ruida `.rd` job files: what RDWorks V8.01.24 writes

`.rd` is the job file the Ruida controller runs, from USB stick or download. Command
names and encodings come from MeerK40t's `meerk40t/ruida/rdjob.py` (MIT). The structure
below is from RDWorks' export of `P1_cut.rld` (`samples/rd/`), and `src/rdwriter.py`
reproduces it. `tests/test_rd.py` checks the generated job against RDWorks' export:
- identical document bounds
- identical settings on all 27 layers
- every cut line within 5 µm, both ways

## Encoding

- **Scrambling:** every byte is scrambled with magic `0x88`: swap bit 7 and bit 0, XOR with the magic, then add 1.
- **Commands:** each starts with a byte ≥ 0x80. All data bytes are < 0x80 (7 bits each).
- **Absolute coordinates:** 5 bytes, a 35-bit signed number in µm.
- **Relative moves:** 2 bytes, a 14-bit signed number in µm. The range is ±8.191 mm; longer steps use absolute coordinates.
- **Power:** 14-bit, `% × 16383 / 100`, truncated, so 12 % is stored as 11.99 %.
- **Speed:** 35-bit, µm/s.

## Coordinates

RDWorks' export starts with `D8 12` (current position). The job runs relative to where
the head is when Start is pressed:
- the artwork's **top-right corner** is (0, 0)
- x is negative to the left
- y is positive towards the front

There is no file checksum in an exported file.

**Open issue:** the Y direction is copied from an export made on RDWorks 8.01.65 on a
laptop. A job sent from that setup cut mirrored top-to-bottom, so the Y sign may depend on
RDWorks' axis-mirror setting or on the machine. It needs confirming with a native RDWorks
drawing of an asymmetric shape.

## Structure

```
D8 12                       origin = current head position
E7 32 <10 bytes>            unknown, constant (copied)
D8 00                       start process
E7 06 0,0  E7 38 00         feed repeat, feed auto-pause
E7 03 (-w, 0)  E7 07 (0, h) document bounds
E7 04 <14 bytes>            process repeat (constant)
E7 05 00                    array direction
per layer i:  C9 04 i speed | C6 31/32 i min/max power 1 | C6 41/42 i power 2 | CA 06 i color
CA 22 n                     last layer index
per cutting block:
  CA 01 00                  layer end / block start
  CA 02 i                   layer number
  CA 01 30, CA 01 10        laser 2 offset 0, laser device 0
  CA 01 13 | 12             air on | off
  C9 02 speed
  C6 12 / C6 13             laser on / off delay (µs)
  C6 50 / C6 51             through power 1 / 2 (10 % when through power is 0)
  C6 01/02, C6 21/22        min/max power 1 and 2
  CA 03 flags               0x31 | 0x02 power 2 on | 0x0C through power active
  CA 10 00
  88/89/8A/8B moves, A8/A9/AA/AB cuts (abs XY / rel XY / rel X / rel Y)
E7 00, D7                   block end, end of file
```

## Notes

- **Cutting blocks:** RDWorks orders them by its path optimiser, not by layer, so a layer can
  appear in several blocks. The writer runs layers in list order: one block per layer.
- **Seal:** after closing a path, the cut continues `seal` mm along its first segment.
- **Layer flags:** the per-layer flags, through power and power-2 values come from the
  `.rld` layer record. Old palette history leaks into exported jobs this way (`rldwriter.NEUTRAL` resets it).
- **Not decoded yet:** scan (engrave) layers, bitmaps, and the `E7 32` field.
