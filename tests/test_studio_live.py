import json
from pathlib import Path
import sys
import threading
import unittest
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.civ_telemetry import (
    CIV_EOM,
    CivTelemetryPoller,
    CivWriteBlockedError,
    MockCivTransport,
    SerialCivTransport,
    encode_bcd_frequency_hz,
    encode_bcd_u16,
    parse_civ_frame,
    validate_serial_port_name,
)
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

        # 2. Fallback mode when no transport is attached
        fb_session = LiveTelemetrySession(None)
        fb_bench = fb_session.run_owner_benchmark(sample_count=3)
        self.assertEqual(fb_bench["source"], "imported_log_fallback")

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


if __name__ == "__main__":
    unittest.main()
