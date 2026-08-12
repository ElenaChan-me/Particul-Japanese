#!/usr/bin/env python3
"""
Step 0 result collector.

Particul runs with devTools:false, contextIsolation:true and sandbox:true, so
the probe script has no Node access and no DevTools console we can read. The
only way to get verification results out of the renderer is over the network,
so this serves a tiny loopback endpoint the probe reports to.

Endpoints (all reply with permissive CORS so a file:// origin can reach them):

  GET  /ping            liveness check
  GET  /log?d=<json>    small payload via <img> beacon (works even if fetch is
                        blocked for any reason)
  POST /log             JSON report body
  POST /png?name=<n>    raw PNG bytes from canvas.toDataURL, saved to disk

Everything is written under build/step0/ and echoed to stdout live.

Usage:
    py tools/step0_collector.py <outdir> [port]
"""
import base64
import json
import sys
import urllib.parse
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

OUTDIR = Path("build/step0")
PORT = 47821

# 1x1 transparent GIF, returned to <img> beacons so the renderer sees success.
BEACON_GIF = base64.b64decode(
    "R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"
)


def stamp() -> str:
    return datetime.now(timezone.utc).astimezone().strftime("%H:%M:%S.%f")[:-3]


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    # ---- plumbing ---------------------------------------------------------
    def log_message(self, fmt, *args):  # silence default request logging
        pass

    def _cors(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")

    def _reply(self, code: int, body: bytes = b"ok", ctype: str = "text/plain") -> None:
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except Exception:
            pass

    def do_OPTIONS(self):
        self._reply(204, b"")

    # ---- routes -----------------------------------------------------------
    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        if url.path == "/ping":
            self._reply(200, b"pong")
            return
        if url.path == "/log":
            qs = urllib.parse.parse_qs(url.query)
            raw = (qs.get("d") or [""])[0]
            try:
                record(json.loads(raw))
            except Exception as exc:
                record({"kind": "raw", "error": str(exc), "text": raw[:2000]})
            self._reply(200, BEACON_GIF, "image/gif")
            return
        self._reply(404, b"no")

    def do_POST(self):
        url = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""

        if url.path == "/png":
            qs = urllib.parse.parse_qs(url.query)
            name = (qs.get("name") or ["canvas"])[0]
            safe = "".join(c for c in name if c.isalnum() or c in "-_.")
            data = body
            if data[:5] == b"data:":  # tolerate a data: URL body
                data = base64.b64decode(data.split(b",", 1)[1])
            path = OUTDIR / f"{safe}.png"
            path.write_bytes(data)
            print(f"[{stamp()}] PNG   {path.name}  ({len(data)} bytes)", flush=True)
            self._reply(200)
            return

        if url.path == "/log":
            try:
                record(json.loads(body.decode("utf-8")))
            except Exception as exc:
                record({"kind": "raw", "error": str(exc), "text": body[:2000].decode("utf-8", "replace")})
            self._reply(200)
            return

        self._reply(404, b"no")


def record(obj: dict) -> None:
    """Append one report to the JSONL log and print a human-readable summary."""
    obj["_received"] = stamp()
    with (OUTDIR / "reports.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(obj, ensure_ascii=False) + "\n")

    kind = obj.get("kind", "?")
    if kind == "note":
        print(f"[{stamp()}] NOTE  {obj.get('text')}", flush=True)
    elif kind == "status":
        h = obj.get("hooks", {})
        s = obj.get("swaps", {})
        d = obj.get("dom", {})
        print(
            f"[{stamp()}] STATUS t+{obj.get('uptime', 0):>5}s  "
            f"calls[tc={h.get('textContent', 0)} nv={h.get('nodeValue', 0)} "
            f"data={h.get('data', 0)} ctn={h.get('createTextNode', 0)} "
            f"fill={h.get('fillText', 0)} meas={h.get('measureText', 0)}]  "
            f"swaps[tc={s.get('textContent', 0)} nv={s.get('nodeValue', 0)} "
            f"data={s.get('data', 0)} ctn={s.get('createTextNode', 0)} "
            f"fill={s.get('fillText', 0)}]  "
            f"DOM[ja={d.get('jaFound', 0)} leftoverEN={d.get('enFound', 0)}]",
            flush=True,
        )
        for cv in obj.get("canvases", []):
            print(
                f"         canvas id={cv['id']:<16} {cv['w']}x{cv['h']} "
                f"css={cv['cssW']}x{cv['cssH']} visible={cv['visible']} "
                f"fillTextCalls={cv['fillTextCalls']}",
                flush=True,
            )
    elif kind in ("engine", "engine-final"):
        s = obj.get("stats", {})
        d = obj.get("database") or {}
        print(
            f"[{stamp()}] {'FINAL ' if kind == 'engine-final' else 'ENGINE'} "
            f"t+{obj.get('uptimeSec', 0):>4}s ready={obj.get('ready')} "
            f"db[units={d.get('units')} exact={d.get('exact')} "
            f"sub={d.get('substring')} frag={d.get('fragmentParts')}]",
            flush=True,
        )
        print(
            f"         dom[exact={s.get('domExact')} sub={s.get('domSubstring')} "
            f"frag={s.get('domFragment')}]  "
            f"canvas[exact={s.get('canvasExact')} sub={s.get('canvasSubstring')} "
            f"measure={s.get('measureText')}]  "
            f"errors={s.get('errors')} observedIds={obj.get('observedIds')}",
            flush=True,
        )
        w = obj.get("wrap") or {}
        if w:
            print(
                f"         wrap[registered={w.get('registered')} planned={w.get('planned')} "
                f"lines={w.get('lines')} merged={w.get('mergedTails')} "
                f"overflow={len(w.get('overflow') or [])}]  "
                f"canvasWrapped={s.get('canvasWrapped')} forced={s.get('measureForced')}",
                flush=True,
            )
        ov = obj.get("overflow") or {}
        if ov:
            print(f"         canvas overflow: {len(ov)}", flush=True)
            for k, v in list(ov.items())[:8]:
                print(f"           {k}: {v['width']}px > {v['limit']}px  {v['text'][:40]}", flush=True)
        if kind == "engine-final":
            unused = obj.get("unusedIds") or []
            print(f"         ids never observed: {len(unused)}", flush=True)
            unknown = obj.get("unknown") or {}
            print(f"         untranslated strings seen: {len(unknown)}", flush=True)
            col = obj.get("collisions") or []
            if col:
                print(f"         collisions: {len(col)}", flush=True)
    elif kind == "screen":
        items = obj.get("items") or []
        clipped = [i for i in items if i.get("clipped")]
        print(
            f"[{stamp()}] SCREEN {obj.get('screen')}: {len(items)} text node(s), "
            f"{len(clipped)} clipped",
            flush=True,
        )
        for i in clipped[:12]:
            print(f"           CLIPPED <{i['tag']}> {i['w']}x{i['h']}  {i['text']}", flush=True)
    elif kind == "dist":
        print(f"[{stamp()}] DIST  ==== distribution-shape probe ====", flush=True)
        print(f"         script url : {obj.get('scriptUrl')}", flush=True)
        print(f"         mod root   : {obj.get('modRoot')}", flush=True)
        print(f"         document   : {obj.get('documentUrl')}", flush=True)
        print(
            f"         relative <script> load: "
            f"{'PASS' if obj.get('relativeScriptLoad') else 'FAIL'}",
            flush=True,
        )
        for name, t in (obj.get("tests") or {}).items():
            print(
                f"         {name:<16} {'PASS' if t.get('ok') else 'FAIL'}  {t.get('detail')}",
                flush=True,
            )
    elif kind == "nav":
        d = obj.get("dom", {})
        s = obj.get("swaps", {})
        print(
            f"[{stamp()}] NAV   {obj.get('step')}\n"
            f"         swaps tc={s.get('textContent')} nv={s.get('nodeValue')} "
            f"ctn={s.get('createTextNode')} fill={s.get('fillText')}   "
            f"DOM ja={d.get('jaFound')} leftoverEN={d.get('enFound')}",
            flush=True,
        )
        hits = d.get("hits", {})
        if hits:
            print(f"         hits: {json.dumps(hits, ensure_ascii=False)}", flush=True)
        print(
            f"         screen: {' | '.join(obj.get('onScreen', [])[:18])}",
            flush=True,
        )
    elif kind == "glyph":
        print(f"[{stamp()}] GLYPH ---------------------------------------", flush=True)
        for row in obj.get("tests", []):
            print(
                f"    {row['label']:<34} ink={row['ink']:>6} "
                f"w={row['width']:>7.2f} sig={row['sig']}",
                flush=True,
            )
        for line in obj.get("verdicts", []):
            print(f"    => {line}", flush=True)
    elif kind == "wrap":
        print(f"[{stamp()}] WRAP  ---------------------------------------", flush=True)
        for row in obj.get("cases", []):
            print(
                f"    {row['label']:<12} lines={row['lines']:>2} "
                f"maxWidth={row['maxWidth']:>7.2f} limit={row['limit']} "
                f"{'OVERFLOW' if row['overflow'] else 'ok'}",
                flush=True,
            )
            for ln in row.get("text", [])[:6]:
                print(f"        | {ln}", flush=True)
    elif kind == "fonts":
        print(f"[{stamp()}] FONTS observed in real game canvas calls:", flush=True)
        for f, n in obj.get("fonts", {}).items():
            print(f"    {n:>6}x  {f}", flush=True)
        for s in obj.get("samples", [])[:25]:
            print(f"    sample: {s}", flush=True)
    elif kind == "error":
        print(f"[{stamp()}] ERROR {obj.get('where')}: {obj.get('message')}", flush=True)
    else:
        print(f"[{stamp()}] {kind.upper()} {json.dumps(obj, ensure_ascii=False)[:400]}", flush=True)


def main() -> int:
    global OUTDIR, PORT
    if len(sys.argv) >= 2:
        OUTDIR = Path(sys.argv[1])
    if len(sys.argv) >= 3:
        PORT = int(sys.argv[2])
    OUTDIR.mkdir(parents=True, exist_ok=True)
    (OUTDIR / "reports.jsonl").write_text("", encoding="utf-8")

    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"Step 0 collector listening on http://127.0.0.1:{PORT}", flush=True)
    print(f"Writing to {OUTDIR.resolve()}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("stopped", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
