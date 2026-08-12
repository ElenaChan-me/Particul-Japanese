#!/usr/bin/env python3
"""
Phase 1/2 helper: extract JS string literals from Particul's webpack bundles.

READ-ONLY with respect to the game install. Writes only into this MOD project.

Two passes are produced:

  all      -- every string literal in the bundle, with occurrence count and a
              short slice of surrounding code so a human can judge context.
  children -- the subset that appears in a React "children:" position, i.e.
              text that is provably rendered into the DOM. High precision.

Usage:
    py tools/extract_strings.py <bundle.js> <out-prefix>
"""
import json
import re
import sys
from pathlib import Path

# A single- or double-quoted JS string literal, honouring backslash escapes.
STRING_RE = re.compile(r"""(['"])((?:\\.|(?!\1)[^\\\n])*)\1""")

# React's production JSX runtime emits `children:"literal"`. Babel's classic
# runtime emits createElement(type, props, "literal"). Catch the former, which
# is what this bundle uses.
CHILDREN_RE = re.compile(r"""children:\s*(['"])((?:\\.|(?!\1)[^\\\n])*)\1""")

# Bare `name:"..."`, `title:"..."`, `description:"..."` — the shape of the
# game's own data tables (particles, upgrades, achievements).
FIELD_RE = re.compile(
    r"""\b(name|title|label|description|desc|text|tooltip|message|hint|caption|"""
    r"""header|subtitle|placeholder|alt):\s*(['"])((?:\\.|(?!\2)[^\\\n])*)\2"""
)

CONTEXT = 90


def decode(raw: str) -> str:
    """Turn the raw literal body into the real runtime string."""
    try:
        return json.loads('"' + raw.replace('"', '\\"').replace("\\'", "'") + '"')
    except Exception:
        return raw


def collect(text: str, pattern: re.Pattern, group: int) -> list[dict]:
    seen: dict[str, dict] = {}
    for m in pattern.finditer(text):
        s = decode(m.group(group))
        if not s.strip():
            continue
        rec = seen.get(s)
        if rec is None:
            lo = max(0, m.start() - CONTEXT)
            rec = seen[s] = {
                "text": s,
                "count": 0,
                "offset": m.start(),
                "context": text[lo : m.end() + CONTEXT],
            }
        rec["count"] += 1
    return sorted(seen.values(), key=lambda r: r["offset"])


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2

    src = Path(sys.argv[1])
    prefix = Path(sys.argv[2])
    prefix.parent.mkdir(parents=True, exist_ok=True)
    text = src.read_text(encoding="utf-8", errors="replace")

    passes = {
        "all": collect(text, STRING_RE, 2),
        "children": collect(text, CHILDREN_RE, 2),
        "fields": collect(text, FIELD_RE, 3),
    }

    print(f"source : {src.name}  ({len(text)} bytes)")
    for tag, rows in passes.items():
        out = prefix.with_name(prefix.name + f".{tag}.json")
        out.write_text(
            json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"  {tag:9s}: {len(rows):5d} unique -> {out.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
