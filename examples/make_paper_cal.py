#!/usr/bin/env python3
"""
Calibration set for medium-weight paper / card stock (~120-250 gsm) on the
150 W Ruida laser. Three tests:

  P1  through-cut   5 powers x 5 speeds, 14 mm squares (do they drop out?)
  P2  score / fold  5 x 5, 16 mm lines (marks without cutting -> clean fold)
  P3  engrave       5 x 5, 14 mm filled squares (scan, 0.1 mm, bidirectional)

Writes RDWorks .rld files (layers pre-set), Ruida .rd job files for P1/P2
(run straight from the controller, from the laser head's position), SVGs, a
settings CSV and a PDF run sheet with boxes for results.

    python3 make_paper_cal.py <empty.rld> <one_rect.rld> [out_dir]
"""
import csv, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, "..", "src")]      # writers live in src/
import make_calibration as mc
import rldwriter as W

# ------------------------------------------------------------- settings ---
# Paper on a 150 W tube: power is held constant (min = max) because a Ruida
# ramps toward MIN power in corners; below the tube's firing threshold
# (~10 % on most glass tubes) corners would not cut at all.
TESTS = [
    dict(key="P1_cut", title="PAPER CUT-THROUGH  120-250gsm", kind="cut",
         powers=[10, 12, 14, 17, 20], speeds=[100, 200, 300, 400, 500]),
    dict(key="P2_score", title="PAPER SCORE / FOLD LINE", kind="score",
         powers=[10, 11, 12, 13, 14], speeds=[300, 400, 500, 600, 700]),
    dict(key="P3_engrave", title="PAPER ENGRAVE (scan)", kind="engrave",
         powers=[10, 11, 12, 14, 16], speeds=[200, 300, 400, 500, 600]),
]
LABEL = dict(speed=700, power=10)      # labels: fastest, lowest — a light mark
FRAME = dict(speed=150, power=18)      # frame: frees the coupon from the sheet
INTERVAL = 0.1
MARGIN = 10.0                          # from the top-right machine origin, mm
PITCH, CELL, LEFT, TOP = 20.0, 14.0, 24.0, 30.0


def drawing(t):
    d = mc.Drawing(t["key"], t["title"])
    sp, pw = t["speeds"], t["powers"]
    W_, H_ = LEFT + PITCH * len(sp) + 4, TOP + PITCH * len(pw) + 8
    d.text(0, t["title"], 4, 9, 3.6)
    d.text(0, "RUIDA 150W  BEZALEL  min=max power", 4, 15.5, 2.3)
    d.text(0, "SPEED mm/s", LEFT + PITCH * len(sp) / 2, 21.5, 2.3, "center")
    d.text(0, "PWR%", 3, TOP + 2.5, 2.3)
    for j, s in enumerate(sp):
        d.text(0, str(s), LEFT + PITCH * j + PITCH / 2, TOP - 2, 2.8, "center")
    cells = []
    k = 0
    for i, p in enumerate(pw):
        y = TOP + PITCH * i
        d.text(0, str(p), LEFT - 3, y + PITCH / 2 + 1.4, 2.8, "right")
        for j, s in enumerate(sp):
            ci = mc.TEST_COLORS[k]; k += 1
            x0 = LEFT + PITCH * j + (PITCH - CELL) / 2
            y0 = y + (PITCH - CELL) / 2
            if t["kind"] == "score":
                yy = y + PITCH / 2
                d.poly(ci, [(x0 - 1, yy), (x0 + CELL + 1, yy)], closed=False)
            else:
                d.rect(ci, x0, y0, CELL, CELL)
            d.layer(ci, f"P{p}_S{s}", "Fill" if t["kind"] == "engrave" else "Line")
            cells.append((ci, p, s))
    d.rect(29, 0, 0, W_, H_)
    d.layer(0, "labels", "Line"); d.layer(29, "frame", "Line")
    return d, cells


