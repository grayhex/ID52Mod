"""P1 — ID52 Studio Live: read-only live CI-V telemetry session, benchmark, and loopback dashboard.

Integrates `CivTelemetryPoller` (`MockCivTransport` or `SerialCivTransport`) with `ChannelBook`
and `RfEventLogger` while strictly enforcing read-only CI-V queries (0x03, 0x04, 0x15 0x01,
0x15 0x02, 0x19 0x00). Never sends PTT, retuning, or settings-write commands.
"""

from __future__ import annotations

from collections import deque
import csv
from dataclasses import asdict
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import threading
import time
from typing import Any, Callable, Sequence

from id52mod.channelbook import ChannelBook
from id52mod.civ_telemetry import (
    CIV_CAPABILITY_MATRIX,
    CIV_DEFAULT_HOST_ADDR,
    CIV_DEFAULT_RADIO_ADDR,
    CivTelemetryPoller,
    CivTelemetrySample,
    CivTransport,
    MockCivTransport,
)
from id52mod.companion_io import LogEntry, build_synthetic_memory_csv, build_synthetic_qso_log_csv, parse_qso_log_csv
from id52mod.rf_event_log import RfEventLogger, RxObservation
from id52mod.smeter_pro import encode_smeter_byte

LIVE_SAFETY_NOTICE = "READ-ONLY CI-V TELEMETRY · NO PTT / NO RETUNING / NO SETTINGS WRITES"


def _smeter_255_to_seg14(raw_255: int | None) -> int:
    if raw_255 is None:
        return 0
    return min(14, max(0, round((raw_255 / 255.0) * 14)))


