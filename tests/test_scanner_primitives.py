from pathlib import Path
import struct
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.scanner_primitives import (
    ID52_MAGIC,
    R15_MAGIC,
    SC01_CAPABILITY_MATRIX,
    TRACED_ID52_SCAN_PRIMITIVES,
    inspect_icom_dat_header,
)


def _synth_id52_dat() -> bytes:
    header = bytearray(ID52_MAGIC)
    for v in ("4.01", "3.02-E00", "3.61-000", "1.80", "3.31", "1.00", "1.00"):
        header.extend(v.ljust(8).encode("ascii"))
    sizes = [(16, 64), (16, 64), (16, 64), (16, 64)]
    for n, sz in sizes:
        header.extend(struct.pack(">II", n, sz))
    body = bytearray()
    for n, _ in sizes:
        body.extend(b"\xaa" * n + b"\x00" * 16)
    return bytes(header + body + bytes.fromhex("3867"))


def _synth_r15_dat() -> bytes:
    header = bytearray(R15_MAGIC)
    for v in ("3.12", "1.50", "3.03"):
        header.extend(v.ljust(8).encode("ascii"))
    sizes = [(24, 128), (32, 256)]
    for n, sz in sizes:
        header.extend(struct.pack(">II", n, sz))
    body = bytearray()
    for n, _ in sizes:
        body.extend(b"\xbb" * n + b"\x11" * 256)
    return bytes(header + body + bytes.fromhex("4322") + b"\x22" * 256)


class ScannerPrimitivesTests(unittest.TestCase):
    def test_inspect_dat_header_distinguishes_id52_and_ic_r15_containers(self):
        id52 = inspect_icom_dat_header(_synth_id52_dat())
        self.assertEqual(id52.family, "id52")
        self.assertEqual(id52.component_count, 4)
        self.assertEqual(id52.autokey_constant_hex, "0xbd")
        self.assertEqual(id52.per_component_check_bytes, 16)
        self.assertEqual(id52.trailer_hex, "3867")
        self.assertEqual(id52.trailing_signature_bytes, 0)
        self.assertFalse(id52.cross_model_flashable)

        r15 = inspect_icom_dat_header(_synth_r15_dat())
        self.assertEqual(r15.family, "ic-r15")
        self.assertEqual(r15.component_count, 2)
        self.assertEqual(r15.autokey_constant_hex, "0xea")
        self.assertEqual(r15.per_component_check_bytes, 256)
        self.assertEqual(r15.trailer_hex, "4322")
        self.assertEqual(r15.trailing_signature_bytes, 256)
        self.assertFalse(r15.cross_model_flashable)

        with self.assertRaises(ValueError):
            inspect_icom_dat_header(b"\x00" * 128)

    def test_capability_matrix_and_traced_primitives_keep_non_compatibility_explicit(self):
        self.assertGreaterEqual(len(SC01_CAPABILITY_MATRIX), 7)
        for row in SC01_CAPABILITY_MATRIX:
            self.assertFalse(row["binary_compatible"])
        self.assertEqual(TRACED_ID52_SCAN_PRIMITIVES["settings_ram_base"]["ram_addr"], "0x0003bbd4")
        self.assertIn("temp_skip_set", TRACED_ID52_SCAN_PRIMITIVES["quick_menu_handlers"])
        self.assertIn("add_to_skip_mr_group", TRACED_ID52_SCAN_PRIMITIVES["quick_menu_handlers"])


if __name__ == "__main__":
    unittest.main()
