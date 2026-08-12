#!/usr/bin/env python3
"""
Pull the CSS that style-loader injects at runtime out of the renderer bundle.

The bundle stores each stylesheet as a JS string literal handed to
`___CSS_LOADER_EXPORT___.push([module.id, "<css>", ""])`. We locate those
literals by looking for the tell-tale css-loader sourcemap comment and for
@font-face / selector syntax, then decode the JS escaping so the CSS is
readable. Also decodes any embedded base64 CSS sourcemaps, which carry the
ORIGINAL authored CSS - invaluable for judging UI layout constraints.

Output goes to the MOD project's build/ directory. The game install is never
touched.

Usage:
    py tools/dump_css.py <bundle.js> <outdir>
"""
import base64
import json
import re
import sys
from pathlib import Path

STRING_RE = re.compile(r"""(['"])((?:\\.|(?!\1)[^\\\n])*)\1""")
CSS_HINT = re.compile(r"(@font-face|@media|@keyframes|[{;]\s*(?:color|display|position|margin|padding|font-family|background)\s*:)")
SOURCEMAP_RE = re.compile(r"sourceMappingURL=data:application/json;(?:charset=[\w-]+;)?base64,([A-Za-z0-9+/=]+)")


def decode(raw: str) -> str:
    try:
        return json.loads('"' + raw.replace('"', '\\"').replace("\\'", "'") + '"')
    except Exception:
        return raw


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2

    src = Path(sys.argv[1])
    outdir = Path(sys.argv[2])
    outdir.mkdir(parents=True, exist_ok=True)
    text = src.read_text(encoding="utf-8", errors="replace")

    blocks: list[str] = []
    for m in STRING_RE.finditer(text):
        raw = m.group(2)
        if len(raw) < 40 or not CSS_HINT.search(raw):
            continue
        blocks.append(decode(raw))

    combined = "\n\n/* ======== next block ======== */\n\n".join(blocks)
    (outdir / "injected.css").write_text(combined, encoding="utf-8")
    print(f"css blocks         : {len(blocks)} -> injected.css ({len(combined)} chars)")

    maps = 0
    for m in SOURCEMAP_RE.finditer(text):
        try:
            data = json.loads(base64.b64decode(m.group(1)).decode("utf-8", "replace"))
        except Exception:
            continue
        for name, content in zip(data.get("sources", []), data.get("sourcesContent", []) or []):
            if not content:
                continue
            maps += 1
            safe = re.sub(r"[^A-Za-z0-9._-]", "_", name.lstrip("./"))
            (outdir / f"src_{maps:02d}_{safe}").write_text(content, encoding="utf-8")
    print(f"sourcemap sources  : {maps} -> src_*.css")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
