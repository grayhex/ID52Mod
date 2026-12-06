from pathlib import Path
import sys
import tempfile
import unittest
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.companion_io import (
    STOCK_CAPABILITY_INVENTORY,
    build_synthetic_memory_csv,
    build_synthetic_nmea_log,
    build_synthetic_qso_log_csv,
    inspect_sd_directory,
    inspect_wav_file,
    nmea_checksum,
    parse_memory_csv,
    parse_nmea_log,
    parse_qso_log_csv,
    scan_wav_recordings,
    verify_nmea_sentence,
    write_memory_csv,
    write_nmea_log,
    write_qso_log_csv,
)


def _write_silence_wav(path: Path, *, sample_rate: int = 8000, duration_s: float = 1.5) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    nframes = int(sample_rate * duration_s)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * nframes)


class CompanionIoTests(unittest.TestCase):
    def test_qso_log_csv_parses_preserves_unknown_fields_and_roundtrips(self):
        src = build_synthetic_qso_log_csv()
        headers, entries = parse_qso_log_csv(src, source_kind="qso_log")
        self.assertEqual(len(entries), 6)
        self.assertEqual(entries[0].timestamp_iso, "2026-12-06T10:15:00")
        self.assertAlmostEqual(entries[0].frequency_mhz, 145.5)
        self.assertEqual(entries[0].mode, "FM")
        self.assertEqual(entries[0].receiver, "A")
        self.assertAlmostEqual(entries[0].tone_hz, 88.5)
        self.assertEqual(entries[0].extra_fields["CustomVendorTag"], "tag-alpha")
        self.assertFalse(entries[0].incomplete)

        # Row with missing timestamp must be explicitly flagged as incomplete.
        self.assertTrue(entries[5].incomplete)
        self.assertIn("missing timestamp", entries[5].incomplete_reason)

        # Lossless CSV round-trip preserves exact header order and unknown columns.
        rebuilt = write_qso_log_csv(headers, entries)
        self.assertEqual(rebuilt, src)

    def test_memory_csv_parses_and_roundtrips_losslessly(self):
        src = build_synthetic_memory_csv()
        headers, records = parse_memory_csv(src)
        self.assertEqual(len(records), 4)
        self.assertEqual(records[0].name, "VHF CALL")
        self.assertAlmostEqual(records[1].offset_mhz, 0.6)
        self.assertEqual(records[1].dup, "DUP-")
        self.assertEqual(records[2].ts, "8.33kHz")
        self.assertEqual(records[3].extra_fields["VendorExtra"], "keep-4")
        self.assertEqual(write_memory_csv(headers, records), src)

    def test_nmea_parser_validates_checksums_and_preserves_unparsed(self):
        src = build_synthetic_nmea_log()
        result = parse_nmea_log(src)
        self.assertEqual(len(result.fixes), 3)
        self.assertEqual(len(result.unparsed_lines), 1)
        self.assertTrue(result.unparsed_lines[0].startswith("$GPGSA"))
        self.assertEqual(len(result.invalid_checksum_lines), 1)
        self.assertFalse(verify_nmea_sentence(result.invalid_checksum_lines[0]))

        first = result.fixes[0]
        self.assertEqual(first.timestamp_iso, "2026-12-06T10:15:00Z")
        self.assertAlmostEqual(first.latitude, 55.7558, places=4)
        self.assertAlmostEqual(first.longitude, 37.6173, places=4)
        self.assertAlmostEqual(result.fixes[1].altitude_m, 156.2)

        # Round-trip preserves valid fixes and unparsed lines, excluding corrupted checksum line.
        rebuilt = write_nmea_log(result)
        reparsed = parse_nmea_log(rebuilt)
        self.assertEqual(len(reparsed.fixes), 3)
        self.assertEqual(len(reparsed.unparsed_lines), 1)
        self.assertEqual(len(reparsed.invalid_checksum_lines), 0)
        self.assertEqual(nmea_checksum("GPGGA,0"), f"{ord('G') ^ ord('P') ^ ord('G') ^ ord('G') ^ ord('A') ^ ord(',') ^ ord('0'):02X}")

    def test_wav_scanner_surfaces_missing_frequency_metadata_and_sd_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "ID-52"
            (root / "QsoLog").mkdir(parents=True)
            (root / "Csv").mkdir(parents=True)
            (root / "Gps").mkdir(parents=True)
            (root / "QsoLog" / "20261206.csv").write_text(build_synthetic_qso_log_csv(), encoding="utf-8")
            (root / "Csv" / "memories.csv").write_text(build_synthetic_memory_csv(), encoding="utf-8")
            (root / "Gps" / "20261206_101500.log").write_text(build_synthetic_nmea_log(), encoding="utf-8")
            wav_path = root / "VoiceRec" / "20261206" / "20261206_101500.wav"
            _write_silence_wav(wav_path, sample_rate=8000, duration_s=2.0)

            info = inspect_wav_file(wav_path)
            self.assertEqual(info.timestamp_iso, "2026-12-06T10:15:00")
            self.assertAlmostEqual(info.duration_s, 2.0)
            self.assertIsNone(info.frequency_mhz)
            self.assertFalse(info.has_frequency_metadata)
            self.assertEqual(len(scan_wav_recordings(root)), 1)

            inv = inspect_sd_directory(root)
            self.assertEqual(inv["qso_log_entries"], 6)
            self.assertEqual(inv["memory_csv_rows"], 4)
            self.assertEqual(inv["gps_valid_fixes"], 3)
            self.assertEqual(inv["gps_invalid_checksum_lines"], 1)
            self.assertEqual(inv["wav_recordings"], 1)
            self.assertEqual(inv["wav_with_frequency_metadata"], 0)
            self.assertIn("ID-52A", STOCK_CAPABILITY_INVENTORY["model_baseline"])


if __name__ == "__main__":
    unittest.main()
