from copy import deepcopy
from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from id52mod.resources import Raster
from id52mod.ui_artwork import compile_artwork, pack_grayscale, rgb565, rgb565_ramp, waterfall_palette
from id52mod.ui_patch import Layout, Target, checked_patch, create_patch, fingerprints


class PatchTests(unittest.TestCase):
    def setUp(self):
        self.base = {"component1": bytes(128), "component4": bytes.fromhex("fffe 0000 1234 5678 ffff")}
        self.selector = {"kind": "image", "id": 0, "preserve": [0]}
        self.after = bytes.fromhex("0000 f800")
        self.target = Raster(2, 2, 1)
        self.revisions = patch("id52mod.ui_patch.read_fonts", side_effect=self.verify)
        self.images = patch("id52mod.ui_patch.native_images", return_value=[(self.target, {})])
        self.addCleanup(self.revisions.stop)
        self.addCleanup(self.images.stop)
        self.revisions.start()
        self.images.start()

    def verify(self, c1, c4):
        if (c1, c4) != (self.base["component1"], self.base["component4"]):
            raise ValueError("unverified fixture")
        return "1.27", []

    def make_patch(self):
        return create_patch(Layout(self.base), [(self.selector, self.after)])

    def test_roundtrip_leaves_all_other_bytes_and_components_intact(self):
        patch_data = self.make_patch()
        original, modified, targets = checked_patch(self.base, patch_data)
        self.assertEqual(original, self.base)
        self.assertEqual(modified["component1"], original["component1"])
        self.assertEqual(modified["component4"], bytes.fromhex("fffe 0000 f800 5678 ffff"))
        self.assertEqual(targets[0].audit(), {"component": "component4", "offset": 2, "size": 4})
        restored, _, _ = checked_patch(modified, patch_data, reverse=True)
        self.assertEqual(restored, original)

    def test_wrong_input_corrupt_payload_and_overlaps_are_rejected(self):
        patch_data = self.make_patch()
        different = self.base | {"component1": b"x" + self.base["component1"][1:]}
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            checked_patch(different, patch_data)
        bad = deepcopy(patch_data)
        bad["edits"][0]["before"] = "%%%%"
        with self.assertRaisesRegex(ValueError, "base64"):
            checked_patch(self.base, bad)
        bad = deepcopy(patch_data)
        bad["edits"].append(bad["edits"][0])
        with self.assertRaisesRegex(ValueError, "overlapping"):
            checked_patch(self.base, bad)

    def test_forged_forward_and_reverse_ranges_are_rejected(self):
        patch_data = self.make_patch()
        forged = deepcopy(patch_data)
        forged["edits"][0]["offset"] = 4
        forged["edits"][0]["before"] = "EjRWeA=="  # The actual original bytes at offset 4.
        bad_input = self.base | {"component4": bytes.fromhex("fffe 0000 0000 f800 ffff")}
        forged["modified_sha256"] = fingerprints(bad_input)
        with self.assertRaisesRegex(ValueError, "verified UI selector"):
            checked_patch(self.base, forged)
        with self.assertRaisesRegex(ValueError, "verified UI selector"):
            checked_patch(bad_input, forged, reverse=True)

    def test_keys_cannot_be_removed_or_introduced(self):
        for after in [bytes.fromhex("ffff 1234"), bytes.fromhex("0000 0000")]:
            with self.subTest(after=after):
                with self.assertRaisesRegex(ValueError, "color-key mask"):
                    create_patch(Layout(self.base), [(self.selector, after)])

    def test_label_roundtrip_leaves_pointer_and_neighboring_bytes(self):
        before = bytearray(self.base["component1"])
        struct.pack_into(">I", before, 0, 0xFFE00010)
        before[16:25] = "表示言語".encode("shift_jis") + b"\0"
        self.base["component1"] = bytes(before)
        selector = {"kind": "label", "id": "test.label"}
        with patch("id52mod.ui_labels.LABEL_POINTERS", {"test.label": 0}):
            layout = Layout(self.base)
            target = layout.resolve(selector)
            patch_data = create_patch(layout, [(selector, target.encode("Фон"))])
            _, modified, _ = checked_patch(self.base, patch_data)
            self.assertEqual(modified["component1"][:16], before[:16])
            self.assertEqual(modified["component1"][25:], before[25:])
            self.assertEqual(checked_patch(modified, patch_data, reverse=True)[0], self.base)
            with self.assertRaisesRegex(ValueError, "Unknown Japanese"):
                layout.resolve({"kind": "label", "id": "speech.language"})

    def test_label_preserves_leading_set_icon_prefix_byte(self):
        before = bytearray(self.base["component1"])
        struct.pack_into(">I", before, 0, 0xFFE00010)
        raw = b"\x0b" + "ディスプレイ設定".encode("shift_jis") + b"\0"
        before[16:16 + len(raw)] = raw
        self.base["component1"] = bytes(before)
        selector = {"kind": "label", "id": "set.display.item"}
        with patch("id52mod.ui_labels.LABEL_POINTERS", {"set.display.item": 0}):
            layout = Layout(self.base)
            target = layout.resolve(selector)
            self.assertEqual(target.offset, 17)
            self.assertEqual(target.size, len(raw) - 1)
            patch_data = create_patch(layout, [(selector, target.encode("Дисплей"))])
            _, modified, _ = checked_patch(self.base, patch_data)
            self.assertEqual(modified["component1"][16], 0x0B)
            self.assertEqual(checked_patch(modified, patch_data, reverse=True)[0], self.base)

    def test_ramp_range_excludes_data_after_color_ramps(self):
        layout = Layout(self.base)
        self.assertEqual(layout.resolve({"kind": "ramp", "theme": 1, "ramp": 34}).offset, 0x427F6)
        with self.assertRaisesRegex(ValueError, "Text ramp"):
            layout.resolve({"kind": "ramp", "theme": 1, "ramp": 35})

    def test_scope_colors_and_waterfall_are_independent_reversible_ranges(self):
        self.base["component1"] = bytes(0x43000)
        layout = Layout(self.base)
        selector = {"kind": "palette-color", "theme": 1, "id": "scope.signal"}
        waterfall = {"kind": "waterfall", "bank": 1}
        recipe = {"edits": [
            {"selector": selector, "color": "#ff0000"},
            {"selector": waterfall, "stops": [[0, "#000000"], [255, "#ffffff"]]},
        ]}
        patch_data = create_patch(layout, compile_artwork(layout, recipe, Path(".")))
        _, modified, _ = checked_patch(self.base, patch_data)
        component = modified["component1"]
        self.assertEqual(component[0x4235F:0x42363], bytes.fromhex("00 f800 00"))
        self.assertEqual(component[0x156F0:0x156F4], bytes(4))
        self.assertEqual(component[0x158F0:0x158F4], bytes.fromhex("ffff 0000"))
        self.assertEqual(checked_patch(modified, patch_data, reverse=True)[0], self.base)
        with self.assertRaisesRegex(ValueError, "Unknown verified UI palette color"):
            layout.resolve(selector | {"id": "scope.unknown"})
        with self.assertRaisesRegex(ValueError, "Waterfall palette bank"):
            layout.resolve(waterfall | {"bank": 2})

    def test_ui05_scope_sweep_and_border_palette_words(self):
        self.base["component1"] = bytes(0x43000)
        layout = Layout(self.base)
        recipe = {"edits": [
            {"selector": {"kind": "palette-color", "theme": 0, "id": "scope.sweep"}, "color": "#d96b1f"},
            {"selector": {"kind": "palette-color", "theme": 1, "id": "scope.border"}, "color": "#f5a623"},
        ]}
        patch_data = create_patch(layout, compile_artwork(layout, recipe, Path(".")))
        _, modified, targets = checked_patch(self.base, patch_data)
        self.assertEqual(targets[0].offset, 0x417A6)
        self.assertEqual(targets[1].offset, 0x423A8)
        self.assertEqual(checked_patch(modified, patch_data, reverse=True)[0], self.base)