class LiveTelemetrySession:
    """Coordinates read-only CI-V polling, ChannelBook matching, RF event logging, and log fallback."""

    def __init__(
        self,
        transport: CivTransport | None = None,
        *,
        catalog: ChannelBook | None = None,
        fallback_entries: Sequence[LogEntry] = (),
        use_demo_fallback: bool = False,
        history_len: int = 60,
        clock_fn: Callable[[], float] | None = None,
    ):
        self.transport = transport
        radio_addr = (
            getattr(transport, "radio_addr", CIV_DEFAULT_RADIO_ADDR)
            if transport is not None
            else CIV_DEFAULT_RADIO_ADDR
        )
        host_addr = (
            getattr(transport, "host_addr", CIV_DEFAULT_HOST_ADDR)
            if transport is not None
            else CIV_DEFAULT_HOST_ADDR
        )
        self.poller = CivTelemetryPoller(transport, radio_addr=radio_addr, host_addr=host_addr)
        self.catalog = catalog if catalog is not None else ChannelBook.from_memory_csv(build_synthetic_memory_csv())
        if fallback_entries:
            self.fallback_entries: tuple[LogEntry, ...] = tuple(fallback_entries)
            self.fallback_source = "imported_log_fallback"
        elif use_demo_fallback:
            _, default_fb = parse_qso_log_csv(build_synthetic_qso_log_csv())
            self.fallback_entries = tuple(default_fb)
            self.fallback_source = "synthetic_demo_fallback"
        else:
            self.fallback_entries = ()
            self.fallback_source = "imported_log_fallback"
        self.samples: deque[CivTelemetrySample] = deque(maxlen=history_len)
        self._fallback_samples: tuple[CivTelemetrySample, ...] = ()
        self.rf_logger = RfEventLogger(capacity=128, min_active_ms=150, merge_gap_ms=3000)
        self._sample_seq = 0
        self._clock_fn: Callable[[], float] = clock_fn if clock_fn is not None else time.monotonic
        self._t0: float = self._clock_fn()
        self._last_ts_ms: int = -1
        self.fallback_active = transport is None
        if self.fallback_active and self.fallback_entries:
            self._populate_fallback_samples()

    def _next_timestamp_ms(self, step_ms: int | None) -> int:
        if step_ms is not None:
            base = 0 if self._last_ts_ms < 0 else self._last_ts_ms
            ts = base + max(1, int(step_ms))
        else:
            ts = max(0, int(round((self._clock_fn() - self._t0) * 1000.0)))
            if self._last_ts_ms >= 0 and ts < self._last_ts_ms:
                ts = self._last_ts_ms
        self._last_ts_ms = ts
        return ts

    def _populate_fallback_samples(self) -> tuple[CivTelemetrySample, ...]:
        loaded: list[CivTelemetrySample] = []
        for idx, entry in enumerate(self.fallback_entries):
            loaded.append(
                CivTelemetrySample(
                    sample_index=idx,
                    frequency_mhz=entry.frequency_mhz,
                    mode=entry.mode,
                    squelch_open=True,
                    smeter_relative_255=None,
                    latency_ms=None,
                    source=self.fallback_source,
                    complete=False,
                    missing_fields=("smeter", "live_civ_transport"),
                    receiver_attribution=f"log:{entry.receiver or 'unknown'}",
                    timestamp_iso=entry.timestamp_iso,
                )
            )
        self._fallback_samples = tuple(loaded)
        return self._fallback_samples

    def _active_records(self) -> Sequence[CivTelemetrySample]:
        if self.fallback_active:
            if not self._fallback_samples and self.fallback_entries:
                self._populate_fallback_samples()
            return self._fallback_samples
        return self.samples

    def poll_step(self, *, step_ms: int | None = None) -> dict[str, Any]:
        """Execute one read-only telemetry poll (or return consistent imported/demo fallback records)."""
        if self.transport is None:
            self.fallback_active = True
            loaded = self._active_records()
            return {
                "mode": "fallback",
                "source": self.fallback_source,
                "samples_count": len(loaded),
                "samples": [asdict(s) for s in loaded],
            }

        self.fallback_active = False
        ts_ms = self._next_timestamp_ms(step_ms)
        sample = self.poller.poll_once(self._sample_seq)
        self._sample_seq += 1
        self.samples.append(sample)

        if sample.frequency_mhz is not None and sample.mode is not None:
            seg = _smeter_255_to_seg14(sample.smeter_relative_255)
            sq = bool(sample.squelch_open)
            raw_sm = encode_smeter_byte(seg, squelch_seg0_blank=not sq, active_visible=sq or seg > 0)
            self.rf_logger.ingest(
                RxObservation(
                    timestamp_ms=ts_ms,
                    receiver="A",
                    frequency_hz=int(round(sample.frequency_mhz * 1_000_000)),
                    mode=sample.mode,
                    raw_smeter_byte=raw_sm,
                )
            )
        return {"mode": "live", "timestamp_ms": ts_ms, "sample": asdict(sample)}

    def run_owner_benchmark(self, *, sample_count: int = 20, step_ms: int = 200) -> dict[str, Any]:
        """Measure latency, completeness, missing fields, and transport recovery across N read-only polls."""
        if sample_count <= 0:
            raise ValueError("sample_count must be positive")
        if self.transport is None:
            self.fallback_active = True
            loaded = self._active_records()
            return {
                "notice": LIVE_SAFETY_NOTICE,
                "source": self.fallback_source,
                "readonly_commands_only": True,
                "writes_sent": 0,
                "sample_count": len(loaded),
                "samples": [asdict(s) for s in loaded],
            }

        batch: list[CivTelemetrySample] = []
        missing_breakdown: dict[str, int] = {}
        for _ in range(sample_count):
            res = self.poll_step(step_ms=step_ms)
            sample = self.samples[-1]
            batch.append(sample)
            for mf in sample.missing_fields:
                missing_breakdown[mf] = missing_breakdown.get(mf, 0) + 1

        latencies = sorted(s.latency_ms for s in batch if s.latency_ms is not None)
        p95 = latencies[min(len(latencies) - 1, int(0.95 * len(latencies)))] if latencies else None
        complete = sum(1 for s in batch if s.complete)
        transport_status = self.transport.status() if hasattr(self.transport, "status") else {"type": type(self.transport).__name__}

        return {
            "notice": LIVE_SAFETY_NOTICE,
            "source": batch[0].source if batch else "unknown",
            "readonly_commands_only": True,
            "writes_sent": 0,
            "sample_count": len(batch),
            "complete_samples": complete,
            "missing_samples": len(batch) - complete,
            "completeness_pct": round(100.0 * complete / len(batch), 2),
            "missing_fields_breakdown": missing_breakdown,
            "latency_ms": {
                "min": latencies[0] if latencies else None,
                "avg": round(sum(latencies) / len(latencies), 2) if latencies else None,
                "p95": p95,
                "max": latencies[-1] if latencies else None,
            },
            "receiver_attribution_caveat": (
                "Documented CI-V 0x03/0x04/0x15 queries reflect the active MAIN band; "
                "Dual-Watch SUB band attribution must be checked manually by the owner on stock firmware."
            ),
            "transport_status": transport_status,
        }

    def snapshot(self) -> dict[str, Any]:
        records = self._active_records()
        latest = records[-1] if records else None
        matched_ch = (
            [c.name for c in self.catalog.find_by_frequency(latest.frequency_mhz)]
            if (latest and latest.frequency_mhz is not None)
            else []
        )
        latencies = [s.latency_ms for s in records if s.latency_ms is not None]
        complete = sum(1 for s in records if s.complete)
        transport_status = (
            self.transport.status()
            if (self.transport is not None and hasattr(self.transport, "status"))
            else {"connected": self.transport is not None, "type": type(self.transport).__name__ if self.transport else "none"}
        )
        return {
            "notice": LIVE_SAFETY_NOTICE,
            "fallback_active": self.fallback_active,
            "data_source": self.fallback_source if self.fallback_active else (latest.source if latest else "live"),
            "transport": transport_status,
            "latest_sample": asdict(latest) if latest else None,
            "matched_channel_names": matched_ch,
            "stats": {
                "samples_collected": len(records),
                "complete_samples": complete,
                "missing_samples": len(records) - complete,
                "latency_avg_ms": round(sum(latencies) / len(latencies), 2) if latencies else None,
                "rf_events_logged": len(self.rf_logger.events),
            },
            "smeter_units_note": "Relative CI-V S-meter 0..255 (uncalibrated — NOT dBm)",
            "capability_matrix_size": len(CIV_CAPABILITY_MATRIX),
            "recent_samples": [asdict(s) for s in list(records)[-15:]],
        }

    def export_live_csv(self) -> str:
        buf = io.StringIO()
        fields = [
            "sample_index", "timestamp_iso", "source", "frequency_mhz", "mode", "squelch_open",
            "smeter_relative_255", "latency_ms", "complete", "missing_fields", "receiver_attribution",
        ]
        writer = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for s in self._active_records():
            writer.writerow(
                {
                    "sample_index": s.sample_index,
                    "timestamp_iso": s.timestamp_iso or "",
                    "source": s.source,
                    "frequency_mhz": f"{s.frequency_mhz:.6f}" if s.frequency_mhz is not None else "",
                    "mode": s.mode or "",
                    "squelch_open": "" if s.squelch_open is None else ("true" if s.squelch_open else "false"),
                    "smeter_relative_255": "" if s.smeter_relative_255 is None else s.smeter_relative_255,
                    "latency_ms": "" if s.latency_ms is None else s.latency_ms,
                    "complete": "true" if s.complete else "false",
                    "missing_fields": ";".join(s.missing_fields),
                    "receiver_attribution": s.receiver_attribution,
                }
            )
        return buf.getvalue()


