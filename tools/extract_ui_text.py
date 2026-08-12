#!/usr/bin/env python3
"""
Extract the strings Particul actually renders to the screen.

The bundle is built with Babel's *classic* JSX runtime, so every piece of
literal UI text ends up as a string argument in position 3 or later of a
`createElement(type, props, ...children)` call:

    e.createElement("button", {...}, "New Game")

This script finds those calls with a brace/paren-aware scanner and pulls out
the literal children. That is a far higher-precision signal than scanning every
string in the file, which also catches CSS values, minifier internals and React's
own error messages.

It additionally collects the game's data-table text (`name:`/`description:`
fields) and template-literal chunks, and tags every string with the
placeholder-ish tokens it contains so Phase 3 can protect them.

READ-ONLY with respect to the game install.

Usage:
    py tools/extract_ui_text.py <bundle.js> <out.json>
"""
import json
import re
import sys
from pathlib import Path

CREATE_RE = re.compile(r"\bcreateElement\s*\(")
FIELD_RE = re.compile(
    r"""\b(name|title|label|description|desc|tooltip|message|header|subtitle|placeholder):"""
    r"""\s*(['"])((?:\\.|(?!\2)[^\\\n])*)\2"""
)
# Interpolations and format tokens that must survive translation untouched.
PLACEHOLDER_RE = re.compile(r"\$\{[^}]*\}|\{\d+\}|\{[A-Za-z_]\w*\}|%[sdif]|\$[A-Z_]{2,}")

# React's own bundled diagnostics and other engine noise we never translate.
SKIP_SUBSTRINGS = (
    "React", "Symbol.iterator", "sourceMappingURL", "webpack", "@@toPrimitive",
    "EventEmitter", "emitter", "Generator", "iterator", "publicPath",
    "class as a function", "Super expression", "Derived constructors",
    "hasn't been called", "setState(...)", "forceFrameRate", "css-loader",
    "style target", "non-minified dev environment",
)


def decode(raw: str) -> str:
    try:
        return json.loads('"' + raw.replace('"', '\\"').replace("\\'", "'") + '"')
    except Exception:
        return raw


def scan_args(text: str, start: int) -> list[tuple[int, str, int]]:
    """
    Walk a call's argument list from just after '(' and return
    (arg_index, literal_text, offset) for every top-level string-literal argument.
    """
    depth = 0
    arg = 0
    i = start
    n = len(text)
    found: list[tuple[int, str, int]] = []

    while i < n:
        c = text[i]

        if c in "\"'":
            q = c
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == q:
                    break
                j += 1
            if depth == 0:
                # Only a literal that *is* the whole argument counts; a literal
                # followed by `+` or `.` is part of a larger expression.
                k = j + 1
                while k < n and text[k] == " ":
                    k += 1
                if k < n and text[k] in ",)":
                    found.append((arg, decode(text[i + 1 : j]), i))
            i = j + 1
            continue

        if c == "`":
            j = i + 1
            nest = 0
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                if text[j] == "$" and j + 1 < n and text[j + 1] == "{":
                    nest += 1
                    j += 2
                    continue
                if text[j] == "}" and nest:
                    nest -= 1
                elif text[j] == "`" and not nest:
                    break
                j += 1
            i = j + 1
            continue

        if c in "([{":
            depth += 1
        elif c in ")]}":
            if c == ")" and depth == 0:
                break
            depth -= 1
        elif c == "," and depth == 0:
            arg += 1
        elif c == "/" and i + 1 < n and text[i + 1] in "/*":
            break

        i += 1

        if i - start > 200_000:  # runaway guard
            break

    return found


def useful(s: str) -> bool:
    s = s.strip()
    if not s or len(s) > 500:
        return False
    if not re.search(r"[A-Za-z]", s):
        return False
    return not any(bad in s for bad in SKIP_SUBSTRINGS)


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2

    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    text = src.read_text(encoding="utf-8", errors="replace")

    rows: dict[str, dict] = {}

    def add(s: str, origin: str, offset: int) -> None:
        if not useful(s):
            return
        rec = rows.get(s)
        if rec is None:
            rec = rows[s] = {
                "text": s,
                "origins": [],
                "count": 0,
                "offset": offset,
                "placeholders": PLACEHOLDER_RE.findall(s),
            }
        rec["count"] += 1
        if origin not in rec["origins"]:
            rec["origins"].append(origin)

    for m in CREATE_RE.finditer(text):
        for arg_idx, s, off in scan_args(text, m.end()):
            if arg_idx >= 2:  # children start at argument index 2
                add(s, "jsx-child", off)

    for m in FIELD_RE.finditer(text):
        add(decode(m.group(3)), f"field:{m.group(1)}", m.start())

    out = sorted(rows.values(), key=lambda r: r["offset"])
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")

    jsx = sum(1 for r in out if "jsx-child" in r["origins"])
    ph = sum(1 for r in out if r["placeholders"])
    print(f"source        : {src.name}")
    print(f"unique strings: {len(out)}")
    print(f"  jsx children: {jsx}")
    print(f"  with tokens : {ph}")
    print(f"written       : {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
