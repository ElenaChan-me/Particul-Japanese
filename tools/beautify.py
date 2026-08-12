#!/usr/bin/env python3
"""
Minimal, string-safe JS line-splitter for reading minified webpack bundles.

This is NOT a full formatter. It walks the file with a lexer that understands
JS string literals, template literals, regex literals and comments, and inserts
newlines + indentation at statement/block boundaries that occur *outside* of
those constructs. That is enough to make a 1-line 1MB bundle greppable and
readable without risking corruption of string contents.

Output goes to the MOD project's build/ directory. The game install is never
touched.

Usage:
    py tools/beautify.py <input.js> <output.js>
"""
import sys
from pathlib import Path

# A regex literal can only start where a value is expected. Track the previous
# significant character to disambiguate `/` as division vs. regex start.
REGEX_PRECEDERS = set("(,=:[!&|?{};+-*%~^<>") | {"\n"}

INDENT = "  "


def beautify(src: str) -> str:
    out: list[str] = []
    depth = 0
    i = 0
    n = len(src)
    prev_sig = "\n"  # last significant (non-space) char emitted
    line_start = True

    def emit(s: str) -> None:
        nonlocal line_start
        if s:
            out.append(s)
            line_start = False

    def newline() -> None:
        nonlocal line_start
        if not line_start:
            out.append("\n")
            out.append(INDENT * depth)
            line_start = True

    while i < n:
        c = src[i]

        # ---- string literals -------------------------------------------------
        if c in "\"'":
            quote = c
            j = i + 1
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == quote:
                    j += 1
                    break
                j += 1
            emit(src[i:j])
            prev_sig = quote
            i = j
            continue

        # ---- template literals (may nest ${ ... }) ---------------------------
        if c == "`":
            j = i + 1
            nest = 0
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == "$" and j + 1 < n and src[j + 1] == "{":
                    nest += 1
                    j += 2
                    continue
                if src[j] == "}" and nest:
                    nest -= 1
                    j += 1
                    continue
                if src[j] == "`" and not nest:
                    j += 1
                    break
                j += 1
            emit(src[i:j])
            prev_sig = "`"
            i = j
            continue

        # ---- comments --------------------------------------------------------
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            j = n if j == -1 else j
            emit(src[i:j])
            newline()
            i = j
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            j = n if j == -1 else j + 2
            emit(src[i:j])
            i = j
            continue

        # ---- regex literals --------------------------------------------------
        if c == "/" and prev_sig in REGEX_PRECEDERS:
            j = i + 1
            in_class = False
            ok = False
            while j < n:
                ch = src[j]
                if ch == "\\":
                    j += 2
                    continue
                if ch == "[":
                    in_class = True
                elif ch == "]":
                    in_class = False
                elif ch == "/" and not in_class:
                    j += 1
                    ok = True
                    break
                elif ch == "\n":
                    break
                j += 1
            if ok:
                while j < n and src[j] in "dgimsuvy":
                    j += 1
                emit(src[i:j])
                prev_sig = "/"
                i = j
                continue

        # ---- structural punctuation -----------------------------------------
        if c == "{" or c == "[":
            emit(c)
            depth += 1
            newline()
            prev_sig = c
            i += 1
            continue

        if c == "}" or c == "]":
            depth = max(0, depth - 1)
            newline()
            emit(c)
            prev_sig = c
            i += 1
            continue

        if c == ";" or c == ",":
            emit(c)
            newline()
            prev_sig = c
            i += 1
            continue

        # ---- whitespace ------------------------------------------------------
        if c in " \t\r\n":
            if not line_start and out and out[-1][-1:] not in " \t\n":
                # collapse runs of whitespace to a single space
                emit(" ")
            i += 1
            continue

        emit(c)
        prev_sig = c
        i += 1

    return "".join(out)


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    src = Path(sys.argv[1])
    dst = Path(sys.argv[2])
    dst.parent.mkdir(parents=True, exist_ok=True)
    text = src.read_text(encoding="utf-8", errors="replace")
    result = beautify(text)
    dst.write_text(result, encoding="utf-8")
    print(f"{src.name}: {len(text)} bytes -> {dst} ({result.count(chr(10)) + 1} lines)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
