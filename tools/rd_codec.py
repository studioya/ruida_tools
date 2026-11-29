"""Ruida .rd scrambling (magic 0x88) and tokenising."""
MAGIC = 0x88
def _sw(x): return (x & 0x7E) | ((x & 1) << 7) | ((x & 0x80) >> 7)
def unscramble(b, m=MAGIC): return bytes(_sw(((x - 1) & 0xFF) ^ m) for x in b)
def scramble(b, m=MAGIC): return bytes(((_sw(x) ^ m) + 1) & 0xFF for x in b)
def tokens(d):
    out, i = [], 0
    while i < len(d):
        j = i + 1
        while j < len(d) and d[j] < 0x80: j += 1
        out.append(d[i:j]); i = j
    return out
