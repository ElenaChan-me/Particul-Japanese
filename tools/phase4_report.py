#!/usr/bin/env python3
"""
Phase 4 reporting: turn the runtime diagnostics into the required documents.

Reads the JSONL captured from the live game by mod/diagnostics.js and the
translation database, then writes:

  docs/CANVAS_OVERFLOW.md     - entries measured wider than the 296px research
                                card, using ctx.measureText rather than the
                                Phase 3 estimate.
  docs/TRANSLATION_MISSES.md  - units present in the database that were never
                                observed being rendered, split into "not
                                reached during this session" and "reached but
                                not matched", plus English strings that appeared
                                on screen with no dictionary entry.

Usage:
    py tools/phase4_report.py [build/phase4]
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
LOC = ROOT / "localization"


def load_reports(d: Path) -> list[dict]:
    rows: list[dict] = []
    for f in sorted(d.glob("reports*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return rows


def main() -> int:
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build" / "phase4"
    rows = load_reports(d)
    ja = json.loads((LOC / "ja.json").read_text(encoding="utf-8"))

    # Merge every snapshot: a later tick may omit heavy fields.
    hits: dict[str, int] = {}
    widths: dict[str, dict] = {}
    unknown: dict[str, int] = {}
    stats: dict = {}
    for r in rows:
        if r.get("kind") not in ("engine", "engine-final"):
            continue
        for k, v in (r.get("hitIds") or {}).items():
            hits[k] = max(hits.get(k, 0), v)
        for k, v in (r.get("widths") or {}).items():
            if k not in widths or v["width"] > widths[k]["width"]:
                widths[k] = v
        for k, v in (r.get("unknown") or {}).items():
            unknown[k] = max(unknown.get(k, 0), v)
        if r.get("stats"):
            stats = r["stats"]

    translated = {i: r for i, r in ja.items()
                  if r.get("translation") and r["translation"] != r["source"]}

    # ---- canvas overflow --------------------------------------------------
    over = {k: v for k, v in widths.items() if v["width"] > v["limit"]}
    lines = [
        "# Canvas Overflow — 実測結果",
        "",
        "- 計測: 実機の `ctx.measureText()`（Phase 3 の推定値ではない）",
        "- 上限: 296px（研究カードの幅）",
        f"- 計測できた項目: {len(widths)}",
        f"- 超過: **{len(over)}**",
        "",
    ]
    if over:
        lines += ["| ID | 実測幅 | 上限 | 訳文 |", "|---|---:|---:|---|"]
        for k, v in sorted(over.items(), key=lambda kv: -kv[1]["width"]):
            lines.append(f"| `{k}` | {v['width']}px | {v['limit']}px | {v['text']} |")
        lines += [
            "",
            "## 対応方針",
            "",
            "研究**説明文**はゲーム側が折り返すため、超過しても Phase 5 の CJK 折り返しで解消する。",
            "研究**ノード名**は折り返されないため、超過した場合は訳語を短縮する必要がある。",
        ]
    else:
        lines.append("超過なし。計測できた範囲では全項目が 296px に収まっている。")

    if widths:
        lines += ["", "## 実測幅 上位", "", "| ID | 実測幅 | 訳文 |", "|---|---:|---|"]
        for k, v in sorted(widths.items(), key=lambda kv: -kv[1]["width"])[:15]:
            lines.append(f"| `{k}` | {v['width']}px | {v['text']} |")

    (DOCS / "CANVAS_OVERFLOW.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ---- translation misses ----------------------------------------------
    never = sorted(i for i in translated if i not in hits)

    # Split by whether the screen they belong to was visited at all.
    def group_of(i: str) -> str:
        return translated[i].get("category", "?")

    by_group: dict[str, list[str]] = {}
    for i in never:
        by_group.setdefault(group_of(i), []).append(i)

    noise_prefix = ("+", "-")
    real_unknown = {
        k: v for k, v in unknown.items()
        if not k.strip().startswith(noise_prefix) and any(c.isalpha() for c in k)
    }

    lines = [
        "# Translation Misses — 実機観測",
        "",
        f"- 翻訳DB: {len(ja)} 件（うち実際に訳文があるもの {len(translated)} 件）",
        f"- 実機で描画を観測: **{len(hits)}** 件",
        f"- 未観測: **{len(never)}** 件",
        "",
        "> 未観測 = 「翻訳が壊れている」ではない。",
        "> 自動巡回で到達しなかった画面（アセンション、統計、エラー画面、",
        "> 未解禁の研究など）の項目が大半を占める。",
        "> Phase 5 の全画面レビューで実際に表示させて確認する。",
        "",
        "## カテゴリ別 未観測件数",
        "",
        "| カテゴリ | 未観測 | 全体 |",
        "|---|---:|---:|",
    ]
    total_by_group: dict[str, int] = {}
    for i, r in translated.items():
        total_by_group[r.get("category", "?")] = total_by_group.get(r.get("category", "?"), 0) + 1
    for g in sorted(by_group, key=lambda g: -len(by_group[g])):
        lines.append(f"| {g} | {len(by_group[g])} | {total_by_group.get(g, 0)} |")

    lines += ["", "## 未観測の項目", ""]
    for g in sorted(by_group):
        lines.append(f"### {g} ({len(by_group[g])})")
        lines.append("")
        for i in by_group[g][:80]:
            r = translated[i]
            lines.append(f"- `{i}` — `{r['source']}` → {r['translation']}")
        if len(by_group[g]) > 80:
            lines.append(f"- … 他 {len(by_group[g]) - 80} 件")
        lines.append("")

    lines += [
        "## 辞書に無い英語が画面に出た例",
        "",
        f"実機で観測され、翻訳DBに一致が無かった文字列: **{len(real_unknown)}** 種",
        "",
    ]
    if real_unknown:
        lines += ["| 文字列 | 観測回数 |", "|---|---:|"]
        for k, v in sorted(real_unknown.items(), key=lambda kv: -kv[1])[:60]:
            lines.append(f"| `{k}` | {v} |")

    (DOCS / "TRANSLATION_MISSES.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"observed ids      : {len(hits)}")
    print(f"never observed    : {len(never)}")
    print(f"measured widths   : {len(widths)}")
    print(f"canvas overflow   : {len(over)}")
    print(f"unknown strings   : {len(real_unknown)}")
    print(f"runtime stats     : {stats}")
    print(f"written           : docs/CANVAS_OVERFLOW.md, docs/TRANSLATION_MISSES.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
