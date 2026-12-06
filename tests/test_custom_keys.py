from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.custom_keys import (
    DEFAULT_KEY_MAP,
    FRAME_SIZE,
    KeyEventDispatcher,
    PROTECTED_KEYS,
    render_custom_keys_preview,
    validate_key_bindings,
)


class CustomKeysTests(unittest.TestCase):
    def test_protected_keys_and_tx_actions_are_strictly_rejected(self):
        for key in PROTECTED_KEYS:
            with self.assertRaisesRegex(ValueError, "Critical/safety key"):
                validate_key_bindings({(key, "short"): "brightness"})
        for bad_action in ("tx_power", "ptt", "dtmf_tx", "voice_tx"):
            with self.assertRaisesRegex(ValueError, "not permitted"):
                validate_key_bindings({("MIC_A", "short"): bad_action})

    def test_short_long_repeat_cancellation_and_stock_default_behavior(self):
        disp = KeyEventDispatcher(DEFAULT_KEY_MAP)

        # Short press (<1000 ms) vs Long press (>=1000 ms)
        r_short = disp.dispatch("MIC_A", 200, screen="single-vfo")
        self.assertEqual(r_short.outcome, "dispatched")
        self.assertEqual(r_short.action_id, "brightness")

        r_long = disp.dispatch("MIC_A", 1100, screen="single-vfo")
        self.assertEqual(r_long.outcome, "dispatched")
        self.assertEqual(r_long.action_id, "scope")

        # Non-repeatable action (scope) does NOT repeat even on long hold >= 1200 ms.
        r_hold = disp.dispatch("MIC_A", 2000, screen="single-vfo")
        self.assertEqual(r_hold.outcome, "dispatched")
        self.assertEqual(r_hold.repeat_count, 0)

        # Repeatable action (brightness on long press) repeats deterministically.
        rep_disp = KeyEventDispatcher({("MIC_A", "long"): "brightness"})
        r_rep = rep_disp.dispatch("MIC_A", 1700, screen="single-vfo")
        self.assertEqual(r_rep.outcome, "repeated")
        self.assertEqual(r_rep.repeat_count, 3)

        # Cancellation suppresses dispatch.
        r_cancel = disp.dispatch("MIC_A", 300, cancelled=True)
        self.assertEqual(r_cancel.outcome, "cancelled")

        # Unmapped key falls back cleanly to stock default.
        r_stock = disp.dispatch("BT_RWD", 200)
        self.assertEqual(r_stock.outcome, "stock-default")

    def test_key_lock_ptt_inhibit_and_screen_specific_availability(self):
        disp = KeyEventDispatcher(DEFAULT_KEY_MAP)

        # Key Lock blocks custom shortcuts while preserving LOCK long-press, PTT, and No-SQL/No-VOL rules.
        self.assertEqual(disp.dispatch("MIC_A", 200, key_locked=True, lock_mode="Normal").outcome, "blocked-lock")
        self.assertEqual(disp.dispatch("LOCK", 1100, key_locked=True, lock_mode="ALL").outcome, "preserved-critical")
        self.assertEqual(disp.dispatch("PTT", 200, key_locked=True, lock_mode="Normal").outcome, "preserved-critical")
        self.assertEqual(disp.dispatch("SQL", 200, key_locked=True, lock_mode="No SQL").outcome, "preserved-critical")
        self.assertEqual(disp.dispatch("VOL", 200, key_locked=True, lock_mode="No VOL").outcome, "preserved-critical")

        # Active PTT blocks custom UI actions.
        self.assertEqual(disp.dispatch("MIC_B", 1100, ptt_active=True).outcome, "blocked-tx")

        # Screen-specific availability: Band Scope unavailable on FM Radio screen.
        r_screen = disp.dispatch("MIC_A", 1100, screen="fm-radio")
        self.assertEqual(r_screen.outcome, "blocked-screen")

        # Stock .icf persistence flag distinguishes external stock slots vs front-panel slots.
        self.assertTrue(disp.bindings[("MIC_A", "short")].persisted_in_stock_icf)
        front = KeyEventDispatcher({("QUICK_LONG", "long"): "last_recording"})
        self.assertFalse(front.bindings[("QUICK_LONG", "long")].persisted_in_stock_icf)

    @unittest.skipUnless(find_spec("PIL"), "requires Pillow")
    def test_preview_renders_native_320x280_for_both_themes(self):
        disp = KeyEventDispatcher(DEFAULT_KEY_MAP)
        for bank in (0, 1):
            img = render_custom_keys_preview(disp, bank=bank, language="ru", key_locked=(bank == 0))
            self.assertEqual(img.size, FRAME_SIZE)


if __name__ == "__main__":
    unittest.main()
