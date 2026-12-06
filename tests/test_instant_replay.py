from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.instant_replay import (
    FRAME_SIZE,
    InstantReplayController,
    RadioAudioState,
    RecordingEntry,
    SDCardState,
    render_instant_replay_preview,
    select_latest_completed,
    trigger_instant_replay,
)


class InstantReplayTests(unittest.TestCase):
    def setUp(self):
        self.old_rec = RecordingEntry("20261206_101500.wav", "20261206", "2026-12-06T10:15:00", 12000, 192044, True, "145.500")
        self.new_rec = RecordingEntry("20261206_123015.wav", "20261206", "2026-12-06T12:30:15", 24000, 384044, True, "433.500")
        self.in_progress = RecordingEntry("20261206_123500.wav", "20261206", "2026-12-06T12:35:00", 5000, 80044, False, "145.500")
        self.corrupt_stub = RecordingEntry("20261206_123600.wav", "20261206", "2026-12-06T12:36:00", 1000, 12, True)

    def test_selects_most_recent_completed_wav_and_ignores_incomplete_or_corrupt(self):
        sd = SDCardState(True, False, (self.old_rec, self.in_progress, self.corrupt_stub, self.new_rec))
        latest = select_latest_completed(sd)
        self.assertEqual(latest, self.new_rec)
        # Read-only invariant: recordings tuple untouched.
        self.assertEqual(len(sd.recordings), 4)

    def test_missing_sd_full_sd_empty_and_conflicts_are_handled_safely(self):
        # Missing SD
        r_nosd = trigger_instant_replay(SDCardState(present=False), RadioAudioState(previous_screen="dual-watch"))
        self.assertEqual(r_nosd.status, "no-sd")
        self.assertIsNone(r_nosd.selected)
        self.assertEqual(r_nosd.return_screen, "dual-watch")
        self.assertFalse(r_nosd.mutated_sd)

        # Empty SD (only incomplete/corrupt files)
        r_empty = trigger_instant_replay(SDCardState(True, False, (self.in_progress, self.corrupt_stub)), RadioAudioState())
        self.assertEqual(r_empty.status, "empty")
        self.assertIsNone(r_empty.selected)

        # Full SD with completed recording -> read-only playback STILL works with advisory!
        sd_full = SDCardState(True, True, (self.new_rec,))
        r_full = trigger_instant_replay(sd_full, RadioAudioState())
        self.assertEqual(r_full.status, "playing")
        self.assertEqual(r_full.selected, self.new_rec)
        self.assertTrue(r_full.sd_full_advisory)
        self.assertFalse(r_full.uses_rolling_buffer)

        # Active recording conflict -> refuses to interrupt recording!
        r_rec = trigger_instant_replay(sd_full, RadioAudioState(recording_active=True))
        self.assertEqual(r_rec.status, "conflict-recording")
        self.assertIsNone(r_rec.selected)

        # Active playback conflict
        r_play = trigger_instant_replay(sd_full, RadioAudioState(playback_active=True))
        self.assertEqual(r_play.status, "conflict-playback")

    def test_live_rx_yield_and_return_to_previous_screen(self):
        sd = SDCardState(True, False, (self.new_rec,))
        # Starts paused if live RX is already active.
        r_rx = trigger_instant_replay(sd, RadioAudioState(live_rx_active=True, previous_screen="memory"))
        self.assertEqual(r_rx.status, "paused-for-rx")
        self.assertEqual(r_rx.selected, self.new_rec)

        ctrl = InstantReplayController(sd, RadioAudioState(previous_screen="scope"))
        res = ctrl.open_replay()
        self.assertEqual(res.status, "playing")
        self.assertEqual(ctrl.active_screen, "instant-replay")
        self.assertEqual(ctrl.advance(8000, live_rx_active=False), "playing")
        self.assertEqual(ctrl.position_ms, 8000)
        # Live RX interrupts playback without deleting recording.
        self.assertEqual(ctrl.advance(1000, live_rx_active=True), "paused-for-rx")
        self.assertTrue(ctrl.paused)
        # Resume and finish -> returns cleanly to previous screen ("scope").
        ctrl.paused = False
        self.assertEqual(ctrl.advance(20000, live_rx_active=False), "completed-returned")
        self.assertEqual(ctrl.active_screen, "scope")
        # Subsequent advance calls after completion must stay idle and not replay/repeat completion.
        self.assertEqual(ctrl.advance(1000, live_rx_active=False), "idle")
        self.assertEqual(ctrl.active_screen, "scope")

        # Explicit early close_and_return() also prevents subsequent advance() ticks from resuming.
        ctrl2 = InstantReplayController(sd, RadioAudioState(previous_screen="dual-watch"))
        self.assertEqual(ctrl2.open_replay().status, "playing")
        self.assertEqual(ctrl2.advance(2000), "playing")
        self.assertEqual(ctrl2.close_and_return(), "dual-watch")
        self.assertEqual(ctrl2.advance(5000), "idle")
        self.assertEqual(ctrl2.position_ms, 2000)
        self.assertEqual(ctrl2.active_screen, "dual-watch")

    @unittest.skipUnless(find_spec("PIL"), "requires Pillow")
    def test_preview_renders_playing_and_empty_states_in_both_themes(self):
        sd = SDCardState(True, False, (self.new_rec,))
        r_play = trigger_instant_replay(sd, RadioAudioState(previous_screen="single-vfo"))
        r_empty = trigger_instant_replay(SDCardState(True, False, ()), RadioAudioState())
        for bank in (0, 1):
            im1 = render_instant_replay_preview(r_play, position_ms=8000, bank=bank, language="ru")
            im2 = render_instant_replay_preview(r_empty, bank=bank, language="en")
            self.assertEqual(im1.size, FRAME_SIZE)
            self.assertEqual(im2.size, FRAME_SIZE)


if __name__ == "__main__":
    unittest.main()