def rld_layers(t, cells):
    scan = t["kind"] == "engrave"
    L = [dict(palette=0, speed=LABEL["speed"], min=LABEL["power"], max=LABEL["power"], mode="cut",
              purpose="labels (light mark) - runs first; turn Output off if they cut through")]
    pos = {0: 0}
    for k, (ci, p, s) in enumerate(cells, start=1):
        e = dict(palette=k, speed=s, min=p, max=p, mode="scan" if scan else "cut",
                 purpose=f"{'engrave' if scan else 'cut' if t['kind'] == 'cut' else 'score'} P{p} S{s}")
        if scan:
            e.update(interval=INTERVAL, bidir=True)
        L.append(e); pos[ci] = k
    L.append(dict(palette=len(cells) + 1, speed=FRAME["speed"], min=FRAME["power"], max=FRAME["power"],
                  mode="cut", purpose="frame - runs last, cuts the coupon free"))
    pos[29] = len(cells) + 1
    for e in L:
        e.update(output=True, air=True)
    return L, pos


def to_rld(tpl, d, L, pos):
    x0, y0, x1, y1 = d.bounds()
    bw, bh = tpl.bed
    ox, oy = bw - MARGIN - (x1 - x0), bh - MARGIN
    tr = lambda p: (round(p[0] - x0 + ox, 4), round(oy - (p[1] - y0), 4))
    from make_rld import merge_segments
    shapes = [(pos[ci], [tr(p) for p in pts], closed) for ci, pts, closed in merge_segments(d.items)]
    shapes.sort(key=lambda s: s[0])
    return W.build(tpl, [{k: v for k, v in e.items() if k != "purpose"} for e in L], shapes)


def to_rd(tpl, d, L, pos):
    """Ruida job file: runs from the laser head's position (head = top-right corner)."""
    from rdwriter import Layer as RdLayer, build_rd
    from make_rld import merge_segments
    layers = []
    for e in L:
        c = tpl.color(e["palette"])
        layers.append(RdLayer(speed=e["speed"], min=e["min"], max=e["max"],
                              color=c[0] | c[1] << 8 | c[2] << 16, air=e.get("air", True),
                              seal=W.NEUTRAL["seal"]))
    paths = [(pos[ci], pts, closed) for ci, pts, closed in merge_segments(d.items)]
    return build_rd(layers, paths)


