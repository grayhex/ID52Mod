from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.civ_telemetry import (
    CIV_CAPABILITY_MATRIX,
    CivTelemetryPoller,
    CivWriteBlockedError,
    MockCivTransport,
    build_readonly_frame,
    decode_bcd_frequency_hz,
    decode_bcd_u16,
    decode_civ_mode,
    encode_bcd_frequency_hz,
    encode_bcd_u16,
    parse_civ_frame,
)
from id52mod.companion_io import build_synthetic_qso_log_csv, parse_qso_log_csv


class CivTelemetryTests(unittest.TestCase):
    def test_bcd_frequency_mode_and_smeter_codecs(self):
        encoded = encode_bcd_frequency_hz(145_500_000)
        self.assertEqual(encoded, bytes([0x00, 0x00, 0x50, 0x45, 0x01]))
        self.assertEqual(decode_bcd_frequency_hz(encoded), 145_500_000)
        self.assertEqual(decode_bcd_u16(encode_bcd_u16(185)), 185)
        self.assertEqual(decode_civ_mode(bytes([0x05, 0x01])), "FM")
        self.assertEqual(decode_civ_mode(bytes([0x05, 0x02])), "FM-N")
        self.assertEqual(decode_civ_mode(bytes([0x17, 0x01])), "DV")

    def test_strict_readonly_allowlist_hard_blocks_tx_retune_and_writes(self):
        # Allowlisted read queries succeed
        f_freq = build_readonly_frame(0x03)
        parsed = parse_civ_frame(f_freq)
        self.assertEqual((parsed.dst, parsed.src, parsed.cmd), (0xA6, 0xE0, 0x03))
        self.assertEqual(parse_civ_frame(build_readonly_frame(0x15, 0x02)).sub, 0x02)

        # PTT (0x1C), retune (0x05/0x06/0x07/0x08/0x0E), settings writes (0x14/0x16/0x1A),
        # and undocumented commands MUST be blocked!
        for bad_cmd, bad_sub in (
            (0x1C, 0x00),  # PTT TX
            (0x05, None),  # Set frequency
            (0x06, None),  # Set mode
            (0x07, None),  # Select VFO
            (0x08, None),  # Select memory
            (0x0E, None),  # Scan control
            (0x14, 0x01),  # Set AF level
            (0x1A, 0x05),  # Settings write
            (0x27, 0x00),  # Undocumented / unverified scope command
        ):
            with self.assertRaises(CivWriteBlockedError):
                build_readonly_frame(bad_cmd, bad_sub)

        # Verify capability matrix documents blocked TX command
        tx_rows = [r for r in CIV_CAPABILITY_MATRIX if r["cmd"] == "0x1C"]
        self.assertEqual(len(tx_rows), 1)
        self.assertFalse(tx_rows[0]["allowed_in_readonly_mode"])

    def test_mock_poller_measures_latency_missing_samples_and_falls_back_to_logs(self):
        # Mock transport dropping every 5th exchange so missing samples are exercised cleanly.
        transport = MockCivTransport(
            frequency_hz=433_500_000,
            mode_byte=0x05,
            squelch_open=True,
            smeter_255=192,
            base_latency_ms=10.0,
            drop_every_n=5,
        )
        poller = CivTelemetryPoller(transport)
        report = poller.poll_or_fallback(count=3)
        self.assertEqual(report.source, "civ_live_mock")
        self.assertEqual(report.total_polls, 3)
        self.assertEqual(report.complete_polls, 1)
        self.assertEqual(report.missing_sample_count, 2)
        self.assertIsNotNone(report.latency_avg_ms)
        self.assertAlmostEqual(report.samples[0].frequency_mhz, 433.5)
        self.assertEqual(report.samples[0].smeter_relative_255, 192)
        self.assertTrue(report.samples[0].squelch_open)

        # Without live transport, gracefully falls back to imported ST-01 logs.
        _, entries = parse_qso_log_csv(build_synthetic_qso_log_csv())
        fallback_report = CivTelemetryPoller(None).poll_or_fallback(fallback_entries=entries)
        self.assertEqual(fallback_report.source, "imported_log_fallback")
        self.assertEqual(fallback_report.total_polls, len(entries))
        self.assertEqual(fallback_report.complete_polls, 5)
        self.assertEqual(fallback_report.missing_sample_count, 1)


if __name__ == "__main__":
    unittest.main()
