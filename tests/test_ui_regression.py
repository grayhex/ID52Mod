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
from id52mod.ui_patch import Layout, THEME_BASE, THEME_STRIDE, create_patch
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
        self.base = {"component1": bytes(c1), "component4": bytes(c4)}
        self.rasters = [
            (Raster(0, 8, 8), {}),
            (Raster(128, 8, 8), {}),
        ]
        for mocked in (
            patch("id52mod.ui_patch.read_fonts", return_value=("1.27", [])),
            patch("id52mod.ui_patch.native_images", return_value=self.rasters),
            patch("id52mod.ui_regression.inventory",
                  return_value={"partially_patched_duplicates": []}),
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
                   return_value={"partially_patched_duplicates": [{"ids": [0, 99]}]}):
            report = audit_patch(self.base, good_icon, strict=False)
            self.assertFalse(report["passed"])
            self.assertFalse(report["checks"]["zero_partial_duplicates"])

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


if __name__ == "__main__":
    unittest.main()
