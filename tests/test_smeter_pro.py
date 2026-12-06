from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.smeter_pro import (
    FRAME_SIZE,
    MAX_SEGMENTS,
    SMeterProTracker,
    UNITS_LABEL,
    decode_smeter_byte,
    encode_smeter_byte,
    format_rx_duration,
    render_smeter_pro_preview,
)


class SMeterProTests(unittest.TestCase):
    def test_smeter_byte_encode_decode_matches_traced_bitfield(self):
        raw = encode_smeter_byte(11, squelch_seg0_blank=False, active_visible=True)
        self.assertEqual(raw, 0xB2)
        dec = decode_smeter_byte(raw)
        self.assertEqual(dec.level, 11)
        self.assertFalse(dec.squelch_seg0_blank)
        self.assertTrue(dec.active_visible)
        self.assertTrue(dec.is_rx_active)

        # Squelch closed (bit 3 set) or hidden meter (bits 2..1 == 0) is NOT active RX.
        squelched = decode_smeter_byte(encode_smeter_byte(5, squelch_seg0_blank=True, active_visible=True))
        self.assertFalse(squelched.is_rx_active)
        hidden = decode_smeter_byte(encode_smeter_byte(9, squelch_seg0_blank=False, active_visible=False))
        self.assertFalse(hidden.is_rx_active)

        # Clamping upper nibble 0xF -> 14 segments max.
        self.assertEqual(decode_smeter_byte(0xF2).level, MAX_SEGMENTS)

    def test_dual_vfo_rx_transitions_duration_and_peak_hold_decay(self):
        tracker = SMeterProTracker(history_len=16, peak_hold_ms=1000, decay_step_ms=250)

        # Both VFOs start idle.
        s_a0 = tracker.update("A", encode_smeter_byte(0, active_visible=False), 0)
        s_b0 = tracker.update("B", encode_smeter_byte(0, active_visible=False), 0)
        self.assertFalse(s_a0.rx_active)
        self.assertFalse(s_b0.rx_active)

        # VFO A receives strong S12 signal while VFO B stays idle.
        s_a1 = tracker.update("A", encode_smeter_byte(12), 1000)
        self.assertTrue(s_a1.rx_active)
        self.assertEqual(s_a1.peak_level, 12)
        self.assertEqual(s_a1.rx_event_count, 1)
        self.assertEqual(tracker.snapshot("B").peak_level, 0)

        # Signal drops to S6 within peak hold window -> peak stays 12, RX duration increases.
        s_a2 = tracker.update("A", encode_smeter_byte(6), 1500)
        self.assertEqual(s_a2.peak_level, 12)
        self.assertEqual(s_a2.current_rx_ms, 500)

        # After hold window + decay steps, peak decays smoothly toward current S6.
        s_a3 = tracker.update("A", encode_smeter_byte(6), 2500)
        self.assertLess(s_a3.peak_level, 12)
        self.assertGreaterEqual(s_a3.peak_level, 6)
        self.assertEqual(s_a3.current_rx_ms, 1500)

        # VFO A returns to idle -> last_rx_ms recorded, current_rx_ms resets.
        s_a4 = tracker.update("A", encode_smeter_byte(0, squelch_seg0_blank=True), 4000)
        self.assertFalse(s_a4.rx_active)
        self.assertEqual(s_a4.current_rx_ms, 0)
        self.assertEqual(s_a4.last_rx_ms, 3000)
        self.assertEqual(format_rx_duration(s_a4.last_rx_ms), "00:03")

        # VFO B operates completely independently.
        s_b1 = tracker.update("B", encode_smeter_byte(8), 4100)
        self.assertTrue(s_b1.rx_active)
        self.assertEqual(s_b1.peak_level, 8)
        self.assertEqual(tracker.snapshot("A").rx_event_count, 1)
        self.assertEqual(s_b1.rx_event_count, 1)

    def test_peak_reset_bounded_history_and_memory_budget(self):
        tracker = SMeterProTracker(history_len=16)
        for i in range(40):
            tracker.update("A", encode_smeter_byte(i % 15), i * 100)
        snap = tracker.snapshot("A")
        self.assertEqual(len(snap.history), 16)
        self.assertEqual(snap.units, UNITS_LABEL)
        self.assertNotIn("dBm", snap.units)

        tracker.reset_peak("A", timestamp_ms=4000)
        self.assertEqual(tracker.snapshot("A").peak_level, tracker.snapshot("A").level)

        budget = tracker.memory_budget()
        self.assertEqual(budget["bytes_per_vfo"], 32)
        self.assertEqual(budget["total_dual_vfo_bytes"], 64)
        self.assertEqual(budget["dynamic_heap_bytes"], 0)
        self.assertEqual(format_rx_duration(999 * 60 * 1000), "99:59")

    def test_peak_decay_is_invariant_across_sampling_cadences(self):
        # Peak 12 at t=0, drops to 0; hold=1000 ms, decay=250 ms -> exact peak 7 at t=2000 ms
        # regardless of whether polled every 100 ms, 250 ms, or in a single jump.
        peaks = {}
        for cadence_ms in (100, 250, 2000):
            tracker = SMeterProTracker(history_len=32, peak_hold_ms=1000, decay_step_ms=250)
            tracker.update("A", encode_smeter_byte(12), 0)
            for t in range(cadence_ms, 2001, cadence_ms):
                tracker.update("A", encode_smeter_byte(0, active_visible=False), t)
            peaks[cadence_ms] = tracker.snapshot("A").peak_level
        self.assertEqual(peaks, {100: 7, 250: 7, 2000: 7})

    @unittest.skipUnless(find_spec("PIL"), "requires Pillow")
    def test_preview_renders_native_320x280_dual_vfo_both_themes(self):
        tracker = SMeterProTracker(history_len=32)
        for i, (la, lb) in enumerate(((4, 0), (8, 0), (12, 3), (10, 6), (7, 5), (9, 0))):
            tracker.update("A", encode_smeter_byte(la), i * 500)
            tracker.update("B", encode_smeter_byte(lb, active_visible=lb > 0), i * 500)
        for bank in (0, 1):
            img = render_smeter_pro_preview(tracker, bank=bank)
            self.assertEqual(img.size, FRAME_SIZE)
            # Verify Dual Watch horizontal divider at y=184..185 is intact and unclipped.
            self.assertEqual(img.getpixel((10, 184)), (123, 121, 123))


if __name__ == "__main__":
    unittest.main()
