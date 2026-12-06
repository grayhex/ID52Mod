import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from id52mod.civ_telemetry import (
    CIV_EOM,
    CivTelemetryPoller,
    CivWriteBlockedError,
    MockCivTransport,
    SerialCivTransport,
    build_readonly_frame,
    encode_bcd_frequency_hz,
    encode_bcd_u16,
    parse_civ_frame,
    validate_serial_port_name,
)
from id52mod.companion_io import build_synthetic_qso_log_csv, parse_qso_log_csv
from id52mod.studio_live import LiveTelemetrySession, make_studio_live_server


class FakeSerialPort:
    """Deterministic in-memory serial port simulating CI-V echo-back, timeouts, and USB disconnects."""

    def __init__(self, *, echo_back: bool = True, fail_on_write_call: int | None = None, timeout_cmd: int | None = None):
        self.echo_back = echo_back
        self.fail_on_write_call = fail_on_write_call
        self.timeout_cmd = timeout_cmd
        self.is_open = True
        self.written: list[bytes] = []
        self._rx = bytearray()

    def reset_input_buffer(self) -> None:
        self._rx.clear()

    def write(self, data: bytes) -> int:
        self.written.append(data)
        if self.fail_on_write_call is not None and len(self.written) == self.fail_on_write_call:
            raise OSError("Simulated USB serial disconnect")
        req = parse_civ_frame(data)
        if self.echo_back:
            self._rx.extend(data)
        if self.timeout_cmd is not None and req.cmd == self.timeout_cmd:
            return len(data)
        if req.cmd == 0x03:
            self._rx.extend(bytes([0xFE, 0xFE, 0xE0, 0xA6, 0x03]) + encode_bcd_frequency_hz(145_500_000) + bytes([CIV_EOM]))
        elif req.cmd == 0x04:
            self._rx.extend(bytes([0xFE, 0xFE, 0xE0, 0xA6, 0x04, 0x05, 0x01, CIV_EOM]))
        elif req.cmd == 0x15 and req.sub == 0x01:
            self._rx.extend(bytes([0xFE, 0xFE, 0xE0, 0xA6, 0x15, 0x01, 0x01, CIV_EOM]))
        elif req.cmd == 0x15 and req.sub == 0x02:
            self._rx.extend(bytes([0xFE, 0xFE, 0xE0, 0xA6, 0x15, 0x02]) + encode_bcd_u16(175) + bytes([CIV_EOM]))
        return len(data)

    def read(self, size: int = 1) -> bytes:
        if not self._rx:
            return b""
        out = bytes(self._rx[:size])
        del self._rx[:size]
        return out

    def close(self) -> None:
        self.is_open = False


