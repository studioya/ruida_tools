"""
Ruida .rd job writer (vector cut layers), matching the structure RDWorks V8.01.24
writes when it exports a job (decoded from samples/rd/P1_cut_rdworks.rd).

Command names and number encodings follow MeerK40t's meerk40t/ruida/rdjob.py
(MIT licence, (c) 2021 meerk40t).

Coordinates in the file are relative to the laser head's position when the job
starts ("current position" origin, D8 12): the artwork's TOP-RIGHT corner sits at
the head; x is negative to the left, y positive towards the front.

    from rdwriter import Layer, build_rd
    layers = [Layer(speed=100, min=12, max=12, color=0x0000FF)]
    paths  = [(0, [(0, 0), (20, 0), (20, 10), (0, 10)], True)]   # mm, y DOWN
    open("job.rd", "wb").write(build_rd(layers, paths))

Scan (engrave) layers are not supported yet.
"""
from dataclasses import dataclass

MAGIC = 0x88
REL_LIMIT = 8191          # µm; larger steps use absolute coordinates

# Constant header fields copied from RDWorks' export (meaning unknown, see docs).
E7_32 = bytes.fromhex("e7 32 01 50 2c 3a 0b 01 50 2c 3a 0b")
E7_04 = bytes.fromhex("e7 04 00 01 00 01 00 00 00 00 00 00 00 00 00 00")


def _sw(x):
    return (x & 0x7E) | ((x & 1) << 7) | ((x & 0x80) >> 7)


def scramble(data, magic=MAGIC):
    return bytes(((_sw(x) ^ magic) + 1) & 0xFF for x in data)


def unscramble(data, magic=MAGIC):
    return bytes(_sw(((x - 1) & 0xFF) ^ magic) for x in data)


def e35(v):
    v = int(v) & ((1 << 35) - 1)
    return bytes([(v >> 28) & 0x7F, (v >> 21) & 0x7F, (v >> 14) & 0x7F, (v >> 7) & 0x7F, v & 0x7F])


def e14(v):
    v = int(v) & 0x3FFF
    return bytes([(v >> 7) & 0x7F, v & 0x7F])


def power(p):                       # % -> 14 bit, truncated as RDWorks does
    return e14(p * 16383 / 100.0)


def speed(mm_s):                    # mm/s -> µm/s
    return e35(round(mm_s * 1000))


@dataclass
class Layer:
    speed: float                    # mm/s
    min: float                      # % power 1
    max: float
    color: int = 0                  # COLORREF 0x00BBGGRR (RDWorks layer color)
    min2: float = 30.0
    max2: float = 30.0
    air: bool = True
    seal: float = 0.0               # mm of overcut past the start of closed paths
    through_power: float = 0.0      # % (0 = off)
    power2_on: bool = False
    open_delay: float = 0.0         # ms
    close_delay: float = 0.0        # ms

    def flags(self):
        return 0x31 | (0x02 if self.power2_on else 0) | (0x0C if self.through_power > 0 else 0)


def _to_um(p, anchor):
    return (round((p[0] - anchor[0]) * 1000), round((p[1] - anchor[1]) * 1000))


class _Stream:
    def __init__(self):
        self.b = bytearray()
        self.pos = None

    def add(self, *parts):
        for p in parts:
            self.b += p

    def go(self, pt, cut):
        x, y = pt
        if self.pos is None:
            self.add(b"\xa8" if cut else b"\x88", e35(x), e35(y))
        else:
            dx, dy = x - self.pos[0], y - self.pos[1]
            if dx == 0 and dy == 0:
                return
            if abs(dx) > REL_LIMIT or abs(dy) > REL_LIMIT:
                self.add(b"\xa8" if cut else b"\x88", e35(x), e35(y))
            elif dy == 0:
                self.add(b"\xaa" if cut else b"\x8a", e14(dx))
            elif dx == 0:
                self.add(b"\xab" if cut else b"\x8b", e14(dy))
            else:
                self.add(b"\xa9" if cut else b"\x89", e14(dx), e14(dy))
        self.pos = (x, y)


def build_rd(layers, paths, scrambled=True):
    """layers: list of Layer (index = part number = run order).
    paths: (layer_index, [(x, y), ...] in mm with y DOWN, closed).
    Layers run in list order; paths within a layer in the order given."""
    pts = [p for _, ps, _ in paths for p in ps]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    anchor = (max(xs), min(ys))                       # top-right of the artwork
    w, h = round((max(xs) - min(xs)) * 1000), round((max(ys) - min(ys)) * 1000)

    s = _Stream()
    s.add(b"\xd8\x12", E7_32, b"\xd8\x00", b"\xe7\x06", e35(0), e35(0), b"\xe7\x38\x00")
    s.add(b"\xe7\x03", e35(-w), e35(0), b"\xe7\x07", e35(0), e35(h), E7_04, b"\xe7\x05\x00")
    for i, L in enumerate(layers):
        s.add(b"\xc9\x04", bytes([i]), speed(L.speed),
              b"\xc6\x31", bytes([i]), power(L.min), b"\xc6\x32", bytes([i]), power(L.max),
              b"\xc6\x41", bytes([i]), power(L.min2), b"\xc6\x42", bytes([i]), power(L.max2),
              b"\xca\x06", bytes([i]), e35(L.color))
    s.add(b"\xca\x22", bytes([len(layers) - 1]))

    for i, L in enumerate(layers):
        mine = [(ps, closed) for li, ps, closed in paths if li == i]
        if not mine:
            continue
        tp = L.through_power if L.through_power > 0 else 10.0
        s.add(b"\xca\x01\x00", b"\xca\x02", bytes([i]), b"\xca\x01\x30", b"\xca\x01\x10",
              b"\xca\x01\x13" if L.air else b"\xca\x01\x12",
              b"\xc9\x02", speed(L.speed),
              b"\xc6\x12", e35(round(L.open_delay * 1000)), b"\xc6\x13", e35(round(L.close_delay * 1000)),
              b"\xc6\x50", power(tp), b"\xc6\x51", power(tp),
              b"\xc6\x01", power(L.min), b"\xc6\x02", power(L.max),
              b"\xc6\x21", power(L.min2), b"\xc6\x22", power(L.max2),
              b"\xca\x03", bytes([L.flags()]), b"\xca\x10\x00")
        s.pos = None
        for ps, closed in mine:
            um = [_to_um(p, anchor) for p in ps]
            if closed and um[0] != um[-1]:
                um.append(um[0])
            s.go(um[0], cut=False)
            for q in um[1:]:
                s.go(q, cut=True)
            if closed and L.seal > 0 and len(um) > 1:
                (x0, y0), (x1, y1) = um[0], um[1]
                seg = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
                if seg > 0:
                    k = min(L.seal * 1000, seg) / seg
                    s.go((round(x0 + (x1 - x0) * k), round(y0 + (y1 - y0) * k)), cut=True)
    s.add(b"\xe7\x00", b"\xd7")
    return scramble(bytes(s.b)) if scrambled else bytes(s.b)
