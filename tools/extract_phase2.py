#!/usr/bin/env python3
"""
Phase 2 extractor: turn Particul's minified bundle into translation units.

The point of this pass is NOT to list strings - tools/extract_ui_text.py already
does that. It is to recover the *meaning units* a translator can actually work
with, because a large share of Particul's on-screen sentences are assembled by
React from several sibling children:

    createElement("span", {id:"clicksPerSecond"},
        "sells 15 ", <expr>, " every ", <expr>, "  s")

Translating those five pieces independently produces broken Japanese. So this
extractor parses each createElement call, keeps the children **in order and
with their expressions intact**, and emits one logical unit per call.

Read-only with respect to the game. Outputs land in localization/.

Usage:
    py tools/extract_phase2.py [--bundle <index.js>] [--out <dir>]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BUNDLE = (
    ROOT.parent
    / "particul-win32-x64"
    / "resources"
    / "app"
    / ".webpack"
    / "renderer"
    / "main_window"
    / "index.js"
)
SOURCE_FILE = "renderer/main_window/index.js"

# ---------------------------------------------------------------------------
# Low-level scanning
# ---------------------------------------------------------------------------

CREATE_RE = re.compile(r"\bcreateElement\s*\(")


def decode_literal(raw: str) -> str:
    """Turn the body of a JS string literal into its runtime value."""
    try:
        return json.loads('"' + raw.replace('"', '\\"').replace("\\'", "'") + '"')
    except Exception:
        return raw


def skip_string(text: str, i: int) -> int:
    """Return the index just past the string literal starting at i."""
    quote = text[i]
    j = i + 1
    n = len(text)
    while j < n:
        if text[j] == "\\":
            j += 2
            continue
        if text[j] == quote:
            return j + 1
        j += 1
    return j


def skip_template(text: str, i: int) -> int:
    j = i + 1
    n = len(text)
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
            return j + 1
        j += 1
    return j


@dataclass
class Arg:
    """One top-level argument of a createElement call."""

    index: int
    start: int
    end: int
    raw: str
    is_literal: bool
    value: str | None = None


def scan_args(text: str, start: int) -> tuple[list[Arg], int]:
    """
    Walk a call's argument list starting just after '(' and return every
    top-level argument with its raw source span, plus the index of the closing
    paren. Nested calls, objects, arrays, strings, templates and regexes are
    skipped over as opaque so they stay attached to the argument that owns them.
    """
    args: list[Arg] = []
    depth = 0
    i = start
    n = len(text)
    arg_start = start
    index = 0

    def flush(end: int) -> None:
        nonlocal index
        raw = text[arg_start:end].strip()
        if raw:
            lit = len(raw) >= 2 and raw[0] in "\"'" and raw[-1] == raw[0]
            # A literal only counts if the quote actually spans the whole arg;
            # "a"+b would otherwise be mistaken for a plain string.
            if lit and skip_string(raw, 0) != len(raw):
                lit = False
            args.append(
                Arg(
                    index=index,
                    start=arg_start,
                    end=end,
                    raw=raw,
                    is_literal=lit,
                    value=decode_literal(raw[1:-1]) if lit else None,
                )
            )
        index += 1

    while i < n:
        c = text[i]
        if c in "\"'":
            i = skip_string(text, i)
            continue
        if c == "`":
            i = skip_template(text, i)
            continue
        if c in "([{":
            depth += 1
            i += 1
            continue
        if c in ")]}":
            if c == ")" and depth == 0:
                flush(i)
                return args, i
            depth -= 1
            i += 1
            continue
        if c == "," and depth == 0:
            flush(i)
            arg_start = i + 1
            i += 1
            continue
        i += 1

    flush(i)
    return args, i


@dataclass
class Call:
    start: int
    end: int
    type_raw: str
    type_name: str
    props_raw: str
    children: list[Arg]
    parent: int | None = None
    depth: int = 0


PROP_ID_RE = re.compile(r"\bid\s*:\s*['\"]([^'\"]+)['\"]")
PROP_CLASS_RE = re.compile(r"\bclassName\s*:\s*['\"]([^'\"]+)['\"]")


def type_name_of(raw: str) -> str:
    if raw and raw[0] in "\"'":
        return decode_literal(raw[1:-1])
    return raw.strip()


def find_calls(text: str) -> list[Call]:
    calls: list[Call] = []
    for m in CREATE_RE.finditer(text):
        args, close = scan_args(text, m.end())
        if not args:
            continue
        type_raw = args[0].raw
        props_raw = args[1].raw if len(args) > 1 else ""
        children = [a for a in args if a.index >= 2]
        calls.append(
            Call(
                start=m.start(),
                end=close,
                type_raw=type_raw,
                type_name=type_name_of(type_raw),
                props_raw=props_raw,
                children=children,
            )
        )
    # Parent links by span containment. Calls are already in start order.
    stack: list[int] = []
    for idx, call in enumerate(calls):
        while stack and calls[stack[-1]].end < call.start:
            stack.pop()
        if stack:
            call.parent = stack[-1]
            call.depth = calls[stack[-1]].depth + 1
        stack.append(idx)
    return calls


# ---------------------------------------------------------------------------
# Object-literal parsing (research tree, particles)
# ---------------------------------------------------------------------------


def match_brace(text: str, i: int) -> int:
    """Given index of '{', return index just past the matching '}'."""
    depth = 0
    n = len(text)
    while i < n:
        c = text[i]
        if c in "\"'":
            i = skip_string(text, i)
            continue
        if c == "`":
            i = skip_template(text, i)
            continue
        if c in "{[(":
            depth += 1
        elif c in "}])":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return i


FIELD_STR_RE = re.compile(r"\b(\w+)\s*:\s*(['\"])((?:\\.|(?!\2)[^\\])*)\2")
FIELD_NUM_RE = re.compile(r"\b(\w+)\s*:\s*(-?[\d.]+)\s*[,}]")


def parse_flat_object(body: str) -> dict:
    """Pull scalar fields out of one object literal body (non-recursive)."""
    out: dict = {}
    for m in FIELD_STR_RE.finditer(body):
        out.setdefault(m.group(1), decode_literal(m.group(3)))
    for m in FIELD_NUM_RE.finditer(body):
        key = m.group(1)
        if key not in out:
            try:
                out[key] = float(m.group(2)) if "." in m.group(2) else int(m.group(2))
            except ValueError:
                pass
    return out


RESEARCH_ENTRY_RE = re.compile(
    # Minified identifiers legitimately contain '$' and '_' (e.g. icon:$e), so
    # \w alone silently skipped several research nodes.
    r"\{\s*icon\s*:\s*[\w$]+\s*,\s*id\s*:\s*(['\"])([\w-]+)\1\s*,\s*name\s*:"
)


def extract_research(text: str) -> list[dict]:
    """
    Recover the research tree. Each node is an object literal carrying its own
    stable id, which we reuse as the translation key - far more durable than a
    key derived from the English wording.
    """
    out: list[dict] = []
    for m in RESEARCH_ENTRY_RE.finditer(text):
        start = m.start()
        end = match_brace(text, start)
        body = text[start:end]
        obj = parse_flat_object(body)
        if "id" not in obj or "name" not in obj:
            continue

        reqs: list[str] = []
        rm = re.search(r"requirements\s*:\s*\[([^\]]*)\]", body)
        if rm:
            reqs = [decode_literal(s) for s in re.findall(r"['\"]([^'\"]+)['\"]", rm.group(1))]

        price: dict[str, int] = {}
        pm = re.search(r"price\s*:\s*\{([^}]*)\}", body)
        if pm:
            for k, v in re.findall(r"(\d+)\s*:\s*(\d+)", pm.group(1)):
                price[k] = int(v)

        out.append(
            {
                "researchId": obj["id"],
                "name": obj.get("name"),
                "description": obj.get("description"),
                "requirements": reqs,
                "price": price,
                "duration": obj.get("duration"),
                "x": obj.get("x"),
                "y": obj.get("y"),
                "offset": start,
            }
        )
    return out


PARTICLE_ENTRY_RE = re.compile(
    r"\{\s*id\s*:\s*(\d+)\s*,\s*name\s*:\s*(['\"])(\w+)\2\s*,\s*enabled\s*:"
)


def extract_particles(text: str) -> list[dict]:
    seen: dict[str, dict] = {}
    for m in PARTICLE_ENTRY_RE.finditer(text):
        start = m.start()
        body = text[start : match_brace(text, start)]
        obj = parse_flat_object(body)
        name = obj.get("name")
        if not name or name in seen:
            continue
        seen[name] = {
            "particleId": int(m.group(1)),
            "name": name,
            "threshold": obj.get("threshold"),
            "cost": obj.get("cost"),
            "color": obj.get("color"),
            "enabledAtStart": None,
            "offset": start,
        }
    return sorted(seen.values(), key=lambda r: r["particleId"])


# ---------------------------------------------------------------------------
# Canvas strings
# ---------------------------------------------------------------------------

# Research-card status lines. They live in ternaries, not in createElement or a
# data table, so neither the JSX walk nor the field scan finds them.
CANVAS_STATUS_STRINGS = [
    "click to start research",
    "click to enqueue research",
    "click to queue research",
    "not enough resources",
    "another research in progress",
    "Researched",
    "researching...",
]


DATA_FIELD_RE = re.compile(
    r"\b(name|title|description|prosDescription|consDescription|label)\s*:\s*"
    r"(['\"])((?:\\.|(?!\2)[^\\\n])*)\2"
)


def extract_data_fields(text: str, covered: list[tuple[int, int]]) -> list[dict]:
    """
    Player-facing text held in plain data tables rather than JSX or the research
    tree: ascension perks (`ir=[{id,name,prosDescription}]`), the research modal
    tab labels (`po=[{id:"research",name:"Research"}]`), and modal titles passed
    as config objects.

    Ranges already claimed by the research and particle extractors are excluded
    so the same string is not emitted twice under two different ids.
    """
    out: list[dict] = []
    for m in DATA_FIELD_RE.finditer(text):
        pos = m.start()
        if any(lo <= pos < hi for lo, hi in covered):
            continue
        value = decode_literal(m.group(3))
        if not value.strip() or is_noise(value) or value.strip() in CSS_KEYWORDS:
            continue
        if not re.search(r"[A-Za-z]{2}", value):
            continue
        # Recover the sibling id when the object carries one - it makes a far
        # more stable translation key than the English wording.
        lo = max(0, pos - 200)
        ids = re.findall(r"\bid\s*:\s*['\"]([\w-]+)['\"]", text[lo:pos])
        out.append(
            {
                "field": m.group(1),
                "source": value,
                "offset": pos,
                "ownerId": ids[-1] if ids else None,
            }
        )
    return out


MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

PUSHTEXT_RE = re.compile(r"\bpushText\s*\(\s*(['\"])((?:\\.|(?!\1)[^\\\n])*)\1")


def extract_display_literals(text: str) -> list[dict]:
    """
    Player-facing text that lives neither in JSX nor in a keyed data table.

    Found by running the MOD against the real game: the on-screen date and the
    floating mining popups were still English because they come from a bare
    string array and from a custom canvas text queue, neither of which the JSX
    walk or the field scan can see.

    Both patterns are matched precisely rather than by a general
    "collect every array of strings" rule, which would drag in event-name lists
    and other internals.
    """
    out: list[dict] = []

    # 1. The month array: ["Jan","Feb",...,"Dec"]. Self-validating - we only
    #    accept it if the full twelve-month sequence is present in order.
    seq = ",".join(f'"{m}"' for m in MONTHS)
    idx = text.find(seq)
    if idx == -1:
        seq = ",".join(f"'{m}'" for m in MONTHS)
        idx = text.find(seq)
    if idx != -1:
        for n, month in enumerate(MONTHS):
            out.append(
                {
                    "source": month,
                    "offset": idx + seq.find(f'"{month}"'),
                    "kind": "month",
                    "index": n,
                }
            )

    # 2. this.pushText(...) - the game's own floating-text queue, drawn onto the
    #    overlay canvas with fillText. The argument is often an expression
    #    rather than a bare literal, e.g.
    #        pushText("+ ".concat(amount, "$ interest"), ...)
    #    so the whole first argument is scanned. Matching only a leading literal
    #    missed the interest popup entirely, which live testing caught.
    for m in re.finditer(r"\bpushText\s*\(", text):
        args, _ = scan_args(text, m.end())
        if not args:
            continue
        first = args[0]
        values = (
            [first.value]
            if first.is_literal
            else literals_in_expression(first.raw)
        )
        for value in values:
            if not value or not value.strip() or is_noise(value):
                continue
            # A bare "+ " or "$" is punctuation glue, not translatable text.
            if not re.search(r"[A-Za-z]{2}", value):
                continue
            out.append(
                {
                    "source": value,
                    "offset": first.start,
                    "kind": "pushText",
                    "composed": not first.is_literal,
                }
            )

    return out


def extract_canvas_status(text: str) -> list[dict]:
    out = []
    for s in CANVAS_STATUS_STRINGS:
        needle = json.dumps(s)[1:-1]
        idx = text.find(needle)
        if idx == -1:
            continue
        out.append({"source": s, "offset": idx, "render": "fillText"})
    return out


# ---------------------------------------------------------------------------
# Classification
# ---------------------------------------------------------------------------

# Engine/library noise that is never shown to a player.
NOISE_PATTERNS = [
    "React", "Symbol.iterator", "sourceMappingURL", "webpack", "@@toPrimitive",
    "EventEmitter", "emitter", "Generator", "iterator", "publicPath", "Minified",
    "class as a function", "Super expression", "Derived constructors", "setState",
    "hasn't been called", "forceFrameRate", "css-loader", "style target",
    "non-minified dev environment", "act(...)", "is not iterable", "Out of bounds",
    "object with keys", "ForwardRef(", "[object ", "use strict", "return this",
    "Automatic publicPath", "Unhandled error", "listeners added", "defaultMaxListeners",
    "argument must be of type", "out of range", "Worker error", "failed to write buffer",
    "Error generating stack",
]

# CSS values and other non-prose that can appear in a children position.
CSS_LIKE_RE = re.compile(
    r"^(?:#[0-9a-fA-F]{3,8}|rgba?\(|translate|polygon|drop-shadow|\d[\d.]*(px|em|%|deg|ms)?|"
    r"[\d.\s,%()+-]+|(normal|bold)\s+\d|all\s|@media|@supports|xlink:|.*\.wgsl)$"
)

DEV_ONLY = {
    "c h e a t s", "d e v", "test Win", "speed up", "get money",
    "get maxxed extractor", "upgrade chances", "research all",
    "start GW research", "reset roll/spin price", "reset ascensions",
    "Cheats", "wins game", "research++", "chance++", "info:",
}

CATEGORY_RULES: list[tuple[str, re.Pattern]] = [
    ("error", re.compile(r"critical error|Error code|Copy Error Code|Reload|WebGPU not supported", re.I)),
    ("settings", re.compile(r"Select Monitor|Window Mode|Borderless|Fullscreen|music vol|Graphics|options|Hide UI|Show UI|Hide| Text", re.I)),
    ("marketplace", re.compile(r"Marketplace|Negotiat|TRADE|prices|rates", re.I)),
    ("trader", re.compile(r"Trader|sells|hire trader|sell cap|select item", re.I)),
    ("research", re.compile(r"[Rr]esearch|Lab|Boost|queue", re.I)),
    ("gambling", re.compile(r"Spin|Wheel|Slot|JACKPOT|BOOTS|Gambler|Re-spin", re.I)),
    ("ascension", re.compile(r"Ascend|Choose one|Iron Man|Merchant|Scientist|Industry Specialist|Gamewinnium", re.I)),
    ("stats", re.compile(r"Stats|Total |Playtime|Run History|Score", re.I)),
    ("menu", re.compile(r"New Game|Continue|Save Game|Exit|Are you sure|Yes|No|Close|close", re.I)),
    ("extractor", re.compile(r"Extractor|buy extractor|upgrade speed|Mouse Drill|Jammed", re.I)),
    ("particle", re.compile(r"particle|chance|Chance\+", re.I)),
]


def categorise(source: str, hint: str = "") -> str:
    for name, rx in CATEGORY_RULES:
        if rx.search(source):
            return name
    if hint:
        return hint
    return "ui"


PRIORITY_BY_CATEGORY = {
    "menu": "P0",
    "error": "P0",
    "settings": "P1",
    "marketplace": "P1",
    "trader": "P1",
    "extractor": "P1",
    "research": "P1",
    "gambling": "P1",
    "ascension": "P2",
    "stats": "P2",
    "particle": "P1",
    "ui": "P1",
    "research_name": "P2",
    "research_description": "P3",
    "canvas": "P2",
    "dev": "P4",
}


def slugify(s: str, limit: int = 40) -> str:
    s = re.sub(r"[^\w\s-]", "", s.strip().lower())
    s = re.sub(r"[\s-]+", "_", s).strip("_")
    return (s[:limit] or "text").rstrip("_")


def is_noise(s: str) -> bool:
    t = s.strip()
    if not t or len(t) > 500:
        return False if not t else True
    if not re.search(r"[A-Za-z]", t):
        return True
    if CSS_LIKE_RE.match(t):
        return True
    return any(p in s for p in NOISE_PATTERNS)


# ---------------------------------------------------------------------------
# Unit building
# ---------------------------------------------------------------------------


def context_path(calls: list[Call], idx: int, limit: int = 4) -> str:
    """Ancestor chain of element types, innermost last - e.g. div > span#clicksPerSecond."""
    chain: list[str] = []
    cur: int | None = idx
    while cur is not None and len(chain) < limit:
        call = calls[cur]
        label = call.type_name if call.type_name else "?"
        if not re.match(r"^[a-z][a-z0-9]*$", label):
            label = "<Component>"
        m = PROP_ID_RE.search(call.props_raw)
        if m:
            label += "#" + m.group(1)
        else:
            cm = PROP_CLASS_RE.search(call.props_raw)
            if cm:
                label += "." + cm.group(1).split()[0]
        chain.append(label)
        cur = call.parent
    return " > ".join(reversed(chain))


def summarise_expression(raw: str) -> str:
    """Compact a minified expression into something a translator can read."""
    s = re.sub(r"\s+", " ", raw).strip()
    return s[:120] + ("..." if len(s) > 120 else "")


# CSS keywords and DOM enum values that appear as object-property values and are
# never shown to a player.
CSS_KEYWORDS = {
    "absolute", "relative", "fixed", "sticky", "static", "none", "block",
    "inline", "inline-block", "flex", "grid", "column", "row", "center",
    "flex-start", "flex-end", "space-between", "space-around", "space-evenly",
    "hidden", "visible", "auto", "scroll", "pointer", "default", "bold",
    "normal", "italic", "uppercase", "lowercase", "capitalize", "nowrap",
    "wrap", "solid", "dashed", "dotted", "transparent", "inherit", "initial",
    "unset", "border-box", "content-box", "cover", "contain", "ease",
    "ease-in", "ease-out", "ease-in-out", "linear", "infinite", "forwards",
    "range", "radio", "checkbox", "text", "button", "slider", "boosted",
    "spin", "wheel", "card", "grab", "grabbing", "left", "right", "top",
    "bottom", "middle", "start", "end", "both", "nearest", "smooth",
    "percentage", "number", "string", "boolean", "object", "function",
}


def call_spans(raw: str) -> list[tuple[int, int]]:
    """Spans of nested createElement(...) calls inside an expression."""
    spans = []
    for m in CREATE_RE.finditer(raw):
        _, close = scan_args(raw, m.end())
        spans.append((m.start(), close + 1))
    return spans


def _is_object_property_value(raw: str, pos: int) -> bool:
    """
    True if the literal at `pos` is an object property value (key:"value")
    rather than a ternary/logical result.

    Both forms sit after a ':', so the colon alone cannot distinguish them.
    The giveaway is what precedes the key: an object property is introduced by
    '{' or ',', whereas a ternary alternative follows an expression.
    """
    i = pos - 1
    while i >= 0 and raw[i].isspace():
        i -= 1
    if i < 0 or raw[i] != ":":
        return False
    i -= 1
    while i >= 0 and raw[i].isspace():
        i -= 1
    if i >= 0 and raw[i] in "\"'":  # quoted key
        q = raw[i]
        i -= 1
        while i >= 0 and raw[i] != q:
            i -= 1
        i -= 1
    else:
        while i >= 0 and (raw[i].isalnum() or raw[i] in "_$"):
            i -= 1
    while i >= 0 and raw[i].isspace():
        i -= 1
    return i < 0 or raw[i] in "{,"


# Calls whose string argument is a lookup key, not something to display.
KEY_CALL_RE = re.compile(
    r"(?:\.(?:includes|indexOf|lastIndexOf|has|get|set|delete|startsWith|endsWith|"
    r"hasOwnProperty|matchMedia|getElementById|querySelector|getItem|setItem|"
    r"addEventListener|removeEventListener|emit|on|once)|"
    r"\b(?:addResearch|activateAchievement|require|import))\s*\($"
)

COMPARISON_RE = re.compile(r"(?:===|!==|==|!=)\s*$")


def _is_lookup_key(raw: str, pos: int, end: int) -> bool:
    """
    True if the literal at [pos:end) is being compared or looked up rather than
    rendered.

    Minified game logic is full of `K.includes("iron-man")` and
    `"research" === s`. Those strings are internal ids; emitting them as
    translation units would put game keys in front of a translator and invite a
    replacement that silently changes behaviour.
    """
    before = raw[:pos]
    if KEY_CALL_RE.search(before) or COMPARISON_RE.search(before):
        return True
    after = raw[end:].lstrip()
    return bool(re.match(r"(?:===|!==|==|!=)", after))


def literals_in_expression(raw: str) -> list[str]:
    """
    String literals that an expression can render, e.g. the branches of
    `c ? "Saving..." : p ? "Saved!" : "Save Game"`.

    Nested createElement(...) regions are skipped: those calls are discovered
    separately by the main walk, so descending into them here would both
    duplicate their children and drag in their props.
    """
    spans = call_spans(raw)
    out: list[str] = []
    i = 0
    n = len(raw)
    while i < n:
        skipped = False
        for lo, hi in spans:
            if lo <= i < hi:
                i = hi
                skipped = True
                break
        if skipped:
            continue
        if raw[i] in "\"'":
            end = skip_string(raw, i)
            value = decode_literal(raw[i + 1 : end - 1])
            if (
                value.strip()
                and not is_noise(value)
                and value.strip() not in CSS_KEYWORDS
                and not _is_object_property_value(raw, i)
                and not _is_lookup_key(raw, i, end)
            ):
                out.append(value)
            i = end
            continue
        if raw[i] == "`":
            i = skip_template(raw, i)
            continue
        i += 1
    return out


def build_jsx_units(text: str, calls: list[Call]) -> list[dict]:
    units: list[dict] = []
    for idx, call in enumerate(calls):
        literals = [c for c in call.children if c.is_literal and not is_noise(c.value or "")]
        if not literals:
            continue

        # Drop calls whose only literals are engine noise or pure punctuation.
        # Expressions get stable indices. Japanese reorders clauses relative to
        # English, so a translation must be able to say "{1} ... {0}" - an
        # unnumbered placeholder would lock the original order in place.
        parts = []
        expressions = []
        for child in call.children:
            if child.is_literal:
                parts.append({"type": "text", "value": child.value})
            else:
                idx_e = len(expressions)
                summary = summarise_expression(child.raw)
                parts.append(
                    {"type": "expression", "index": idx_e, "source": summary}
                )
                expressions.append({"index": idx_e, "source": summary})

        text_parts = [p for p in parts if p["type"] == "text"]
        expr_parts = [p for p in parts if p["type"] == "expression"]

        # A group is a sentence assembled from several children. One clean label
        # sitting next to an icon is not a group; a literal with edge whitespace
        # beside an expression is.
        edge_ws = any(
            p["value"] != p["value"].strip() for p in text_parts if p["value"]
        )
        is_group = len(text_parts) > 1 or (expr_parts and edge_ws)

        if is_group:
            # A composed sentence: keep the full pattern with numbered slots.
            source = "".join(
                p["value"] if p["type"] == "text" else "{%d}" % p["index"]
                for p in parts
            )
        else:
            # A plain label that merely sits beside an icon or an <input>.
            # Emitting "{0}" here would corrupt the string a translator sees.
            source = "".join(p["value"] for p in text_parts)

        # Edge whitespace is NOT cosmetic here. The game concatenates siblings,
        # so a trailing space (often U+00A0) is the separator before a number.
        # Stripping it would silently jam the value against the label once
        # translated, so the exact string is preserved and the requirement is
        # made explicit for Phase 3.
        if not source.strip():
            continue

        ctx = context_path(calls, idx)
        units.append(
            {
                "offset": call.start,
                "type": "jsx_fragment_group" if is_group else "jsx_text",
                "parts": parts,
                "expressions": expressions,
                "source": source,
                "textParts": [p["value"] for p in text_parts],
                "element": call.type_name,
                "contextPath": ctx,
                "fragment": bool(is_group),
            }
        )
    return units


def build_conditional_units(text: str, calls: list[Call]) -> list[dict]:
    """
    Recover strings that only exist inside a child expression, e.g.

        createElement("button", {...}, c ? "Saving..." : p ? "Saved!" : "Save Game")

    These are mutually exclusive states of one control, so each branch is its
    own translation unit rather than part of a composed sentence.
    """
    units: list[dict] = []
    seen: set[tuple[int, str]] = set()
    for idx, call in enumerate(calls):
        for child in call.children:
            if child.is_literal:
                continue
            # Distinguish a branch that IS the rendered text ("Save Game") from
            # one that is only a piece of a string built with .concat()/+
            # (" years "). The first can be swapped by comparing the whole text
            # node; the second only ever reaches the DOM glued to its
            # neighbours, so it needs substring replacement instead.
            concatenated = bool(
                ".concat(" in child.raw
                or re.search(r"['\"]\s*\+|\+\s*['\"]", child.raw)
            )
            for value in literals_in_expression(child.raw):
                key = (call.start, value)
                if key in seen:
                    continue
                seen.add(key)
                units.append(
                    {
                        "offset": child.start,
                        "type": "jsx_conditional_text",
                        "source": value,
                        "element": call.type_name,
                        "contextPath": context_path(calls, idx),
                        "siblingBranches": literals_in_expression(child.raw),
                        "fragment": False,
                        "concatenated": concatenated,
                    }
                )
    return units


def nearby_strings(text: str, offset: int, span: int = 400, limit: int = 5) -> list[str]:
    lo, hi = max(0, offset - span), offset + span
    out = []
    for m in re.finditer(r"(['\"])((?:\\.|(?!\1)[^\\\n]){3,60})\1", text[lo:hi]):
        v = decode_literal(m.group(2))
        if v.strip() and not is_noise(v) and v not in out:
            out.append(v)
        if len(out) >= limit:
            break
    return out


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", default=str(DEFAULT_BUNDLE))
    ap.add_argument("--out", default=str(ROOT / "localization"))
    args = ap.parse_args()

    bundle = Path(args.bundle)
    outdir = Path(args.out)
    outdir.mkdir(parents=True, exist_ok=True)

    if not bundle.exists():
        print(f"! bundle not found: {bundle}")
        return 1
    text = bundle.read_text(encoding="utf-8", errors="replace")
    print(f"bundle : {bundle}  ({len(text):,} bytes)")

    calls = find_calls(text)
    print(f"createElement calls parsed : {len(calls)}")

    jsx_units = build_jsx_units(text, calls)
    conditional_units = build_conditional_units(text, calls)
    research = extract_research(text)
    particles = extract_particles(text)
    canvas_status = extract_canvas_status(text)
    display_literals = extract_display_literals(text)

    covered = [(r["offset"], match_brace(text, r["offset"])) for r in research]
    covered += [(p["offset"], match_brace(text, p["offset"])) for p in particles]
    data_fields = extract_data_fields(text, covered)

    print(f"jsx units                  : {len(jsx_units)}")
    print(f"conditional-branch units   : {len(conditional_units)}")
    print(f"research nodes             : {len(research)}")
    print(f"particles                  : {len(particles)}")
    print(f"data-table fields          : {len(data_fields)}")
    print(f"canvas status strings      : {len(canvas_status)}")
    print(f"display literals           : {len(display_literals)}")

    # ---- assemble entries -------------------------------------------------
    entries: list[dict] = []
    used_ids: dict[str, int] = {}

    def make_id(prefix: str, slug: str) -> str:
        base = f"{prefix}.{slug}"
        n = used_ids.get(base, 0)
        used_ids[base] = n + 1
        return base if n == 0 else f"{base}_{n + 1}"

    research_text = {r["name"] for r in research} | {
        r["description"] for r in research if r["description"]
    }

    for u in jsx_units + conditional_units:
        src = u["source"]
        if not src or is_noise(src):
            continue
        dev = any(t.strip() in DEV_ONLY for t in u.get("textParts", [src]))
        cat = "dev" if dev else categorise(src)
        complexity = (
            "high"
            if u["type"] == "jsx_fragment_group"
            else ("medium" if len(src) > 90 else "low")
        )
        entry = {
            "id": make_id(cat, slugify(src)),
            "source": src,
            "leadingSpace": src[:1].isspace(),
            "trailingSpace": src[-1:].isspace(),
            "category": cat,
            "type": u["type"],
            "fragment": u["fragment"],
            "render": "dom",
            "location": f"{SOURCE_FILE}@{u['offset']}",
            "offset": u["offset"],
            "element": u["element"],
            "context": u["contextPath"],
            "nearby": nearby_strings(text, u["offset"]),
            "complexity": complexity,
            "priority": "P4" if dev else PRIORITY_BY_CATEGORY.get(cat, "P1"),
        }
        if u["type"] == "jsx_conditional_text":
            branches = [b for b in u.get("siblingBranches", []) if b != src]
            concat = u.get("concatenated", False)
            entry["runtimeMatch"] = "substring" if concat else "exact"
            entry["context"] = (
                f"{u['contextPath']} - one branch of a conditional"
                + (f"; alternatives: {branches}" if branches else "")
                + (
                    "; BUILT WITH .concat() - reaches the DOM glued to neighbouring "
                    "text, so it must be replaced as a substring, not as a whole node"
                    if concat
                    else ""
                )
            )
        if u["type"] == "jsx_fragment_group":
            entry["parts"] = u["parts"]
            entry["expressions"] = u["expressions"]
            # Explicit contract for Phase 3: the translation must reuse every
            # {N} exactly once, but may place them in any order.
            entry["placeholders"] = [f"{{{e['index']}}}" for e in u["expressions"]]
        entries.append(entry)

    for r in research:
        entries.append(
            {
                "id": f"research.{r['researchId']}.name",
                "source": r["name"],
                "category": "research_name",
                "type": "data_field",
                "fragment": False,
                "render": "canvas",
                "location": f"{SOURCE_FILE}@{r['offset']}",
                "offset": r["offset"],
                "element": "researchCanvas",
                "context": f"research tree node '{r['researchId']}'; requires={r['requirements'] or 'none'}",
                "nearby": [],
                "complexity": "low",
                "priority": "P2",
            }
        )
        if r["description"]:
            entries.append(
                {
                    "id": f"research.{r['researchId']}.description",
                    "source": r["description"],
                    "category": "research_description",
                    "type": "data_field",
                    "fragment": False,
                    "render": "canvas",
                    "location": f"{SOURCE_FILE}@{r['offset']}",
                    "offset": r["offset"],
                    "element": "researchCanvas",
                    "context": (
                        f"tooltip body for research '{r['researchId']}' ({r['name']}); "
                        "wrapped by the game at 296px using space splitting"
                    ),
                    "nearby": [],
                    "complexity": "medium",
                    "priority": "P3",
                }
            )

    for p in particles:
        entries.append(
            {
                "id": f"particle.{p['name']}",
                "source": p["name"],
                "category": "particle",
                "type": "data_field",
                "fragment": False,
                "render": "dom+canvas",
                "location": f"{SOURCE_FILE}@{p['offset']}",
                "offset": p["offset"],
                "element": "particle table",
                "context": (
                    f"particle id={p['particleId']}; ALSO USED AS AN INTERNAL KEY - "
                    "translate at display time only, never in save data"
                ),
                "nearby": [],
                "complexity": "high",
                "priority": "P1",
            }
        )

    for d in data_fields:
        owner = d["ownerId"] or slugify(d["source"], 24)
        cat = categorise(d["source"])
        entries.append(
            {
                "id": make_id(f"data.{cat}", f"{owner}.{d['field']}"),
                "source": d["source"],
                "category": cat,
                "type": "data_field",
                "fragment": False,
                "render": "dom",
                "location": f"{SOURCE_FILE}@{d['offset']}",
                "offset": d["offset"],
                "element": "data table",
                "context": (
                    f"data-table field '{d['field']}'"
                    + (f" of '{d['ownerId']}'" if d["ownerId"] else "")
                ),
                "nearby": nearby_strings(text, d["offset"]),
                "complexity": "medium" if len(d["source"]) > 90 else "low",
                "priority": PRIORITY_BY_CATEGORY.get(cat, "P2"),
            }
        )

    for d in display_literals:
        is_month = d["kind"] == "month"
        entries.append(
            {
                "id": (
                    f"date.month.{d['index'] + 1:02d}"
                    if is_month
                    else f"canvas.popup.{slugify(d['source'])}"
                ),
                "source": d["source"],
                "category": "hud" if is_month else "canvas",
                "type": "display_literal",
                "fragment": False,
                "render": "dom" if is_month else "fillText",
                "location": f"{SOURCE_FILE}@{d['offset']}",
                "offset": d["offset"],
                "element": "date display" if is_month else "floating popup",
                "context": (
                    "month abbreviation in the always-visible in-game date"
                    if is_month
                    else "floating text pushed onto the overlay canvas via pushText()"
                ),
                "nearby": [],
                "complexity": "low",
                "priority": "P1",
                # A popup built by concatenation only ever reaches the canvas
                # glued to its numbers, so it must be replaced as a substring.
                **({"runtimeMatch": "substring"} if d.get("composed") else {}),
            }
        )

    for c in canvas_status:
        entries.append(
            {
                "id": f"canvas.research_status.{slugify(c['source'])}",
                "source": c["source"],
                "category": "canvas",
                "type": "canvas_text",
                "fragment": False,
                "render": "fillText",
                "location": f"{SOURCE_FILE}@{c['offset']}",
                "offset": c["offset"],
                "element": "researchCanvas",
                "context": "research card status line, drawn right-aligned via fillText",
                "nearby": [],
                "complexity": "low",
                "priority": "P2",
            }
        )

    entries.sort(key=lambda e: (e["offset"], e["id"]))

    # ---- duplicates (reported, never merged) ------------------------------
    norm_map: dict[str, list[str]] = {}
    for e in entries:
        key = re.sub(r"[\s\W_]+", "", e["source"].lower())
        norm_map.setdefault(key, []).append(e["id"])
    duplicates = []
    for key, ids in norm_map.items():
        if len(ids) < 2:
            continue
        sources = sorted({next(e["source"] for e in entries if e["id"] == i) for i in ids})
        exact = len(sources) == 1
        duplicates.append(
            {
                "normalised": key,
                "ids": ids,
                "sources": sources,
                "match": "exact" if exact else "normalised",
                "note": "kept separate; context may require different wording",
            }
        )
    dup_ids = {i for d in duplicates for i in d["ids"]}
    for e in entries:
        e["sameSource"] = e["id"] in dup_ids

    fragments = [e for e in entries if e["type"] == "jsx_fragment_group"]

    # ---- write ------------------------------------------------------------
    def write(name: str, payload) -> None:
        p = outdir / name
        p.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"  {name:<24} {len(json.dumps(payload)):>9,} bytes")

    print("\nwriting:")
    write("source.json", entries)
    write("fragments.json", fragments)
    write("research.json", research)
    write("particles.json", particles)
    write(
        "canvas.json",
        [e for e in entries if e["render"] in ("canvas", "fillText", "dom+canvas")],
    )
    write("duplicates.json", duplicates)
    write(
        "translation_work.json",
        [
            {
                "id": e["id"],
                "source": e["source"],
                "translation": "",
                "category": e["category"],
                "context": e["context"],
                "complexity": e["complexity"],
                "priority": e["priority"],
                "fragment": e["fragment"],
                **(
                    {
                        "preserveEdgeWhitespace": True,
                        "edgeNote": (
                            f"leading={'yes' if e.get('leadingSpace') else 'no'}, "
                            f"trailing={'yes' if e.get('trailingSpace') else 'no'} "
                            "- this text is concatenated with a value; keep the edge spacing"
                        ),
                    }
                    if e.get("leadingSpace") or e.get("trailingSpace")
                    else {}
                ),
                **(
                    {
                        "parts": e["parts"],
                        "expressions": e["expressions"],
                        "placeholders": e["placeholders"],
                        "rule": "reuse every placeholder exactly once; order may change",
                    }
                    if "parts" in e
                    else {}
                ),
            }
            for e in entries
            if e["category"] != "dev"
        ],
    )

    # ---- summary ----------------------------------------------------------
    from collections import Counter

    print("\nby category:")
    for k, v in Counter(e["category"] for e in entries).most_common():
        print(f"  {k:<24} {v}")
    print("\nby render target:")
    for k, v in Counter(e["render"] for e in entries).most_common():
        print(f"  {k:<24} {v}")
    print("\nby complexity:")
    for k, v in Counter(e["complexity"] for e in entries).most_common():
        print(f"  {k:<24} {v}")
    print("\nby priority:")
    for k, v in Counter(e["priority"] for e in entries).most_common():
        print(f"  {k:<24} {v}")
    print(f"\ntotal entries      : {len(entries)}")
    print(f"fragment groups    : {len(fragments)}")
    print(f"duplicate clusters : {len(duplicates)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
