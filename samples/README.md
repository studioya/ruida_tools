# Samples

Every file here was saved by **RDWorks V8.01.24** on the Bezalel modelling center's 150 W
Ruida laser, unless it's in a `generated/` folder. The method:
1. Save a baseline.
2. Change one thing.
3. Save As, using odd values that are easy to find in the file.
4. Diff against the baseline.

| Folder | Contents | Status |
|---|---|---|
| `batch1/` | First rectangles; edits were cumulative ([NOTES](batch1/NOTES.md)). `t1.rld` (empty project) is the writers' template | decoded |
| `batch2/` | Baseline `b00`, position, layers, layer fields, shapes, text, bitmaps ([checklist](batch2/CHECKLIST.md)) | decoded |
| `batch3/saved/` | Remaining layer fields, bitmap layers, TrueType text, groups ([checklist](batch3/CHECKLIST.md)) | decoded |
| `batch3/generated/`, `batch3/resaved/` | Writer output, and RDWorks re-saving it unchanged ([user notes](batch3/resaved/NOTES_from_user.txt)) | all 6 identical |
| `batch4/` | Other layer parameters, bitmap processing, per-object cut options ([checklist](batch4/CHECKLIST.md)) | **waiting for samples** |
| `rd/` | `.rd` job: `P1_cut.rld` and RDWorks' export of it, `P1_cut_rdworks.rd` ([notes](rd/NOTES.md)) | decoded (vector layers) |

Templates passed to `Template(empty, one_rect)`: `batch1/t1.rld` and
`batch2/b00_base_top_right_anchor.rld`.

**Privacy note:** an `.rld` file carries the saving machine's whole layer table, with
every palette color's last-used speed and power settings.