def runsheet(path, jobs, pngs):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import ImageReader
    Wp, Hp = A4; M = 14 * mm
    c = canvas.Canvas(path, pagesize=A4); c.setTitle("Paper calibration run sheet")
    c.setFont("Helvetica-Bold", 15); c.drawString(M, Hp - M - 5 * mm, "Paper calibration (120-250 gsm), Ruida 150W")
    y = Hp - M - 16 * mm
    lines = [
        ("Before running", True),
        ("- Weigh the sheet down at the edges (magnets or tape). Loose paper lifts and flutters.", False),
        ("- Focus on the paper surface. Use LOW air assist: strong air blows the sheet and the coupons.", False),
        ("- Paper flames easily. Stay at the machine, lid closed, extraction on.", False),
        ("- Labels run first at 10% / 700 mm/s. If they cut through on your stock, turn Output off", False),
        ("  for that layer (layer 1 in the list) and run again.", False),
        ("- Power is constant (min = max) on every layer, so corners are cut as fully as straights.", False),
        ("- .rd files (P1, P2) run from the controller from where the head is: jog the head to where", False),
        ("  the TOP-RIGHT corner of the test should be, then Start. Each test is 128 x 138 mm.", False),
        ("- P3 (engrave) is .rld only: open it in RDWorks and send it from there.", False),
        ("", False),
        ("Run order", True),
        ("1. P1 cut-through: note the fastest cell that drops out cleanly (Y), and any scorched edges (B).", False),
        ("2. P2 score: choose a line that folds crisply WITHOUT cutting through. Fold each line to test.", False),
        ("3. P3 engrave: pick the lightest square that is still even, and the darkest one with no burn-through.", False),
        ("", False),
        ("Reading results", True),
        ("- Production cut: back off one step slower than the fastest clean cell, or one power step up.", False),
        ("- Thicker card (300 gsm+) will need the cut grid shifted: edit TESTS in make_paper_cal.py.", False),
        ("- If even 10% / 700 cuts through in P2, your tube fires hard at its minimum: score faster,", False),
        ("  or defocus by 2-3 mm.", False),
    ]
    for txt, bold in lines:
        c.setFont("Helvetica-Bold" if bold else "Helvetica", 10 if bold else 9); c.drawString(M, y, txt); y -= 5.2 * mm
    c.showPage()
    for (t, L), png in zip(jobs, pngs):
        c.setFont("Helvetica-Bold", 14); c.drawString(M, Hp - M - 5 * mm, t["title"])
        c.setFont("Helvetica", 9); c.drawString(M, Hp - M - 11 * mm, f"File: {t['key']}.rld   Layer order = run order")
        ir = ImageReader(png); iw, ih = ir.getSize(); pw_ = 80 * mm; ph = pw_ * ih / iw
        top = Hp - M - 16 * mm
        c.drawImage(ir, M, top - ph, pw_, ph)
        # results grid
        gx = M + pw_ + 10 * mm; cw = (Wp - M - gx - 10 * mm) / 5; ch = min(cw, 12 * mm)
        c.setFont("Helvetica-Bold", 9)
        legend = {"cut": "Y dropped out  ~ needed push  N not through  B burnt",
                  "score": "F folds clean  T cut through  N too faint",
                  "engrave": "write shade 1 (faint) - 5 (dark), B = burnt"}[t["kind"]]
        c.drawString(gx, top - 3 * mm, "Results")
        c.setFont("Helvetica", 7.5); c.drawString(gx, top - 7.5 * mm, legend)
        gy = top - 12 * mm
        for j, s in enumerate(t["speeds"]):
            c.setFont("Helvetica-Bold", 8); c.drawCentredString(gx + 10 * mm + cw * j + cw / 2, gy - 2 * mm, str(s))
        for i, p in enumerate(t["powers"]):
            yy = gy - 4 * mm - ch * (i + 1)
            c.drawRightString(gx + 8 * mm, yy + ch / 2 - 1 * mm, f"{p}%")
            for j in range(5): c.rect(gx + 10 * mm + cw * j, yy, cw, ch)
        ny = gy - 4 * mm - ch * 5 - 8 * mm
        c.setFont("Helvetica", 9)
        for ln in ["Paper / gsm: ______________________", "Chosen: ______ mm/s @ ______ %    Date: ________"]:
            c.drawString(gx, ny, ln); ny -= 6 * mm
        # layer table
        y = min(top - ph, ny) - 10 * mm
        c.setFont("Helvetica-Bold", 8)
        for x, h in ((0, "Layer"), (14, "Mode"), (30, "Speed"), (48, "Power %"), (66, "Purpose")):
            c.drawString(M + x * mm, y, h)
        y -= 4.6 * mm; c.setFont("Helvetica", 7.6)
        for n, e in enumerate(L, start=1):
            for x, v in ((0, str(n)), (14, e["mode"]), (30, f"{e['speed']}"), (48, f"{e['min']} / {e['max']}"), (66, e["purpose"])):
                c.drawString(M + x * mm, y, v)
            y -= 4.2 * mm
        c.showPage()
    c.save()


def main():
    args = sys.argv[1:]
    out = args[2] if len(args) > 2 else "paper_cal"
    os.makedirs(out, exist_ok=True)
    tpl = W.Template(args[0], args[1])
    rows, jobs, pngs = [], [], []
    import cairosvg
    for t in TESTS:
        d, cells = drawing(t)
        L, pos = rld_layers(t, cells)
        open(os.path.join(out, t["key"] + ".rld"), "wb").write(to_rld(tpl, d, L, pos))
        if t["kind"] != "engrave":            # .rd: vector layers only (scan not supported yet)
            open(os.path.join(out, t["key"] + ".rd"), "wb").write(to_rd(tpl, d, L, pos))
        svg = os.path.join(out, t["key"] + ".svg"); d.write_svg(svg)
        png = os.path.join(out, "_" + t["key"] + ".png")
        cairosvg.svg2png(url=svg, write_to=png, output_width=900, background_color="white")
        pngs.append(png); jobs.append((t, L))
        for n, e in enumerate(L, start=1):
            rows.append(dict(file=t["key"] + ".rld", layer=n, mode=e["mode"], speed_mm_s=e["speed"],
                             min_power=e["min"], max_power=e["max"],
                             interval_mm=e.get("interval", ""), purpose=e["purpose"]))
    with open(os.path.join(out, "paper_layers.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    runsheet(os.path.join(out, "paper_run_sheet.pdf"), jobs, pngs)
    print("wrote", out)


if __name__ == "__main__":
    main()
