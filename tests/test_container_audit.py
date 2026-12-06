import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.container_audit import audit, audit_many


def fixture(*, trailer=b"\x38\x67", versions=None):
    versions = versions or ("9.91", "3.02-E00", "3.61-000", "1.80", "3.31", "1.00", "1.00")
    payloads = (b"9.99-000\0DX3867 V9.91\0", b"3.02-E00",
                "3.61-000".encode("utf-16-be"),
                b"DX3867 V1.80\0DX3867 V3.31\0DX3867 V1.00\0DX3867 V1.00\0")
    blocks = []
    for payload in payloads:
        # Independent literal stream and Autokey calculation.
        stream = b"".join(b"\xff" + payload[start:start + 8] for start in range(0, len(payload), 8))
        previous = 42
        stored = bytearray()
        for index, value in enumerate(stream):
            stored.append(value ^ ((previous + index - 0xBD) % 256))
            previous = value
        blocks.append(bytes(stored))
    header = bytes.fromhex("33886677") + b"".join(value.encode("ascii").ljust(8) for value in versions)
    header += b"".join(struct.pack(">II", len(block), len(payload)) for block, payload in zip(blocks, payloads))
    return header + b"".join(block + hashlib.md5(block).digest() for block in blocks) + trailer


class ContainerAuditTests(unittest.TestCase):
    def test_links_keep_all_candidates_and_preserve_distinct_version_spaces(self):
        report = audit(fixture())
        self.assertEqual(report["application_version"], "9.99-000")
        fields = report["version_links"]
        self.assertEqual(fields[0]["value"], "9.91")
        self.assertEqual(fields[0]["matches"], [9])
        self.assertEqual(fields[2]["encoding"], "utf-16-be")
        self.assertEqual(fields[2]["matches"], [0])
        self.assertEqual(fields[5]["matches"], [26, 39])
        self.assertEqual(fields[5]["matches"], fields[6]["matches"])
        changed = audit(fixture(versions=("8.88", "3.02-E00", "3.61-000", "1.80", "3.31", "1.00", "1.00")))
        self.assertEqual(changed["version_links"][0]["matches"], [])

    def test_trailer_controls_and_cross_release_groups_are_observations(self):
        left = fixture()
        right = fixture(trailer=b"\x3a\x67")
        report = audit_many([left, right])
        self.assertEqual(report["samples"][0]["trailer"]["packed_decimal_candidate"], "3867")
        self.assertIsNone(report["samples"][1]["trailer"]["packed_decimal_candidate"])
        controls = [sample["trailer"]["checksum_controls"] for sample in report["samples"]]
        self.assertEqual(controls[0], controls[1])
        self.assertTrue(all(not control["matches_big_endian"] and not control["matches_little_endian"]
                            for control in controls[0]))
        self.assertEqual(len(report["component_groups"]), 4)
        self.assertTrue(all(len(group["inputs"]) == 2 for group in report["component_groups"]))
        self.assertEqual(audit(fixture(trailer=b""))["trailer"]["hex"], "")
        with self.assertRaisesRegex(ValueError, "at least one"):
            audit_many([])

    def test_cli_and_stored_integrity_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "fixture.dat"
            source.write_bytes(fixture())
            command = [sys.executable, str(ROOT / "tools/id52_research.py"), "container-audit", str(source)]
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(len(json.loads(result.stdout)["samples"]), 1)
            damaged = bytearray(source.read_bytes())
            damaged[0x5C] ^= 1
            source.write_bytes(damaged)
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("MD5 mismatch", result.stderr)
            self.assertEqual(result.stdout, "")

    def test_inspect_regional_config_readonly_script_counts_aligned_and_subcpu_peripherals(self):
        sys.path.insert(0, str(ROOT / "tools"))
        import inspect_regional_config

        c1 = bytearray(0x60000)
        c1[0:8] = b"1.27-000"
        c1[9:17] = b"3.31    "
        c1[0x12:0x1B] = b"CTCSS AGC"
        c1[0x1C:0x2C] = b"DX3867 V4.01    "
        c1[0x474:0x474 + 39] = b"Smalight OS     for RX600(BIG)  Ver3.10"
        c1[0x592ED:0x592ED + 7] = b"GRP_FS:"
        c1[0x5B89A:0x5B89F] = b"Adj:\0"
        c1[0x5B89F:0x5B8A4] = b"Mat:\0"
        struct.pack_into(">I", c1, 0x1000, 146_000_000)
        struct.pack_into(">I", c1, 0x1004, 148_000_000)

        c2 = bytearray(0x400)
        struct.pack_into("<4I", c2, 0, 0x20002000, 0x08001019, 0x08002001, 0x0800200B)
        # Populate 32 Cortex-M0+ external IRQ vectors (0x40..0xbf) plus 16 nonzero words
        # immediately past the vector table (0xc0..0xff) to verify the 32-IRQ boundary.
        for irq_idx in range(32):
            struct.pack_into("<I", c2, 0x40 + irq_idx * 4, 0x08002101 + irq_idx * 2)
        for extra_idx in range(16):
            struct.pack_into("<I", c2, 0xC0 + extra_idx * 4, 0xDEADBEEF)
        struct.pack_into("<2I", c2, 0x100, 0x50000400, 0x40013000)  # GPIOB, SPI1

        report = inspect_regional_config.inspect_components(bytes(c1), bytes(c2))
        self.assertEqual(report["mode"], "READ_ONLY_OFFLINE_FEASIBILITY")
        self.assertEqual(report["component1"]["rtos_banner_offset"], "0x000474")
        self.assertEqual(report["component1"]["adj_label_offset"], "0x05b89a")
        self.assertEqual(report["component1"]["mat_label_offset"], "0x05b89f")
        self.assertEqual(report["component1"]["frequency_literal_counts_be_u32"]["146_mhz_eur_vhf_high"]["aligned_u32_matches"], 1)
        self.assertEqual(report["component1"]["frequency_literal_counts_be_u32"]["148_mhz_usa_vhf_high"]["aligned_u32_matches"], 1)
        self.assertIn("do NOT prove TX-limit table membership", report["component1"]["frequency_literal_caveat"])
        self.assertEqual(report["component2"]["initial_sp"], "0x20002000")
        self.assertEqual(report["component2"]["populated_irq_vectors"], 32)
        self.assertEqual(report["component2"]["stm32l0_peripheral_literal_refs"]["GPIOB@0x50000400"], 1)
        self.assertEqual(report["component2"]["stm32l0_peripheral_literal_refs"]["SPI1@0x40013000"], 1)
        self.assertEqual(report["component2"]["frequency_literal_hits_any_endian"], 0)
