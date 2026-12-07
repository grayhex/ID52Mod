import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.resources import Raster
from id52mod.ui_artwork import color, rgb565, rgb565_ramp
from id52mod.ui_labels import (
    ISOLATED_LANGUAGE_TABLE_OFFSET,
    ISOLATED_LANGUAGE_TABLE_SIZE,
    ISOLATED_LANGUAGE_TABLE_VA,
    LANGUAGE_OPTION_POINTERS,
    SHARED_LANGUAGE_TABLE_VA,
    SPEECH_LANGUAGE_OPTIONS_POINTER,
    STRING_POOL_OFFSET,
    STRING_POOL_VA,
    LanguageOptionPointerTarget,
    LanguageOptionTableTarget,
    encode_prefixed_ui_string,
)
from id52mod.ui_inventory import THEME_ROLES
from id52mod.ui_patch import (
    Layout,
    THEME_BASE,
    THEME_STRIDE,
    checked_patch,
    create_patch,
)
from id52mod.ui_regression import (
    MIN_ICON_CONTRAST,
    MIN_TEXT_CONTRAST,
    MIN_UI_CONTRAST,
    audit_patch,
    contrast_ratio,
    relative_luminance,
)


def _icon_bytes(width, height, bg_word, fg_word):
    words = [bg_word] * (width * height)
    for y in range(2, height - 2):
        for x in range(2, width - 2):
            words[y * width + x] = fg_word
    return struct.pack(f">{width * height}H", *words)


