"""Turns a picture page into a 256-colour PNG, in plain Python. A 2048 x 2048 page takes some seconds."""
import math
import struct
import zlib
from collections import Counter
from itertools import accumulate

SIGN = b"\x89PNG\r\n\x1a\n"


def chunks(data):
    at = 8
    while at + 8 <= len(data):
        n, kind = struct.unpack(">I4s", data[at:at + 8])
        yield kind, data[at + 8:at + 8 + n]
        at += 12 + n


def decode(data):
    """(width, height, RGBA bytes), or None for a kind of PNG that GameMaker doesn't write."""
    if data[:8] != SIGN:
        return None
    idat, plte, trns, head = [], b"", b"", None
    for kind, body in chunks(data):
        if kind == b"IHDR":
            head = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            plte = body
        elif kind == b"tRNS":
            trns = body
        elif kind == b"IDAT":
            idat.append(body)
    if not head:
        return None
    w, h, depth, color, _, _, lace = head
    if depth != 8 or lace or color not in (0, 2, 3, 4, 6) or (trns and color != 3):
        return None
    n = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[color]
    raw, size, rows, prev = zlib.decompress(b"".join(idat)), w * n, [], bytes(w * n)
    for y in range(h):
        at = y * (size + 1)
        kind, row = raw[at], bytearray(raw[at + 1:at + 1 + size])
        if kind == 1:
            for c in range(n):
                row[c::n] = bytes(v & 255 for v in accumulate(row[c::n]))
        elif kind == 2:
            row = bytearray((a + b) & 255 for a, b in zip(row, prev))
        elif kind == 3:
            for i in range(size):
                row[i] = (row[i] + (((row[i - n] if i >= n else 0) + prev[i]) >> 1)) & 255
        elif kind == 4:
            for i in range(min(n, size)):
                row[i] = (row[i] + prev[i]) & 255
            for i in range(n, size):
                a, b, c = row[i - n], prev[i], prev[i - n]
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                row[i] = (row[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(bytes(row))
        prev = row
    flat = b"".join(rows)
    if color == 6:
        return w, h, flat
    out = bytearray(b"\xff" * (w * h * 4))
    if color == 2:
        for c in range(3):
            out[c::4] = flat[c::3]
    elif color == 3:
        for c in range(3):
            out[c::4] = flat.translate(plte[c::3].ljust(256, b"\0")[:256])
        out[3::4] = flat.translate(trns.ljust(256, b"\xff")[:256])
    else:
        for c in range(3):
            out[c::4] = flat[0::n]
        if color == 4:
            out[3::4] = flat[1::2]
    return w, h, bytes(out)


def encode_indexed(w, h, index, palette):
    def part(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    raw = b"".join(b"\0" + index[y * w:(y + 1) * w] for y in range(h))
    plte = b"".join(bytes(p[:3]) for p in palette)
    alpha = bytes(p[3] for p in palette).rstrip(b"\xff")
    packed = None
    for strategy in (zlib.Z_DEFAULT_STRATEGY, zlib.Z_FILTERED):
        z = zlib.compressobj(9, zlib.DEFLATED, 15, 9, strategy)
        new = z.compress(raw) + z.flush()
        packed = new if packed is None or len(new) < len(packed) else packed
    return SIGN + part(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0)) + part(b"PLTE", plte) + \
        (part(b"tRNS", alpha) if alpha else b"") + part(b"IDAT", packed) + part(b"IEND", b"")


def _cut(colors, room):
    """Median cut over [(r, g, b, a, count)]: a list of at most <room> groups."""
    def measure(box):
        n = sum(c[4] for c in box)
        best, axis = 0.0, 0
        for k in range(4):
            mean = sum(c[k] * c[4] for c in box) / n
            var = sum((c[k] - mean) ** 2 * c[4] for c in box)
            if var > best:
                best, axis = var, k
        return best, axis
    boxes = [(measure(colors), colors)]
    while len(boxes) < room:
        i = max(range(len(boxes)), key=lambda j: boxes[j][0][0])
        (spread, axis), box = boxes[i]
        if spread <= 0 or len(box) < 2:
            break
        n = sum(c[4] for c in box)
        mean = sum(c[axis] * c[4] for c in box) / n
        low = [c for c in box if c[axis] <= mean]
        high = [c for c in box if c[axis] > mean]
        if not low or not high:
            break
        boxes[i] = (measure(low), low)
        boxes.append((measure(high), high))
    return [b for _, b in boxes]


def to_256(data, colors=256):
    """(new PNG, mean error per channel 0..255), or None when the picture can't be read."""
    got = decode(data)
    if not got:
        return None
    w, h, rgba = got
    pixels = memoryview(rgba).cast("I")
    count = Counter(pixels)
    little = struct.pack("=I", 1)[0] == 1

    def split(v):
        b = v.to_bytes(4, "little" if little else "big")
        return b[0], b[1], b[2], b[3]
    seen, clear = {}, {}
    shift = 0
    while True:                        # too many colours for plain Python: near ones count as one
        seen.clear()
        clear.clear()
        for v, n in count.items():
            r, g, b, a = split(v)
            key = (r >> shift, g >> shift, b >> shift, a >> shift)
            (clear if a == 0 else seen).setdefault(key, []).append((v, r, g, b, a, n))
        if len(seen) <= 60000 or shift >= 3:
            break
        shift += 1
    # colours under fully clear pixels matter a little: smooth drawing mixes them into the edges
    palette, where = [], {}

    def add(groups, room, force_alpha=None):
        if not groups:
            return
        items = []
        for k, members in groups.items():
            n = sum(m[5] for m in members)
            items.append(tuple(sum(m[c] * m[5] for m in members) / n for c in (1, 2, 3, 4)) + (n, members))
        for box in _cut(items, room):
            n = sum(c[4] for c in box)
            p = [min(255, max(0, round(sum(c[k] * c[4] for c in box) / n))) for k in range(4)]
            if force_alpha is not None:
                p[3] = force_alpha
            for c in box:
                for m in c[5]:
                    where[m[0]] = len(palette)
            palette.append(tuple(p))
    add(clear, min(16, max(1, len(clear))) if len(clear) < 4096 else 16, 0)
    add(seen, colors - len(palette))
    order = sorted(range(len(palette)), key=lambda i: (palette[i][3], sum(palette[i][:3])))   # clear ones first: a shorter tRNS
    rank = {old: new for new, old in enumerate(order)}
    where = {v: rank[i] for v, i in where.items()}
    palette = [palette[i] for i in order]
    error = total = 0
    for v, n in count.items():
        c = split(v)
        if c[3]:
            p = palette[where[v]]
            error += n * sum(((c[k] - p[k]) * c[3] / 255) ** 2 for k in range(3)) + n * (c[3] - p[3]) ** 2
            total += 4 * n
    index = bytes(map(where.__getitem__, pixels))
    return encode_indexed(w, h, index, palette), math.sqrt(error / total) if total else 0.0
