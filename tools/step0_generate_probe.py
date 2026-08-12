#!/usr/bin/env python3
"""
Generate the Step 0 probe from its template.

Two jobs beyond simple substitution:

1. VALIDATE the probe's test strings against the Phase 1 extraction
   (build/ui-text.json). A probe that watches for a string the game never
   renders would report FAIL for the wrong reason, so every candidate is
   checked for presence and how it is drawn (DOM vs canvas) before it is baked
   into the dictionary.

2. ESCAPE all non-ASCII to \\uXXXX. The probe is loaded over file:// where
   there is no HTTP Content-Type charset; emitting pure ASCII removes any
   possibility of the Japanese test strings being mis-decoded, which would
   otherwise look identical to a font failure.

This is a verification probe, NOT a translation. The dictionary is deliberately
tiny - just enough to observe hook behaviour.

Usage:
    py tools/step0_generate_probe.py [--port 47821]
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "probe" / "step0_probe.template.js"
OUTPUT = ROOT / "probe" / "step0_probe.js"
UI_TEXT = ROOT / "build" / "ui-text.json"

# DOM-rendered strings to swap. Chosen from the Phase 1 extraction as things
# visible early, without needing deep progression. Kept short so any layout
# effect is attributable to the hook, not to length.
DOM_CANDIDATES = {
    "Continue": "つづきから",
    "New Game": "新規ゲーム",
    "Save Game": "セーブ",
    "Graphics": "グラフィック",
    "Exit": "終了",
    "Stats": "統計",
    "Marketplace": "マーケット",
    "Research Lab": "研究ラボ",
    # Tabs inside the research/extractor/trader modal (bundle: po = [...]).
    # "Research" is the tab that actually mounts <canvas id="researchCanvas">.
    "Research": "研究",
    "Extractors": "採掘機一覧",
    "Traders": "トレーダー一覧",
    "Extractor": "採掘機",
    "Trader": "トレーダー",
    "Boost": "ブースト",
    "Hide UI": "UIを隠す",
    "Show UI": "UIを表示",
    "Slot Machine": "スロットマシン",
    "Price Wheel": "プライスホイール",
    "Close": "閉じる",
    "Yes": "はい",
    "No": "いいえ",
}

# Canvas-rendered strings (research tree node names and status lines). These
# exercise the fillText path, which is the one at real risk.
CANVAS_CANDIDATES = {
    "The Marketplace": "マーケットプレイス",
    "Term Deposit": "定期預金",
    "Hedge Fund": "ヘッジファンド",
    "Slot Machine": "スロットマシン",
    "Mouse Drill": "マウスドリル",
    "Research Queue": "研究キュー",
    "Parallel Research": "並列研究",
    "Lab Equipment": "実験設備",
    "Extractor Efficiency": "採掘機効率",
    "Extractor Overdrive": "採掘機オーバードライブ",
    "Lubricants": "潤滑剤",
    "Gemstone Mastery": "宝石マスタリー",
    "Market Negotiation": "価格交渉",
    "Price Wheel": "プライスホイール",
    "Sell Capacity": "売却容量",
    "Trader Overdrive": "トレーダーオーバードライブ",
    "researching...": "研究中...",
    "click to start research": "クリックで研究開始",
    "click to queue research": "クリックで研究を予約",
    "click to enqueue research": "クリックで研究を予約",
    "not enough resources": "資源が足りません",
    "another research in progress": "他の研究が進行中",
    "Researched": "研究済み",
}

# A real research description from the bundle, with a faithful Japanese
# translation. Used to measure the canvas word-wrap behaviour on both.
WRAP_EN = (
    "Gives the extractor a small chance to mine two particles at once. "
    "Also gives a smaller chance to jam for 0.5s"
)
WRAP_JA = (
    "採掘機に低確率で2個のパーティクルを同時に採掘する能力を与える。"
    "また、より低い確率で0.5秒間ジャムする。"
)


def js_ascii(value) -> str:
    """JSON-encode with every non-ASCII character escaped as \\uXXXX."""
    return json.dumps(value, ensure_ascii=True, sort_keys=True)


def load_bundle() -> str:
    """
    The renderer bundle itself is the ground truth for 'does this string exist'.

    The Phase 1 extractor only recognises createElement children and data-table
    fields, so strings built inside ternary expressions (the research-card
    status lines) are absent from ui-text.json even though the game definitely
    draws them. Checking the bundle directly avoids dropping a valid probe
    target because of a limitation in our own tooling.
    """
    for candidate in [
        ROOT.parent
        / "particul-win32-x64"
        / "resources"
        / "app"
        / ".webpack"
        / "renderer"
        / "main_window"
        / "index.js",
        ROOT / "build" / "renderer.pretty.js",
    ]:
        if candidate.exists():
            print(f"bundle    : {candidate}")
            return candidate.read_text(encoding="utf-8", errors="replace")
    print("! renderer bundle not found - falling back to extraction only")
    return ""


def load_known() -> tuple[set[str], set[str]]:
    """Return (all extracted strings, strings known to be canvas-drawn)."""
    if not UI_TEXT.exists():
        print(f"! {UI_TEXT} not found - run tools/extract_ui_text.py first")
        return set(), set()
    rows = json.loads(UI_TEXT.read_text(encoding="utf-8"))
    everything = {r["text"] for r in rows}
    # Research names/descriptions come from data tables and are drawn with
    # fillText; JSX children are drawn into the DOM.
    canvas_side = {
        r["text"]
        for r in rows
        if any(o.startswith("field:") for o in r["origins"])
        and "jsx-child" not in r["origins"]
    }
    return everything, canvas_side


def filter_candidates(
    name: str, candidates: dict, known: set[str], bundle: str
) -> dict:
    """Keep a candidate if the extraction OR the raw bundle contains it."""
    kept, dropped, via_bundle = {}, [], []
    for en, ja in candidates.items():
        if known and en in known:
            kept[en] = ja
        elif bundle and json.dumps(en)[1:-1] in bundle:
            kept[en] = ja
            via_bundle.append(en)
        else:
            dropped.append(en)
    print(f"  {name}: {len(kept)} kept ({len(via_bundle)} via bundle), {len(dropped)} dropped")
    for d in via_bundle:
        print(f"      confirmed in bundle (missed by extractor): {d!r}")
    for d in dropped:
        print(f"      DROPPED - string not present in game: {d!r}")
    return kept


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=47821)
    args = ap.parse_args()

    if not TEMPLATE.exists():
        print(f"! template missing: {TEMPLATE}")
        return 1

    bundle = load_bundle()
    known, canvas_side = load_known()
    print(f"extraction: {len(known)} strings known, {len(canvas_side)} canvas-side")

    dom = filter_candidates("DOM dict", DOM_CANDIDATES, known, bundle)
    canvas = filter_candidates("Canvas dict", CANVAS_CANDIDATES, known, bundle)

    # Strings the extraction says are canvas-drawn should not be in the DOM
    # dictionary, or a PASS on one channel could be misread as the other.
    overlap = sorted(set(dom) & canvas_side)
    if overlap:
        print(f"  note: also drawn on canvas, kept in both: {overlap}")

    src = TEMPLATE.read_text(encoding="utf-8")
    for token, value in [
        ("__PORT__", str(args.port)),
        ("__DICT__", js_ascii(dom)),
        ("__CANVAS_DICT__", js_ascii(canvas)),
        ("__WRAP_EN__", js_ascii(WRAP_EN)),
        ("__WRAP_JA__", js_ascii(WRAP_JA)),
    ]:
        if token not in src:
            print(f"! placeholder {token} not present in template")
            return 1
        src = src.replace(token, value)

    # Belt and braces: escape any remaining non-ASCII left in the template
    # (comments, sample text) so the emitted file is pure ASCII.
    out = "".join(c if ord(c) < 128 else "\\u%04x" % ord(c) for c in src)

    OUTPUT.write_text(out, encoding="ascii")
    non_ascii = sum(1 for c in out if ord(c) > 127)
    print()
    print(f"written : {OUTPUT}")
    print(f"bytes   : {len(out)}")
    print(f"non-ASCII bytes remaining: {non_ascii} (must be 0)")
    print(f"collector port: {args.port}")
    return 0 if non_ascii == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
