from pathlib import Path
import struct
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from id52mod.language_menu import COMPONENT1_BASE, language_records
from id52mod.ui_labels import LabelTarget, label_text


class LanguageMenuTests(unittest.TestCase):
    def test_reads_shared_options_and_distinct_setting_fields(self):
        data = bytearray(1024)
        offsets = (0, 68, 136)
        text_offset = 512

        def string(text):
            nonlocal text_offset
            encoded = text.encode("shift_jis") + b"\0"
            data[text_offset:text_offset + len(encoded)] = encoded
            address = COMPONENT1_BASE + text_offset
            text_offset += len(encoded)
            return address

        values = ("English", "Japanese", "英語", "日本語", "Date", "GPS Information")
        struct.pack_into(">6I", data, 256, *(string(text) for text in values))
        for offset, title, flag in zip(offsets, ("SPEECH", "Display", "System"), (1, 1, 2)):
            struct.pack_into(">I", data, offset + 0x14, string(title))
            struct.pack_into(">I", data, offset + 0x20, string("表示"))
            struct.pack_into(">II", data, offset + 0x28, COMPONENT1_BASE + 256, offset + 7)
            data[offset + 0x3C] = flag
        with patch("id52mod.language_menu.LANGUAGE_RECORDS", offsets):
            rows = language_records(data)
        self.assertEqual([row["titles"] for row in rows],
                         [["SPEECH", "表示"], ["Display", "表示"], ["System", "表示"]])
        self.assertEqual([row["raw_3c"] for row in rows], [1, 1, 2])
        self.assertEqual([row["setting_field"] for row in rows], [7, 75, 143])
        for row in rows:
            self.assertEqual(row["option_offset"], 256)
            self.assertEqual(row["option_labels"], list(values[:4]))
            self.assertEqual(row["following_labels"], list(values[4:]))

    def test_text_replacement_preserves_extent_and_zeros_suffix(self):
        target = LabelTarget(16, 9, "test")
        before = "表示言語".encode("shift_jis") + b"\0"
        after = target.encode("Фон")
        self.assertEqual(after, bytes.fromhex("84558480847e000000"))
        target.validate_bytes(before, after)
        self.assertEqual(label_text(after), "Фон")
        with self.assertRaisesRegex(ValueError, "slot holds"):
            target.encode("Подсветка")
        with self.assertRaisesRegex(ValueError, "terminator or padding"):
            target.validate_bytes(before, after[:-1] + b"x")
        with self.assertRaisesRegex(ValueError, "printable"):
            target.encode("a\0b")


if __name__ == "__main__":
    unittest.main()
