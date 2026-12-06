from importlib.util import find_spec
import json
from pathlib import Path
import struct
import sys
from types import SimpleNamespace
import unittest

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = ROOT / "examples/night-amber"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(EXAMPLE))

from id52mod.resources import Raster, rgb_row
from id52mod.ui_artwork import color, rgb565_ramp
from id52mod.ui_patch import RAMP_START, THEME_BASE, THEME_STRIDE


@unittest.skipUnless(find_spec("PIL"), "requires Pillow")
class OperatorProofTests(unittest.TestCase):
    def test_native_ramp_preserves_the_field_matte_and_maps_each_nibble(self):
        from PIL import Image
        from operator_preview import draw_frequency, native_ramp

        recipe = json.loads((EXAMPLE / "recipe.json").read_text(encoding="utf-8"))
        ramps = {edit["selector"]["theme"]: edit for edit in recipe["edits"]
                 if edit["selector"]["kind"] == "ramp" and edit["selector"]["ramp"] == 0}
        component = bytearray(THEME_BASE + 2 * THEME_STRIDE)
        for bank, paper in enumerate((0xFFFF, 0)):
            edit = ramps[bank]
            packed = rgb565_ramp(color(edit["ink"]), color(edit["paper"]))
            self.assertEqual(packed[-2:], struct.pack(">H", paper))
            offset = THEME_BASE + bank * THEME_STRIDE + RAMP_START
            component[offset:offset + len(packed)] = packed
            ramp = native_ramp(component, bank, 0)
            self.assertEqual(ramp, rgb_row(packed, "rgb565be"))
            canvas = Image.new("RGB", (20, 6), "#777777")
            glyph = SimpleNamespace(advance=16, top=1, raster=Raster(0, 16, 1, "gray4"))
            pixels = bytes.fromhex("0123456789abcdef")
            draw_frequency(canvas, pixels, {"0": glyph}, "0", ((1, 1, 17, 3), 1), ramp=ramp)
            self.assertEqual(canvas.crop((1, 3, 17, 4)).tobytes(), ramp)
            self.assertEqual(canvas.getpixel((17, 4)), tuple(ramp[-3:]))
            self.assertEqual(canvas.getpixel((0, 3)), (119, 119, 119))

    def test_native_meter_has_two_pixel_gaps_and_common_baseline(self):
        from PIL import Image
        from operator_preview import meter

        component = bytearray(THEME_BASE + THEME_STRIDE)
        struct.pack_into(">2H", component, THEME_BASE + 12, 0x001F, 0xF800)
        canvas = Image.new("RGB", (320, 280))
        meter(canvas, component, 0, (58, 167), bytes((8, 6, 8, 9, 8, 12)), 8)
        active, idle, blank = (255, 0, 0), (0, 0, 255), (0, 0, 0)
        for segment in range(14):
            x = 58 + 10 * segment
            top = (173, 170, 167)[segment // 5]
            ink = active if segment < 8 else idle
            self.assertEqual(canvas.getpixel((x, top)), ink)
            self.assertEqual(canvas.getpixel((x + 7, 178)), ink)
            for point in ((x, top - 1), (x + 8, 178), (x + 9, 178), (x, 179)):
                self.assertEqual(canvas.getpixel(point), blank)

    def test_status_pixels_fit_their_cells_and_keep_the_factory_matte(self):
        from id52mod.status_widgets import STATUS_WIDGETS
        from operator_ui import STYLES, status_icon

        expected = {"radio": (405, 0x3D9C4), "picture": (404, 0x3D9D4)}
        self.assertEqual({widget.name: (widget.role, widget.table_offset) for widget in STATUS_WIDGETS
                          if widget.name in expected}, expected)
        for widget in STATUS_WIDGETS:
            if widget.name in ("usb-com", "vox"):
                continue
            for style in STYLES:
                style = style | {"status_matte": (57, 60, 57)}
                rendered = status_icon(widget.name, style, widget.size)
                self.assertEqual(rendered.size, widget.size)
                self.assertEqual(rendered.getpixel((0, 0)), style["status_matte"])
                self.assertEqual(rendered.getpixel((widget.size[0] - 1, widget.size[1] - 1)),
                                 style["status_matte"])
        radio = status_icon("radio", style, (21, 22))
        picture = status_icon("picture", style, (21, 22))
        self.assertNotEqual(radio.tobytes(), picture.tobytes())
        with self.assertRaisesRegex(ValueError, "badge renderer"):
            status_icon("unknown", style, (20, 22))

    def test_battery_and_gps_states_remain_distinguishable(self):
        from PIL import ImageFont
        from operator_ui import STYLES, battery, chip, status_icon

        font = ImageFont.load_default()
        for bank, style in enumerate(STYLES):
            style = style | {"status_matte": (57, 60, 57)}
            battery_states = [battery(name, style, (34, 22)).tobytes()
                              for name in ("empty", "one", "two", "three", "low", "blue", "bolt")]
            self.assertEqual(len(set(battery_states)), 7)
            gps_states = [status_icon("gps-" + state, style, (21, 22)).tobytes()
                          for state in ("search", "receive", "fix")]
            self.assertEqual(len(set(gps_states)), 3)
            self.assertNotEqual(status_icon("sd", style, (18, 22)).tobytes(),
                                status_icon("sd-idle", style, (18, 22)).tobytes())
            active = chip("A", "active", style, (49, 16), font)
            idle = chip("A", "idle", style, (49, 16), font)
            self.assertNotEqual(active.tobytes(), idle.tobytes())
            expected_matte = (255, 255, 255) if bank == 0 else (0, 0, 0)
            self.assertEqual(active.getpixel((0, 0)), expected_matte)
            self.assertEqual(idle.getpixel((48, 15)), expected_matte)
