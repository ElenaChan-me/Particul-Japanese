#!/usr/bin/env python3
"""
Determine Electron's app-resolution search order WITHOUT touching the game.

The distribution question "can a MOD load without modifying any existing game
file?" hinges on one detail: when both resources/app/ and resources/app.asar
exist, which does Electron load? If 'app' is searched first, dropping in an
app.asar shim does nothing and the folder-only install is impossible.

Rather than experiment on the live installation (a broken shim would stop the
game launching), read the answer out of the binary. Electron's browser
bootstrap contains the literal search-path list and the surrounding source,
compiled into the executable as UTF-8 and/or UTF-16 text.

READ-ONLY. Usage:
    py tools/find_app_search_order.py <electron.exe>
"""
import re
import sys
from pathlib import Path

NEEDLES = [
    b"default_app.asar",
    b"app.asar",
    b"Unable to find a valid app",
    b"electron/js2c",
]

WINDOW = 700


def contexts(data: bytes, needle: bytes, encoding: str, limit: int = 6):
    """Yield readable text around each occurrence of needle."""
    out = []
    start = 0
    while len(out) < limit:
        i = data.find(needle, start)
        if i == -1:
            break
        start = i + len(needle)
        lo = max(0, i - WINDOW // 2)
        chunk = data[lo : i + WINDOW // 2]
        try:
            text = chunk.decode(encoding, "replace")
        except Exception:
            continue
        # Collapse unprintable runs so the real source lines stand out.
        text = re.sub(r"[^\x20-\x7e\n]+", " ", text)
        text = re.sub(r" {3,}", "  ", text)
        out.append((i, text))
    return out


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2

    path = Path(sys.argv[1])
    data = path.read_bytes()
    print(f"scanning {path.name} ({len(data):,} bytes)\n")

    for needle in NEEDLES:
        for enc, probe in (("utf-8", needle), ("utf-16-le", needle.decode().encode("utf-16-le"))):
            found = contexts(data, probe, enc)
            if not found:
                continue
            print(f"=== {needle.decode()}  [{enc}]  {len(found)} hit(s) shown ===")
            for off, text in found:
                print(f"--- offset 0x{off:X} ---")
                print(text.strip())
                print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