class UIRegressionTests(unittest.TestCase):
    def setUp(self):
        c1 = bytearray(THEME_BASE + 2 * THEME_STRIDE)
        # Set canvas word (index 2, offset +4) to white for Bank 0 and black for Bank 1.
        struct.pack_into(">H", c1, THEME_BASE + 4, 0xFFFF)
        struct.pack_into(">H", c1, THEME_BASE + THEME_STRIDE + 4, 0x0000)
        # Populate 2 valid 8x8 rasters in component4: opaque (id 0) and color-keyed (id 1).
        c4 = bytearray()
        c4.extend(_icon_bytes(8, 8, 0xFFFF, 0x0000))
        c4.extend(_icon_bytes(8, 8, 0x0000, 0xFFFF))
        c4.extend(struct.pack(">26H", *([0x1111] * 26)))  # id 2: small 2x13 strip A
        c4.extend(struct.pack(">26H", *([0x2222] * 26)))  # id 3: small 2x13 strip B (distinct!)
        c4.extend(_icon_bytes(8, 8, 0xF81F, 0x0000))      # id 4: monochrome 0xF81F color-keyed
        self.base = {"component1": bytes(c1), "component4": bytes(c4)}
        self.rasters = [
            (Raster(0, 8, 8), {}),
            (Raster(128, 8, 8), {}),
            (Raster(256, 2, 13), {}),
            (Raster(308, 2, 13), {}),
            (Raster(360, 8, 8), {}),
        ]
        for mocked in (
            patch("id52mod.ui_patch.read_fonts", return_value=("1.27", [])),
            patch("id52mod.ui_patch.native_images", return_value=self.rasters),
            patch("id52mod.ui_regression.inventory",
                  return_value={"partially_patched_duplicates": [], "theme_pairs": [], "image_inventory": []}),
        ):
            mocked.start()
            self.addCleanup(mocked.stop)

    def test_wcag_contrast_math(self):
        self.assertAlmostEqual(relative_luminance((0, 0, 0)), 0.0, places=5)
        self.assertAlmostEqual(relative_luminance((255, 255, 255)), 1.0, places=5)
        self.assertAlmostEqual(contrast_ratio((0, 0, 0), (255, 255, 255)), 21.0, places=3)
        self.assertAlmostEqual(contrast_ratio((255, 255, 255), (0, 0, 0)), 21.0, places=3)
        self.assertAlmostEqual(contrast_ratio((120, 120, 120), (120, 120, 120)), 1.0, places=5)

    def test_valid_patch_passes_all_regression_gates(self):
        layout = Layout(self.base)
        replacements = [
            ({"kind": "ramp", "theme": 1, "ramp": 0}, rgb565_ramp(color("#f2c46d"), color("#000000"))),
            ({"kind": "palette-color", "theme": 1, "id": "scope.signal"}, struct.pack(">H", rgb565(color("#f5a623")))),
            ({"kind": "palette-color", "theme": 1, "id": "scope.sweep"}, struct.pack(">H", rgb565(color("#60c8e8")))),
            ({"kind": "image", "id": 0, "preserve": []}, _icon_bytes(8, 8, 0xFFFF, 0x03CE)),
            ({"kind": "image", "id": 1, "preserve": [0]}, _icon_bytes(8, 8, 0x0000, 0xFD24)),
        ]
        patch_data = create_patch(layout, replacements)
        report = audit_patch(self.base, patch_data, strict=True)
        self.assertTrue(report["passed"])
        self.assertTrue(all(report["checks"].values()))
        self.assertEqual(report["summary"]["images_audited"], 2)
        self.assertEqual(report["summary"]["ramps_audited"], 1)
        self.assertEqual(report["summary"]["palette_words_audited"], 2)
        self.assertGreaterEqual(report["summary"]["min_icon_contrast"], MIN_ICON_CONTRAST)

    def test_low_contrast_ramp_and_palette_collisions_fail(self):
        layout = Layout(self.base)
        bad_ramp = create_patch(layout, [
            ({"kind": "ramp", "theme": 0, "ramp": 0}, rgb565_ramp(color("#c0c0c0"), color("#ffffff"))),
        ])
        with self.assertRaisesRegex(ValueError, f"< {MIN_TEXT_CONTRAST}"):
            audit_patch(self.base, bad_ramp, strict=True)
        report = audit_patch(self.base, bad_ramp, strict=False)
        self.assertFalse(report["passed"])
        self.assertFalse(report["checks"]["rgb565_contrast"])

        bad_palette = create_patch(layout, [
            ({"kind": "palette-color", "theme": 1, "id": "scope.signal"}, struct.pack(">H", rgb565(color("#222222")))),
        ])
        with self.assertRaisesRegex(ValueError, f"< {MIN_UI_CONTRAST}"):
            audit_patch(self.base, bad_palette, strict=True)

        colliding = create_patch(layout, [
            ({"kind": "palette-color", "theme": 1, "id": "scope.signal"}, struct.pack(">H", rgb565(color("#f5a623")))),
            ({"kind": "palette-color", "theme": 1, "id": "scope.sweep"}, struct.pack(">H", rgb565(color("#f5a623")))),
        ])
        report = audit_patch(self.base, colliding, strict=False)
        self.assertFalse(report["passed"])
        self.assertFalse(report["checks"]["rgb565_contrast"])
        self.assertTrue(any("quantized to the same" in msg for msg in report["failures"]))

    def test_flat_or_low_contrast_icons_and_partial_duplicates_fail(self):
        layout = Layout(self.base)
        flat_icon = create_patch(layout, [
            ({"kind": "image", "id": 0, "preserve": []}, struct.pack(">64H", *([0x1234] * 64))),
        ])
        with self.assertRaisesRegex(ValueError, "flat color"):
            audit_patch(self.base, flat_icon, strict=True)

        washed_out = create_patch(layout, [
            ({"kind": "image", "id": 0, "preserve": []}, _icon_bytes(8, 8, 0xFFFF, 0xDEFB)),
        ])
        with self.assertRaisesRegex(ValueError, "internal contrast"):
            audit_patch(self.base, washed_out, strict=True)

        good_icon = create_patch(layout, [
            ({"kind": "image", "id": 0, "preserve": []}, _icon_bytes(8, 8, 0xFFFF, 0x03CE)),
        ])
        with patch("id52mod.ui_regression.inventory",
                   return_value={"partially_patched_duplicates": [{"ids": [0, 99]}], "theme_pairs": [], "image_inventory": []}):
            report = audit_patch(self.base, good_icon, strict=False)
            self.assertFalse(report["passed"])
            self.assertFalse(report["checks"]["zero_partial_duplicates"])

    def test_half_patched_theme_pairs_collapsed_pairs_and_legibility_buckets(self):
        layout = Layout(self.base)
        # 1. Half-patched theme pair (Bank 0 id 0 patched, Bank 1 id 1 stock) must fail.
        only_day = create_patch(layout, [
            ({"kind": "image", "id": 0, "preserve": []}, _icon_bytes(8, 8, 0xFFFF, 0x03CE)),
        ])
        with patch("id52mod.ui_regression.inventory", return_value={
            "partially_patched_duplicates": [],
            "theme_pairs": [{"role": 28, "image_ids": [0, 1]}],
            "image_inventory": [],
        }):
            report = audit_patch(self.base, only_day, strict=False)
            self.assertFalse(report["passed"])
            self.assertFalse(report["checks"]["zero_half_patched_theme_pairs"])
            self.assertEqual(len(report["summary"]["half_patched_theme_pairs"]), 1)
            self.assertEqual(report["summary"]["half_patched_theme_pairs"][0]["role"], 28)

        # 2. Distinct stock rasters (ids 2 and 3) collapsing to identical patched pixels must fail.
        same_strip = struct.pack(">26H", *([0x3333] * 26))
        collapsed = create_patch(layout, [
            ({"kind": "image", "id": 2, "preserve": []}, same_strip),
            ({"kind": "image", "id": 3, "preserve": []}, same_strip),
        ])
        report = audit_patch(self.base, collapsed, strict=False)
        self.assertFalse(report["passed"])
        self.assertFalse(report["checks"]["zero_collapsed_distinct_pairs"])
        self.assertEqual(report["summary"]["collapsed_distinct_pairs"], [[2, 3]])
        self.assertEqual(report["summary"]["images_skipped_too_small"], 2)
        self.assertEqual(report["summary"]["images_checked"], 0)
        # Explicit allowlist permits a documented collapse.
        allowed_report = audit_patch(self.base, collapsed, strict=True, allowed_collapsed_pairs=[(2, 3)])
        self.assertTrue(allowed_report["passed"])

        # 3. Single-color 0xF81F icon is counted as needs_background_context (not fabricated 3.0).
        keyed_patch = create_patch(layout, [
            ({"kind": "image", "id": 4, "preserve": [0xF81F]}, _icon_bytes(8, 8, 0xF81F, 0x03CE)),
        ])
        with patch("id52mod.ui_regression.inventory", return_value={
            "partially_patched_duplicates": [],
            "theme_pairs": [],
            "image_inventory": [{"id": 4, "theme_bindings": [{"theme": "daylight", "role": 412}]}],
        }):
            keyed_report = audit_patch(self.base, keyed_patch, strict=True)
            self.assertTrue(keyed_report["passed"])
            self.assertEqual(keyed_report["summary"]["images_needs_background_context"], 1)
            self.assertEqual(keyed_report["summary"]["images_checked"], 0)
            self.assertIsNone(keyed_report["summary"]["min_icon_contrast"])

    def test_cli_audit_subcommand_writes_report_and_enforces_exit_code(self):
        layout = Layout(self.base)
        good_patch = create_patch(layout, [
            ({"kind": "ramp", "theme": 1, "ramp": 0}, rgb565_ramp(color("#f2c46d"), color("#000000"))),
        ])
        bad_patch = create_patch(layout, [
            ({"kind": "ramp", "theme": 0, "ramp": 0}, rgb565_ramp(color("#d8d8d8"), color("#ffffff"))),
        ])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            c1, c4 = root / "c1.bin", root / "c4.bin"
            c1.write_bytes(self.base["component1"])
            c4.write_bytes(self.base["component4"])
            good_path = root / "good.json"
            bad_path = root / "bad.json"
            out_path = root / "audit.json"
            good_path.write_text(json.dumps(good_patch), encoding="utf-8")
            bad_path.write_text(json.dumps(bad_patch), encoding="utf-8")

            # Invoke regression_audit directly to exercise the CLI handler with synthetic layout mocks.
            sys.path.insert(0, str(ROOT / "tools"))
            import id52_ui
            from types import SimpleNamespace

            res = id52_ui.regression_audit(
                SimpleNamespace(patch=good_path, out=out_path, allow_failures=False),
                self.base,
            )
            self.assertTrue(res["passed"])
            self.assertTrue(out_path.exists())
            self.assertEqual(json.loads(out_path.read_text(encoding="utf-8"))["passed"], True)

            with self.assertRaises(ValueError):
                id52_ui.regression_audit(
                    SimpleNamespace(patch=bad_path, out=None, allow_failures=False),
                    self.base,
                )
            soft = id52_ui.regression_audit(
                SimpleNamespace(patch=bad_path, out=None, allow_failures=True),
                self.base,
            )
            self.assertFalse(soft["passed"])

    def test_isolated_language_option_table_and_speech_protection(self):
        # Build a synthetic component1 buffer extending past 0x18fe30 with 0xFF slack
        # and stock 0xffe29d70 pointers at SPEECH, Display, and System Language offsets.
        c1 = bytearray(ISOLATED_LANGUAGE_TABLE_OFFSET + ISOLATED_LANGUAGE_TABLE_SIZE)
        c1[ISOLATED_LANGUAGE_TABLE_OFFSET:] = b"\xff" * ISOLATED_LANGUAGE_TABLE_SIZE
        for ptr_off in (
            SPEECH_LANGUAGE_OPTIONS_POINTER,
            LANGUAGE_OPTION_POINTERS["display.language-options"],
            LANGUAGE_OPTION_POINTERS["system.language-options"],
        ):
            struct.pack_into(">I", c1, ptr_off, SHARED_LANGUAGE_TABLE_VA)
        base = {"component1": bytes(c1), "component4": self.base["component4"]}
        layout = Layout(base)

        table_target = LanguageOptionTableTarget()
        encoded_table = table_target.encode({"en": ["English", "Russian"], "ru": ["English", "Русский"]})
        self.assertEqual(len(encoded_table), ISOLATED_LANGUAGE_TABLE_SIZE)
        self.assertEqual(table_target.decode_labels(encoded_table), ["English", "Russian", "English", "Русский"])

        ptr_bytes = LanguageOptionPointerTarget(
            LANGUAGE_OPTION_POINTERS["display.language-options"],
            "Display Language option table pointer",
        ).encode("display-system-en-ru")
        self.assertEqual(ptr_bytes, struct.pack(">I", ISOLATED_LANGUAGE_TABLE_VA))

        patch_data = create_patch(layout, [
            ({"kind": "language-option-table", "id": "display-system-en-ru"}, encoded_table),
            ({"kind": "language-option-pointer", "id": "display.language-options"}, ptr_bytes),
            ({"kind": "language-option-pointer", "id": "system.language-options"}, ptr_bytes),
        ])
        report = audit_patch(base, patch_data, strict=True)
        self.assertTrue(report["passed"])
        self.assertTrue(report["checks"]["clipping_and_labels"])

        # Apply & exact reverse must leave SPEECH Language pointer untouched and round-trip bit-for-bit.
        _, patched, _ = checked_patch(base, patch_data)
        self.assertEqual(
            struct.unpack_from(">I", patched["component1"], SPEECH_LANGUAGE_OPTIONS_POINTER)[0],
            SHARED_LANGUAGE_TABLE_VA,
        )
        self.assertEqual(
            struct.unpack_from(">I", patched["component1"], LANGUAGE_OPTION_POINTERS["display.language-options"])[0],
            ISOLATED_LANGUAGE_TABLE_VA,
        )
        self.assertEqual(
            struct.unpack_from(">I", patched["component1"], LANGUAGE_OPTION_POINTERS["system.language-options"])[0],
            ISOLATED_LANGUAGE_TABLE_VA,
        )
        restored, _, _ = checked_patch(patched, patch_data, reverse=True)
        self.assertEqual(restored["component1"], base["component1"])

        # Dangling language-option-pointer without a valid populated table must be rejected (PR #49 Codex P2).
        with self.assertRaisesRegex(ValueError, "outside table string pool"):
            create_patch(layout, [
                ({"kind": "language-option-pointer", "id": "system.language-options"}, ptr_bytes),
            ])

        # Non-erased flash slack must be rejected by validation.
        non_erased = bytearray(c1)
        non_erased[ISOLATED_LANGUAGE_TABLE_OFFSET] = 0x00
        with self.assertRaisesRegex(ValueError, "not erased 0xFF"):
            create_patch(Layout({"component1": bytes(non_erased), "component4": self.base["component4"]}), [
                ({"kind": "language-option-table", "id": "display-system-en-ru"}, encoded_table),
            ])

        # Corrupting SPEECH Language pointer outside the patch must fail the audit check.
        bad_speech = bytearray(c1)
        struct.pack_into(">I", bad_speech, SPEECH_LANGUAGE_OPTIONS_POINTER, ISOLATED_LANGUAGE_TABLE_VA)
        bad_base = {"component1": bytes(bad_speech), "component4": self.base["component4"]}
        bad_report = audit_patch(bad_base, create_patch(Layout(bad_base), [
            ({"kind": "language-option-table", "id": "display-system-en-ru"}, encoded_table),
        ]), strict=False)
        self.assertFalse(bad_report["passed"])
        self.assertTrue(any("SPEECH Language" in msg for msg in bad_report["failures"]))

    def test_selected_row_coherence_gate(self):
        # Synthetic 38-image layout with Bank 0 strip (id 7), chevron (id 11),
        # Bank 1 strip (id 26), chevron (id 30), and selected SET icon (role 283 -> id 36 / 37).
        c1 = bytearray(THEME_BASE + 2 * THEME_STRIDE)
        struct.pack_into(">H", c1, THEME_BASE + 4, 0xFFFF)
        struct.pack_into(">H", c1, THEME_BASE + THEME_STRIDE + 4, 0x0000)
        # Bind role 283 -> id 36 (Bank 0) and id 37 (Bank 1); other roles default to id 0.
        struct.pack_into(">I", c1, THEME_BASE + THEME_ROLES + 283 * 4, 36)
        struct.pack_into(">I", c1, THEME_BASE + THEME_STRIDE + THEME_ROLES + 283 * 4, 37)

        c4 = bytearray()
        rasters = []
        for idx in range(38):
            off = len(c4)
            if idx in (7, 15, 26, 34):
                w, h = 1, 37
                c4.extend(struct.pack(">37H", *([0x1111 + idx] * 37)))
            elif idx in (11, 12, 30, 31):
                w, h = 10, 37
                c4.extend(_icon_bytes(w, h, 0x1111, 0xFFFF))
            else:
                w, h = 12, 12
                c4.extend(_icon_bytes(w, h, 0x2222, 0xFFFF))
            rasters.append((Raster(off, w, h), {}))
        base = {"component1": bytes(c1), "component4": bytes(c4)}

        teal_word = rgb565(color("#0d7a7a"))
        amber_word = rgb565(color("#ee9e1f"))
        stock_blue_word = rgb565(color("#085dcd"))

        with patch("id52mod.ui_patch.native_images", return_value=rasters):
            layout = Layout(base)
            # 1. Coherent full-height teal strip + matching Ramp 12 + matching selected icon & chevron PASSES.
            good_patch = create_patch(layout, [
                ({"kind": "ramp", "theme": 0, "ramp": 12}, rgb565_ramp(color("#ffffff"), color("#0d7a7a"))),
                ({"kind": "image", "id": 7, "preserve": []}, struct.pack(">37H", *([teal_word] * 37))),
                ({"kind": "image", "id": 11, "preserve": []}, _icon_bytes(10, 37, teal_word, 0xFFFF)),
                ({"kind": "image", "id": 36, "preserve": []}, _icon_bytes(12, 12, teal_word, 0xFFFF)),
            ])
            good_report = audit_patch(base, good_patch, strict=True)
            self.assertTrue(good_report["passed"])
            self.assertTrue(good_report["checks"]["selected_row_coherence"])

            # 2. Half-height split strip (Beta 1 bug) FAILS selected_row_coherence.
            split_strip = struct.pack(">37H", *([rgb565(color("#161b22"))] * 18 + [amber_word] * 19))
            split_patch = create_patch(layout, [
                ({"kind": "image", "id": 26, "preserve": []}, split_strip),
            ])
            split_report = audit_patch(base, split_patch, strict=False)
            self.assertFalse(split_report["passed"])
            self.assertFalse(split_report["checks"]["selected_row_coherence"])
            self.assertTrue(any("abrupt vertical jump" in msg for msg in split_report["failures"]))

            # 3. Residual stock royal-blue box on selected SET icon FAILS selected_row_coherence.
            blue_box_patch = create_patch(layout, [
                ({"kind": "ramp", "theme": 1, "ramp": 12}, rgb565_ramp(color("#0e1012"), color("#ee9e1f"))),
                ({"kind": "image", "id": 26, "preserve": []}, struct.pack(">37H", *([amber_word] * 37))),
                ({"kind": "image", "id": 37, "preserve": []}, _icon_bytes(12, 12, stock_blue_word, 0xFFFF)),
            ])
            blue_report = audit_patch(base, blue_box_patch, strict=False)
            self.assertFalse(blue_report["passed"])
            self.assertFalse(blue_report["checks"]["selected_row_coherence"])
            self.assertTrue(any("mismatches strip" in msg for msg in blue_report["failures"]))

    def test_relocated_string_pool_and_pointer_invariants(self):
        c1 = bytearray(STRING_POOL_OFFSET + 64)
        c1[STRING_POOL_OFFSET:] = b"\xff" * 64
        stock_target = 0x525B7
        ptr_off = 0x20000
        struct.pack_into(">I", c1, ptr_off, 0xFFE00000 + stock_target)
        base = {"component1": bytes(c1), "component4": self.base["component4"]}
        layout = Layout(base)

        entry = encode_prefixed_ui_string("Настройки", "test", prefix=0x04)
        pool_blob = entry.ljust(32, b"\xff")

        # 1. Valid pool + pointer passes create_patch, checked_patch, reverse, and audit_patch.
        patch_data = create_patch(layout, [
            ({"kind": "string-pool", "id": "ru-ui-strings", "size": len(pool_blob)}, pool_blob),
            ({"kind": "string-pointer", "offset": ptr_off, "expected_target": stock_target},
             struct.pack(">I", STRING_POOL_VA)),
        ])
        report = audit_patch(base, patch_data, strict=True)
        self.assertTrue(report["passed"])
        _, mod, _ = checked_patch(base, patch_data)
        self.assertEqual(struct.unpack_from(">I", mod["component1"], ptr_off)[0], STRING_POOL_VA)
        restored, _, _ = checked_patch(mod, patch_data, reverse=True)
        self.assertEqual(restored["component1"], base["component1"])

        # 2. Dangling string-pointer without populated pool is rejected.
        with self.assertRaisesRegex(ValueError, "empty or unterminated"):
            create_patch(layout, [
                ({"kind": "string-pointer", "offset": ptr_off, "expected_target": stock_target},
                 struct.pack(">I", STRING_POOL_VA)),
            ])

        # 3. Protected SPEECH Language pointer (0x2bdac) and shared speech strings are forbidden.
        with self.assertRaisesRegex(ValueError, "protected"):
            layout.resolve({"kind": "string-pointer", "offset": SPEECH_LANGUAGE_OPTIONS_POINTER, "expected_target": 0x525B7})
        with self.assertRaisesRegex(ValueError, "SPEECH Language"):
            layout.resolve({"kind": "string-pointer", "offset": ptr_off, "expected_target": 0x55B18})

        # 4. Over-wide relocated string-pointer label (> 240 px in Font 3) fails clipping_and_labels (PR #51 Codex P2).
        c1_wide = bytearray(STRING_POOL_OFFSET + 128)
        c1_wide[STRING_POOL_OFFSET:] = b"\xff" * 128
        struct.pack_into(">I", c1_wide, ptr_off, 0xFFE00000 + stock_target)
        wide_base = {"component1": bytes(c1_wide), "component4": self.base["component4"]}
        wide_entry = encode_prefixed_ui_string("А" * 30, "wide-test", prefix=0x04)
        wide_pool = wide_entry.ljust(96, b"\xff")

        class _FakeGlyph:
            advance = 10

        class _FakeFont:
            def glyph(self, _data, ch):
                return _FakeGlyph()

        wide_patch = create_patch(Layout(wide_base), [
            ({"kind": "string-pool", "id": "ru-ui-strings", "size": len(wide_pool)}, wide_pool),
            ({"kind": "string-pointer", "offset": ptr_off, "expected_target": stock_target},
             struct.pack(">I", STRING_POOL_VA)),
        ])
        with patch("id52mod.ui_patch.read_fonts", return_value=("1.27", [_FakeFont()] * 5)):
            wide_report = audit_patch(wide_base, wide_patch, strict=False)
            self.assertFalse(wide_report["passed"])
            self.assertFalse(wide_report["checks"]["clipping_and_labels"])
            self.assertEqual(wide_report["summary"]["labels_audited"], 1)
            self.assertEqual(wide_report["summary"]["max_label_advance_px_font3"], 300)
            self.assertTrue(any("width 300 px > 240 px" in msg for msg in wide_report["failures"]))
            # Short string passes and records advance measurement.
            ok_report = audit_patch(base, patch_data, strict=True)
            self.assertTrue(ok_report["passed"])
            self.assertEqual(ok_report["summary"]["labels_audited"], 1)
            self.assertEqual(ok_report["summary"]["max_label_advance_px_font3"], 90)


if __name__ == "__main__":
    unittest.main()
