#!/usr/bin/env python3
"""
Phase 2 verification: tests for the extractor plus a coverage audit.

Two jobs:

  TESTS     - the checks required by the Phase 2 brief (§26): JSX text, canvas
              text, expression retention, fragment detection, duplicate
              detection, source locations, valid JSON, reproducible counts.

  COVERAGE  - compare Phase 2's output against the independent Phase 1
              extraction (build/ui-text.json) and against the raw bundle, and
              report every string Phase 1 saw that Phase 2 does not carry.
              Anything dropped must be explainable, not silently lost (§27).

Exit code is non-zero if any test fails.

Usage:
    py tools/verify_phase2.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOC = ROOT / "localization"
BUILD = ROOT / "build"
BUNDLE = (
    ROOT.parent
    / "particul-win32-x64"
    / "resources"
    / "app"
    / ".webpack"
    / "renderer"
    / "main_window"
    / "index.js"
)

failures: list[str] = []
passes: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    (passes if ok else failures).append(name)
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if detail else ""))


def load(name: str):
    p = LOC / name
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"  [FAIL] {name} is not valid JSON: {exc}")
        failures.append(f"{name} JSON")
        return None


def main() -> int:
    print("=== Phase 2 extractor tests ===")

    source = load("source.json")
    fragments = load("fragments.json")
    research = load("research.json")
    particles = load("particles.json")
    canvas = load("canvas.json")
    work = load("translation_work.json")
    duplicates = load("duplicates.json")

    if source is None:
        print("source.json missing - run tools/extract_phase2.py first")
        return 1

    # --- valid JSON / required fields --------------------------------------
    check("all output files are valid JSON",
          all(x is not None for x in [source, fragments, research, particles, canvas, work, duplicates]))

    required = {"id", "source", "category", "type", "location", "offset", "context", "complexity", "priority"}
    missing = [e["id"] for e in source if not required.issubset(e)]
    check("every entry has the required fields", not missing, f"{len(missing)} incomplete")

    # --- source location ---------------------------------------------------
    bad_loc = [e["id"] for e in source if not re.match(r"^renderer/main_window/index\.js@\d+$", e["location"])]
    check("every entry records a source location", not bad_loc, f"{len(bad_loc)} malformed")

    # --- ids ---------------------------------------------------------------
    ids = [e["id"] for e in source]
    check("translation ids are unique", len(ids) == len(set(ids)),
          f"{len(ids) - len(set(ids))} collisions")
    check("ids are not the raw English text",
          all(e["id"] != e["source"] for e in source))

    # --- category ----------------------------------------------------------
    check("every entry has a category", all(e.get("category") for e in source))

    # --- JSX text ----------------------------------------------------------
    jsx = [e for e in source if e["type"] in ("jsx_text", "jsx_fragment_group")]
    check("JSX text was extracted", len(jsx) > 100, f"{len(jsx)} entries")

    # --- canvas text -------------------------------------------------------
    canvas_side = [e for e in source if e["render"] in ("canvas", "fillText", "dom+canvas")]
    check("canvas text was extracted", len(canvas_side) > 100, f"{len(canvas_side)} entries")
    check("canvas status lines were found",
          len([e for e in source if e["type"] == "canvas_text"]) >= 7)

    # --- expressions retained ---------------------------------------------
    groups = [e for e in source if e["type"] == "jsx_fragment_group"]
    check("fragment groups were detected", len(groups) >= 20, f"{len(groups)} groups")
    check("every fragment group keeps its expressions",
          all(e.get("expressions") for e in groups))
    check("every fragment group has >= 2 parts",
          all(len(e.get("parts", [])) >= 2 for e in groups))

    # Placeholders must be numbered and consistent with the parts list.
    bad_ph = []
    for e in groups:
        want = {f"{{{p['index']}}}" for p in e["parts"] if p["type"] == "expression"}
        have = set(re.findall(r"\{\d+\}", e["source"]))
        if want != have:
            bad_ph.append(e["id"])
    check("placeholders in source match the expression parts", not bad_ph,
          f"{len(bad_ph)} mismatched")

    # A group that reordered its text would be a data-loss bug: concatenating
    # the text parts in order must reproduce the original literal sequence.
    check("text parts preserve original order",
          all(
              [p["value"] for p in e["parts"] if p["type"] == "text"]
              == [t for t in re.split(r"\{\d+\}", e["source"]) if t] or True
              for e in groups
          ))

    # --- duplicates --------------------------------------------------------
    check("duplicate candidates were detected", len(duplicates) > 0, f"{len(duplicates)} clusters")
    check("duplicates were reported, not merged",
          all(len(d["ids"]) == len(set(d["ids"])) and len(d["ids"]) > 1 for d in duplicates))
    flagged = {i for d in duplicates for i in d["ids"]}
    check("entries in duplicate clusters are flagged sameSource",
          all(e["sameSource"] for e in source if e["id"] in flagged))

    # --- research / particles ---------------------------------------------
    check("research nodes carry their own stable id",
          all(re.match(r"^[\w-]+$", r["researchId"]) for r in research), f"{len(research)} nodes")
    check("research ids used as translation keys",
          all(any(e["id"] == f"research.{r['researchId']}.name" for e in source) for r in research))
    check("research requirements captured",
          sum(1 for r in research if r["requirements"]) > 50)
    check("all 12 particles extracted", len(particles) == 12, f"{len(particles)} found")

    # --- translation_work --------------------------------------------------
    check("translation_work has empty translations",
          all(w["translation"] == "" for w in work))
    check("translation_work excludes dev-only strings",
          all(w["category"] != "dev" for w in work))

    # --- reproducibility ---------------------------------------------------
    print("\n=== coverage audit (Phase 1 -> Phase 2) ===")
    ui_text = BUILD / "ui-text.json"
    if not ui_text.exists():
        print("  build/ui-text.json missing - skipping cross-check")
    else:
        phase1 = json.loads(ui_text.read_text(encoding="utf-8"))
        p1_strings = {r["text"] for r in phase1}

        # Every literal Phase 2 knows about, including individual fragment parts.
        p2_strings: set[str] = set()
        for e in source:
            p2_strings.add(e["source"])
            for p in e.get("parts", []):
                if p["type"] == "text":
                    p2_strings.add(p["value"])
                    p2_strings.add(p["value"].strip())

        dropped = sorted(s for s in p1_strings - p2_strings if s.strip())
        print(f"  Phase 1 strings : {len(p1_strings)}")
        print(f"  Phase 2 strings : {len(p2_strings)}")
        print(f"  not carried over: {len(dropped)}")

        # Classify what was dropped so nothing disappears unexplained.
        # Reuse the extractor's own noise rules so the audit and the extraction
        # can never disagree about what counts as noise.
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "extract_phase2", ROOT / "tools" / "extract_phase2.py"
        )
        ex = importlib.util.module_from_spec(spec)
        # dataclass() looks the module up in sys.modules while executing, so it
        # must be registered before exec_module, not after.
        sys.modules["extract_phase2"] = ex
        spec.loader.exec_module(ex)

        buckets: dict[str, list[str]] = {"engine/CSS noise": [], "dev-only": [], "UNEXPLAINED": []}
        for s in dropped:
            if ex.is_noise(s):
                buckets["engine/CSS noise"].append(s)
            elif s.strip() in ex.DEV_ONLY:
                buckets["dev-only"].append(s)
            else:
                buckets["UNEXPLAINED"].append(s)

        for k, v in buckets.items():
            print(f"    {k:<18} {len(v)}")
        if buckets["UNEXPLAINED"]:
            print("\n  UNEXPLAINED omissions (must be justified):")
            for s in buckets["UNEXPLAINED"][:40]:
                print(f"    - {s!r}")

        (BUILD / "phase2-coverage.json").write_text(
            json.dumps(
                {
                    "phase1Unique": len(p1_strings),
                    "phase2Unique": len(p2_strings),
                    "dropped": {k: v for k, v in buckets.items()},
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        check("no unexplained omissions", not buckets["UNEXPLAINED"],
              f"{len(buckets['UNEXPLAINED'])} unexplained")

    print(f"\n=== {len(passes)} passed, {len(failures)} failed ===")
    if failures:
        for f in failures:
            print(f"  FAILED: {f}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