class StudioLiveAndSerialTransportTests(unittest.TestCase):
    def test_serial_transport_echo_filtering_disconnect_recovery_and_strict_blocklist(self):
        created_ports: list[FakeSerialPort] = []

        def factory(port: str, baud: int, timeout: float) -> FakeSerialPort:
            # First port disconnects on 2nd write; reconnected 2nd port succeeds cleanly.
            fail_call = 2 if len(created_ports) == 0 else None
            fp = FakeSerialPort(echo_back=True, fail_on_write_call=fail_call)
            created_ports.append(fp)
            return fp

        self.assertEqual(validate_serial_port_name("COM5"), "COM5")
        self.assertEqual(validate_serial_port_name("/dev/ttyUSB0"), "/dev/ttyUSB0")
        with self.assertRaises(ValueError):
            validate_serial_port_name("bad;port")

        transport = SerialCivTransport("COM5", baudrate=19200, timeout_s=0.2, port_factory=factory)
        # Hard-block PTT (0x1C) and retune (0x05) BEFORE touching serial port!
        with self.assertRaises(CivWriteBlockedError):
            transport.exchange(bytes([0xFE, 0xFE, 0xA6, 0xE0, 0x1C, 0x00, 0x01, CIV_EOM]))
        with self.assertRaises(CivWriteBlockedError):
            transport.exchange(bytes([0xFE, 0xFE, 0xA6, 0xE0, 0x05, 0x00, 0x00, 0x50, 0x45, 0x01, CIV_EOM]))
        self.assertEqual(len(created_ports), 0)  # Zero ports opened or bytes written!

        poller = CivTelemetryPoller(transport)
        # Poll 1 hits disconnect on 0x04 -> reconnects cleanly on 0x15 0x01!
        s1 = poller.poll_once(0)
        self.assertAlmostEqual(s1.frequency_mhz, 145.5)
        self.assertIn("mode", s1.missing_fields)  # dropped on simulated USB disconnect
        self.assertEqual(s1.source, "civ_usb_serial")
        st = transport.status()
        self.assertEqual(st["disconnect_count"], 1)
        self.assertEqual(st["reconnect_count"], 1)
        self.assertGreaterEqual(st["echo_frames_discarded"], 3)

        # Poll 2 after reconnect is 100% complete!
        s2 = poller.poll_once(1)
        self.assertTrue(s2.complete)
        self.assertEqual(s2.mode, "FM")
        self.assertTrue(s2.squelch_open)
        self.assertEqual(s2.smeter_relative_255, 175)
        transport.close()

    def test_studio_live_benchmark_fallback_and_loopback_http_dashboard(self):
        # 1. Benchmark on mocked transport + ChannelBook matching
        session = LiveTelemetrySession(MockCivTransport(frequency_hz=145_500_000, smeter_255=160))
        bench = session.run_owner_benchmark(sample_count=5)
        self.assertTrue(bench["readonly_commands_only"])
        self.assertEqual(bench["writes_sent"], 0)
        self.assertEqual(bench["complete_samples"], 5)
        self.assertEqual(bench["completeness_pct"], 100.0)
        snap = session.snapshot()
        self.assertEqual(snap["matched_channel_names"], ["VHF CALL"])

        # 2. Fallback mode distinguishes real imported log vs explicit synthetic demo data
        _, imported_rows = parse_qso_log_csv(build_synthetic_qso_log_csv())
        fb_session = LiveTelemetrySession(None, fallback_entries=imported_rows)
        fb_bench = fb_session.run_owner_benchmark(sample_count=3)
        self.assertEqual(fb_bench["source"], "imported_log_fallback")
        self.assertEqual(fb_bench["sample_count"], len(imported_rows))
        self.assertIsNotNone(fb_session.snapshot()["latest_sample"])
        self.assertIn("145.500000", fb_session.export_live_csv())

        demo_session = LiveTelemetrySession(None, use_demo_fallback=True)
        demo_bench = demo_session.run_owner_benchmark(sample_count=3)
        self.assertEqual(demo_bench["source"], "synthetic_demo_fallback")
        self.assertIsNotNone(demo_session.snapshot()["latest_sample"])

        # 3. Loopback-only HTTP dashboard smoke test
        srv = make_studio_live_server(session, host="127.0.0.1", port=0)
        port = srv.server_address[1]
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            with urlopen(f"http://127.0.0.1:{port}/", timeout=5) as resp:
                html_txt = resp.read().decode("utf-8")
                self.assertIn("READ-ONLY CI-V TELEMETRY", html_txt)
                self.assertNotIn("https://", html_txt)

            req = Request(f"http://127.0.0.1:{port}/api/poll", method="POST")
            with urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                self.assertEqual(data["state"]["stats"]["samples_collected"], 6)

            with urlopen(f"http://127.0.0.1:{port}/api/export.csv", timeout=5) as resp:
                csv_txt = resp.read().decode("utf-8")
                self.assertIn("145.500000", csv_txt)
        finally:
            srv.shutdown()
            srv.server_close()
            t.join(timeout=2)

    def test_pr43_codex_and_audit44_frame_validation_offline_gate_custom_addr_and_clock(self):
        import id52_studio_live

        # 1. PR #43 Codex #1: Concatenated read + PTT frame & extra payloads are hard-blocked.
        smuggled = build_readonly_frame(0x03) + bytes.fromhex("fefea6e01c0001fd")
        with self.assertRaises(ValueError):
            parse_civ_frame(smuggled)

        mock_tr = MockCivTransport()
        with self.assertRaises(CivWriteBlockedError):
            mock_tr.exchange(smuggled)
        with self.assertRaises(CivWriteBlockedError):
            mock_tr.exchange(bytes([0xFE, 0xFE, 0xA6, 0xE0, 0x03, 0x99, CIV_EOM]))

        created_ports: list[FakeSerialPort] = []
        ser_tr = SerialCivTransport("COM5", port_factory=lambda p, b, t: (created_ports.append(FakeSerialPort()) or created_ports[-1]))
        with self.assertRaises(CivWriteBlockedError):
            ser_tr.exchange(smuggled)
        self.assertEqual(len(created_ports), 0)

        # 2. PR #43 Codex #3: Live hardware serial access is disabled during the offline phase.
        hw_tr = SerialCivTransport("COM5")
        with self.assertRaisesRegex(RuntimeError, "offline phase"):
            hw_tr.connect()
        with self.assertRaises(SystemExit):
            id52_studio_live.main(["benchmark", "--port", "COM5"])

        # 3. Audit #12 & PR #43 Codex #2: Custom radio_addr (0xA4) propagates end-to-end.
        custom_tr = MockCivTransport(radio_addr=0xA4, frequency_hz=433_500_000, smeter_255=190)
        custom_session = LiveTelemetrySession(custom_tr)
        self.assertEqual(custom_session.poller.radio_addr, 0xA4)
        res = custom_session.run_owner_benchmark(sample_count=3)
        self.assertEqual(res["complete_samples"], 3)
        self.assertEqual(res["completeness_pct"], 100.0)
        self.assertAlmostEqual(custom_session.snapshot()["latest_sample"]["frequency_mhz"], 433.5)

        # CLI --radio-addr 0xA4 also works cleanly.
        with tempfile.TemporaryDirectory() as tmp:
            out_json = Path(tmp) / "bench.json"
            rc = id52_studio_live.main(["benchmark", "--radio-addr", "0xA4", "--samples", "2", "--out", str(out_json)])
            self.assertEqual(rc, 0)
            payload = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(payload["completeness_pct"], 100.0)

            # Audit #15 CLI --fallback-log imports real CSV and populates samples cleanly.
            fb_csv = Path(tmp) / "qso.csv"
            fb_csv.write_text(build_synthetic_qso_log_csv(), encoding="utf-8")
            fb_json = Path(tmp) / "fb.json"
            rc2 = id52_studio_live.main(["benchmark", "--fallback-log", str(fb_csv), "--out", str(fb_json)])
            self.assertEqual(rc2, 0)
            fb_payload = json.loads(fb_json.read_text(encoding="utf-8"))
            self.assertEqual(fb_payload["source"], "imported_log_fallback")
            self.assertGreater(fb_payload["sample_count"], 0)

        # 4. Audit #16: Real RX duration follows monotonic clock, independent of poll cadence.
        for cadence_s in (0.10, 0.50):
            now = [100.0]
            tr = MockCivTransport(frequency_hz=145_500_000, squelch_open=True, smeter_255=180)
            sess = LiveTelemetrySession(tr, clock_fn=lambda: now[0])
            t_end = 101.05
            while now[0] < t_end:
                sess.poll_step()
                now[0] = min(t_end, round(now[0] + cadence_s, 4))
            tr.squelch_open = False
            tr.smeter_255 = 0
            sess.poll_step()
            self.assertEqual(len(sess.rf_logger.events), 1)
            self.assertEqual(sess.rf_logger.events[0].duration_ms, 1050)

    def test_pr45_codex_fallback_preserves_timestamps_and_full_dataset_above_history_len(self):
        from id52mod.companion_io import LogEntry

        # Build 150 imported log entries exceeding the default history_len=60 live ring.
        entries = [
            LogEntry(
                source_kind="qso_log",
                timestamp_iso=f"2026-12-06T12:{idx // 60:02d}:{idx % 60:02d}",
                frequency_mhz=145.500,
                mode="FM",
                receiver="A",
            )
            for idx in range(150)
        ]
        sess = LiveTelemetrySession(None, fallback_entries=entries, history_len=60)
        self.assertEqual(len(sess.samples), 0)  # Bounded live deque stays clean.

        bench = sess.run_owner_benchmark(sample_count=10)
        self.assertEqual(bench["sample_count"], 150)
        self.assertEqual(bench["samples"][0]["timestamp_iso"], "2026-12-06T12:00:00")
        self.assertEqual(bench["samples"][149]["timestamp_iso"], "2026-12-06T12:02:29")

        snap = sess.snapshot()
        self.assertEqual(snap["stats"]["samples_collected"], 150)
        self.assertEqual(snap["latest_sample"]["timestamp_iso"], "2026-12-06T12:02:29")
        self.assertEqual(len(snap["recent_samples"]), 15)

        csv_lines = [line for line in sess.export_live_csv().splitlines() if line.strip()]
        self.assertEqual(len(csv_lines), 151)  # 1 header + all 150 imported rows
        self.assertIn("2026-12-06T12:00:00", csv_lines[1])
        self.assertIn("2026-12-06T12:02:29", csv_lines[-1])


if __name__ == "__main__":
    unittest.main()
