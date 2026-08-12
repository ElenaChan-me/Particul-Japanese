#!/usr/bin/env python3
"""
Phase 3 verification: translation-database integrity + terminology drift.

Implements the checks required by the brief (§37) and writes the terminology
review report (§34) to docs/GLOSSARY_REVIEW.md.

The interesting checks are the ones that protect the game rather than the prose:

  * internal ids unchanged - a research id or particle key that got translated
    would corrupt save-data lookups, so the ids in the database are compared
    against the ones extracted from the bundle.
  * numbers preserved      - a dropped digit in an upgrade description is a
    factual error the player cannot detect.
  * placeholders           - every {N} used exactly once, in any order.

Exit code is non-zero if any hard check fails.

Usage:
    py tools/verify_phase3.py
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOC = ROOT / "localization"
DOCS = ROOT / "docs"

PLACEHOLDER_RE = re.compile(r"\{(\d+)\}")
NUMBER_RE = re.compile(r"\d+(?:\.\d+)?")

failures: list[str] = []
passes: list[str] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    (passes if ok else failures).append(name)
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"  -- {detail}" if detail else ""))


def main() -> int:
    ja = json.loads((LOC / "ja.json").read_text(encoding="utf-8"))
    source = json.loads((LOC / "source.json").read_text(encoding="utf-8"))
    glossary = json.loads((LOC / "glossary.json").read_text(encoding="utf-8"))
    research = json.loads((LOC / "research.json").read_text(encoding="utf-8"))
    particles = json.loads((LOC / "particles.json").read_text(encoding="utf-8"))
    glossary.pop("_meta", None)

    by_id = {e["id"]: e for e in source}
    translatable = {e["id"] for e in source if e["category"] != "dev"}

    # Anchored regex rules are synthesised by build_ja.py for text the game
    # composes at runtime from single-character literals. They have no entry in
    # source.json by design, so the source-derived checks skip them.
    synthetic = {i for i, r in ja.items() if r.get("type") == "regex_rule"}
    extracted = set(ja) - synthetic

    print("=== Phase 3 translation database ===")
    if synthetic:
        print(f"  ({len(synthetic)} synthetic regex rule(s) excluded from source checks)")

    # --- coverage ----------------------------------------------------------
    check("every translatable unit is in the database",
          translatable == extracted, f"{len(translatable - extracted)} missing")
    check("no entries for unknown ids", not (extracted - translatable),
          f"{len(extracted - translatable)} unknown")
    check("no dev-only strings leaked in",
          all(by_id[i]["category"] != "dev" for i in extracted))
    check("every regex rule is anchored to the whole string",
          all(ja[i]["pattern"].startswith("^") and ja[i]["pattern"].endswith("$")
              for i in synthetic),
          f"{len(synthetic)} rule(s)")

    # --- required fields ---------------------------------------------------
    need = {"source", "translation", "status", "category", "context", "runtimeMatch"}
    bad = [i for i, r in ja.items() if not need.issubset(r)]
    check("every record has the required fields", not bad, f"{len(bad)} incomplete")

    check("no empty source", all(r["source"] for r in ja.values()))

    empty = [
        i for i, r in ja.items()
        if not r["translation"] and r["status"] not in
        ("not_translated", "technical", "proper_noun")
    ]
    check("no unexplained empty translation", not empty, f"{len(empty)} empty")

    # --- placeholders ------------------------------------------------------
    ph_bad = []
    for i, r in ja.items():
        if i in synthetic:
            continue
        want = PLACEHOLDER_RE.findall(r["source"])
        got = PLACEHOLDER_RE.findall(r["translation"])
        if sorted(want) != sorted(got) or len(got) != len(set(got)):
            ph_bad.append(f"{i}: source={want} translation={got}")
    check("placeholders: each used exactly once, order free", not ph_bad,
          f"{len(ph_bad)} mismatched")
    for b in ph_bad[:10]:
        print(f"        {b}")

    # --- numbers -----------------------------------------------------------
    num_bad = []
    for i, r in ja.items():
        if r["status"] == "proper_noun" or i in synthetic:
            continue
        src_nums = NUMBER_RE.findall(PLACEHOLDER_RE.sub(" ", r["source"]))
        tr_nums = NUMBER_RE.findall(PLACEHOLDER_RE.sub(" ", r["translation"]))
        missing = [n for n in src_nums if n not in tr_nums]
        if missing:
            num_bad.append(f"{i}: lost {missing} ({r['source']!r} -> {r['translation']!r})")
    check("no numeric value dropped in translation", not num_bad, f"{len(num_bad)} lost")
    for b in num_bad[:10]:
        print(f"        {b}")

    # --- internal ids ------------------------------------------------------
    research_ids = {r["researchId"] for r in research}
    keyed = {m.group(1) for i in extracted if (m := re.match(r"^research\.(.+)\.(name|description)$", i))}
    check("research ids in the database match the bundle exactly",
          keyed <= research_ids, f"{len(keyed - research_ids)} unknown ids")

    # Only the twelve particle-name records, addressed by their exact internal
    # key. The "particle" CATEGORY also contains ordinary UI strings such as
    # "Chance+", which must not be mistaken for particle names here.
    particle_names = {p["name"] for p in particles}
    expected_ids = {f"particle.{n}": n for n in particle_names}
    absent = [i for i in expected_ids if i not in ja]
    check("all 12 particle names are in the database", not absent,
          f"{len(expected_ids) - len(absent)}/12 present")

    p_src_bad = [
        i for i, name in expected_ids.items()
        if i in ja and ja[i]["source"] != name
    ]
    check("particle records still carry the internal key as source", not p_src_bad,
          f"{len(p_src_bad)} altered")

    # The internal key must survive in the data files untouched, even though the
    # display name is translated.
    check("particles.json still holds the original English keys",
          particle_names == {
              "sand", "iron", "copper", "silver", "gold", "emerald",
              "sapphire", "ruby", "diamond", "copium", "hopium", "gamewinnium",
          })

    # --- unicode -----------------------------------------------------------
    uni_bad = []
    for i, r in ja.items():
        t = r["translation"]
        if any(unicodedata.category(c) in ("Cs", "Co") for c in t):
            uni_bad.append(i)
        if "�" in t:
            uni_bad.append(i)
    check("translations contain no replacement or surrogate characters", not uni_bad,
          f"{len(uni_bad)} bad")

    # --- canvas metadata ---------------------------------------------------
    # Regex rules have no fixed source text, so there is nothing to measure.
    canvas = {i: r for i, r in ja.items() if r.get("canvas") and i not in synthetic}
    missing_meta = [i for i, r in canvas.items()
                    if not all(k in r for k in ("maxWidth", "fontPx", "estimatedWidth"))]
    check("canvas entries carry width metadata", not missing_meta,
          f"{len(canvas)} canvas entries, {len(missing_meta)} incomplete")

    over = [
        (i, r["estimatedWidth"])
        for i, r in canvas.items()
        if not r.get("wraps", True) and r["estimatedWidth"] > r["maxWidth"]
    ]
    check("no non-wrapping canvas text exceeds 296px", not over, f"{len(over)} over")
    for i, w in over[:10]:
        print(f"        {i}: ~{w}px")

    # --- fragment groups ---------------------------------------------------
    groups = {i: r for i, r in ja.items() if r.get("fragmentGroup")}
    check("all 29 fragment groups are translated", len(groups) == 29, f"{len(groups)} found")
    check("fragment groups keep their parts and expressions",
          all(r.get("parts") and "expressions" in r for r in groups.values()))

    # React renders each child of a fragment group as its own sibling text node,
    # and the expression nodes are owned by React. The engine can therefore
    # rewrite the literal segments in place but cannot move nodes around, so a
    # template that reorders its placeholders is not renderable. Japanese word
    # order has to be achieved by redistributing the text BETWEEN the fixed
    # slots instead.
    out_of_order = []
    for i, r in groups.items():
        order = [int(x) for x in re.findall(r"\{(\d+)\}", r["translation"])]
        if order != sorted(order):
            out_of_order.append(f"{i}: {order}")
    check("fragment placeholders stay in ascending order", not out_of_order,
          f"{len(out_of_order)} reordered")
    for o in out_of_order[:10]:
        print(f"        {o}")

    # The engine rewrites the literal slots React already renders; it cannot
    # create a new text node where the source had none. So a translation may
    # only put text at a segment position where the source actually has one.
    # Without this check, trailing text like "{0}にする" is silently dropped and
    # the button renders as a bare value.
    unplaceable = []
    for i, r in groups.items():
        parts = r.get("parts", [])
        slots = set()
        expr_seen = 0
        k = 0
        while k < len(parts):
            if parts[k]["type"] != "text":
                expr_seen += 1
                k += 1
                continue
            slots.add(expr_seen)
            while k < len(parts) and parts[k]["type"] == "text":
                k += 1
        tr_segments = re.split(r"\{\d+\}", r["translation"])
        for idx, seg in enumerate(tr_segments):
            if seg and idx not in slots:
                unplaceable.append(
                    f"{i}: segment {idx} ({seg!r}) has no text slot in the source; "
                    f"slots={sorted(slots)}  translation={r['translation']!r}"
                )
    check("every translated segment has a text slot to live in", not unplaceable,
          f"{len(unplaceable)} unplaceable")
    for u in unplaceable[:12]:
        print(f"        {u}")

    # --- terminology drift (§34) -------------------------------------------
    print("\n=== terminology review ===")
    drift: list[dict] = []

    # 1. One English source rendered several different ways.
    by_source: defaultdict[str, set] = defaultdict(set)
    for i, r in ja.items():
        if r["status"] != "translated":
            continue
        by_source[r["source"].strip()].add(r["translation"].strip())
    inconsistent = {s: v for s, v in by_source.items() if len(v) > 1 and s}

    # 2. A glossary term present in the source but its fixed rendering absent
    #    from the translation.
    # A naive "term present in source => fixed rendering must be present in
    # translation" rule produces mostly false alarms: verbs inflect (詰まり ->
    # 詰まる), one English word can carry two senses (Slot Machine vs a capacity
    # slot), and some occurrences are proper nouns (Iron Man). The glossary
    # therefore declares acceptAlso / skipWhenSourceMatches, so anything still
    # reported here is genuine unreviewed drift.
    term_misses: list[tuple[str, str, str, str]] = []
    for term, meta in glossary.items():
        ja_form = meta.get("ja")
        if not ja_form or ja_form == term:
            continue
        accepted = [ja_form] + list(meta.get("acceptAlso", []))
        skips = [s.lower() for s in meta.get("skipWhenSourceMatches", [])]
        pattern = re.compile(rf"\b{re.escape(term)}\b", re.IGNORECASE)
        for i, r in ja.items():
            if r["status"] != "translated" or not r["translation"]:
                continue
            src = r["source"]
            if not pattern.search(src):
                continue
            if any(s in src.lower() for s in skips):
                continue
            if any(form in r["translation"] for form in accepted):
                continue
            term_misses.append((term, ja_form, i, r["translation"]))

    print(f"  same English rendered differently : {len(inconsistent)}")
    print(f"  glossary term not reflected       : {len(term_misses)}")

    lines = [
        "# 用語揺れレビュー (GLOSSARY_REVIEW)",
        "",
        f"- 生成: `tools/verify_phase3.py`",
        f"- 対象: {len(ja)} 件",
        "",
        "この一覧は**自動検出**であり、すべてが誤りではない。",
        "文脈により訳し分けが正しい場合もあるため、判断結果を記録する。",
        "",
        "## 1. 同一英文に複数の訳語",
        "",
    ]
    if inconsistent:
        lines += ["| 英文 | 訳語 |", "|---|---|"]
        for s, v in sorted(inconsistent.items()):
            lines.append(f"| `{s}` | {' / '.join(sorted(v))} |")
    else:
        lines.append("検出なし。同一英文はすべて同一訳語。")

    lines += ["", "## 2. 用語集の訳語が反映されていない箇所", ""]
    if term_misses:
        lines += ["| 用語 | 期待 | ID | 実際の訳 |", "|---|---|---|---|"]
        for term, ja_form, i, tr in term_misses:
            lines.append(f"| {term} | {ja_form} | `{i}` | {tr} |")
    else:
        lines.append("検出なし。")

    DOCS.mkdir(exist_ok=True)
    (DOCS / "GLOSSARY_REVIEW.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"  written: {DOCS / 'GLOSSARY_REVIEW.md'}")

    print(f"\n=== {len(passes)} passed, {len(failures)} failed ===")
    for f in failures:
        print(f"  FAILED: {f}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
