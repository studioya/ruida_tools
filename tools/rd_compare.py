"""Compare two .rd jobs by meaning: per-layer settings and the set of cut segments
(absolute µm, direction-independent). Order of execution is ignored."""
import sys, collections
sys.path.insert(0, __import__('os').path.dirname(__file__))
from rd_codec import unscramble, tokens
def s35(d):
    v = 0
    for x in d: v = (v << 7) | x
    return v - (1 << 35) if v >= (1 << 34) else v
def s14(d):
    v = (d[0] << 7) | d[1]
    return v - (1 << 14) if v >= (1 << 13) else v
def u14(d): return (d[0] << 7) | d[1]
def analyse(b):
    d = unscramble(b); part = None; pos = None
    settings = collections.defaultdict(dict); segs = collections.defaultdict(collections.Counter); header = {}
    for t in tokens(d):
        c, a = t[:2], t
        if c == b'\xca\x02': part = t[2]; pos = None; continue
        if part is None:
            if t[:2] in (b'\xe7\x03', b'\xe7\x07'): header[t[:2].hex()] = (s35(t[2:7]), s35(t[7:12]))
            if t[:2] == b'\xc9\x04': settings[t[2]]['part_speed'] = s35(t[3:8])
            if t[:2] in (b'\xc6\x31', b'\xc6\x32', b'\xc6\x41', b'\xc6\x42'): settings[t[2]]['part_' + t[1:2].hex()] = u14(t[3:5])
            if t[:2] == b'\xca\x06': settings[t[2]]['color'] = s35(t[3:8])
            continue
        op = t[0]
        if op in (0x88, 0xa8): new = (s35(t[1:6]), s35(t[6:11]))
        elif op in (0x89, 0xa9): new = (pos[0] + s14(t[1:3]), pos[1] + s14(t[3:5]))
        elif op in (0x8a, 0xaa): new = (pos[0] + s14(t[1:3]), pos[1])
        elif op in (0x8b, 0xab): new = (pos[0], pos[1] + s14(t[1:3]))
        else:
            if t[:2] in (b'\xc9\x02',): settings[part]['speed'] = s35(t[2:7])
            elif t[0] == 0xc6 and len(t) >= 4: settings[part]['c6' + t[1:2].hex()] = u14(t[2:4]) if len(t) == 4 else s35(t[2:7])
            elif t[:2] in (b'\xca\x03', b'\xca\x10'): settings[part][t[:2].hex()] = t[2]
            elif t[:3] in (b'\xca\x01\x12', b'\xca\x01\x13'): settings[part]['air'] = t[2]
            continue
        if op >= 0xa8:
            seg = tuple(sorted([pos, new])); segs[part][seg] += 1
        pos = new
    return header, settings, segs
def compare(a, b, label_a='A', label_b='B', tol=5):
    ha, sa, ga = analyse(a); hb, sb, gb = analyse(b); ok = True
    if ha != hb: ok = False; print('header bounds differ', ha, hb)
    for p in sorted(set(sa) | set(sb)):
        if sa.get(p) != sb.get(p):
            ok = False; print(f'layer {p} settings differ:\n   {label_a}: {sa.get(p)}\n   {label_b}: {sb.get(p)}')
    def samples(segs, min_len):
        """Points every 0.2 mm along all segments longer than min_len (µm)."""
        pts = []
        for (p, q), n in segs.items():
            L = ((q[0] - p[0]) ** 2 + (q[1] - p[1]) ** 2) ** 0.5
            if L <= min_len: continue
            k = max(1, int(L // 200))
            pts += [(p[0] + (q[0] - p[0]) * i / k, p[1] + (q[1] - p[1]) * i / k) for i in range(k + 1)]
        return pts
    def covered(pts, segs, tol):
        def dist(pt, p, q):
            vx, vy = q[0] - p[0], q[1] - p[1]; L2 = vx * vx + vy * vy
            t = 0 if L2 == 0 else max(0, min(1, ((pt[0] - p[0]) * vx + (pt[1] - p[1]) * vy) / L2))
            return ((pt[0] - p[0] - t * vx) ** 2 + (pt[1] - p[1] - t * vy) ** 2) ** 0.5
        S = list(segs)
        return [pt for pt in pts if min(dist(pt, p, q) for p, q in S) > tol]
    for p in sorted(set(ga) | set(gb)):
        stub = 100   # µm: ignore seal overcut stubs (start point is RDWorks' optimiser's choice)
        miss_b = covered(samples(ga.get(p, {}), stub), gb.get(p, {}), tol)
        miss_a = covered(samples(gb.get(p, {}), stub), ga.get(p, {}), tol)
        if miss_a or miss_b:
            ok = False
            print(f"layer {p} geometry differs: {len(miss_b)} points of {label_a} not on {label_b}, {len(miss_a)} the other way", (miss_b or miss_a)[:3])
    return ok
if __name__ == '__main__':
    a, b = open(sys.argv[1], 'rb').read(), open(sys.argv[2], 'rb').read()
    print('EQUIVALENT' if compare(a, b, sys.argv[1], sys.argv[2]) else 'DIFFERENT')
