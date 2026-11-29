# ruida_tools: RDWorks `.rld` projects and Ruida `.rd` jobs

Python tools for Ruida-controlled CO2 lasers, built by reverse-engineering two
undocumented formats:

| Format | What it is | Read | Write |
|---|---|---|---|
| `.rld` | RDWorks project: layers + geometry, opened in RDWorks | all object types | vector paths and bitmaps, all main layer settings |
| `.rd` | Controller job: runs from the machine's USB/memory | yes | vector cut layers (no scan/engrave yet) |

Developed for the Bezalel Academy modelling center's 150 W laser (Ruida controller,
1300 × 900 mm bed, RDWorks V8.01.24). The other formats and machine sizes are untested.

## Quick start

```bash
pip install -r requirements.txt
# paper / card calibration set: .rld + .rd + SVG + run sheet PDF
python3 examples/make_paper_cal.py samples/batch1/t1.rld samples/batch2/b00_base_top_right_anchor.rld out/paper
# wood / acrylic / cardboard / textile calibration set as .rld
python3 examples/make_rld.py samples/batch1/t1.rld samples/batch2/b00_base_top_right_anchor.rld out/materials
```

The two `.rld` arguments are templates: an empty project and a one-rectangle project.
They are from the lab's RDWorks; for another machine, save those two files from your
own RDWorks and pass them instead.

## Writing `.rld` (RDWorks project)

```python
import sys; sys.path.insert(0, "src")
from rldwriter import Template, build, Bitmap
tpl = Template("empty.rld", "one_rect.rld")
layers = [dict(palette=0, speed=20, min=55, max=65, mode="cut")]       # mode: cut / scan / dot
shapes = [(0, [(100, 100), (120, 100), (120, 110), (100, 110)], True)]  # mm, y UP, closed
open("out.rld", "wb").write(build(tpl, layers, shapes))
```

- **Coordinates:** mm, origin at the bed's bottom-left, y up. RDWorks displays them from the
  top-right machine origin.
- **Layer settings:** see `OPTIONAL_FIELDS` and `NEUTRAL` in `src/rldwriter.py`. Fields a layer
  doesn't set are reset to neutral values, so nothing is inherited from the template
  machine's palette history.
- **Bitmaps:** `layers.append(dict(bitmap=True, speed=300, min=10, max=20))`, then
  `shapes.append((1, Bitmap.from_image(img, width_mm=40, center=(200, 150)), True))`.

## Writing `.rd` (controller job)

```python
from rdwriter import Layer, build_rd
layers = [Layer(speed=100, min=12, max=12)]
paths  = [(0, [(0, 0), (20, 0), (20, 10), (0, 10)], True)]   # mm, y DOWN
open("job.rd", "wb").write(build_rd(layers, paths))
```

The job runs relative to the laser head: the artwork's **top-right corner is where the
head is** when Start is pressed, the same as RDWorks' "current position" export. Layers run
in list order.

## Reading and checking

| Command | Does |
|---|---|
| `python3 tools/rld_parse.py -v file.rld` | Layers and objects of an `.rld` (a healthy file ends with `trailer 48`) |
| `python3 tools/rd_dump.py job.rd` | Every command of an `.rd`, annotated |
| `python3 tools/rd_compare.py a.rd b.rd` | Compares two jobs by layer settings and cut geometry |
| `python3 tests/test_roundtrip.py` | Parses all samples; rebuilds 44 of them and checks against RDWorks' bytes; RDWorks re-save check; 15 layer-field checks |
| `python3 tests/test_rd.py` | Generated `.rd` against RDWorks' own export |

Run both tests after any change to `src/`.

## Repository layout

| Path | Contents |
|---|---|
| `docs/FORMAT.md` | `.rld` specification, with each finding tagged confirmed / observed / guess |
| `docs/RD_FORMAT.md` | `.rd` specification |
| `docs/img/` | RDWorks dialog screenshots used to name fields |
| `src/` | `rldwriter.py`, `rdwriter.py` |
| `tools/` | Parsers, dump, compare, hex diff |
| `examples/` | Calibration generators: `make_calibration.py` (geometry, SVG/DXF), `make_rld.py`, `make_paper_cal.py` |
| `samples/` | RDWorks-saved samples by batch, with checklists and status ([index](samples/README.md)) |
| `test_inputs/` | DXF/PNG files with known geometry, imported into RDWorks for samples |
| `skills/ruida-laser-files/` | Claude skill: how to use this repo to make and check laser files |

## Status

- RDWorks opens `.rld` files from the writer, and re-saving them in RDWorks changes nothing
  (6 test files).
- **Generated `.rd` jobs:** tested against RDWorks' own export, but not yet run on the machine.
- **Known issue, under investigation:** a generated `.rld`, opened in RDWorks 8.01.65 on a
  laptop and sent to the machine, displayed correctly but **cut mirrored top-to-bottom**.
  The `.rd` writer copies the Y direction of an export made with that same setup, so until
  this is resolved, generated `.rd` jobs may cut mirrored too.
- **Open questions** are at the end of `docs/FORMAT.md`. Batch 4 of samples is prepared and waiting.

## Credits

The `.rd` command names and number encodings follow MeerK40t's
[`meerk40t/ruida/rdjob.py`](https://github.com/meerk40t/meerk40t/blob/main/meerk40t/ruida/rdjob.py)
(MIT licence, © 2021 meerk40t). The `.rld` format was decoded here from controlled
samples.

## Note on samples

An `.rld` file carries the saving machine's whole layer table: every palette color with
its last-used speed and power settings. The samples here include the lab's.
