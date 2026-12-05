import hashlib
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from id52mod.component4 import RESOURCE_BASE, glyph_entries, image_entries, verify_component
from id52mod.explorer import export_sheet
from id52mod.resources import Raster, catalog_rasters, rank_row_widths, rgb_row, signature_hits


class ResourceTests(unittest.TestCase):
    def test_known_primary_colors_and_byte_order(self):
        red_green_blue = b"\xff\x00\x00\x00\xff\x00\x00\x00\xff"
        self.assertEqual(rgb_row(bytes.fromhex("f80007e0001f"), "rgb565be"), red_green_blue)
        self.assertEqual(rgb_row(bytes.fromhex("00f8e0071f00"), "rgb565le"), red_green_blue)
        self.assertEqual(rgb_row(bytes.fromhex("001f07e0f800"), "bgr565be"), red_green_blue)
        self.assertEqual(rgb_row(bytes.fromhex("7c0003e0001f"), "rgb555be"), red_green_blue)
        self.assertEqual(rgb_row(b"\x80", "gray8"), b"\x80" * 3)

    def test_png_preserves_stride_and_pixel_values(self):
        raster = Raster(1, 2, 2, stride=6)
        image = raster.png(bytes.fromhex("aa f800001f bbbb 07e0ffff"))
        self.assertEqual(image[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack_from(">II", image, 16), (2, 2))
        length, name = struct.unpack_from(">I4s", image, 33)
        self.assertEqual(name, b"IDAT")
        self.assertEqual(zlib.decompress(image[41:41 + length]),
                         bytes.fromhex("00 ff0000 0000ff 00 00ff00 ffffff"))

    def test_invalid_raster_geometry(self):
        for raster in [Raster(-2, 1, 1), Raster(0, 0, 1), Raster(0, 2, 2, stride=2),
                       Raster(0, 2, 2), Raster(0, 2049, 1)]:
            with self.subTest(raster=raster):
                with self.assertRaises(ValueError):
                    raster.png(b"\0" * 6)

    def test_scan_detects_period_and_excludes_blank_pairs(self):
        row = struct.pack(">7H", 0, 2, 9, 70, 5, 151, 0xFFFF)
        data = row * 30
        widths = rank_row_widths(data, 0, 5, 12)
        self.assertEqual(widths[0]["width"], 7)
        self.assertEqual(widths[0]["score"], 1)
        self.assertEqual(rank_row_widths(b"\xff" * 100, 0, 4, 8), [])
        with self.assertRaisesRegex(ValueError, "at least two rows"):
            rank_row_widths(row, 0, 5, 7)

    def test_signature_matches_are_bounded(self):
        hits = signature_hits(b"BM" * 40 + b"\x89PNG\r\n\x1a\n")
        self.assertEqual(hits["PNG"], {"count": 1, "first_offsets": [80]})
        self.assertEqual(hits["BMP"]["count"], 40)
        self.assertEqual(len(hits["BMP"]["first_offsets"]), 32)

    def test_catalog_validation_and_private_export(self):
        data = b"\0\0\xf8\0"
        sha256 = hashlib.sha256(data).hexdigest()
        catalog = {
            "component_sha256": sha256,
            "resources": [{
                "label": "<test>", "offset": 0, "width": 2, "height": 1,
                "format": "rgb565be", "pixel_sha256": sha256,
                "confidence": "fixture", "evidence": "Known bytes",
            }],
        }
        rasters = list(catalog_rasters(data, catalog))
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "catalog"
            export_sheet(out, data, rasters)
            self.assertIn("&lt;test&gt;", (out / "index.html").read_text())
            preview, = json.loads((out / "resources.json").read_text())
            self.assertEqual(preview["stride"], 4)
            self.assertTrue((out / preview["preview"]).is_file())
            with self.assertRaises(FileExistsError):
                export_sheet(out, data, rasters)
        with self.assertRaisesRegex(ValueError, "Component SHA-256"):
            list(catalog_rasters(b"bad", catalog))
        catalog["resources"][0]["pixel_sha256"] = "bad"
        with self.assertRaisesRegex(ValueError, "Pixel SHA-256"):
            list(catalog_rasters(data, catalog))


class NativeResourceTests(unittest.TestCase):
    def test_image_record_uses_width_height_and_mapped_pointer(self):
        pixels = bytes.fromhex("f800001f07e0ffff0000ffff")
        descriptors = struct.pack(">HHIHHI", 2, 1, RESOURCE_BASE, 1, 4, RESOURCE_BASE + 4)
        entries = list(image_entries(
            pixels + descriptors, directory=range(12, 28, 8), pixels=range(12), first_index=38,
        ))
        first, evidence = entries[0]
        self.assertEqual(first, Raster(0, 2, 1))
        self.assertEqual(evidence["index"], 38)
        self.assertEqual(evidence["descriptor_offset"], 12)
        self.assertEqual(evidence["pixel_end"], 4)
        self.assertEqual(entries[1][0], Raster(4, 1, 4))

    def test_geometry_gap_and_truncated_directory_are_rejected(self):
        for width, pointer, end in [(0, 0, 12), (1, 1, 12), (3, 0, 12), (1, 0, 20)]:
            with self.subTest(width=width, pointer=pointer, end=end):
                data = b"\0" * 4 + struct.pack(">HHI", width, 2, RESOURCE_BASE + pointer)
                with self.assertRaises(ValueError):
                    list(image_entries(data, directory=range(4, end, 8), pixels=range(4)))
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            verify_component(b"an unrelated component")

    def test_glyph_packing_uses_sorted_distinct_pointers_and_keeps_index(self):
        pixels = b"\0" * 11
        descriptors = b"".join(struct.pack(">BBBBI", *record) for record in [
            (5, 1, 2, 2, RESOURCE_BASE + 4),
            (0, 0, 0, 0, 0),
            (5, 2, 1, 2, RESOURCE_BASE),
            (5, 2, 1, 2, RESOURCE_BASE),
            (1, 0, 0, 1, RESOURCE_BASE + 10),
        ])
        entries = list(glyph_entries(
            pixels + descriptors, directory=range(11, 51, 8), pixels=range(11),
        ))
        self.assertEqual(entries[0][0], Raster(4, 5, 2, "gray4"))
        self.assertEqual(entries[0][1]["metric_bytes"], [1, 2])
        self.assertEqual(entries[1][1]["reason"], "zero pixel pointer")
        self.assertEqual(entries[2][0], Raster(0, 5, 2, "gray2"))
        self.assertEqual(entries[3][0], entries[2][0])
        self.assertEqual(entries[3][1]["index"], 3)
        self.assertIsNone(entries[4][0])

    def test_packed_grayscale_respects_row_padding(self):
        raster = Raster(0, 5, 2, "gray2")
        image = raster.png(bytes.fromhex("1bc0 e43f"))
        length = struct.unpack_from(">I", image, 33)[0]
        self.assertEqual(zlib.decompress(image[41:41 + length]),
                         b"\0" + b"".join(bytes([x]) * 3 for x in [0, 85, 170, 255, 255])
                         + b"\0" + b"".join(bytes([x]) * 3 for x in [255, 170, 85, 0, 0]))
        self.assertEqual(rgb_row(bytes.fromhex("18f0"), "gray4", 3),
                         bytes.fromhex("111111888888ffffff"))


if __name__ == "__main__":
    unittest.main()
