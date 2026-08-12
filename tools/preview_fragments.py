#!/usr/bin/env python3
"""
Render what composed sentences will actually look like in game.

Fragment groups and .concat() chains are the only places where a per-string
translation can read perfectly on its own and still produce nonsense once the
game glues the pieces together. This substitutes representative runtime values
so the assembled Japanese can be judged as a sentence.

Usage:
    py tools/preview_fragments.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOC = ROOT / "localization"

# Stand-ins for the runtime expressions, chosen to look like real play values.
SAMPLES = ["鉄", "3", "5", "10", "120"]


def fill(pattern: str) -> str:
    def sub(m: re.Match) -> str:
        return f"[{SAMPLES[int(m.group(1)) % len(SAMPLES)]}]"
    return re.sub(r"\{(\d+)\}", sub, pattern)


def show(title: str, rows: list[tuple[str, str, str]]) -> None:
    print(f"\n=== {title} ===")
    for eid, en, ja in rows:
        print(f"  {eid}")
        print(f"    EN  {fill(en)}")
        print(f"    JA  {fill(ja)}")


def main() -> int:
    ja = json.loads((LOC / "ja.json").read_text(encoding="utf-8"))

    groups = [
        (i, r["source"], r["translation"])
        for i, r in ja.items()
        if r.get("fragmentGroup")
    ]
    show(f"fragment groups ({len(groups)})", groups)

    # The playtime formatter concatenates its pieces in a fixed order:
    #   "{y} years {m} months ({h} h {min} min)"
    print("\n=== composed .concat() chains ===")

    def t(key: str) -> str:
        return ja[key]["translation"]

    print("  playtime, under a year:")
    print(f"    EN  7{ja['ui.months']['source']}35{ja['ui.seconds']['source']}")
    print(f"    JA  7{t('ui.months')}35{t('ui.seconds')}")

    print("  playtime, under 60 years:")
    print(
        f"    EN  3{ja['ui.years']['source']}5{ja['ui.months']['source']}3{ja['ui.min']['source']}"
    )
    print(f"    JA  3{t('ui.years')}5{t('ui.months')}3{t('ui.min')}")

    print("  playtime, long run:")
    print(
        f"    EN  90{ja['ui.years']['source']}5{ja['ui.months_2']['source']}(2{ja['ui.h']['source']}30{ja['ui.min']['source']}"
    )
    print(f"    JA  90{t('ui.years')}5{t('ui.months_2')}（2{t('ui.h')}30{t('ui.min')}")

    print("\n  boost hint, research branch:")
    print(
        f"    EN  Use 5 [img] {ja['research.to_boost']['source']}実験設備"
        f"{ja['research.research_by']['source']}5%"
    )
    print(
        f"    JA  5 [img]{t('research.to_boost')}実験設備{t('research.research_by')}5%"
    )

    print("  boost hint, particle branch:")
    print(
        f"    EN  Use 5 [img] {ja['research.to_boost']['source']}gamewinnium"
        f"{ja['ui.by_100_for']['source']}20{ja['ui.months_7']['source']}"
    )
    print(
        f"    JA  5 [img]{t('research.to_boost')}ゲームウィニウム"
        f"{t('ui.by_100_for')}20{t('ui.months_7')}"
    )

    print("\n  negotiation effectiveness:")
    print(f"    EN  25.00{ja['ui.effectiveness']['source']}")
    print(f"    JA  25.00{t('ui.effectiveness')}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