_DASHBOARD_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>ID52 Studio Live — Read-Only CI-V Telemetry</title>
<style>
body{font-family:system-ui,sans-serif;background:#111418;color:#ece7dc;margin:20px;max-width:960px;}
.banner{background:#182b2b;border:1px solid #0d7a7a;color:#7de6dc;padding:8px 12px;border-radius:6px;margin-bottom:16px;font-size:13px;}
.cards{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-bottom:16px;}
.card{background:#181d24;border:1px solid #2c3440;border-radius:8px;padding:12px;}
.lbl{color:#9ca7b4;font-size:11px;text-transform:uppercase;}
.val{color:#f5a623;font-size:22px;font-weight:700;margin-top:4px;}
button,a.btn{background:#1e252d;color:#f5c26b;border:1px solid #3c4652;border-radius:5px;padding:7px 12px;cursor:pointer;text-decoration:none;font-size:13px;margin-right:8px;}
pre{background:#161b22;border:1px solid #2b3138;padding:10px;border-radius:6px;font-size:12px;overflow:auto;max-height:360px;}
</style></head><body>
<h1>ID52 Studio Live</h1>
<div class="banner">READ-ONLY CI-V TELEMETRY · NO PTT / NO RETUNING / NO SETTINGS WRITES · LOOPBACK 127.0.0.1</div>
<div class="cards">
  <div class="card"><div class="lbl">Frequency (MAIN)</div><div class="val" id="freq">---.---</div></div>
  <div class="card"><div class="lbl">Mode / Squelch</div><div class="val" id="mode">--</div></div>
  <div class="card"><div class="lbl">Relative S-Meter</div><div class="val" id="smeter">-- / 255</div></div>
  <div class="card"><div class="lbl">Avg Latency</div><div class="val" id="lat">-- ms</div></div>
</div>
<div style="margin-bottom:14px;">
  <button onclick="pollOnce()">Poll Once (Read-Only)</button>
  <button onclick="toggleAuto()" id="autoBtn">Start Auto Poll</button>
  <a class="btn" href="/api/export.csv">Export CSV</a>
</div>
<pre id="raw">Loading...</pre>
<script>
let timer = null;
function render(st){
  const s = st.latest_sample;
  document.getElementById('freq').textContent = (s && s.frequency_mhz != null) ? s.frequency_mhz.toFixed(4) + ' MHz' : '---.----';
  document.getElementById('mode').textContent = s ? ((s.mode || '--') + ' · ' + (s.squelch_open ? 'OPEN' : 'SQL')) : '--';
  document.getElementById('smeter').textContent = (s && s.smeter_relative_255 != null) ? (s.smeter_relative_255 + ' / 255') : '-- / 255';
  document.getElementById('lat').textContent = (st.stats.latency_avg_ms != null) ? (st.stats.latency_avg_ms + ' ms') : 'FALLBACK';
  document.getElementById('raw').textContent = JSON.stringify(st, null, 2);
}
async function refresh(){ render(await (await fetch('/api/live')).json()); }
async function pollOnce(){ await fetch('/api/poll', {method:'POST'}); await refresh(); }
function toggleAuto(){
  if(timer){ clearInterval(timer); timer=null; document.getElementById('autoBtn').textContent='Start Auto Poll'; }
  else { timer=setInterval(pollOnce, 500); document.getElementById('autoBtn').textContent='Stop Auto Poll'; }
}
refresh();
</script></body></html>
"""


def make_studio_live_server(
    session: LiveTelemetrySession,
    *,
    host: str = "127.0.0.1",
    port: int = 0,
) -> ThreadingHTTPServer:
    """Create a loopback-only HTTP server for ID52 Studio Live read-only telemetry."""
    if host not in ("127.0.0.1", "localhost"):
        raise ValueError("ID52 Studio Live dashboard is strictly loopback-only (127.0.0.1)")
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args) -> None:  # noqa: A002
            return

        def _send(self, body: bytes, content_type: str, code: int = HTTPStatus.OK) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            if path == "/":
                self._send(_DASHBOARD_HTML.encode("utf-8"), "text/html; charset=utf-8")
                return
            if path == "/api/live":
                with lock:
                    snap = session.snapshot()
                self._send((json.dumps(snap, indent=2) + "\n").encode("utf-8"), "application/json")
                return
            if path == "/api/export.csv":
                with lock:
                    csv_txt = session.export_live_csv()
                self._send(csv_txt.encode("utf-8"), "text/csv; charset=utf-8")
                return
            self._send(b'{"error":"not found"}\n', "application/json", HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:  # noqa: N802
            path = self.path.split("?", 1)[0]
            if path == "/api/poll":
                with lock:
                    res = session.poll_step()
                    snap = session.snapshot()
                self._send((json.dumps({"poll": res, "state": snap}, indent=2) + "\n").encode("utf-8"), "application/json")
                return
            self._send(b'{"error":"not found"}\n', "application/json", HTTPStatus.NOT_FOUND)

    return ThreadingHTTPServer((host, port), Handler)
