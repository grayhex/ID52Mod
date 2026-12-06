#!/usr/bin/env python3
"""CLI for P1 ID52 Studio Live: read-only USB CI-V benchmark & loopback dashboard.

Strictly read-only CI-V telemetry (0x03, 0x04, 0x15 0x01, 0x15 0x02, 0x19 0x00).
Never sends PTT, retuning, or settings-write commands.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.civ_telemetry import MockCivTransport
from id52mod.companion_io import parse_qso_log_csv, read_csv_text_strict
from id52mod.studio_live import LIVE_SAFETY_NOTICE, LiveTelemetrySession, make_studio_live_server


def _build_session(args: argparse.Namespace) -> LiveTelemetrySession:
    if args.port:
        raise SystemExit(
            "Error: Live hardware USB serial access (--port) is disabled during the offline phase (AGENTS.md). "
            "Use the default mocked CI-V transport, --fallback-log PATH, or --demo-fallback."
        )
    if args.fallback_log:
        try:
            text, _ = read_csv_text_strict(args.fallback_log, encoding=args.encoding)
        except ValueError as exc:
            raise SystemExit(f"Error: {exc}") from exc
        _, entries = parse_qso_log_csv(text, source_kind="qso_log")
        return LiveTelemetrySession(None, fallback_entries=entries)
    if args.demo_fallback:
        return LiveTelemetrySession(None, use_demo_fallback=True)
    transport = MockCivTransport(
        radio_addr=int(args.radio_addr, 0),
        frequency_hz=int(round(args.mock_freq_mhz * 1_000_000)),
        smeter_255=args.mock_smeter,
        drop_every_n=args.mock_drop_every,
    )
    return LiveTelemetrySession(transport)


def _cmd_benchmark(args: argparse.Namespace) -> int:
    session = _build_session(args)
    try:
        report = session.run_owner_benchmark(sample_count=args.samples)
    finally:
        if session.transport is not None and hasattr(session.transport, "close"):
            session.transport.close()
    text = json.dumps(report, indent=2) + "\n"
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(text, encoding="utf-8")
    print(text, end="")
    return 0


def _cmd_serve(args: argparse.Namespace) -> int:
    session = _build_session(args)
    srv = make_studio_live_server(session, host="127.0.0.1", port=args.port_http)
    print(f"ID52 Studio Live listening on http://127.0.0.1:{srv.server_address[1]}/ ({LIVE_SAFETY_NOTICE})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
        if session.transport is not None and hasattr(session.transport, "close"):
            session.transport.close()
    return 0


def _add_transport_args(p: argparse.ArgumentParser) -> None:
    p.add_argument("--port", help="Deferred until offline phase is lifted (AGENTS.md); rejected in offline mode.")
    p.add_argument("--baud", type=int, default=19200, choices=(4800, 9600, 19200))
    p.add_argument("--timeout", type=float, default=0.35)
    p.add_argument("--radio-addr", default="0xA6", help="CI-V transceiver address (default 0xA6 for original ID-52A/E).")
    p.add_argument("--fallback-log", help="Import an actual ST-01 QSO/RX log CSV in offline fallback mode.")
    p.add_argument("--encoding", default="auto", help="CSV encoding for --fallback-log (default: auto [utf-8-sig, cp932]).")
    p.add_argument("--demo-fallback", action="store_true", help="Run with explicitly labeled synthetic demo fallback data.")
    p.add_argument("--mock-freq-mhz", type=float, default=145.5)
    p.add_argument("--mock-smeter", type=int, default=145)
    p.add_argument("--mock-drop-every", type=int, default=0)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="ID52 Studio Live read-only CI-V telemetry CLI.")
    sub = p.add_subparsers(dest="command", required=True)

    p_bench = sub.add_parser("benchmark", help="Run read-only CI-V latency and completeness benchmark.")
    _add_transport_args(p_bench)
    p_bench.add_argument("--samples", type=int, default=10)
    p_bench.add_argument("--out", help="Optional JSON output path.")
    p_bench.set_defaults(func=_cmd_benchmark)

    p_srv = sub.add_parser("serve", help="Run loopback-only (127.0.0.1) live telemetry dashboard.")
    _add_transport_args(p_srv)
    p_srv.add_argument("--port-http", type=int, default=8767)
    p_srv.set_defaults(func=_cmd_serve)

    args = p.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
