"""Generate P1_cut as .rd from the same drawing and layer settings RDWorks had,
and compare with RDWorks' own export (samples/rd/P1_cut_rdworks.rd) by meaning:
header bounds, every layer's settings, and the cut geometry of every layer."""
import os, struct, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, d) for d in ("src", "tools", "examples")]
import rld_parse as P, rd_compare as C, make_paper_cal as M
from make_rld import merge_segments
from rdwriter import Layer, build_rd

def p1_from_rld(rld_path):
    _, L, _, _ = P.parse(open(rld_path, "rb").read())
    t = M.TESTS[0]
    d, cells = M.drawing(t)
    layers_spec, pos = M.rld_layers(t, cells)
    layers = []
    for x in L:   # settings exactly as stored in the .rld RDWorks exported from
        col = bytes.fromhex(x["color"]); colorref = col[0] | col[1] << 8 | col[2] << 16
        layers.append(Layer(speed=x["speed"], min=x["min"], max=x["max"], min2=x["min2"], max2=x["max2"],
                            color=colorref, air=bool(x["air"]), seal=round(x["seal"], 6),
                            through_power=x["through_power1"], power2_on=bool(x["power2_on"])))
    paths = [(pos[ci], pts, closed) for ci, pts, closed in merge_segments(d.items)]
    return build_rd(layers, paths)

if __name__ == "__main__":
    ref = open(os.path.join(ROOT, "samples/rd/P1_cut_rdworks.rd"), "rb").read()
    out = p1_from_rld(os.path.join(ROOT, "samples/rd/P1_cut.rld"))
    os.makedirs(os.path.join(ROOT, "tests", "out"), exist_ok=True)
    open(os.path.join(ROOT, "tests", "out", "P1_cut_generated.rd"), "wb").write(out)
    ok = C.compare(out, ref, "generated", "RDWorks")
    print("PASS" if ok else "FAIL"); sys.exit(0 if ok else 1)
