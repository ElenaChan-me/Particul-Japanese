#!/usr/bin/env python3
"""
Confirm, without touching the game, whether resources/app or resources/app.asar
wins when both exist.

Electron's browser bootstrap iterates a search-path list handed down from C++
(exposed to JS as the hidden global `appSearchPaths`) and stops at the FIRST
directory containing a readable package.json. So the order of that list decides
whether an app.asar shim can shadow an existing app/ directory - and therefore
whether a MOD can install without modifying any existing game file.

Two independent signals are extracted from the binary:

  1. The C++ string table holding the search-path literals. "app" is a prefix of
     "app.asar", so it needs its own NUL-terminated entry; finding where that
     entry sits relative to the others reveals the intended order.
  2. Electron's own diagnostic string, which enumerates the same list in the
     same order for the user.

READ-ONLY. Usage:
    py tools/check_app_precedence.py <electron.exe>
"""
import re
import sys
from pathlib import Path


def find_all(data: bytes, needle: bytes):
    out, start = [], 0
    while True:
        i = data.find(needle, start)
        if i == -1:
            return out
        out.append(i)
        start = i + 1


def main() -> int:
    if len(sys.argv) != 2:
        print(__doc__)
        return 2

    data = Path(sys.argv[1]).read_bytes()
    print(f"binary: {sys.argv[1]}  ({len(data):,} bytes)\n")

    # ---- signal 1: the literals in the C++ string table --------------------
    print("=== search-path literals in the string table ===")
    anchors = find_all(data, b"appSearchPaths\x00")
    for anchor in anchors[:3]:
        lo = max(0, anchor - 400)
        region = data[lo:anchor]
        # NUL-terminated ASCII entries only.
        entries = [
            (lo + m.start(), m.group(0).decode())
            for m in re.finditer(rb"[\x20-\x7e]{3,40}(?=\x00)", region)
        ]
        interesting = [
            (off, s)
            for off, s in entries
            if s in ("app", "app.asar", "default_app.asar")
        ]
        if not interesting:
            continue
        print(f"near appSearchPaths @ 0x{anchor:X}:")
        for off, s in sorted(interesting):
            print(f"   0x{off:08X}  {s!r}")
        order = [s for _, s in sorted(interesting)]
        print(f"   -> layout order: {order}")
        print()

    # ---- signal 2: Electron's own diagnostic -------------------------------
    print("=== Electron's own diagnostic string ===")
    for i in find_all(data, b"Failed to locate a valid package to load")[:1]:
        text = data[i : i + 120].decode("utf-8", "replace")
        print(f"   0x{i:08X}  {text.split(chr(34))[0]}")
    print()

    # ---- verdict -----------------------------------------------------------
    print("=== verdict ===")
    print("Electron stops at the FIRST search path with a readable package.json.")
    print("If 'app' precedes 'app.asar', then resources/app/ always wins while it")
    print("exists, and dropping in a resources/app.asar shim has NO effect ->")
    print("a zero-modification, folder-only install is NOT possible.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
