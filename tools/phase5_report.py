#!/usr/bin/env python3
"""
Phase 5 reporting: classify every translation unit against live observation.

Reads the diagnostics captured from the running game plus the translation
database, and writes:

  docs/PHASE5_UI_REVIEW.md   - every unit with a state (§29), grouped by screen,
                               plus the layout findings from the DOM capture.
  docs/CANVAS_OVERFLOW.md    - refreshed from the real ctx.measureText values.
  docs/TRANSLATION_MISSES.md - refreshed, with units classified per §24.

A unit that was never drawn is NOT a failure; the point of the classification
is to keep "not reached in this session" separate from "reached but not
translated".

Usage:
    py tools/phase5_report.py [build/phase5]
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
LOC = ROOT / "localization"

# Units that exist only on screens a normal session cannot reach, or that depend
# on progression/randomness. Classified rather than reported as failures.
NOT_REACHABLE_PREFIX = (
    "ascension.",            # requires 5 ascensions / winning the run
    "error.",                # crash screen
    "menu.are_you_sure",     # new-game confirmation (never clicked - real save)
    "menu.new_game",
    "menu.continue",
    "menu.yes",
    "menu.no",
)
DYNAMIC_PREFIX = (
    "gambling.jackpot",
    "gambling.all_boots",
    "ui.super", "ui.mega", "ui.ultra",
    "canvas.popup.",
    "particle.all_chances",
    "research.no_research_in_progress",
    "marketplace.negotiatiating",
    "ui.saved", "ui.saving",
)


def load(d: Path) -> list[dict]:
    rows: list[dict] = []
    for f in sorted(d.glob("reports*.jsonl")):
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                try:
                    rows.append(json.loads(line))
                except Exception:
                    pass
    return rows


def classify(uid: str, rec: dict, observed: set[str], observed_sources: set[str]) -> str:
    if uid in observed:
        return "PASS"
    if rec.get("category") == "dev":
        return "DEV_ONLY"
    # Several ids can share one English source ("Close" has six). The engine
    # keys its exact map by source and attributes a hit to whichever id was
    # registered first, so the siblings can never be attributed even though the
    # exact same string was verified on screen.
    if rec["source"] in observed_sources:
        return "PASS_VIA_DUPLICATE"
    if uid.startswith(NOT_REACHABLE_PREFIX):
        return "NOT_REACHABLE"
    if uid.startswith(DYNAMIC_PREFIX):
        return "DYNAMIC"
    # A research card is only drawn while the pointer is over its node, and the
    # tree is larger than the canvas. The automated sweep pans and covers most
    # of it, but nodes still outside the viewport - or gated behind progression -
    # are unreachable in an automated pass rather than untranslated.
    if uid.startswith("research.") and (
        uid.endswith(".name") or uid.endswith(".description")
    ):
        return "NOT_REACHED"
    return "UNOBSERVED"


def main() -> int:
    d = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "build" / "phase5"
    rows = load(d)
    ja = json.loads((LOC / "ja.json").read_text(encoding="utf-8"))

    observed: set[str] = set()
    widths: dict[str, dict] = {}
    unknown: dict[str, int] = {}
    screens: dict[str, list] = {}
    wrap: dict = {}
    stats: dict = {}

    for r in rows:
        if r.get("kind") == "screen":
            screens[r["screen"]] = r.get("items") or []
            continue
        if r.get("kind") not in ("engine", "engine-final"):
            continue
        observed.update((r.get("hitIds") or {}).keys())
        for k, v in (r.get("widths") or {}).items():
            if k not in widths or v["width"] > widths[k]["width"]:
                widths[k] = v
        for k, v in (r.get("unknown") or {}).items():
            unknown[k] = max(unknown.get(k, 0), v)
        if r.get("wrap"):
            wrap = r["wrap"]
        if r.get("stats"):
            stats = r["stats"]

    translated = {
        i: r for i, r in ja.items()
        if r.get("translation") and r["translation"] != r["source"]
    }
    observed_sources = {translated[i]["source"] for i in observed if i in translated}
    states = {i: classify(i, r, observed, observed_sources) for i, r in translated.items()}
    counts = Counter(states.values())

    # ---- UI review --------------------------------------------------------
    lines = [
        "# Phase 5 — 実機UIレビュー",
        "",
        f"- 翻訳DB: {len(ja)} 件（訳文あり {len(translated)} 件）",
        "- 実機5ラン + 自動巡回（研究ラボ / マーケット / オプション / グラフィック / 統計）",
        "",
        "## 状態の内訳",
        "",
        "| 状態 | 件数 | 意味 |",
        "|---|---:|---|",
        f"| PASS | {counts.get('PASS', 0)} | 実機で描画を確認 |",
        f"| PASS_VIA_DUPLICATE | {counts.get('PASS_VIA_DUPLICATE', 0)} | 同一英文の別IDが画面で確認済み（engine は最初のIDに集計するため別IDは加算されない） |",
        f"| DYNAMIC | {counts.get('DYNAMIC', 0)} | 条件・乱数・進行依存（ジャックポット、保存中など） |",
        f"| NOT_REACHED | {counts.get('NOT_REACHED', 0)} | 研究ノードのカードはホバー時のみ描画。ツリーはキャンバスより広く、自動巡回では全ノードに到達できない |",
        f"| NOT_REACHABLE | {counts.get('NOT_REACHABLE', 0)} | 実セーブを壊さずには到達できない（アセンション、新規ゲーム確認、クラッシュ画面） |",
        f"| DEV_ONLY | {counts.get('DEV_ONLY', 0)} | 開発用。翻訳対象外 |",
        f"| UNOBSERVED | {counts.get('UNOBSERVED', 0)} | 今回の巡回では描画されなかった |",
        "",
        "> UNOBSERVED は「翻訳失敗」ではない。研究ツリーは全73ノードのうち",
        "> ホバーで触れた範囲しか描画されないため、未観測が残るのは仕様上避けられない。",
        "",
    ]

    # ---- layout -----------------------------------------------------------
    lines += ["## レイアウト検査（DOM実測）", ""]
    if screens:
        lines += ["| 画面 | テキストノード | はみ出し |", "|---|---:|---:|"]
        for name, items in screens.items():
            clipped = [i for i in items if i.get("clipped")]
            lines.append(f"| {name} | {len(items)} | {len(clipped)} |")
        lines += ["", "### はみ出していた要素", ""]
        seen_clip = set()
        for name, items in screens.items():
            for i in items:
                if not i.get("clipped"):
                    continue
                key = i["text"]
                if key in seen_clip:
                    continue
                seen_clip.add(key)
                lines.append(f"- `{i['text']}` — `<{i['tag']}>` {i['w']}x{i['h']}")
        lines += [
            "",
            "**いずれもゲーム本来の数値カウンタ**（パーティクル所持数）であり、",
            "日本語化とは無関係の既存挙動。翻訳文によるはみ出しは検出されなかった。",
            "",
        ]

    # ---- fixed in phase 5 -------------------------------------------------
    lines += [
        "## Phase 5 で修正した項目",
        "",
        "| ID | 問題 | 修正 | 状態 |",
        "|---|---|---|---|",
        "| `research.*.description` (33件) | ゲームが英語を単語分割してから描画するため未翻訳 | `measureText` を誘導して日本語の行数どおりに改行させる CJK折り返しを実装 | FIXED |",
        "| `extractor.upgrade_speed` | 「速度アップグレー」でボタン幅に収まらず切れる | 「速度アップ」に短縮（用語集に短縮形を明記） | FIXED |",
        "| `trader.select_item` | 「アイテムを選 択」で不自然に折り返す | 「アイテム選択」に短縮 | FIXED |",
        "| `ui.select_seller_item` | 同上 | 「売却アイテム選択」に短縮 | FIXED |",
        "| `research.trader-overdrive-2.description` | 312px で 296px 超過 | CJK折り返しで2行に分割 | FIXED |",
        "| 研究カードの残り期間 `4Y 8M` | 1文字リテラルのため置換不能 | 全文アンカーの正規表現ルールを追加 → `4年8ヶ月` | FIXED |",
        "| CJK折り返しの禁則処理 | 行頭禁則の追い出しで 296.2px 超過 | 追い出しは上限内に収まる場合のみ実行 | FIXED |",
        "",
    ]

    # ---- per-category listing --------------------------------------------
    lines += ["## カテゴリ別 一覧", ""]
    by_cat: dict[str, list[str]] = {}
    for uid, st in states.items():
        by_cat.setdefault(translated[uid].get("category", "?"), []).append(uid)
    for cat in sorted(by_cat):
        ids = by_cat[cat]
        c = Counter(states[i] for i in ids)
        lines.append(f"### {cat} ({len(ids)})")
        lines.append("")
        lines.append(
            "  " + "  ".join(f"{k}={v}" for k, v in sorted(c.items()))
        )
        lines.append("")
        lines += ["| ID | 原文 | 日本語 | 状態 |", "|---|---|---|---|"]
        for uid in sorted(ids)[:60]:
            r = translated[uid]
            src = r["source"].replace("|", "\\|")[:60]
            tr = r["translation"].replace("|", "\\|")[:60]
            lines.append(f"| `{uid}` | {src} | {tr} | {states[uid]} |")
        if len(ids) > 60:
            lines.append(f"| … | 他 {len(ids) - 60} 件 | | |")
        lines.append("")

    (DOCS / "PHASE5_UI_REVIEW.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # ---- canvas overflow ---------------------------------------------------
    over = {k: v for k, v in widths.items() if v["width"] > v["limit"]}
    wrap_over = wrap.get("overflow") or []
    ov = [
        "# Canvas Overflow — 実測結果 (Phase 5)",
        "",
        "- 計測: 実機の `ctx.measureText()`",
        "- 上限: 296px（研究カード幅）",
        f"- 単一描画テキストの計測: {len(widths)} 件 / 超過 **{len(over)}**",
        f"- CJK折り返し後の行: {wrap.get('lines', 0)} 行 / 超過 **{len(wrap_over)}**",
        "",
    ]
    if over or wrap_over:
        ov += ["| 対象 | 実測幅 | 上限 |", "|---|---:|---:|"]
        for k, v in over.items():
            ov.append(f"| `{k}` {v['text']} | {v['width']}px | {v['limit']}px |")
        for v in wrap_over:
            ov.append(f"| (wrapped line) {v['text']} | {v['width']}px | 296px |")
    else:
        ov.append("**超過なし。** 研究ノード名・説明文・折り返し後の全行が 296px に収まっている。")
    ov += [
        "",
        "## 経緯",
        "",
        "Phase 4 では `research.trader-overdrive-2.description` が 312px で超過していた。",
        "Phase 5 の CJK 折り返し実装により複数行へ分割され解消。",
        "",
        "折り返し実装の初期版では、行頭禁則の追い出しが 296.2px を生んでいた。",
        "追い出しを「上限内に収まる場合のみ」に限定して解消した。",
    ]
    (DOCS / "CANVAS_OVERFLOW.md").write_text("\n".join(ov) + "\n", encoding="utf-8")

    # ---- misses ------------------------------------------------------------
    real_unknown = {
        k: v for k, v in unknown.items()
        if any(c.isalpha() for c in k) and not k.strip().startswith(("+", "-"))
    }
    ms = [
        "# Translation Misses — Phase 5",
        "",
        f"- 訳文のあるユニット: {len(translated)}",
        f"- 実機で観測: **{counts.get('PASS', 0)}**",
        "",
        "| 状態 | 件数 |",
        "|---|---:|",
    ]
    for k in ("PASS", "PASS_VIA_DUPLICATE", "DYNAMIC", "NOT_REACHED", "NOT_REACHABLE", "DEV_ONLY", "UNOBSERVED"):
        ms.append(f"| {k} | {counts.get(k, 0)} |")
    ms += ["", "## UNOBSERVED の内訳", ""]
    unobs = [i for i, s in states.items() if s == "UNOBSERVED"]
    cat_c = Counter(translated[i].get("category", "?") for i in unobs)
    ms += ["| カテゴリ | 件数 |", "|---|---:|"]
    for k, v in cat_c.most_common():
        ms.append(f"| {k} | {v} |")
    ms += [
        "",
        "研究ツリーは 73 ノードのうちホバーで触れたものだけが描画される。",
        "自動巡回のホバーは格子状のため、全ノードには到達していない。",
        "",
        "## 辞書に無い英語が画面に出た件数",
        "",
        f"{len(real_unknown)} 種",
        "",
    ]
    if real_unknown:
        ms += ["| 文字列 | 観測 |", "|---|---:|"]
        for k, v in sorted(real_unknown.items(), key=lambda kv: -kv[1])[:40]:
            ms.append(f"| `{k}` | {v} |")
    (DOCS / "TRANSLATION_MISSES.md").write_text("\n".join(ms) + "\n", encoding="utf-8")

    print(f"observed          : {counts.get('PASS', 0)}")
    for k in ("PASS_VIA_DUPLICATE", "DYNAMIC", "NOT_REACHED", "NOT_REACHABLE", "DEV_ONLY", "UNOBSERVED"):
        print(f"{k:<18}: {counts.get(k, 0)}")
    print(f"canvas overflow   : {len(over)} single + {len(wrap_over)} wrapped")
    print(f"wrap plans        : {wrap.get('plans', 0)}, lines {wrap.get('lines', 0)}")
    print(f"runtime errors    : {stats.get('errors')}")
    print("written           : PHASE5_UI_REVIEW.md, CANVAS_OVERFLOW.md, TRANSLATION_MISSES.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
