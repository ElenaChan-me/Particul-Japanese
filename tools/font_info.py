#!/usr/bin/env python3
"""
Report a TrueType font's name records and Unicode coverage.

Phase 4 of the MOD needs a hard answer to "can the shipped font draw Japanese?"
Guessing from file size is not good enough, so this parses the real `name` and
`cmap` tables and reports which Unicode blocks are actually covered.

READ-ONLY, no external dependencies. Usage:
    py tools/font_info.py <font.ttf> [font.ttf ...]
"""
import struct
import sys
from pathlib import Path

NAME_IDS = {
    1: "Family",
    2: "Subfamily",
    4: "Full name",
    6: "PostScript name",
    8: "Manufacturer",
    9: "Designer",
    13: "License",
}

# Blocks that matter for a Japanese localisation, plus Latin for a baseline.
BLOCKS = [
    ("Basic Latin", 0x0020, 0x007E),
    ("Latin-1 Supplement", 0x00A0, 0x00FF),
    ("CJK Symbols & Punctuation", 0x3000, 0x303F),
    ("Hiragana", 0x3040, 0x309F),
    ("Katakana", 0x30A0, 0x30FF),
    ("CJK Unified Ideographs", 0x4E00, 0x9FFF),
    ("Halfwidth/Fullwidth Forms", 0xFF00, 0xFFEF),
]


def read_table_dir(data: bytes) -> dict[str, tuple[int, int]]:
    num_tables = struct.unpack(">H", data[4:6])[0]
    tables = {}
    for i in range(num_tables):
        off = 12 + i * 16
        tag = data[off : off + 4].decode("latin-1")
        offset, length = struct.unpack(">II", data[off + 8 : off + 16])
        tables[tag] = (offset, length)
    return tables


def parse_name(data: bytes, offset: int) -> dict[str, str]:
    count, string_off = struct.unpack(">HH", data[offset + 2 : offset + 6])
    storage = offset + string_off
    out: dict[str, str] = {}
    for i in range(count):
        rec = offset + 6 + i * 12
        pid, eid, lid, nid, length, off = struct.unpack(">HHHHHH", data[rec : rec + 12])
        if nid not in NAME_IDS:
            continue
        raw = data[storage + off : storage + off + length]
        try:
            text = raw.decode("utf-16-be") if pid == 3 else raw.decode("latin-1")
        except Exception:
            continue
        out.setdefault(NAME_IDS[nid], text.strip())
    return out


def parse_cmap(data: bytes, offset: int) -> set[int]:
    """Return the set of Unicode code points the font maps to a glyph."""
    n_tables = struct.unpack(">H", data[offset + 2 : offset + 4])[0]
    best = None
    for i in range(n_tables):
        rec = offset + 4 + i * 8
        pid, eid, sub_off = struct.unpack(">HHI", data[rec : rec + 8])
        # Prefer Windows Unicode BMP (3,1) then Unicode full (3,10) / (0,x).
        score = {(3, 10): 4, (3, 1): 3, (0, 4): 2, (0, 3): 2}.get((pid, eid), 1)
        if best is None or score > best[0]:
            best = (score, offset + sub_off)
    if best is None:
        return set()

    sub = best[1]
    fmt = struct.unpack(">H", data[sub : sub + 2])[0]
    cps: set[int] = set()

    if fmt == 4:
        seg_x2 = struct.unpack(">H", data[sub + 6 : sub + 8])[0]
        seg = seg_x2 // 2
        ends = struct.unpack(f">{seg}H", data[sub + 14 : sub + 14 + seg_x2])
        starts_off = sub + 16 + seg_x2
        starts = struct.unpack(f">{seg}H", data[starts_off : starts_off + seg_x2])
        for s, e in zip(starts, ends):
            if s == 0xFFFF:
                continue
            cps.update(range(s, min(e, 0xFFFE) + 1))
    elif fmt == 12:
        n_groups = struct.unpack(">I", data[sub + 12 : sub + 16])[0]
        for g in range(n_groups):
            go = sub + 16 + g * 12
            start, end, _gid = struct.unpack(">III", data[go : go + 12])
            cps.update(range(start, min(end, start + 0x10000) + 1))
    elif fmt == 6:
        first, cnt = struct.unpack(">HH", data[sub + 6 : sub + 10])
        cps.update(range(first, first + cnt))
    return cps


def report(path: Path) -> None:
    data = path.read_bytes()
    print(f"=== {path.name}  ({len(data):,} bytes) ===")
    try:
        tables = read_table_dir(data)
    except Exception as exc:
        print(f"  ! could not read table directory: {exc}")
        return
    print(f"  tables: {' '.join(sorted(tables))}")

    if "name" in tables:
        for k, v in parse_name(data, tables["name"][0]).items():
            print(f"  {k:16s}: {v[:110]}")

    if "cmap" not in tables:
        print("  ! no cmap table")
        return
    cps = parse_cmap(data, tables["cmap"][0])
    print(f"  mapped code points: {len(cps)}")
    for label, lo, hi in BLOCKS:
        have = sum(1 for c in cps if lo <= c <= hi)
        total = hi - lo + 1
        pct = 100.0 * have / total
        mark = "OK " if pct > 50 else ("part" if have else "NONE")
        print(f"    {mark:4s} {label:28s} {have:5d}/{total:<5d} ({pct:5.1f}%)")
    print()


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    for p in sys.argv[1:]:
        report(Path(p))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
