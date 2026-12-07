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

    def test_operating_layouts_extracts_traced_five_state_geometry(self):
        from operator_ui import GEOMETRY_TABLE, operating_layouts

        component = bytearray(0x5B000)

        def put_rect(offset, bounds):
            struct.pack_into(">4H", component, GEOMETRY_TABLE + offset, *bounds)

        def put_slot(table_offset, slot, bounds):
            struct.pack_into(">I", component, table_offset, slot)
            put_rect(slot * 8, bounds)

        put_rect(0x08, (0, 0, 319, 23))
        put_rect(0x30, (0, 24, 319, 279))
        put_rect(0x120, (3, 1, 36, 22))
        put_rect(0x138, (112, 1, 131, 22))
        put_rect(0x150, (176, 1, 196, 22))
        put_rect(0x160, (212, 1, 229, 22))
        put_rect(0x178, (2, 26, 50, 41))
        put_rect(0x188, (53, 24, 104, 42))
        put_rect(0x198, (111, 24, 133, 42))
        put_rect(0x1A0, (141, 24, 208, 42))
        struct.pack_into(">H", component, GEOMETRY_TABLE + 0x1E2, 162)
        put_rect(0x248, (58, 50, 195, 61))
        put_rect(0x370, (202, 164, 251, 181))
        put_rect(0x378, (254, 159, 317, 182))
        put_rect(0x398, (209, 48, 251, 63))
        put_rect(0x1738, (2, 226, 317, 259))
        put_rect(0x1A18, (24, 197, 301, 276))
        component[0x73E4:0x73EA] = bytes((8, 6, 8, 9, 8, 12))

        put_slot(0x40E9C, 500, (0, 184, 319, 185))
        put_slot(0x40EA0, 501, (0, 119, 319, 120))
        put_slot(0x3DE20 + 4, 502, (10, 58, 310, 113))
        struct.pack_into(">2I", component, 0x3DE20 + 0x10, 6, 0)
        put_slot(0x3DE20 + 28 + 4, 503, (10, 58, 310, 113))
        struct.pack_into(">2I", component, 0x3DE20 + 28 + 0x10, 6, 0)
        put_slot(0x3DE20 + 3 * 28 + 4, 504, (44, 55, 223, 88))
        struct.pack_into(">2I", component, 0x3DE20 + 3 * 28 + 0x10, 3, 0)
        put_slot(0x3E600 + 4, 505, (10, 56, 310, 111))
        struct.pack_into(">2I", component, 0x3E600 + 0x10, 6, 0)
        put_slot(0x3E9F0 + 4, 506, (2, 126, 317, 159))
        struct.pack_into(">2I", component, 0x3E9F0 + 0x10, 0, 1)

        put_slot(0x3B700, 510, (1, 54, 318, 174))
        put_slot(0x3B6C0, 511, (1, 114, 318, 114))
        put_slot(0x3B6E0, 512, (55, 54, 55, 174))
        put_slot(0x3BD60, 513, (2, 55, 54, 113))
        put_slot(0x3BD40, 514, (2, 65, 54, 102))
        put_slot(0x3C040 + 4, 515, (58, 57, 315, 90))
        put_slot(0x3BFC0 + 4, 516, (58, 91, 315, 113))
        put_slot(0x3C180, 517, (2, 115, 54, 173))
        put_slot(0x3C160, 518, (2, 135, 54, 153))
        put_slot(0x3C740 + 4, 519, (58, 117, 315, 150))
        put_slot(0x3C8E0 + 4, 520, (58, 151, 162, 173))
        put_slot(0x3C640 + 4, 521, (173, 153, 315, 173))

        for layout_bank, case, slot, y_shift in (
            (0, 0, 530, 117), (0, 1, 534, 214), (0, 2, 531, 141),
            (0, 4, 535, 52), (0, 5, 532, 214), (2, 2, 533, 94),
        ):
            put_slot(0x5A960 + layout_bank * 0x30 + case * 4, slot, (0, y_shift, 0, 0))

        for layout_bank, case, slot, y_shift, compact in (
            (0, 0, 540, 0, 0), (0, 1, 544, 97, 0), (0, 2, 541, 24, 0),
            (0, 4, 545, 52, 1), (0, 5, 542, 214, 1), (2, 2, 543, 94, 1),
        ):
            put_rect(slot * 8, (0, y_shift, 0, 0))
            struct.pack_into(">2I", component, 0x5A9F0 + layout_bank * 0x60 + case * 8,
                             0xFFE00000 + GEOMETRY_TABLE + slot * 8, compact << 24)

        layouts = operating_layouts(component)
        self.assertEqual(layouts["dual_divider_a"], (0, 184, 319, 185))
        self.assertEqual(layouts["dual_divider_b"], (0, 119, 319, 120))
        self.assertEqual(layouts["dual_watch_b"]["b_shift"], 97)
        self.assertEqual(layouts["single"]["meter"], (58, 191))
        self.assertEqual(layouts["single"]["mode_chip"], (202, 188))
        self.assertEqual(layouts["dual_watch"]["mode_b"], (209, 262))
        self.assertEqual(layouts["memory"]["ch_rect"], (254, 183, 317, 206))
        self.assertEqual(layouts["dr"]["frame"], (1, 54, 318, 174))
        self.assertEqual(layouts["scope"]["meter"], (58, 144))
        self.assertEqual(layouts["scope"]["mode_chip"], (209, 142))

    def test_draw_native_text_maps_ramp_and_clips_to_bounds(self):
        from PIL import Image
        from operator_preview import draw_native_text

        ramp = rgb_row(rgb565_ramp(color("#f2c46d"), color("#000000")), "rgb565be")
        glyph_a = SimpleNamespace(advance=16, top=1, raster=Raster(0, 16, 1, "gray4"))
        glyph_space = SimpleNamespace(advance=4, top=0, raster=None)
        font = SimpleNamespace(
            line_height=4,
            glyph=lambda _pixels, ch: {"A": glyph_a, " ": glyph_space}.get(ch),
        )
        canvas = Image.new("RGB", (24, 8), "#333333")
        pixels = bytes.fromhex("0123456789abcdef")
        draw_native_text(canvas, pixels, font, "A A", (2, 1, 12, 5), ramp)
        # First 11 pixels of the 16 px glyph fit in x=2..12; x=13 stays untouched.
        self.assertEqual(canvas.crop((2, 2, 13, 3)).tobytes(), ramp[:11 * 3])
        self.assertEqual(canvas.getpixel((13, 2)), (51, 51, 51))
        with self.assertRaisesRegex(ValueError, "lacks glyphs"):
            draw_native_text(canvas, pixels, font, "?", (0, 0, 10, 5), ramp)

    def test_dr_widget_preserves_mattes_and_distinct_variants(self):
        from PIL import ImageFont
        from operator_ui import STYLES, dr_widget

        font = ImageFont.load_default()
        for bank, base_style in enumerate(STYLES):
            select_matte = (0, 89, 205) if bank == 0 else (98, 194, 255)
            style = base_style | {
                "select_matte": select_matte,
                "select_ink": "#ffffff" if bank == 0 else "#0e1012",
            }
            idle_matte = (255, 255, 255) if bank == 0 else (0, 0, 0)
            from_idle = dr_widget("from-idle", "dr-from", style, (53, 19), font)
            from_sel = dr_widget("from-selected", "dr-from", style, (53, 19), font)
            self.assertEqual(from_idle.getpixel((0, 0)), idle_matte)
            self.assertEqual(from_sel.getpixel((0, 0)), select_matte)
            self.assertNotEqual(from_idle.tobytes(), from_sel.tobytes())
            for size in ((53, 38), (53, 23), (53, 36)):
                idle_imgs = [dr_widget(v, "dr-to-idle", style, size, font)
                             for v in ("group", "person", "local", "reply", "server")]
                sel_imgs = [dr_widget(v, "dr-to-selected", style, size, font)
                            for v in ("group", "person", "local", "reply", "server")]
                self.assertEqual(len({im.tobytes() for im in idle_imgs}), 5)
                self.assertEqual(len({im.tobytes() for im in sel_imgs}), 5)
                for im in idle_imgs:
                    self.assertEqual(im.getpixel((0, 0)), idle_matte)
                for im in sel_imgs:
                    self.assertEqual(im.getpixel((0, 0)), select_matte)

    def test_render_native_glyph_keeps_uniform_baseline(self):
        from PIL import ImageFont
        from typography import render_native_glyph

        font = ImageFont.load_default(size=72)
        upper_h = SimpleNamespace(top=4, raster=SimpleNamespace(width=14, height=14))
        lower_c = SimpleNamespace(top=7, raster=SimpleNamespace(width=8, height=11))
        cell_h, w_h = render_native_glyph(font, "H", 21, 18, upper_h)
        cell_c, w_c = render_native_glyph(font, "c", 21, 18, lower_c)
        self.assertEqual((cell_h.size, w_h), ((14, 14), 14))
        self.assertEqual((cell_c.size, w_c), ((8, 11), 8))
        # Proportional mode narrows wide Cyrillic/narrow cells <= stock width.
        wide_i = SimpleNamespace(top=7, raster=SimpleNamespace(width=14, height=11))
        cell_i, w_i = render_native_glyph(font, "i", 21, 18, wide_i, proportional=True)
        self.assertLess(w_i, 14)
        self.assertEqual(cell_i.size, (w_i, 11))
        # Both cells contain visible dark ink inside their native bounds.
        self.assertLess(min(cell_h.tobytes()), 128)
        self.assertLess(min(cell_c.tobytes()), 128)

    def test_ui03_settings_and_chrome_icons_are_distinct_and_keep_mattes(self):
        from PIL import Image, ImageFont
        from operator_ui import STYLES
        from ui03_chrome import SET_CONCEPTS, draw_ui03_widget

        font = ImageFont.load_default(size=11)
        for bank, style in enumerate(STYLES):
            idle_bg = Image.new("RGB", (36, 34), style["matte"])
            sel_bg = Image.new("RGB", (36, 34), (24, 109, 222) if bank == 0 else (156, 214, 255))
            idle_set = [draw_ui03_widget(257 + i, name, "set-normal", (36, 34), bank, style, idle_bg, font).tobytes()
                        for i, name in enumerate(SET_CONCEPTS)]
            sel_set = [draw_ui03_widget(283 + i, name, "set-selected", (36, 34), bank, style, sel_bg, font).tobytes()
                       for i, name in enumerate(SET_CONCEPTS)]
            self.assertEqual(len(set(idle_set)), len(SET_CONCEPTS))
            self.assertEqual(len(set(sel_set)), len(SET_CONCEPTS))
            self.assertNotEqual(idle_set[0], sel_set[0])
            rec = draw_ui03_widget(406, "rec", "rec-small", (16, 16), bank, style,
                                   Image.new("RGB", (16, 16), style["matte"]), font)
            pause = draw_ui03_widget(407, "pause", "rec-small", (16, 16), bank, style,
                                     Image.new("RGB", (16, 16), style["matte"]), font)
            self.assertNotEqual(rec.tobytes(), pause.tobytes())
            self.assertEqual(rec.getpixel((0, 0)), (255, 255, 255) if bank == 0 else (0, 0, 0))

    def test_ui05_scope_arrows_preserve_magenta_key_and_badges_keep_mattes(self):
        from PIL import Image, ImageFont
        from operator_preview import draw_frequency
        from operator_ui import STYLES
        from ui05_scope import MAGENTA_KEY, draw_scope_arrow, draw_ui05_widget

        # Color-keyed scope arrow preserves every 0xF81F magenta key pixel verbatim.
        stock_words = (MAGENTA_KEY, 0xFFFF, 0xEB21, 0xF590)
        c4_day = struct.pack(">4H", *stock_words)
        arrow_day = draw_scope_arrow(c4_day, Raster(0, 4, 1), 0)
        self.assertEqual(arrow_day.getpixel((0, 0)), (255, 0, 255))
        self.assertEqual(arrow_day.getpixel((1, 0)), (255, 255, 255))
        self.assertNotEqual(arrow_day.getpixel((2, 0)), (255, 0, 255))

        font = ImageFont.load_default(size=11)
        for bank, style in enumerate(STYLES):
            expected_matte = (255, 255, 255) if bank == 0 else (0, 0, 0)
            f_badge = draw_ui05_widget("F", "scope-badge", (14, 17), style, font)
            s_badge = draw_ui05_widget("S", "scope-badge", (14, 19), style, font)
            mute = draw_ui05_widget("meter-mute", "meter-mute", (52, 20), style, font)
            auto_r = draw_ui05_widget("auto-reply", "auto-reply", (26, 20), style, font)
            for im in (f_badge, s_badge, mute, auto_r):
                self.assertEqual(im.getpixel((0, 0)), expected_matte)
            self.assertNotEqual(f_badge.tobytes(), s_badge.tobytes())

        # Scan state blanks decimal point while keeping exact glyph advance.
        canvas = Image.new("RGB", (40, 8), "#000000")
        g0 = SimpleNamespace(advance=10, top=1, raster=Raster(0, 8, 1, "gray4"))
        gdot = SimpleNamespace(advance=6, top=1, raster=Raster(0, 4, 1, "gray4"))
        pixels = bytes.fromhex("01234567")
        draw_frequency(canvas, pixels, {"1": g0, ".": gdot}, "1 1", ((2, 1, 38, 5), 0), ink=(255, 255, 255))
        # Middle blanked decimal region (x=12..17) stays black while second '1' draws at x=18.
        self.assertEqual(canvas.getpixel((14, 2)), (0, 0, 0))
        self.assertNotEqual(canvas.getpixel((18, 2)), (0, 0, 0))

    def test_ui06_status_icons_meet_contrast_on_factory_strip_matte_and_gallery_has_10_states(self):
        from id52mod.status_widgets import STATUS_WIDGETS
        from id52mod.ui_regression import contrast_ratio
        from operator_preview import OPERATING_STATES, STATE_TITLES
        from operator_ui import STYLES, status_icon

        self.assertEqual(len(OPERATING_STATES), 10)
        self.assertIn("dual-watch-b", OPERATING_STATES)
        self.assertIn("scope-41", OPERATING_STATES)
        self.assertIn("alert-rec", OPERATING_STATES)
        self.assertEqual(set(OPERATING_STATES), set(STATE_TITLES))

        # Stock status-strip mattes: Bank 0 #a4a5a4 (164, 165, 164), Bank 1 #393c39 (57, 60, 57).
        factory_mattes = ((164, 165, 164), (57, 60, 57))
        for bank, (base_style, matte) in enumerate(zip(STYLES, factory_mattes)):
            style = base_style | {"status_matte": matte}
            for widget in STATUS_WIDGETS:
                if widget.name in ("usb-com", "vox"):
                    continue
                rendered = status_icon(widget.name, style, widget.size)
                pixels = {rendered.getpixel((x, y))
                          for y in range(rendered.height) for x in range(rendered.width)}
                max_ratio = max(contrast_ratio(px, matte) for px in pixels)
                self.assertGreaterEqual(
                    max_ratio, 3.0,
                    f"Bank {bank} {widget.name} contrast {max_ratio:.2f}:1 < 3.0:1 on factory matte {matte}",
                )
