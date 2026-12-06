from pathlib import Path
import sys
import tempfile
import unittest
import wave

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.channelbook import ChannelBook
from id52mod.companion_io import (
    build_synthetic_memory_csv,
    build_synthetic_nmea_log,
    build_synthetic_qso_log_csv,
    inspect_wav_file,
    parse_nmea_log,
    parse_qso_log_csv,
)
from id52mod.studio import RFActivityStudio, STOCK_WAV_METADATA_NOTICE


def _make_wav(path: Path, duration_s: float = 1.0) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(8000)
        wf.writeframes(b"\x00\x00" * int(8000 * duration_s))
    return path


class StudioAndDiscoveryTests(unittest.TestCase):
    def test_deterministic_import_deduplication_conservative_linking_and_exports(self):
        _, entries = parse_qso_log_csv(build_synthetic_qso_log_csv())
        nmea = parse_nmea_log(build_synthetic_nmea_log())

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            # One WAV matches 10:15:00 (+1s); another WAV has no matching log row (must stay unlinked!).
            wav_matched = inspect_wav_file(_make_wav(root / "20261206" / "20261206_101501.wav", 2.5))
            wav_orphan = inspect_wav_file(_make_wav(root / "20261206" / "20261206_114500.wav", 3.0))

            studio = RFActivityStudio(wav_tolerance_s=5.0, gps_tolerance_s=60.0)
            r1 = studio.import_entries(entries)
            r2 = studio.import_entries(entries)  # Re-import identical log -> 100% deduplicated
            self.assertEqual(r1, {"added": 6, "duplicates_skipped": 0})
            self.assertEqual(r2, {"added": 0, "duplicates_skipped": 6})
            self.assertEqual(studio.duplicates_skipped, 6)

            studio.import_wavs([wav_matched, wav_orphan])
            studio.import_gps_fixes(nmea.fixes)

            sessions = studio.sessions()
            self.assertEqual(len(sessions), 6)
            # First session (10:15:00, 145.500) links both WAV and GPS within tolerance.
            s0 = sessions[0]
            self.assertIsNotNone(s0.linked_wav)
            self.assertEqual(s0.linked_wav.filename, "20261206_101501.wav")
            self.assertIsNotNone(s0.linked_gps)
            self.assertAlmostEqual(s0.linked_gps.latitude, 55.7558, places=4)
            # Session at 10:28:10 is outside 60s GPS window -> MUST NOT fabricate GPS link.
            s_disc = [s for s in sessions if s.entry.frequency_mhz == 438.2][0]
            self.assertIsNone(s_disc.linked_gps)
            self.assertIsNone(s_disc.linked_wav)

            # Aggregation and filtering
            agg = studio.aggregate_by_frequency()
            by_freq = {round(a.frequency_mhz, 3): a for a in agg}
            self.assertEqual(by_freq[145.5].hit_count, 2)  # 1 complete + 1 incomplete row on 145.500
            self.assertEqual(by_freq[145.5].linked_recordings, 1)
            self.assertEqual(len(studio.filter_sessions(mode="AM")), 1)
            self.assertEqual(len(studio.filter_sessions(include_incomplete=False)), 5)

            # CSV export preserves unknown CustomVendorTag column
            csv_out = studio.export_activity_csv()
            self.assertIn("CustomVendorTag", csv_out)
            self.assertIn("tag-alpha", csv_out)

            # Local HTML export is self-contained (zero external http/https assets)
            html_out = studio.export_studio_html()
            self.assertIn("145.5000 MHz", html_out)
            self.assertIn("unknown (not in WAV)", html_out)
            self.assertNotIn("http://", html_out)
            self.assertNotIn("https://", html_out)

    def test_replay_index_and_discovery_report_with_favorite_promotion(self):
        _, entries = parse_qso_log_csv(build_synthetic_qso_log_csv())
        catalog = ChannelBook.from_memory_csv(build_synthetic_memory_csv())
        studio = RFActivityStudio()
        studio.import_entries(entries)

        with tempfile.TemporaryDirectory() as tmp:
            wav_orphan = inspect_wav_file(_make_wav(Path(tmp) / "20261206" / "20261206_120000.wav", 1.5))
            studio.import_wavs([wav_orphan])

            clips = studio.recent_replay_index()
            self.assertEqual(len(clips), 1)
            self.assertIsNone(clips[0].linked_frequency_mhz)
            self.assertEqual(clips[0].metadata_limitation, STOCK_WAV_METADATA_NOTICE)

            report = studio.discovery_report(catalog)
            self.assertEqual(report.incomplete_session_count, 1)
            self.assertEqual(report.unlinked_wav_count, 1)
            self.assertEqual(report.wav_metadata_notice, STOCK_WAV_METADATA_NOTICE)
            # 438.200 MHz is absent from synthetic memory CSV -> surfaced as unknown discovery!
            self.assertEqual([d.frequency_mhz for d in report.unknown_discoveries], [438.2])
            self.assertEqual(len(report.known_activity), 4)

            # Promote unknown discovery into ChannelBook favorites -> disappears from unknown list.
            promoted = studio.promote_discovery_to_favorites(catalog, 438.2, name="UHF DISC")
            self.assertTrue(promoted.favorite)
            self.assertEqual(promoted.category, "discovery")
            report_after = studio.discovery_report(catalog)
            self.assertEqual(report_after.unknown_discoveries, ())

    def test_ambiguous_wav_match_across_competing_frequencies_stays_unresolved(self):
        # P2 regression: simultaneous A/B entries at 145.500 & 433.500 MHz must NOT arbitrarily
        # assign a timestamp-matched WAV to 145.500 MHz.
        dual_csv = (
            "Date/Time,Band,Freq(MHz),Mode,Duration(s)\n"
            "2026/12/06 14:00:00,A,145.500,FM,12\n"
            "2026/12/06 14:00:00,B,433.500,FM,15\n"
        )
        _, entries = parse_qso_log_csv(dual_csv)
        studio = RFActivityStudio(wav_tolerance_s=5.0)
        studio.import_entries(entries)
        with tempfile.TemporaryDirectory() as tmp:
            wav = inspect_wav_file(_make_wav(Path(tmp) / "20261206" / "20261206_140000.wav", 2.0))
            studio.import_wavs([wav])
            for sess in studio.sessions():
                self.assertIsNone(sess.linked_wav)
            clips = studio.recent_replay_index()
            self.assertEqual(len(clips), 1)
            self.assertIsNone(clips[0].linked_frequency_mhz)
            self.assertIn("Ambiguous", clips[0].metadata_limitation)
            self.assertIn("145.5000", clips[0].metadata_limitation)
            self.assertIn("433.5000", clips[0].metadata_limitation)


if __name__ == "__main__":
    unittest.main()
