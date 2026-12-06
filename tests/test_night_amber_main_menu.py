from hashlib import sha256
from importlib.util import find_spec
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/night-amber"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(EXAMPLE))

from id52mod.resources import Raster
from id52mod.ui_artwork import import_png
from id52mod.ui_patch import Target


class ManifestTests(unittest.TestCase):
    def test_verified_ranges_and_pinned_assets(self):
        directory = EXAMPLE / "main-menu"
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["rasterization"]["color_keys"], [])
        self.assertEqual(manifest["role_order"], [
            "icon_normal", "icon_selected", "english_normal", "english_selected",
            "japanese_normal", "japanese_selected",
        ])
        self.assertEqual(len(manifest["concepts"]), 10)
        for bank, first_id in enumerate((327, 715)):
            mapped = [image_id for concept in manifest["concepts"] for image_id in concept["ids"][bank]]
            self.assertEqual(sorted(mapped), list(range(first_id, first_id + 60)))
            for index, concept in enumerate(manifest["concepts"]):
                starts = (40, 50, 0, 10, 20, 30)
                self.assertEqual(concept["ids"][bank], [first_id + start + index for start in starts])
        for concept in manifest["concepts"]:
            icon = concept["icon"]
            self.assertEqual(concept["status"], "reused")
            self.assertEqual((icon["source"], icon["variant"]), ("phosphor", "duotone"))
            self.assertEqual(sha256((directory / icon["file"]).read_bytes()).hexdigest(), icon["sha256"])


@unittest.skipUnless(find_spec("PIL") and find_spec("cairosvg"), "requires Pillow and CairoSVG")
class RenderTests(unittest.TestCase):
    def test_svg_fit_and_repeatable_exact_rgb565_variants(self):
        from main_menu import ASSETS, fit_icon, read_manifest, render

        manifest = read_manifest()
        geometry, settings = manifest["geometry"], manifest["rasterization"]
        svg = (ASSETS / "phosphor/microphone-duotone.svg").read_bytes()
        masks = fit_icon(svg, settings)
        self.assertEqual(masks[0].size, masks[1].size)
        self.assertLess(masks[0].width, masks[0].height)
        self.assertEqual(masks[0].height, 36 * 4)
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "icon.png"
            variants = (
                (0xFFFF, (0x1104, 0xB659, 0xCEBA), (0x1104, 0x85D7, 0x13CF)),
                (0, (0xED48, 0x6A64, 0x39A6), (0xFF36, 0xA385, 0xF524)),
            )
            for bank, (matte_word, normal_words, selected_words) in zip(manifest["banks"], variants):
                matte = struct.pack(">H", matte_word)
                self.assertEqual((bank["normal"]["edge_width"], bank["selected"]["edge_width"]), (1, 2))
                normal = render(masks, "icon_normal", bank, geometry, settings)
                selected = render(masks, "icon_selected", bank, geometry, settings)
                self.assertEqual(selected.size, (106, 55))
                self.assertNotEqual(normal.tobytes(), selected.tobytes())
                target = Target("component4", Raster(0, 106, 55), "main menu")
                original = matte * (106 * 55)
                normal.save(output)
                normal_native = import_png(output, target, original)
                self.assertEqual(normal_native[:106 * 2], matte * 106)
                self.assertTrue(all(row[:4] == row[-4:] == matte * 2 for row in target.raster.rows(normal_native)))
                normal_mid = struct.unpack_from(">5H", normal_native, 27 * 106 * 2)
                self.assertEqual(normal_mid[:3], (matte_word, matte_word, normal_words[2]))
                self.assertNotEqual(normal_mid[3], normal_words[2])
                self.assertTrue(set(normal_words).issubset({word for word, in struct.iter_unpack(">H", normal_native)}))
                selected.save(output)
                native = import_png(output, target, original)
                self.assertEqual(len(native), 11660)
                self.assertEqual(native[:106 * 2], matte * 106)
                self.assertTrue(all(row[:4] == row[-4:] == matte * 2 for row in target.raster.rows(native)))
                selected_mid = struct.unpack_from(">5H", native, 27 * 106 * 2)
                self.assertEqual(selected_mid[:4], (matte_word, matte_word, selected_words[2], selected_words[2]))
                words = {word for word, in struct.iter_unpack(">H", native)}
                self.assertTrue(set(selected_words).issubset(words))
                repeat = render(fit_icon(svg, settings), "icon_selected", bank, geometry, settings)
                repeat.save(output)
                self.assertEqual(import_png(output, target, original), native)
                label = render((masks[1].resize((40, 42)),), "japanese_selected", bank, geometry, settings)
                self.assertEqual(label.size, (106, 24))
                self.assertEqual(selected.crop((0, 54, 4, 55)).tobytes(),
                                 label.crop((0, 0, 4, 1)).tobytes())
                for x in (4, 25, 53, 80, 101):
                    above, below = selected.getpixel((x, 54)), label.getpixel((x, 0))
                    self.assertLessEqual(max(abs(a - b) for a, b in zip(above, below)), 2)

    def test_png_import_preserves_only_declared_key_words(self):
        from PIL import Image

        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "art.png"
            Image.new("RGB", (3, 1), "#ff0000").save(output)
            stock = struct.pack(">3H", 0xFFFF, 0, 0x1234)
            raster = Raster(0, 3, 1)
            keyed = Target("component4", raster, "keyed tile", (0, 0xFFFF))
            opaque = Target("component4", raster, "opaque main-menu tile")
            self.assertEqual(import_png(output, keyed, stock), bytes.fromhex("ffff 0000 f800"))
            self.assertEqual(import_png(output, opaque, stock), bytes.fromhex("f800 f800 f800"))
