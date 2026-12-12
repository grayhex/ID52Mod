import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from id52mod.component4 import RESOURCE_BASE
from id52mod.localization import Font, measure
from id52mod.menu_proof import menu_proof


def fixture_font():
    pixels = bytes.fromhex("0ff0")
    space = struct.pack(">BBBBI", 2, 3, 0, 0, 0)
    letter = struct.pack(">BBBBI", 3, 1, 1, 1, RESOURCE_BASE)
    return Font(3, "gray4", ((32, 32, 2), (0x8440, 0x8440, 10))), pixels + space + letter


class LocalizationTests(unittest.TestCase):
    @patch("id52mod.localization.GLYPH_PIXELS", range(2))
    def test_shift_jis_slots_and_advance_including_space(self):
        font, data = fixture_font()
        glyphs, metrics = measure(font, data, "А А")
        self.assertEqual(metrics, {
            "missing_glyphs": [], "advance_px": 8, "shift_jis_bytes_with_nul": 6,
        })
        self.assertEqual((glyphs[0].top, glyphs[0].bottom), (1, 1))
        self.assertIsNone(glyphs[1].raster)
        self.assertEqual(glyphs[0].raster.rows(data), [data[:2]])

    @patch("id52mod.localization.GLYPH_PIXELS", range(2))
    def test_encodable_missing_and_nonencodable_characters(self):
        font, data = fixture_font()
        _, metrics = measure(font, data, "Б")
        self.assertEqual(metrics, {
            "missing_glyphs": ["Б"], "advance_px": None, "shift_jis_bytes_with_nul": 3,
        })
        _, metrics = measure(font, data, "🙂")
        self.assertIsNone(metrics["shift_jis_bytes_with_nul"])
        self.assertIsNone(metrics["advance_px"])

    @patch("id52mod.localization.GLYPH_PIXELS", range(2))
    def test_rejects_bad_glyph_geometry(self):
        font, data = fixture_font()
        invalid = data[:11] + b"\x02" + data[12:]
        with self.assertRaisesRegex(ValueError, "Invalid glyph geometry"):
            font.glyph(invalid, "А")

    @patch("id52mod.localization.GLYPH_PIXELS", range(2))
    def test_menu_distinguishes_storage_from_visual_fit(self):
        font, data = fixture_font()
        config = {
            "font": 0, "title": "А",
            "entries": [{"offset": "0x1", "source": "AB", "translation": "АА"}],
        }
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)
            with patch("id52mod.menu_proof.read_fonts", return_value=("fixture", [font])):
                report = menu_proof(b"\0AB\0", data, config, path / "proof")
                label, = report["entries"]
                self.assertEqual(label["advance_px"], 6)
                self.assertFalse(label["fits_original_byte_span"])
                self.assertTrue(label["fits_preview_width"])
                self.assertEqual(json.loads((path / "proof/report.json").read_text(encoding="utf-8")), report)
                image = (path / "proof/menu.png").read_bytes()
                self.assertEqual(struct.unpack_from(">II", image, 16), (320, 240))
                config["entries"][0]["offset"] = "0x2"
                with self.assertRaisesRegex(ValueError, "Source label does not match"):
                    menu_proof(b"\0AB\0", data, config, path / "bad")
                self.assertFalse((path / "bad").exists())


if __name__ == "__main__":
    unittest.main()
