from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.channelbook import ChannelBook
from id52mod.companion_io import build_synthetic_memory_csv
from id52mod.rf_event_log import (
    RF_EVENT_RECORD_BYTES,
    RfEventLogger,
    RxObservation,
)
from id52mod.smeter_pro import encode_smeter_byte
from id52mod.studio import RFActivityStudio


class RfEventLogTests(unittest.TestCase):
    def test_glitch_rejection_reopen_dedup_fixed32_pack_and_discovery(self):
        logger = RfEventLogger(capacity=32, min_active_ms=150, merge_gap_ms=3000)
        idle = encode_smeter_byte(0, squelch_seg0_blank=True, active_visible=True)

        # 1. Short 80 ms glitch on 145.500 -> rejected as glitch
        logger.ingest(RxObservation(1000, "A", 145_500_000, "FM", encode_smeter_byte(6)))
        self.assertIsNone(logger.ingest(RxObservation(1080, "A", 145_500_000, "FM", idle)))
        self.assertEqual(logger.dropped_short_glitches, 1)
        self.assertEqual(len(logger.events), 0)

        # 2. Real QSO on known 145.500 MHz with quick 1.5s reopen -> merged into 1 event (reopen_count=2)
        logger.ingest(RxObservation(2000, "A", 145_500_000, "FM", encode_smeter_byte(8), ctcss_hz=88.5))
        logger.ingest(RxObservation(3200, "A", 145_500_000, "FM", encode_smeter_byte(11)))
        ev1 = logger.ingest(RxObservation(4000, "A", 145_500_000, "FM", idle))
        self.assertIsNotNone(ev1)
        self.assertEqual(ev1.duration_ms, 2000)
        self.assertEqual(ev1.peak_smeter_0_14, 11)

        logger.ingest(RxObservation(5500, "A", 145_500_000, "FM", encode_smeter_byte(9)))
        ev1_merged = logger.ingest(RxObservation(7000, "A", 145_500_000, "FM", idle))
        self.assertEqual(len(logger.events), 1)
        self.assertEqual(ev1_merged.reopen_count, 2)
        self.assertEqual(ev1_merged.duration_ms, 3500)
        self.assertEqual(logger.merged_reopens, 1)
        self.assertEqual(len(ev1_merged.pack_fixed32()), RF_EVENT_RECORD_BYTES)

        # 3. Unknown discovery on Receiver B at 438.200 MHz
        logger.ingest(RxObservation(8000, "B", 438_200_000, "FM", encode_smeter_byte(10), recording_ref="102810.wav"))
        ev2 = logger.ingest(RxObservation(12500, "B", 438_200_000, "FM", idle))
        self.assertEqual(len(logger.events), 2)
        self.assertEqual(ev2.receiver, "B")
        self.assertEqual(len(ev2.pack_fixed32()), RF_EVENT_RECORD_BYTES)

        # 4. Discovery summary vs known ChannelBook + export into ST-02 Studio fallback
        catalog = ChannelBook.from_memory_csv(build_synthetic_memory_csv())
        summary = logger.summarize_discovery(catalog)
        self.assertEqual([k.frequency_mhz for k in summary.known_frequencies], [145.5])
        self.assertEqual([u.frequency_mhz for u in summary.unknown_discoveries], [438.2])
        self.assertEqual(summary.memory_budget["dynamic_heap_bytes"], 0)
        self.assertEqual(summary.memory_budget["bytes_per_record"], 32)

        studio = RFActivityStudio()
        studio.import_entries(logger.to_studio_log_entries())
        self.assertEqual(len(studio.sessions()), 2)

    def test_ring_bound_and_nonblocking_sd_failure_handling(self):
        logger = RfEventLogger(capacity=16, min_active_ms=100, merge_gap_ms=500)
        idle = encode_smeter_byte(0, active_visible=False)
        for i in range(20):
            t = i * 5000
            logger.ingest(RxObservation(t, "A", 144_000_000 + i * 25_000, "FM", encode_smeter_byte(7)))
            logger.ingest(RxObservation(t + 500, "A", 144_000_000 + i * 25_000, "FM", idle))
        self.assertEqual(len(logger.events), 16)
        self.assertEqual(logger.overwritten_ring_events, 4)

        # SD absent / full / write error retain all RAM events and never block RX/audio.
        for kw, expected in (
            ({"sd_present": False}, "no-sd"),
            ({"sd_present": True, "sd_full": True}, "sd-full"),
            ({"sd_present": True, "simulate_write_error": True}, "write-error"),
        ):
            res = logger.flush_to_sd(**kw)
            self.assertEqual(res.status, expected)
            self.assertEqual(res.flushed_count, 0)
            self.assertEqual(res.retained_in_ram, 16)
            self.assertFalse(res.rx_audio_blocked)

        ok = logger.flush_to_sd(sd_present=True, sd_full=False)
        self.assertEqual(ok.status, "ok")
        self.assertEqual(ok.flushed_count, 16)
        self.assertEqual(logger.flush_to_sd().status, "nothing-to-flush")

    def test_studio_export_preserves_day_rollover_past_24_hours(self):
        # PR #40 Codex P2 regression: events 24h apart must advance the calendar date instead of
        # wrapping % 24 onto the same day and being deduplicated by RFActivityStudio.
        logger = RfEventLogger(capacity=16, min_active_ms=100, merge_gap_ms=500)
        idle = encode_smeter_byte(0, active_visible=False)
        logger.ingest(RxObservation(1_000, "A", 145_500_000, "FM", encode_smeter_byte(8)))
        logger.ingest(RxObservation(2_000, "A", 145_500_000, "FM", idle))
        logger.ingest(RxObservation(86_401_000, "A", 145_500_000, "FM", encode_smeter_byte(8)))
        logger.ingest(RxObservation(86_402_000, "A", 145_500_000, "FM", idle))

        entries = logger.to_studio_log_entries(base_date_iso="2026-12-06")
        self.assertEqual([e.timestamp_iso for e in entries], ["2026-12-06T00:00:01", "2026-12-07T00:00:01"])
        studio = RFActivityStudio()
        res = studio.import_entries(entries)
        self.assertEqual(res, {"added": 2, "duplicates_skipped": 0})


if __name__ == "__main__":
    unittest.main()
