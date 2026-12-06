from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.channelbook import ChannelBook, ChannelEntry
from id52mod.companion_io import build_synthetic_memory_csv
from id52mod.smart_scan import (
    FRAME_SIZE,
    ProgramScanEdge,
    QuickGroupPreset,
    SmartScanController,
    render_smart_scan_preview,
)


class SmartScanTests(unittest.TestCase):
    def test_quick_groups_favorites_temp_avoid_expiry_and_unsupported_rejection(self):
        book = ChannelBook.from_memory_csv(build_synthetic_memory_csv())
        ids = [e.channel_id for e in book.entries]
        book.set_favorite(ids[0], True)  # VHF CALL (145.500, group 0)
        book.set_favorite(ids[2], True)  # TOWER (118.100, group 1, airband)
        # Add an unsupported out-of-band channel -> must ALWAYS be excluded!
        book.add(
            ChannelEntry(
                channel_id="bad-800mhz",
                name="BAD 800",
                frequency_mhz=850.0,
                mode="P25",
                group_no=0,
            )
        )

        ctrl = SmartScanController()
        # Preset 1: Link 1: Local VHF/UHF (groups 0, 2)
        plan1 = ctrl.resolve_active_set(book, now_ms=0)
        self.assertEqual([c.name for c in plan1.active_channels], ["VHF CALL", "LOCAL RPT", "UHF CALL"])
        self.assertTrue(plan1.priority_watch_preserved)
        self.assertFalse(plan1.sd_backed_active_sets_enabled)
        skipped_ids = {s.channel_id for s in plan1.skipped_channels}
        self.assertIn("bad-800mhz", skipped_ids)

        # Quick toggle group 2 off -> only group 0 remains; toggling group 0 off too -> empty active set (NOT all groups!).
        ctrl.toggle_group(2)
        plan_g0 = ctrl.resolve_active_set(book, now_ms=0)
        self.assertEqual([c.name for c in plan_g0.active_channels], ["VHF CALL", "LOCAL RPT"])
        ctrl.toggle_group(0)
        self.assertEqual(ctrl.resolve_active_set(book, now_ms=0).active_channels, ())
        ctrl.toggle_group(0)  # re-enable group 0

        # Add temporary avoid on LOCAL RPT with Balanced preset (10min TTL) -> expires after 10 min
        ctrl.add_temp_avoid(ids[1], now_ms=1000)
        plan_avoided = ctrl.resolve_active_set(book, now_ms=5000)
        self.assertEqual([c.name for c in plan_avoided.active_channels], ["VHF CALL"])
        self.assertEqual(plan_avoided.active_temp_avoid_count, 1)

        plan_expired = ctrl.resolve_active_set(book, now_ms=1000 + 10 * 60 * 1000)
        self.assertEqual([c.name for c in plan_expired.active_channels], ["VHF CALL", "LOCAL RPT"])
        self.assertEqual(plan_expired.active_temp_avoid_count, 0)

        # Switch to Link 3: Favorites (While Scanning temp skip scope)
        ctrl.select_preset("link-3-favorites")
        plan_fav = ctrl.resolve_active_set(book, now_ms=2000)
        self.assertEqual([c.name for c in plan_fav.active_channels], ["VHF CALL", "TOWER"])
        ctrl.add_temp_avoid(ids[2], now_ms=2500)
        self.assertEqual([c.name for c in ctrl.resolve_active_set(book, now_ms=3000).active_channels], ["VHF CALL"])
        self.assertEqual(ctrl.end_scan_session(), 1)
        self.assertEqual([c.name for c in ctrl.resolve_active_set(book, now_ms=4000).active_channels], ["VHF CALL", "TOWER"])

    def test_scan_edge_and_preset_validation_reject_invalid_ranges(self):
        # Cross-band edge (170..230 crosses gap) or unsupported mode must fail.
        with self.assertRaises(ValueError):
            ProgramScanEdge("bad", "Cross Band", 170.0, 230.0)
        with self.assertRaises(ValueError):
            ProgramScanEdge("bad-mode", "DMR", 144.0, 146.0, mode="DMR")
        with self.assertRaises(ValueError):
            QuickGroupPreset("bad-grp", "Bad", groups=(99,))

    @unittest.skipUnless(find_spec("PIL"), "requires Pillow")
    def test_preview_renders_native_320x280_in_both_themes(self):
        book = ChannelBook.from_memory_csv(build_synthetic_memory_csv())
        ctrl = SmartScanController()
        plan = ctrl.resolve_active_set(book)
        for bank in (0, 1):
            img = render_smart_scan_preview(plan, bank=bank)
            self.assertEqual(img.size, FRAME_SIZE)


if __name__ == "__main__":
    unittest.main()
