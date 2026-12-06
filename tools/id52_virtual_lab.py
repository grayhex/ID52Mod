#!/usr/bin/env python3
"""CLI & loopback (127.0.0.1) interactive web harness for P0.3 ID52 Virtual Lab.

Strictly a behavioral simulation harness (NOT CPU emulation) running locally only.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
from pathlib import Path
import sys
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.virtual_lab import (
    ID52VirtualLab,
    LabEvent,
    SIMULATION_NOTICE,
    default_demo_scenario,
    replay_scenario,
)

_HTML_UI = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>ID52 Virtual Lab — Offline Simulation Harness</title>
<style>
body{font-family:system-ui,sans-serif;background:#111418;color:#ece7dc;margin:20px;max-width:980px;}
.banner{background:#2d1a16;border:1px solid #c93b32;color:#ff9b8a;padding:8px 12px;border-radius:6px;margin-bottom:16px;font-size:13px;}
.grid{display:grid;grid-template-columns:340px 1fr;gap:20px;align-items:start;}
.screen{background:#000;border:2px solid #f5a623;border-radius:8px;padding:8px;text-align:center;}
.controls{display:flex;flex-wrap:wrap;gap:8px;margin-bottom:12px;}
button{background:#1e252d;color:#f5c26b;border:1px solid #3c4652;border-radius:5px;padding:6px 10px;cursor:pointer;}
button:hover{background:#2a3440;}
pre{background:#161b22;border:1px solid #2b3138;padding:10px;border-radius:6px;font-size:12px;overflow:auto;max-height:300px;}
</style></head><body>
<h1>ID52 Virtual Lab</h1>
<div class="banner">SIMULATION HARNESS — NOT CPU EMULATION · OFFLINE ONLY (127.0.0.1)</div>
<div class="grid">
  <div class="screen"><img id="frame" width="320" height="280" src="/api/frame.png" alt="ID52 320x280"></div>
  <div>
    <div class="controls">
      <button onclick="send('screen',{screen:'dual-watch'})">Dual Watch</button>
      <button onclick="send('key',{key:'QUICK'})">QUICK Menu</button>
      <button onclick="send('key',{key:'MIC_B',duration_ms:1200})">Instant Replay</button>
      <button onclick="send('screen',{screen:'battery'})">Battery Pro</button>
      <button onclick="send('smart_scan',{op:'preset',preset_id:'link-1-local'})">Smart Scan</button>
      <button onclick="send('key',{key:'BACK'})">BACK</button>
    </div>
    <div class="controls">
      <button onclick="send('rx',{vfo:'A',level:11,squelch_open:true})">RX A S11</button>
      <button onclick="send('rx',{vfo:'A',level:0,squelch_open:false})">RX A Idle</button>
      <button onclick="send('rx',{vfo:'B',level:8,squelch_open:true})">RX B S08</button>
      <button onclick="send('battery',{decivolts:64,source:'li-ion'})">Low Bat 6.4V</button>
      <button onclick="send('profile',{name:'Outdoor'})">Profile: Outdoor</button>
      <button onclick="send('profile',{name:'Everyday'})">Profile: Everyday</button>
      <button onclick="send('language',{language:'en'})">EN</button>
      <button onclick="send('language',{language:'ru'})">RU</button>
      <button onclick="resetLab()">Reset</button>
    </div>
    <pre id="state">Loading...</pre>
  </div>
</div>
<script>
let tick = 1000;
async function refresh(){
  const st = await (await fetch('/api/state')).json();
  document.getElementById('state').textContent = JSON.stringify(st, null, 2);
  document.getElementById('frame').src = '/api/frame.png?t=' + Date.now();
}
async function send(kind, payload){
  tick += 1000;
  await fetch('/api/event', {method:'POST', headers:{'Content-Type':'application/json'},
    body: JSON.stringify({timestamp_ms: tick, kind, payload})});
  await refresh();
}
async function resetLab(){
  tick = 1000;
  await fetch('/api/reset', {method:'POST'});
  await refresh();
}
refresh();
</script></body></html>
"""


def make_lab_server(
    host: str = "127.0.0.1",
    port: int = 0,
    *,
    font_path: Path | None = None,
) -> ThreadingHTTPServer:
    """Create a loopback-only HTTP server hosting the interactive Virtual Lab."""
    if host not in ("127.0.0.1", "localhost"):
        raise ValueError("ID52 Virtual Lab server is strictly loopback-only (127.0.0.1)")
    lab_holder = {"lab": ID52VirtualLab()}
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

        def _send_json(self, obj: object, code: int = HTTPStatus.OK) -> None:
            data = (json.dumps(obj, indent=2) + "\n").encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            if path == "/":
                data = _HTML_UI.encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            if path == "/api/state":
                with lock:
                    state = lab_holder["lab"].snapshot_state()
                self._send_json(state)
                return
            if path == "/api/frame.png":
                with lock:
                    img = lab_holder["lab"].render_current_frame(font_path=font_path)
                buf = io.BytesIO()
                img.save(buf, format="PNG")
                data = buf.getvalue()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return
            self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            if path == "/api/reset":
                with lock:
                    lab_holder["lab"] = ID52VirtualLab()
                    st = lab_holder["lab"].snapshot_state()
                self._send_json(st)
                return
            if path == "/api/event":
                try:
                    body = json.loads(raw.decode("utf-8"))
                    ev = LabEvent(
                        timestamp_ms=int(body.get("timestamp_ms", 0)),
                        kind=str(body["kind"]),
                        payload=dict(body.get("payload", {})),
                    )
                    with lock:
                        step = lab_holder["lab"].apply_event(ev)
                        st = lab_holder["lab"].snapshot_state()
                    self._send_json({"step": asdict(step), "state": st})
                except Exception as exc:
                    self._send_json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
                return
            self._send_json({"error": "not found"}, HTTPStatus.NOT_FOUND)

    return ThreadingHTTPServer((host, port), Handler)


def _cmd_demo(args: argparse.Namespace) -> int:
    transcript = replay_scenario(default_demo_scenario())
    if args.out:
        outdir = Path(args.out)
        outdir.mkdir(parents=True, exist_ok=True)
        font = Path(args.font) if args.font else None
        lab = ID52VirtualLab()
        for ev in default_demo_scenario():
            lab.apply_event(ev)
        lab.render_current_frame(font_path=font).save(outdir / "virtual-lab-final.png")
        (outdir / "transcript.json").write_text(json.dumps(asdict(transcript), indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"notice": SIMULATION_NOTICE, "state_sha256": transcript.state_sha256, "steps": len(transcript.steps), "final_state": transcript.final_state}, indent=2))
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    font = Path(args.font) if args.font else None
    srv = make_lab_server("127.0.0.1", args.port, font_path=font)
    print(f"ID52 Virtual Lab listening on http://127.0.0.1:{srv.server_address[1]}/ ({SIMULATION_NOTICE})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="ID52 Virtual Lab offline simulation harness.")
    sub = p.add_subparsers(dest="command", required=True)
    p_demo = sub.add_parser("demo", help="Run deterministic cross-feature demo replay.")
    p_demo.add_argument("--out", help="Optional output directory for transcript.json and 1x PNG.")
    p_demo.add_argument("--font", help="Optional path to Inter-SemiBold.otf.")
    p_demo.set_defaults(func=_cmd_demo)

    p_srv = sub.add_parser("serve", help="Run loopback-only interactive web UI on 127.0.0.1.")
    p_srv.add_argument("--port", type=int, default=8766)
    p_srv.add_argument("--font", help="Optional path to Inter-SemiBold.otf.")
    p_srv.set_defaults(func=_cmd_serve)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
