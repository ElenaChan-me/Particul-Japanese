#!/usr/bin/env python3
"""
Phase 3: merge the hand-authored Japanese into the translation database.

Reads localization/source.json (Phase 2 units) and localization/translations.ja.json
(hand-authored Japanese) and produces localization/ja.json, the single artefact
Phase 4's runtime engine will consume.

Also computes the metadata the runtime and the reviewers need:

  * runtimeMatch  - whether a string reaches the DOM whole ("exact") or glued to
                    neighbouring text ("substring"), which decides how the
                    engine may replace it.
  * canvas/maxWidth - the 296px research-card constraint.
  * estimatedWidth  - a pixel estimate for Japanese text, because character
                      count and rendered width are not the same thing.
  * lengthRatio     - flags translations that ballooned relative to the source.

Usage:
    py tools/build_ja.py
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOC = ROOT / "localization"

CANVAS_MAX_WIDTH = 296
CANVAS_DESC_FONT_PX = 12
CANVAS_NAME_FONT_PX = 14

# Japanese counters attach straight to a number, so the English separator space
# is not merely optional - keeping it would render "3 年". These ids are allowed
# to drop the source's edge whitespace.
ALLOW_EDGE_TRIM = {
    "ui.h", "ui.h_2", "ui.h_3",
    "ui.min", "ui.min_2", "ui.min_3",
    "ui.months", "ui.months_2", "ui.months_3", "ui.months_4",
    "ui.months_5", "ui.months_6", "ui.months_7",
    "ui.seconds", "ui.seconds_2", "ui.seconds_3",
    "ui.years", "ui.years_2", "ui.years_3",
    "ui.and", "research.to_boost", "research.research_by",
}

PLACEHOLDER_RE = re.compile(r"\{(\d+)\}")
NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")


def estimate_px(text: str, font_px: int) -> float:
    """
    Rough rendered width. Full-width CJK glyphs occupy ~1em; Latin and
    half-width punctuation ~0.5em. Good enough to flag overflow candidates for
    the Phase 4 measurement pass, which uses the real canvas metrics.
    """
    total = 0.0
    for ch in text:
        if unicodedata.east_asian_width(ch) in ("W", "F"):
            total += font_px
        else:
            total += font_px * 0.5
    return round(total, 1)


def main() -> int:
    source = json.loads((LOC / "source.json").read_text(encoding="utf-8"))
    raw = json.loads((LOC / "translations.ja.json").read_text(encoding="utf-8"))
    raw.pop("_meta", None)
    patterns = raw.pop("_patterns", {}) or {}
    patterns.pop("_note", None)

    by_id = {e["id"]: e for e in source}
    translatable = [e for e in source if e["category"] != "dev"]

    db: dict[str, dict] = {}
    problems: list[str] = []

    unknown = sorted(set(raw) - set(by_id))
    for u in unknown:
        problems.append(f"translation for unknown id: {u}")

    for entry in translatable:
        eid = entry["id"]
        value = raw.get(eid)
        if value is None:
            problems.append(f"missing translation: {eid}  ({entry['source']!r})")
            translation, status, reason = "", "not_translated", "missing"
        elif isinstance(value, dict):
            translation = value.get("translation", "")
            status = value.get("status", "translated")
            reason = value.get("reason")
        else:
            translation, status, reason = value, "translated", None

        src = entry["source"]
        rec: dict = {
            "source": src,
            "translation": translation,
            "status": status,
            "category": entry["category"],
            "context": entry["context"],
            "priority": entry["priority"],
            "type": entry["type"],
            "location": entry["location"],
        }
        if reason:
            rec["reason"] = reason

        # How the runtime is allowed to match this string.
        rec["runtimeMatch"] = entry.get("runtimeMatch", "exact")

        # Particle names appear both as standalone labels and glued into the
        # floating mining popups the game builds as `"+ 1 " + name`. Live testing
        # showed the popups staying English, so these entries are matched both
        # ways. Word-boundary guards in the engine keep "gold" out of "golden".
        if entry["category"] == "particle" and entry["type"] == "data_field":
            rec["alsoSubstring"] = True

        # Canvas metadata.
        on_canvas = entry["render"] in ("canvas", "fillText", "dom+canvas")
        if on_canvas:
            font = (
                CANVAS_NAME_FONT_PX
                if entry["category"] == "research_name"
                else CANVAS_DESC_FONT_PX
            )
            rec["canvas"] = True
            rec["maxWidth"] = CANVAS_MAX_WIDTH
            rec["fontPx"] = font
            rec["estimatedWidth"] = estimate_px(translation, font)
            rec["sourceEstimatedWidth"] = estimate_px(src, font)
            # Research node names are drawn without any wrapping at all, so an
            # over-long name is clipped rather than reflowed.
            rec["wraps"] = entry["category"] != "research_name"
            if entry["category"] == "research_name" and rec["estimatedWidth"] > CANVAS_MAX_WIDTH:
                rec["status"] = "needs_review"
                problems.append(
                    f"research name too wide: {eid} ~{rec['estimatedWidth']}px > {CANVAS_MAX_WIDTH}px"
                )

        # Fragment groups carry their placeholder contract forward.
        if entry["type"] == "jsx_fragment_group":
            rec["fragmentGroup"] = True
            rec["placeholders"] = entry.get("placeholders", [])
            rec["parts"] = entry["parts"]
            rec["expressions"] = entry.get("expressions", [])

        # Edge whitespace contract.
        if entry.get("leadingSpace") or entry.get("trailingSpace"):
            rec["preserveEdgeWhitespace"] = eid not in ALLOW_EDGE_TRIM

        db[eid] = rec

    # ---- anchored regex rules --------------------------------------------
    # For text the game builds from single-character literals ("Y ", "M"),
    # which are far too short to replace as substrings without damaging
    # unrelated strings. Each pattern is full-string anchored.
    for pid, spec in patterns.items():
        db[pid] = {
            "source": spec.get("source", pid),
            "translation": spec.get("translation", ""),
            "status": "translated",
            "category": spec.get("category", "canvas"),
            "context": spec.get("context", ""),
            "priority": "P2",
            "type": "regex_rule",
            "location": "composed at runtime",
            "runtimeMatch": "regex",
            "pattern": spec["pattern"],
            "replacement": spec["replacement"],
            "replacementNoGroup2": spec.get("replacementNoGroup2"),
            "canvas": True,
        }

    # ---- length sanity ----------------------------------------------------
    for eid, rec in db.items():
        if rec["status"] != "translated" or not rec["translation"]:
            continue
        s, t = rec["source"].strip(), rec["translation"].strip()
        if not s:
            continue
        ratio = len(t) / max(1, len(s))
        rec["lengthRatio"] = round(ratio, 2)
        tight = rec["category"] in ("menu", "settings", "canvas") or rec.get("canvas")
        if ratio > (1.6 if tight else 2.2) and len(t) > 12:
            rec["status"] = "needs_review"
            rec["reason"] = f"translation is {ratio:.1f}x the source length"

    LOC.joinpath("ja.json").write_text(
        json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # The shipped copy. localization/ stays the authoritative working directory
    # and is excluded from the release package, so the runtime reads this one.
    # Generated rather than hand-copied so the two can never drift apart, and
    # minified because it is loaded on every launch.
    shipped = ROOT / "translations"
    shipped.mkdir(exist_ok=True)
    shipped.joinpath("ja.json").write_text(
        json.dumps(db, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
    )

    # ---- report -----------------------------------------------------------
    from collections import Counter

    stats = Counter(r["status"] for r in db.values())
    print(f"units in database : {len(db)}")
    for k, v in stats.most_common():
        print(f"  {k:<18} {v}")
    print(f"\nfragment groups   : {sum(1 for r in db.values() if r.get('fragmentGroup'))}")
    print(f"canvas entries    : {sum(1 for r in db.values() if r.get('canvas'))}")
    print(f"substring matches : {sum(1 for r in db.values() if r['runtimeMatch'] == 'substring')}")
    print(f"written           : {LOC / 'ja.json'}")

    if problems:
        print(f"\n{len(problems)} problem(s):")
        for p in problems[:60]:
            print(f"  - {p}")
    return 1 if any(p.startswith("missing") or p.startswith("translation for unknown") for p in problems) else 0


if __name__ == "__main__":
    raise SystemExit(main())
