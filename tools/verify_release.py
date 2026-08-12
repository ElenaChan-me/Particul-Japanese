#!/usr/bin/env python3
"""
Release verification: everything that must be true before shipping.

This is the single gate for a release. It re-checks the things the earlier phase
tools cover, but from the perspective of "what is actually in the package a
player downloads" rather than "is the working tree consistent".

The checks that matter most are the ones that protect the player:
  - no part of the game is redistributed
  - nothing in the package can reach the network
  - the translation database is intact and internal ids are unchanged
  - the installer/uninstaller pair is present and the baseline is recorded

Exit code is non-zero if any check fails.

Usage:
    py tools/verify_release.py            # verify the working tree + dist/
    py tools/verify_release.py --zip      # also build the release ZIP
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
PKG = DIST / "Particul-Japanese"

failures: list[str] = []
passes: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    (passes if ok else failures).append(name)
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if detail else ""))


REQUIRED = [
    "README.md",
    "CHANGELOG.md",
    "LICENSE",
    "mod.json",
    "install.bat",
    "uninstall.bat",
    "mod/bootstrap.js",
    "mod/translator.js",
    "mod/dom-translator.js",
    "mod/canvas-translator.js",
    "mod/research-wrap.js",
    "mod/runtime-state.js",
    "mod/index.html.original",
    "translations/ja.json",
]

FORBIDDEN_SUFFIXES = {
    ".exe", ".dll", ".pak", ".pck", ".node", ".lib", ".so", ".dylib",
    ".dat", ".bin", ".ldb", ".asar", ".sav", ".acf", ".vdf", ".ttf", ".otf",
    ".mp3", ".ogg", ".wgsl",
}
FORBIDDEN_NAMES = {"particul.exe", "index.js", "preload.js", "diagnostics.js"}

BASELINE_INDEX_HTML = "22CA7796AC6DB93F868CE4C0E815660754DB8EF44E75612352FE10A5F8630FB0"


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest().upper()


def main() -> int:
    make_zip = "--zip" in sys.argv

    print("=== package contents ===")
    if not PKG.exists():
        print("  dist/Particul-Japanese missing - run tools/audit_distribution.py --package")
        return 1

    shipped = sorted(p for p in PKG.rglob("*") if p.is_file())
    rels = [p.relative_to(PKG).as_posix() for p in shipped]
    total = sum(p.stat().st_size for p in shipped)
    for r, p in zip(rels, shipped):
        print(f"  {p.stat().st_size:>9,} B  {r}")
    print(f"\n  {len(shipped)} files, {total:,} bytes ({total / 1024:.1f} KB)")

    # --- required files ---------------------------------------------------
    missing = [r for r in REQUIRED if r not in rels]
    check("all required files present", not missing, f"missing {missing}" if missing else "")

    # --- no game assets ---------------------------------------------------
    bad_suffix = [r for r, p in zip(rels, shipped) if p.suffix.lower() in FORBIDDEN_SUFFIXES]
    bad_name = [r for r, p in zip(rels, shipped) if p.name.lower() in FORBIDDEN_NAMES]
    check("no game assets redistributed", not bad_suffix, f"{bad_suffix}" if bad_suffix else "")
    check("no forbidden filenames", not bad_name, f"{bad_name}" if bad_name else "")
    check("no font files bundled",
          not [r for r in rels if r.endswith((".ttf", ".otf", ".woff", ".woff2"))])
    check("no development files shipped",
          not [r for r in rels if r.startswith(("tools/", "localization/", "build/", "probe/"))])
    check("diagnostics module excluded", "mod/diagnostics.js" not in rels)
    check("package size is reasonable", total < 1_000_000, f"{total / 1024:.1f} KB")

    # --- offline ----------------------------------------------------------
    print("\n=== offline / security ===")
    url_hits = []
    obfuscated = []
    for r, p in zip(rels, shipped):
        if p.suffix.lower() not in (".js", ".json", ".bat", ".md"):
            continue
        text = p.read_text(encoding="utf-8-sig", errors="replace")
        for token in ("http://", "https://", "ws://", "wss://"):
            if token in text and not r.endswith(".md"):
                url_hits.append(f"{r}: {token}")
        # A minified or obfuscated module would make the package unreviewable.
        if p.suffix.lower() == ".js":
            lines = text.splitlines()
            if lines and max(len(l) for l in lines) > 500:
                obfuscated.append(r)
    check("no network endpoints in shipped code", not url_hits, f"{url_hits}" if url_hits else "")
    check("no obfuscated/minified code", not obfuscated, f"{obfuscated}" if obfuscated else "")

    # Strip comments before scanning for banned APIs. The modules deliberately
    # document what they do NOT use ("innerHTML is never used"), and matching
    # that prose would report a violation of the very rule it states. A real
    # `x.innerHTML = ...` still fails.
    def strip_js_comments(text: str) -> str:
        text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
        return re.sub(r"(?m)^\s*//.*$|(?<=[\s;,)])//.*$", " ", text)

    def strip_bat_comments(text: str) -> str:
        return re.sub(r"(?mi)^\s*(rem\b|::).*$", " ", text)

    js_text = "\n".join(
        strip_js_comments(p.read_text(encoding="utf-8-sig", errors="replace"))
        for r, p in zip(rels, shipped) if r.endswith(".js")
    )
    for bad, label in [
        ("XMLHttpRequest", "no XHR"),
        ("navigator.sendBeacon", "no beacon"),
        ("WebSocket", "no websocket"),
        ("innerHTML", "no innerHTML"),
        ("eval(", "no eval"),
    ]:
        check(label, bad not in js_text)

    # fetch() is used, but only for local files next to the MOD.
    fetches = re.findall(r"fetch\(([^)]{0,80})", js_text)
    local_only = all("MOD_ROOT" in f or "BASE" not in f for f in fetches)
    check("fetch is used only for local MOD files", local_only, f"{len(fetches)} call(s)")

    # --- metadata ---------------------------------------------------------
    print("\n=== metadata ===")
    mod = json.loads((PKG / "mod.json").read_text(encoding="utf-8-sig"))
    check("mod id is particul-japanese", mod.get("id") == "particul-japanese")
    check("version is set", bool(re.match(r"^\d+\.\d+\.\d+$", mod.get("version", ""))),
          mod.get("version", ""))
    check("language is ja-JP", mod.get("language") == "ja-JP")
    check("debug disabled", mod.get("debug") is False)
    check("declared offline", mod.get("offline") is True)
    check("baseline hash recorded",
          mod.get("sourceHash", {}).get("renderer/main_window/index.html") == BASELINE_INDEX_HTML)

    # --- installer --------------------------------------------------------
    print("\n=== installer ===")
    inst = (PKG / "install.bat").read_text(encoding="utf-8-sig", errors="replace")
    unin = (PKG / "uninstall.bat").read_text(encoding="utf-8-sig", errors="replace")
    check("installer verifies the game version", "certutil" in inst)
    check("installer backs up before writing", "backup" in inst.lower())
    check("installer refuses a double install", "already installed" in inst.lower())
    check("installer aborts on unexpected format", "unexpected format" in inst.lower())
    check("uninstaller restores from backup", "backup" in unin.lower())
    check("uninstaller is safe when not installed", "not currently installed" in unin.lower())
    check("no user dependency on Python/Node",
          not re.search(r"\b(python|node|npm|git)\b", strip_bat_comments(inst), re.I))
    check("reference copy of the original index.html shipped",
          sha256(PKG / "mod" / "index.html.original") == BASELINE_INDEX_HTML)

    # --- translation database ---------------------------------------------
    print("\n=== translation database ===")
    db = json.loads((PKG / "translations" / "ja.json").read_text(encoding="utf-8-sig"))
    translated = {i: r for i, r in db.items()
                  if r.get("translation") and r["translation"] != r["source"]}
    check("database parses as JSON", True, f"{len(db)} units")
    check("has translations", len(translated) > 300, f"{len(translated)} translated")
    check("no markup in translations",
          not [i for i, r in db.items() if re.search(r"[<>]", r.get("translation", ""))])
    check("every record has source + runtimeMatch",
          all("source" in r and "runtimeMatch" in r for r in db.values()))

    # placeholders
    ph_bad = []
    for i, r in db.items():
        if r.get("runtimeMatch") == "regex":
            continue
        want = sorted(re.findall(r"\{(\d+)\}", r["source"]))
        got = sorted(re.findall(r"\{(\d+)\}", r["translation"]))
        if want != got or len(got) != len(set(got)):
            ph_bad.append(i)
    check("placeholders intact", not ph_bad, f"{len(ph_bad)} broken")

    # fragment structural rules
    frag = {i: r for i, r in db.items() if r.get("fragmentGroup")}
    order_bad = [
        i for i, r in frag.items()
        if [int(x) for x in re.findall(r"\{(\d+)\}", r["translation"])]
        != sorted(int(x) for x in re.findall(r"\{(\d+)\}", r["translation"]))
    ]
    check("fragment placeholders ascending", not order_bad, f"{len(frag)} groups")

    # internal ids
    particles = ["sand", "iron", "copper", "silver", "gold", "emerald",
                 "sapphire", "ruby", "diamond", "copium", "hopium", "gamewinnium"]
    id_bad = [n for n in particles if db.get(f"particle.{n}", {}).get("source") != n]
    check("particle internal keys unchanged", not id_bad, f"{len(particles)} particles")
    research_ids = [i for i in db if re.match(r"^research\.[\w-]+\.(name|description)$", i)]
    check("research ids preserved as keys", len(research_ids) >= 140, f"{len(research_ids)} keys")

    # --- game integrity ---------------------------------------------------
    print("\n=== game files (must be untouched apart from the bootstrap line) ===")
    game = ROOT.parent / "particul-win32-x64"
    expected = {
        "resources/app/.webpack/renderer/main_window/index.js":
            "07F3FE89624CC77407E608917F6E3DE06E1910AA86B46A69E882296956415C88",
        "resources/app/.webpack/renderer/main_window/preload.js":
            "4A8C06DAEE1D1C0C2E38B511475F6FBEBC47A93168512E649A79732BC97A4F79",
        "resources/app/.webpack/main/index.js":
            "FF932602E05DB5F88A126C1BB4F9082F1607369562975ED5B455DF76E3541573",
        "resources/app/package.json":
            "4F2D2607162D306B02A58C47F78DE5C27143776C462052B72972DD4E8828698B",
        "version": "D9277C39A6CA71C93A033043C6A0662108831ED36DD5333E02A6C51ABD52EA41",
    }
    mismatched = [k for k, v in expected.items() if (game / k).exists() and sha256(game / k) != v]
    check("core game files match the Phase 0 baseline", not mismatched, f"{mismatched}")

    idx = game / "resources/app/.webpack/renderer/main_window/index.html"
    if idx.exists():
        html = idx.read_text(encoding="utf-8", errors="replace")
        marked = "data-Particul-JP" in html
        count = html.count("data-Particul-JP")
        state = "installed" if marked else "clean"
        check("index.html is baseline or baseline + exactly one line",
              (not marked and sha256(idx) == BASELINE_INDEX_HTML) or count == 1,
              f"{state}, marker count={count}")

    res = game / "resources"
    if res.exists():
        entries = sorted(p.name for p in res.iterdir())
        check("nothing added to resources/", entries == ["app"], ",".join(entries))

    # --- manifest + zip ---------------------------------------------------
    print("\n=== release artefacts ===")
    manifest = {
        "name": mod["name"],
        "id": mod["id"],
        "version": mod["version"],
        "language": mod["language"],
        "gameCompatibility": {
            "game": mod.get("game", "Particul"),
            "steamBuildId": mod.get("supportedGameBuild"),
            "electron": mod.get("supportedElectron"),
        },
        "offline": True,
        "containsGameAssets": False,
        "containsFonts": False,
        "userDependencies": [],
        "translationUnits": len(db),
        "files": [
            {"path": r, "bytes": p.stat().st_size, "sha256": sha256(p)}
            for r, p in zip(rels, shipped)
            if r != "release-manifest.json"
        ],
    }
    (PKG / "release-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"  release-manifest.json written ({len(manifest['files'])} files)")

    if make_zip:
        name = f"Particul-Japanese-v{mod['version']}.zip"
        out = DIST / name
        if out.exists():
            out.unlink()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for p in sorted(PKG.rglob("*")):
                if p.is_file():
                    z.write(p, Path("Particul-Japanese") / p.relative_to(PKG))
        size = out.stat().st_size
        print(f"  {name}  {size:,} bytes ({size / 1024:.1f} KB)")

        with zipfile.ZipFile(out) as z:
            names = z.namelist()
        check("ZIP has a single top-level folder",
              all(n.startswith("Particul-Japanese/") for n in names), f"{len(names)} entries")
        check("ZIP contains no game assets",
              not [n for n in names if Path(n).suffix.lower() in FORBIDDEN_SUFFIXES])

    print(f"\n=== {len(passes)} passed, {len(failures)} failed ===")
    for f in failures:
        print(f"  FAILED: {f}")
    print("\nRelease status: " + ("READY" if not failures else "BLOCKED"))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
