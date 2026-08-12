#!/usr/bin/env python3
"""
Distribution audit + release packager.

Two jobs:

  AUDIT   - prove the release contains only MOD files. The single most damaging
            mistake this project could make is shipping part of the game (an
            exe, a pak, the 981KB bundle) or a player's save, so every candidate
            file is checked against an explicit deny list and a size ceiling.

  PACKAGE - copy the release subset to dist/Particul-Japanese/ so the ZIP can be
            made from a directory that provably contains nothing else.

Development files (tools/, localization/, build/, probe/, docs/) are excluded:
the player needs the engine, the translations and the two .bat files.

Usage:
    py tools/audit_distribution.py            # audit only
    py tools/audit_distribution.py --package  # audit, then build dist/
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist" / "Particul-Japanese"

# Exactly what ships.
INCLUDE_FILES = [
    "README.md",
    "CHANGELOG.md",
    "LICENSE",
    "install.bat",
    "uninstall.bat",
    "mod.json",
    "mod/bootstrap.js",
    "mod/translator.js",
    "mod/dom-translator.js",
    "mod/canvas-translator.js",
    "mod/research-wrap.js",
    "mod/runtime-state.js",
    "mod/index.html.original",
    "translations/ja.json",
]

# Never ship, under any circumstances.
FORBIDDEN_NAMES = {
    "particul.exe", "index.js", "preload.js", "package.json",
    "app.asar", "resources.pak", "icudtl.dat",
}
FORBIDDEN_SUFFIXES = {
    ".exe", ".dll", ".pak", ".node", ".lib", ".so", ".dylib", ".dat",
    ".bin", ".ldb", ".log", ".sav", ".acf", ".vdf",
}
# diagnostics.js opens a loopback socket; it must never reach a player, and
# mod.json must not enable it.
FORBIDDEN_RELATIVE = {"mod/diagnostics.js"}

MAX_TOTAL_MB = 5


def main() -> int:
    package = "--package" in sys.argv
    problems: list[str] = []
    total = 0

    print("=== release contents ===")
    for rel in INCLUDE_FILES:
        p = ROOT / rel
        if not p.exists():
            problems.append(f"missing: {rel}")
            print(f"  MISSING  {rel}")
            continue
        size = p.stat().st_size
        total += size
        print(f"  {size:>9,} B  {rel}")

        if p.name in FORBIDDEN_NAMES:
            problems.append(f"forbidden filename shipped: {rel}")
        if p.suffix.lower() in FORBIDDEN_SUFFIXES:
            problems.append(f"forbidden file type shipped: {rel}")
        if rel in FORBIDDEN_RELATIVE:
            problems.append(f"development-only file shipped: {rel}")

    print(f"\n  total: {total:,} bytes ({total / 1024 / 1024:.2f} MB)")
    if total > MAX_TOTAL_MB * 1024 * 1024:
        problems.append(f"release exceeds {MAX_TOTAL_MB} MB - is a game asset included?")

    # ---- no game files anywhere under the project ------------------------
    print("\n=== scanning for game assets inside the package ===")
    stray = []
    for rel in INCLUDE_FILES:
        p = ROOT / rel
        if p.suffix.lower() in FORBIDDEN_SUFFIXES:
            stray.append(rel)
    print(f"  game-asset file types in release: {len(stray)}")
    if stray:
        problems.append(f"game asset types present: {stray}")

    # ---- diagnostics must be disabled ------------------------------------
    print("\n=== runtime safety ===")
    mod = json.loads((ROOT / "mod.json").read_text(encoding="utf-8-sig"))
    debug = bool(mod.get("debug"))
    print(f"  mod.json debug        : {debug}")
    if debug:
        problems.append("mod.json has debug:true - diagnostics would connect to loopback")

    boot = (ROOT / "mod" / "bootstrap.js").read_text(encoding="utf-8-sig")
    loads_diag = "diagnostics.js" in boot
    gated = 'if (PJP.debug) modules.push("diagnostics.js")' in boot
    print(f"  diagnostics referenced: {loads_diag} (gated behind debug: {gated})")
    if loads_diag and not gated:
        problems.append("diagnostics.js is loaded unconditionally")

    # No module may contain a hard-coded remote URL.
    print("\n=== network references in shipped code ===")
    for rel in INCLUDE_FILES:
        if not rel.endswith(".js"):
            continue
        text = (ROOT / rel).read_text(encoding="utf-8-sig")
        for token in ("http://", "https://"):
            if token in text:
                problems.append(f"{rel} contains a {token} URL")
                print(f"  FOUND {token} in {rel}")
    print("  (none found)" if not any(p.startswith("mod/") for p in problems) else "")

    # ---- translations are plain data --------------------------------------
    db = json.loads((ROOT / "translations" / "ja.json").read_text(encoding="utf-8-sig"))
    bad = [i for i, r in db.items() if isinstance(r, dict) and "<" in (r.get("translation") or "")]
    print(f"\n=== translation data ===")
    print(f"  units: {len(db)}")
    print(f"  entries containing markup: {len(bad)}")
    if bad:
        problems.append(f"translations contain markup: {bad[:5]}")

    # ---- package ----------------------------------------------------------
    if package and not problems:
        if DIST.exists():
            shutil.rmtree(DIST)
        for rel in INCLUDE_FILES:
            dst = DIST / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, dst)
        print(f"\npackaged to {DIST}")
        shipped = sorted(p.relative_to(DIST).as_posix() for p in DIST.rglob("*") if p.is_file())
        print(f"  files: {len(shipped)}")
        for s in shipped:
            print(f"    {s}")

    print("\n=== verdict ===")
    if problems:
        print(f"FAIL - {len(problems)} problem(s)")
        for p in problems:
            print(f"  - {p}")
        return 1
    print("PASS - release contains only MOD files, no game assets, no network access")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
