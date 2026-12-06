from importlib.util import find_spec
from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.quick_menu_pro import (
    DEFAULT_PRO_ORDER,
    DISALLOWED_TX_ACTIONS,
    FRAME_SIZE,
    QM_RECORD_STRIDE,
    QuickMenuNavigator,
    RadioContext,
    extract_quick_menu_records,
    render_quick_menu_preview,
    resolve_quick_menu,
    validate_custom_order,
)


class QuickMenuProTests(unittest.TestCase):
    def test_custom_order_preserves_sequence_and_rejects_tx_or_duplicates(self):
        order = ("voltage", "band_scope", "backlight", "gps_position")
        resolved = resolve_quick_menu(order, RadioContext(mode="vfo"))
        self.assertFalse(resolved.used_fallback)
        self.assertEqual([item.action_id for item in resolved.visible], list(order))
        self.assertEqual(resolved.skipped, ())

        for bad in DISALLOWED_TX_ACTIONS:
            with self.assertRaisesRegex(ValueError, "Transmit/RF"):
                validate_custom_order([bad])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            validate_custom_order(["backlight", "backlight"])
        with self.assertRaisesRegex(ValueError, "Unknown"):
            validate_custom_order(["nonexistent_action"])

    def test_context_filtering_hides_unavailable_actions_and_updates_rec_label(self):
        ctx = RadioContext(mode="vfo", sd_present=False, gps_enabled=False, scanning=False)
        resolved = resolve_quick_menu(DEFAULT_PRO_ORDER, ctx)
        self.assertFalse(resolved.used_fallback)
        visible_ids = [item.action_id for item in resolved.visible]
        self.assertEqual(visible_ids, ["backlight", "band_scope", "voltage", "att"])
        skipped_map = {s.action_id: s.reason for s in resolved.skipped}
        self.assertIn("microSD", skipped_map["voice_rec"])
        self.assertIn("microSD", skipped_map["voice_player"])
        self.assertIn("GPS", skipped_map["gps_position"])
        self.assertIn("vfo", skipped_map["scan_skip"])
        self.assertIn("Memory or active Scan", skipped_map["temp_skip"])

        rec_ctx = RadioContext(mode="memory", sd_present=True, recording=True)
        rec_resolved = resolve_quick_menu(("voice_rec", "scan_skip"), rec_ctx)
        self.assertEqual(rec_resolved.visible[0].title_en, "<<REC Stop>>")
        self.assertEqual(rec_resolved.visible[0].stock_offset, 0x1C810)
        self.assertEqual(rec_resolved.visible[1].action_id, "scan_skip")

    def test_fallback_to_stock_when_empty_or_all_items_unavailable(self):
        empty = resolve_quick_menu([], RadioContext(mode="scope"))
        self.assertTrue(empty.used_fallback)
        self.assertEqual([item.action_id for item in empty.visible],
                         ["scope_mode", "band_scope", "voltage", "att"])

        # All custom items require GPS or SD, both absent in FM radio mode -> fallback!
        unavailable = resolve_quick_menu(
            ("gps_position", "voice_rec", "scan_skip"),
            RadioContext(mode="fm-radio", gps_enabled=False, sd_present=False),
        )
        self.assertTrue(unavailable.used_fallback)
        self.assertEqual(len(unavailable.skipped), 3)
        self.assertEqual([item.action_id for item in unavailable.visible],
                         ["backlight", "voltage", "fm_radio"])

    def test_navigator_wraps_dispatches_and_cancels(self):
        resolved = resolve_quick_menu(("backlight", "band_scope", "voltage"), RadioContext(mode="vfo"))
        nav = QuickMenuNavigator(resolved)
        self.assertEqual(nav.current().action_id, "backlight")
        nav.move(-1)
        self.assertEqual(nav.current().action_id, "voltage")
        nav.move(1)
        self.assertEqual(nav.current().action_id, "backlight")
        result = nav.select()
        self.assertEqual(result["dispatched"], "backlight")
        self.assertFalse(nav.is_open)
        with self.assertRaisesRegex(ValueError, "No selectable"):
            nav.select()

    def test_extract_quick_menu_records_decodes_synthetic_60_byte_record(self):
        c1 = bytearray(0x60000)
        en_off, jp_off = 0x52819, 0x52824
        c1[en_off:en_off + 11] = b"Band Scope\x00"
        jp_bytes = "バンドスコープ".encode("shift_jis") + b"\x00"
        c1[jp_off:jp_off + len(jp_bytes)] = jp_bytes
        rec_off = 0x1C5F4
        struct.pack_into(">4I", c1, rec_off, 0xF8000000, 0x0003F756, 0x0003F7FC, 0x80000000)
        struct.pack_into(">2I", c1, rec_off + 0x10, 0xFFE00000 + en_off, 0xFFE00000 + jp_off)
        struct.pack_into(">5I", c1, rec_off + 0x24, 0xFFE95237, 0, 0xFFE92BB0, 0xFFE94498, 0xFFE9527B)
        records = extract_quick_menu_records(bytes(c1), rec_off, rec_off + QM_RECORD_STRIDE)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].title_en, "Band Scope")
        self.assertEqual(records[0].title_jp, "バンドスコープ")
        self.assertEqual(records[0].visibility_mask, 0xF8000000)
        self.assertEqual(records[0].handlers[0], 0xFFE95237)

    @unittest.skipUnless(find_spec("PIL"), "requires Pillow")
    def test_preview_renders_native_320x280_for_both_themes_and_languages(self):
        for bank in (0, 1):
            for lang in ("en", "ru"):
                resolved = resolve_quick_menu(DEFAULT_PRO_ORDER, RadioContext(mode="memory", language=lang))
                img = render_quick_menu_preview(resolved, bank=bank, selected_index=1)
                self.assertEqual(img.size, FRAME_SIZE)
                self.assertEqual(img.getpixel((0, 0)), (164, 165, 164) if bank == 0 else (57, 60, 57))

        # Selecting items beyond the 7-row viewport (e.g. indices 7 and 8 of 9) must scroll
        # the preview window rather than clamping the highlight to row 6.
        resolved = resolve_quick_menu(DEFAULT_PRO_ORDER, RadioContext(mode="memory", language="en"))
        self.assertGreater(len(resolved.visible), 7)
        img6 = render_quick_menu_preview(resolved, bank=1, selected_index=6)
        img7 = render_quick_menu_preview(resolved, bank=1, selected_index=7)
        img8 = render_quick_menu_preview(resolved, bank=1, selected_index=8)
        self.assertNotEqual(img6.tobytes(), img7.tobytes())
        self.assertNotEqual(img7.tobytes(), img8.tobytes())


if __name__ == "__main__":
    unittest.main()