class ArtworkTests(unittest.TestCase):
    def test_rgb565_and_ramp_endianness(self):
        self.assertEqual(rgb565((255, 0, 0)), 0xF800)
        self.assertEqual(rgb565((0, 255, 0)), 0x07E0)
        self.assertEqual(rgb565((0, 0, 255)), 0x001F)
        colors = struct.unpack(">16H", rgb565_ramp((255, 0, 0), (0, 0, 255)))
        self.assertEqual((colors[0], colors[-1]), (0xF800, 0x001F))

    def test_waterfall_ramp_interpolates_each_span_in_big_endian_order(self):
        stops = [[0, "#ff0000"], [2, "#00ff00"], [4, "#0000ff"]]
        self.assertEqual(waterfall_palette(stops, 5), bytes.fromhex("f800 8400 07e0 0410 001f"))
        for invalid in ([[1, "#000000"], [4, "#ffffff"]],
                        [[0, "#000000"], [0, "#ffffff"], [4, "#ffffff"]],
                        [[0, "#000000"], [3, "#ffffff"]],
                        [[0, "#000000"], [4, "white"]]):
            with self.subTest(stops=invalid), self.assertRaises(ValueError):
                waterfall_palette(invalid, 5)

    def test_grayscale_import_preserves_partial_byte_in_each_row(self):
        raster = Raster(0, 3, 2, "gray4")
        before = bytes.fromhex("777a 777b")
        packed = pack_grayscale([0, 136, 255, 255, 0, 0], raster, before)
        self.assertEqual(packed, bytes.fromhex("08fa f00b"))
        target = Target("component4", raster, "Toy glyph")
        target.validate_bytes(before, packed)
        with self.assertRaisesRegex(ValueError, "padding"):
            target.validate_bytes(before, bytes.fromhex("08f0 f00b"))

    def test_two_bit_rows_keep_low_padding_bits(self):
        raster = Raster(0, 5, 1, "gray2")
        before = bytes.fromhex("55 3e")
        self.assertEqual(pack_grayscale([0, 85, 170, 255, 255], raster, before),
                         bytes.fromhex("1b fe"))


if __name__ == "__main__":
    unittest.main()
