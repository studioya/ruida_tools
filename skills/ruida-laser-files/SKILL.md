---
name: ruida-laser-files
description: Generate RDWorks .rld projects and Ruida .rd job files, including laser calibration grids, for Bezalel's 150W Ruida CO2 laser; also decode or inspect .rld/.rd files.
---

# Ruida laser files (.rld / .rd)

For Bezalel modelling center's 150 W CO2 laser: Ruida controller, 1300 × 900 mm bed,
RDWorks V8.01.24. Use this skill when Yarden asks for a laser calibration file, a job
to run on the Ruida, an RDWorks project with layers pre-set, or to read or fix an
`.rld`/`.rd` file.

All code, the format specs and the reference samples are in the public repo
**github.com/studioya/ruida_tools**. Never rewrite the encoders from memory; clone it:

```bash
git clone --depth 1 https://github.com/studioya/ruida_tools
pip install --break-system-packages -r ruida_tools/requirements.txt
```

| File | Purpose |
|---|---|
| `docs/FORMAT.md` | `.rld` format (RDWorks project) |
| `docs/RD_FORMAT.md` | `.rd` format (controller job) |
| `src/rldwriter.py` | `.rld` writer: vector paths (lines, cubic Béziers) and bitmaps; all layer fields |
| `src/rdwriter.py` | `.rd` writer: **vector cut layers only** (no scan/engrave yet) |
| `tools/rld_parse.py`, `tools/rd_dump.py`, `tools/rd_compare.py` | Read back, annotate, compare |
| `examples/make_calibration.py` + `make_rld.py` | Material calibration sets (cut/engrave grids, kerf combs, scan offset) |
| `examples/make_paper_cal.py` | Paper/card set: cut, score/fold, engrave; `.rld` + `.rd` + run sheet |
| `samples/batch1/t1.rld` (empty project) + `samples/batch2/b00_*.rld` (one rectangle) | Templates from the lab's own RDWorks, passed to `Template(empty, one_rect)` |
| `tests/test_roundtrip.py`, `tests/test_rd.py` | Must pass after any change to the writers |
| `samples/README.md` | Index of sample batches and their status (what's decoded, what's waiting) |

## Workflow

1. **Settle the job.** Material and thickness, which tests (cut / score / engrave / kerf /
   scan offset), and the output: `.rld` (open in RDWorks), `.rd` (run from the controller's
   USB/memory), or SVG/DXF (LightBurn). Default to `.rld` plus `.rd` for vector-only jobs.
2. **Build** with an existing example generator when one fits. Edit its ranges (`TESTS`,
   `GRIDS`), don't write new geometry code. For a new material, copy
   `make_paper_cal.py` and change the ranges.
3. **Verify before delivering. Every time:**
   - `python3 tools/rld_parse.py out/*.rld`: every file must end with `trailer 48`.
     Generate into `out/` (git-ignored), never into `samples/`.
   - Check the layers carry no inherited history. Through power, power 2, delays and sew
     comp are reset by `rldwriter.NEUTRAL` (the default `neutral=True`); never pass
     `neutral=False` except in tests.
   - `.rd`: `python3 tools/rd_dump.py job.rd` and check the speeds/powers, the bounds
     (`E7 03`/`E7 07` = job size) and the `CA 03` flags (`0x31` normal).
   - Render a preview (SVG → PNG, or plot parsed segments) and look at it. Text must read
     correctly, not mirrored.
   - If a writer changed, run both tests.
4. **Deliver** binaries in a **zip**, with the run sheet PDF when it's a calibration set.
   State plainly what's been verified against RDWorks and what hasn't run on the machine yet.

## Machine and format facts that bite

- **Coordinates.**
  - `.rld` stores mm with x right, y **up**, origin at the bed's bottom-left. RDWorks
    displays them mirrored from the top-right machine origin.
  - `.rd` files start with `D8 12` (current position): the job runs relative to the head,
    and the **artwork's top-right corner = head position**. Tell the user to jog there before Start.
- **Y mirroring (open issue).** A generated `.rld` sent from RDWorks 8.01.65 on Yarden's
  laptop cut mirrored top-to-bottom, although it displayed correctly. Until this is resolved,
  warn that `.rd` output may cut mirrored, and suggest a small asymmetric test ("F") on scrap first.
- **Palette history.** An `.rld` template carries every palette slot's last-used settings.
  Without `NEUTRAL`, cells silently get through power 50 % or power 2 enabled.
- **Power near the threshold.** Glass tubes don't fire below ~10 %. For thin material set
  min = max, otherwise the controller ramps toward min in corners and leaves them uncut.
- **Power encoding.** `.rd` power is 14-bit and truncated (12 % shows as 11.99 %). Normal.
- **Seal.** RDWorks' default is 0.06 mm. In `.rd` it is an overcut after a closed path
  returns to its start.
- **Run order.**
  - RDWorks reorders cutting blocks by its path optimiser when it exports `.rd`.
  - The writers keep layer order: labels first, frame/outer cuts last.
- **Bitmaps / scan.**
  - `.rld` supports bitmaps (layer slot 256, embedded `.bmp`) and scan layers.
  - `.rd` scan encoding is **not decoded yet**. For engraving, deliver `.rld` only and say
    so, or ask for an RDWorks `.rd` export containing a scan layer (zipped) to decode it.
- **Uploads.** Binary `.rd`/`.rld` files attached directly can arrive corrupted (bytes
  replaced by `EF BF BD`). If a file is mostly that sequence, ask for it **zipped**.
- **Colors.** RDWorks shows 20 layer colors in its picker; higher palette slots still open
  and save fine.

## Calibration defaults (150 W, starting points, not measured)

| Material | Test | Power | Speed |
|---|---|---|---|
| Paper/card 120–250 gsm | cut | 10–20 % | 100–500 mm/s |
| | score | 10–14 % | 300–700 mm/s |
| | engrave | 10–16 % | 200–600 mm/s, 0.1 mm interval |
| Plywood/solid wood 3–5 mm | cut | 45–85 % | 12–40 mm/s |
| Plywood 6–8 / solid 6–10 mm | cut | 58–90 % | 4–16 mm/s |
| Cast acrylic 3–5 mm | cut | 45–85 % | 8–30 mm/s |
| Cast acrylic 6–8 mm | cut | 58–90 % | 3–12 mm/s |

- Grids are 5 × 5. Labels are single-stroke text on layer 0 (light mark); the frame is
  last and frees the coupon.
- Cap power at 90 %.
- Never PVC, vinyl or chlorinated material.
- Note in the run sheet that paper, cardboard and textiles can flare up: stay at the machine.

## Extending the format (reverse-engineering)

Use controlled samples:
- Yarden saves a baseline in RDWorks, then one change per file via Save As (never chained),
  using odd values (0.123, 4.5…).
- Diff against the baseline with `tools/hexdiff.py`.
- Checklists live in `samples/batchN/CHECKLIST.md`.
- A finding is *confirmed* only when the writer reproduces RDWorks' bytes, or RDWorks
  re-saves a generated file unchanged.
- Record findings in the spec with their source sample, update `samples/README.md` and the
  README status, and commit to `ruida_tools`.

Open items (see the spec): `.rd` scan layers, "Other layer parameters", bitmap
processing settings, the 188-byte path trailer, text/group writing.
