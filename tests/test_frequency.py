from contextlib import ExitStack
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from id52mod import frequency
from id52mod.resources import Raster
from id52mod.ui_patch import Layout


class FrequencyBankTests(unittest.TestCase):
    def setUp(self):
        self.banks = ((800, 400, 496), (1000, 496, 592), (32, 592, 688), (1200, 688, 784))
        self.component1 = bytearray(frequency.FREQUENCY_DIRECTORY + 32)
        self.component4 = bytearray(2100)
        for size, (descriptor, start, _) in enumerate(self.banks):
            frequency.FREQUENCY_RECORD.pack_into(
                self.component1, frequency.FREQUENCY_DIRECTORY + 8 * size,
                5, 1, 0, frequency.RESOURCE_BASE + descriptor,
            )
            for slot in range(16):
                values = (3, 1, 1, 3, frequency.RESOURCE_BASE + start + slot * 6)
                frequency.GLYPH_RECORD.pack_into(self.component4, descriptor + slot * 8, *values)
                if size == 3 and slot < 10:
                    frequency.GLYPH_RECORD.pack_into(self.component4, 2000 + slot * 8, *values)
        overrides = ExitStack()
        self.addCleanup(overrides.close)
        overrides.enter_context(patch.multiple(frequency, BANKS=self.banks, FONT5_DIGITS=2000,
                                               GLYPH_TABLE=range(800, 2080, 8)))

    def test_frequency_selector_keeps_the_small_bank_and_verified_alias_bounds(self):
        components = {"component1": self.component1, "component4": self.component4}
        with patch("id52mod.ui_patch.read_fonts", return_value=("1.27", [])):
            layout = Layout(components)
        selector = {"kind": "frequency-glyph", "size": 2, "character": "."}
        self.assertEqual(layout.resolve(selector).raster, Raster(652, 3, 3, "gray4"))
        self.assertEqual(layout.resolve(selector | {"size": 3, "character": "0"}).raster.offset, 688)
        with self.assertRaisesRegex(ValueError, "digit or decimal"):
            layout.resolve(selector | {"character": "A"})

    def test_rejects_unexpected_alias_and_boundary_change(self):
        self.component4[2001] = 2
        with self.assertRaisesRegex(ValueError, "font 5 alias"):
            frequency.read_frequency_glyphs(self.component1, self.component4)
        self.component4[2001] = 1
        struct.pack_into(">I", self.component4, 1804, frequency.RESOURCE_BASE + 688)
        with self.assertRaisesRegex(ValueError, "Unexpected frequency glyph aliases"):
            frequency.read_frequency_glyphs(self.component1, self.component4)
        self.component4[1804:1808] = b"\0" * 4
        struct.pack_into(">I", self.component4, 44, frequency.RESOURCE_BASE + 599)
        with self.assertRaisesRegex(ValueError, "Unexpected frequency glyph geometry"):
            frequency.read_frequency_glyphs(self.component1, self.component4)
