from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.radio_profiles import (
    FRAME_SIZE,
    PRESET_PROFILES,
    PROTECTED_SETTINGS,
    RadioProfile,
    apply_profile,
    default_radio_state,
    render_profile_preview,
    rollback_profile,
    validate_profile,
)


class RadioProfilesTests(unittest.TestCase):
    def test_all_five_named_presets_validate_and_preserve_protected_fields(self):
        self.assertEqual(set(PRESET_PROFILES), {"Everyday", "Airband", "Travel", "Outdoor", "D-STAR"})
        base = default_radio_state()
        for name, profile in PRESET_PROFILES.items():
            validate_profile(profile)
            tx = apply_profile(base, profile)
            # Determinism: applying twice yields identical state & changes.
            tx2 = apply_profile(base, profile)
            self.assertEqual(tx.after_state, tx2.after_state)
            self.assertEqual(tx.changes, tx2.changes)
            # Protected TX, calibration, and memories are never modified.
            self.assertEqual(tx.after_state["tx_power"], base["tx_power"])
            self.assertEqual(tx.after_state["repeater_tone"], base["repeater_tone"])
            self.assertEqual(tx.after_state["rf_calibration"], base["rf_calibration"])
            self.assertEqual(tx.after_state["memories"], base["memories"])
            # Exact rollback restores baseline identically.
            restored = rollback_profile(tx.after_state, tx)
            self.assertEqual(restored, base)

    def test_protected_and_unsupported_settings_and_invalid_values_are_rejected(self):
        for forbidden in PROTECTED_SETTINGS:
            with self.assertRaisesRegex(ValueError, "Protected TX"):
                validate_profile(RadioProfile("Bad", "bad", {forbidden: "LOW"}))
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            validate_profile(RadioProfile("Unknown", "bad", {"mystery_reg": "1"}))
        with self.assertRaisesRegex(ValueError, "Invalid value"):
            validate_profile(RadioProfile("BadVal", "bad", {"background_color": "NeonPink"}))

    def test_chained_profile_switches_roll_back_cleanly(self):
        base = default_radio_state()
        original_copy = deepcopy(base)
        tx_air = apply_profile(base, PRESET_PROFILES["Airband"])
        self.assertEqual(tx_air.after_state["power_save"], "OFF")
        self.assertEqual(tx_air.after_state["scan_pause_timer"], "2sec")

        tx_out = apply_profile(tx_air.after_state, PRESET_PROFILES["Outdoor"])
        self.assertEqual(tx_out.after_state["background_color"], "White")
        self.assertEqual(tx_out.after_state["contrast"], "Dark")

        back_to_air = rollback_profile(tx_out.after_state, tx_out)
        self.assertEqual(back_to_air, tx_air.after_state)
        back_to_base = rollback_profile(back_to_air, tx_air)
        self.assertEqual(back_to_base, original_copy)

    @unittest.skipUnless(find_spec("PIL"), "requires Pillow")
    def test_preview_renders_native_320x280_for_day_and_night_presets(self):
        base = default_radio_state()
        for preset in ("Outdoor", "Airband", "D-STAR"):
            tx = apply_profile(base, PRESET_PROFILES[preset])
            img = render_profile_preview(tx, language="ru")
            self.assertEqual(img.size, FRAME_SIZE)


if __name__ == "__main__":
    unittest.main()
