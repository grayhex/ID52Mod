import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from id52mod.resources import Raster
from id52mod.ui_inventory import ROLE_COUNT, THEME_ROLES, export_inventory, inventory, known_uses
from id52mod.ui_patch import Layout, THEME_BASE, THEME_STRIDE


class InventoryTests(unittest.TestCase):
    def setUp(self):
        self.component = bytearray(THEME_BASE + THEME_STRIDE * 2)
        for bank in range(2):
            for role in range(ROLE_COUNT):
                struct.pack_into(">I", self.component,
                                 THEME_BASE + bank * THEME_STRIDE + THEME_ROLES + role * 4,
                                 bank)
        self.layout = object.__new__(Layout)
        self.layout.release = "fixture"
        self.layout.originals = {"component1": self.component, "component4": b"\x12\x34\x12\x34\x56\x78"}
        # IDs 0/1 own independent equal pixels. ID 2 aliases ID 0's actual extent.
        self.layout.images = [Raster(0, 1, 1), Raster(2, 1, 1), Raster(0, 1, 1), Raster(4, 1, 1)]
        self.use = {"screen": "operating", "role": "band", "state": "active",
                    "evidence": "fixture", "priority": "high", "render_mode": "opaque"}
        self.roles = patch("id52mod.ui_inventory.known_uses", return_value={1: [self.use]})
        self.roles.start()
        self.addCleanup(self.roles.stop)

    def test_duplicates_aliases_and_unresolved_replacements_stay_distinct(self):
        report = inventory(self.layout, [{"kind": "image", "id": 2, "preserve": [0]}])
        self.assertEqual(report["shared_extents"], [[0, 2]])
        self.assertEqual(report["identical_pixels"], [[0, 1, 2]])
        self.assertEqual(report["partially_patched_duplicates"], [[0, 1, 2]])
        self.assertEqual(report["theme_pairs"][1], {"role": 1, "image_ids": [0, 1]})
        records = report["image_inventory"]
        self.assertEqual(records[0]["screens"], ["operating"])
        self.assertEqual(records[2]["screens"], ["unresolved"])
        self.assertEqual(records[2]["disposition"], "unresolved")
        self.assertEqual(records[2]["preserve_words"], [0])
        self.assertEqual(records[3]["theme_bindings"], [])
        self.assertEqual(report["by_screen"]["unresolved"], {"images": 2, "patched": 1, "stock": 1})
        self.assertEqual(len(records[0]["uses"]), 1)

    def test_invalid_theme_id_and_repeated_selection_are_rejected(self):
        selector = {"kind": "image", "id": 0, "preserve": []}
        with self.assertRaisesRegex(ValueError, "Duplicate replacement"):
            inventory(self.layout, [selector, selector])
        offset = THEME_BASE + THEME_ROLES
        struct.pack_into(">I", self.component, offset, 4)
        with self.assertRaisesRegex(ValueError, "Invalid image ID"):
            inventory(self.layout)

    def test_private_export_keeps_the_screen_and_state_metadata(self):
        report = inventory(self.layout)
        with tempfile.TemporaryDirectory() as temp:
            directory = Path(temp) / "review"
            export_inventory(directory, self.layout, report)
            rows = json.loads((directory / "resources.json").read_text())
            self.assertEqual(rows[0]["uses"][0], self.use)
            self.assertEqual(len(rows), len(self.layout.images))
            self.assertIn("operating", (directory / "index.html").read_text())
            with self.assertRaises(FileExistsError):
                export_inventory(directory, self.layout, report)

    def test_known_uses_qualifies_resolved_duplicate_roles(self):
        uses = known_uses(bytearray(0x5A000))
        self.assertEqual(uses[175], [{
            "screen": "shared-chrome", "role": "right-indicator", "state": "list-style-2",
            "priority": "high", "render_mode": "opaque",
            "evidence": "docs/reverse-engineering/operating-layouts.md",
        }])
        self.assertEqual(uses[174], [{
            "screen": "channel-detail", "role": "compact-mode", "state": "mr",
            "priority": "high", "render_mode": "opaque",
            "evidence": "docs/reverse-engineering/operating-layouts.md",
        }])
        self.assertEqual(uses[148], [{
            "screen": "channel-detail", "role": "compact-mode", "state": "call",
            "priority": "high", "render_mode": "opaque",
            "evidence": "docs/reverse-engineering/operating-layouts.md",
        }])

    def test_known_uses_qualifies_dr_widget_tables(self):
        component = bytearray(0x5A000)
        tables = (
            (0x3AD48, (179, 180)),
            (0x3AB48, (181, 182, 183, 184, 185)),
            (0x3AC38, (186, 187, 188, 189, 190)),
            (0x3AA80, (201, 202, 203, 204, 205)),
            (0x3ACB0, (206, 207, 208, 209, 210)),
            (0x3AB98, (221, 222, 223, 224, 225)),
            (0x3AC88, (226, 227, 228, 229, 230)),
        )
        for base, roles in tables:
            for idx, role in enumerate(roles):
                struct.pack_into(">I2H", component, base + idx * 8, role, 0, 0)
        uses = known_uses(component)
        for _, roles in tables:
            for role in roles:
                self.assertTrue(any(u["screen"] == "operating-dr" for u in uses[role]), f"Missing DR role {role}")

    def test_known_uses_qualifies_ui03_chrome_and_settings_roles(self):
        component = bytearray(0x5A000)
        for base, roles in (
            (0x40C60, (406, 407)),
            (0x40DB8, (131, 133)),
            (0x40DD0, (132, 134)),
            (0x433F8, (427, 426, 429, 428)),
        ):
            for idx, role in enumerate(roles):
                struct.pack_into(">I2H", component, base + idx * 8, role, 0, 0)
        uses = known_uses(component)
        for role in (*range(257, 309), 369):
            self.assertTrue(any(u["screen"] == "settings-list" for u in uses[role]), f"Missing SET role {role}")
        for role, screen in (
            (176, "shared-chrome"), (406, "recording"), (408, "recording"),
            (426, "audio"), (421, "fm-radio"), (422, "fm-radio"),
            (131, "operating"), (149, "channel-detail"), (244, "key-hints"),
        ):
            self.assertTrue(any(u["screen"] == screen for u in uses[role]), f"Missing {screen} role {role}")

    def test_known_uses_qualifies_ui05_scope_and_scan_roles(self):
        component = bytearray(0x5A000)
        records = (
            (0x59F3C, 412, "band-scope", "color-keyed"),
            (0x59F4C, 413, "band-scope", "color-keyed"),
            (0x59F5C, 414, "band-scope", "color-keyed"),
            (0x3AA30, 415, "band-scope", "opaque"),
            (0x3AA40, 416, "band-scope", "opaque"),
            (0x40D14, 390, "operating", "opaque"),
            (0x40C08, 231, "operating", "opaque"),
        )
        for offset, role, _, _ in records:
            struct.pack_into(">I2H", component, offset, role, 0, 0)
        uses = known_uses(component)
        for _, role, screen, mode in records:
            matched = [u for u in uses[role] if u["screen"] == screen and u["render_mode"] == mode]
            self.assertTrue(matched, f"Missing UI-05 role {role} ({screen}, {mode})")
