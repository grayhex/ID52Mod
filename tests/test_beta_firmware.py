"""Synthetic tests for DAT packing, Bank-1 marker coordination, and radio updater simulation."""

from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.beta_firmware import (
    COMP1_AUDIT_BANK0_MARKER_OFFSET,
    COMP1_AUDIT_BANK1_MARKER_OFFSET,
    COMP1_AUDIT_BANK2_MARKER_OFFSET,
    COMP1_BOOT_BLOCK_OFFSET,
    COMP1_DISPLAY_BANK0_MARKER_OFFSET,
    COMP1_EDITION_TAG_OFFSET,
    COMP1_MAIN_DX_OFFSET,
    COMP1_MIN_FLOOR_OFFSET,
    COMP1_SIZE,
    COMP2_SIZE,
    COMP3_SIZE,
    COMP4_BANK0_MARKER_OFFSET,
    COMP4_BANK1_MARKER_OFFSET,
    COMP4_SIZE,
    RadioAutokey,
    RadioFlashState,
    RadioLzss,
    _validate_bank1_version,
    post_boot_version_audit,
    simulate_radio_update,
)
from id52mod.codecs import autokey_encode, compress, decompress
from id52mod.container import (
    encode_header_fields,
    extract_stored_blocks,
    header_feedbacks,
    pack,
    unpack,
)


def _make_synthetic_radio_components():
    """Build minimal synthetic 4-component images matching verified ID-52A/E layout."""
    c1 = bytearray(b"\xff" * COMP1_SIZE)
    c1[0x000000:0x000009] = b"1.27-000\x00"
    c1[COMP1_MIN_FLOOR_OFFSET:COMP1_MIN_FLOOR_OFFSET + 9] = b"3.31    \x00"
    c1[COMP1_EDITION_TAG_OFFSET:COMP1_EDITION_TAG_OFFSET + 10] = b"CTCSS AGC\x00"
    c1[COMP1_MAIN_DX_OFFSET:COMP1_MAIN_DX_OFFSET + 17] = b"DX3867 V4.01    \x00"
    c1[0x05442C:0x054435] = b"3.02-E00\x00"
    c1[0x054435:0x05443E] = b"3.61-000\x00"
    c1[COMP1_AUDIT_BANK2_MARKER_OFFSET:COMP1_AUDIT_BANK2_MARKER_OFFSET + 16] = b"DX3867 V1.00    "
    c1[COMP1_AUDIT_BANK1_MARKER_OFFSET:COMP1_AUDIT_BANK1_MARKER_OFFSET + 16] = b"DX3867 V3.31    "
    c1[COMP1_AUDIT_BANK0_MARKER_OFFSET:COMP1_AUDIT_BANK0_MARKER_OFFSET + 16] = b"DX3867 V1.80    "
    c1[COMP1_DISPLAY_BANK0_MARKER_OFFSET:COMP1_DISPLAY_BANK0_MARKER_OFFSET + 16] = b"DX3867 V1.80    "
    c1[COMP1_BOOT_BLOCK_OFFSET + 0x1AF0:COMP1_BOOT_BLOCK_OFFSET + 0x1B00] = b"DX3867 V0.10-000"

    c2 = bytearray(b"\x00" * COMP2_SIZE)
    c2[0:8] = b"SUBCPU00"
    c3 = bytearray(b"\xaa" * COMP3_SIZE)
    c3[0:8] = b"DSPIMG00"

    c4 = bytearray(b"\xff" * COMP4_SIZE)
    c4[0x01FFF0:0x020000] = b"DX3867 V1.80    "
    c4[0x040000:0x040020] = b"STOCK_UI_RASTER_PAYLOAD_01234567"
    c4[COMP4_BANK1_MARKER_OFFSET:COMP4_BANK1_MARKER_OFFSET + 16] = b"DX3867 V3.31    "
    c4[0xF9FFF0:0xFA0000] = b"DX3867 V1.00    "
    c4[0xFBFFF0:0xFC0000] = b"DX3867 V1.00    "

    versions = ["4.01", "3.02-E00", "3.61-000", "1.80", "3.31", "1.00", "1.00"]
    return [bytes(c1), bytes(c2), bytes(c3), bytes(c4)], versions


class BetaFirmwareTest(unittest.TestCase):
    def test_header_feedbacks_match_official_127_values(self):
        versions_127 = ["4.01", "3.02-E00", "3.61-000", "1.80", "3.31", "1.00", "1.00"]
        self.assertEqual(header_feedbacks(versions_127), (67, 149, 133, 10))
        versions_126 = ["3.91", "3.02-E00", "3.61-000", "1.80", "3.31", "1.00", "1.00"]
        self.assertEqual(header_feedbacks(versions_126), (75, 149, 133, 10))
        versions_beta = ["4.01", "3.02-E00", "3.61-000", "1.80", "3.32", "1.00", "1.00"]
        self.assertEqual(header_feedbacks(versions_beta), (67, 149, 133, 11))

    def test_encode_header_fields_rejects_invalid_values(self):
        with self.assertRaises(ValueError):
            encode_header_fields(["4.01"] * 6)
        with self.assertRaises(ValueError):
            encode_header_fields(["123456789", "a", "b", "c", "d", "e", "f"])
        with self.assertRaises(ValueError):
            encode_header_fields(["4.01\n", "a", "b", "c", "d", "e", "f"])

    def test_pack_roundtrip_and_preserved_blocks(self):
        versions = ["4.01", "3.02-E00", "3.61-000", "1.80", "3.31", "1.00", "1.00"]
        small_images = [
            b"C1_HEADER_" + b"ABCD" * 300,
            b"C2_SUBCPU_" + bytes(range(256)) * 4,
            b"C3_DSPIMG_" + b"\x55\xaa" * 512,
            b"C4_EXTROM_" + b"\xff" * 4096 + b"UI_TILE" * 64,
        ]
        dat = pack(small_images, versions)
        unpacked, manifest = unpack(dat)
        self.assertEqual(manifest["header_versions"], versions)
        self.assertEqual(manifest["trailer_hex"], "3867")
        self.assertEqual([bytes(img) for _, img in unpacked], small_images)
        self.assertEqual(
            [c["initial_feedback"] for c in manifest["components"]],
            list(header_feedbacks(versions)),
        )

        # Preserved blocks reproduce the exact DAT byte-for-byte.
        blocks = [blk for blk, _ in extract_stored_blocks(dat)]
        repacked = pack(small_images, versions, preserved_blocks=blocks)
        self.assertEqual(repacked, dat)

        # Reject a preserved block whose decoded content does not match.
        bad_images = list(small_images)
        bad_images[1] = b"X" * len(small_images[1])
        with self.assertRaises(ValueError):
            pack(bad_images, versions, preserved_blocks=blocks)

    def test_lzss_and_radio_incremental_stream_match(self):
        # Include long RLE runs, 4096-byte periodic repeats, and pseudo-random patterns.
        pattern = (
            b"PREFIX0123456789"
            + b"\xff" * 2048
            + bytes((i * 37 + 13) & 0xFF for i in range(4200))
            + b"REPEAT_4096_"
            + b"\x00" * 4085
            + b"REPEAT_4096_TAIL"
        )
        compressed = compress(pattern)
        self.assertEqual(compressed[0], 0xFF)
        self.assertEqual(bytes(decompress(compressed, len(pattern))), pattern)

        cipher = bytes(autokey_encode(compressed, 0x43))
        autokey = RadioAutokey(0x43, 0x43)
        lzss = RadioLzss()
        in_buf = bytearray()
        out_buf = bytearray()
        decoded = bytearray()
        pos = 0
        while len(decoded) < len(pattern):
            while len(in_buf) <= 0x400 and pos < len(cipher):
                take = min(0x200, len(cipher) - pos)
                in_buf.extend(autokey.decrypt_into(cipher[pos:pos + take]))
                pos += take
            need = min(0x200, len(pattern) - len(decoded))
            if len(out_buf) < need:
                chunk, used = lzss.decompress_chunk(in_buf, need - len(out_buf))
                del in_buf[:used]
                out_buf.extend(chunk)
            decoded.extend(out_buf[:need])
            del out_buf[:need]
        self.assertEqual(bytes(decoded), pattern)
        self.assertEqual(len(in_buf), 0)
        self.assertEqual(len(out_buf), 0)

    def test_validate_bank1_version_rejects_stock_331(self):
        with self.assertRaises(ValueError):
            _validate_bank1_version("3.31")
        with self.assertRaises(ValueError):
            _validate_bank1_version("   ")
        self.assertEqual(_validate_bank1_version("3.32"), b"3.32    ")

    def test_synthetic_forward_install_and_stock_rollback_simulation(self):
        stock_images, stock_versions = _make_synthetic_radio_components()
        stock_dat = pack(stock_images, stock_versions)
        stock_blocks = [blk for blk, _ in extract_stored_blocks(stock_dat)]
        stock_state = RadioFlashState.from_dat(stock_dat)
        self.assertTrue(post_boot_version_audit(stock_state)["passed"])

        # Negative test 1: Keeping Field 5 == "3.31" skips Bank 1 completely!
        c4_unbumped = bytearray(stock_images[3])
        c4_unbumped[0x040000:0x040020] = b"MODIFIED_UI_RASTER_PAYLOAD_99999"
        dat_unbumped = pack(
            [stock_images[0], stock_images[1], stock_images[2], bytes(c4_unbumped)],
            stock_versions,
            preserved_blocks=(stock_blocks[0], stock_blocks[1], stock_blocks[2], None),
        )
        unbumped_state, unbumped_sim = simulate_radio_update(dat_unbumped, stock_state)
        self.assertEqual(unbumped_sim["dirty_flags"], [1, 0, 0, 0, 0, 0, 0])
        self.assertFalse(unbumped_sim["extrom_updated"])
        self.assertEqual(unbumped_state.component4[0x040000:0x040020], b"STOCK_UI_RASTER_PAYLOAD_01234567")

        # Negative test 2: Bumping Field 5 & comp4 marker WITHOUT updating comp1 0x05444f fails post-boot audit!
        c4_beta = bytearray(stock_images[3])
        c4_beta[0x040000:0x040020] = b"MODIFIED_UI_RASTER_PAYLOAD_99999"
        c4_beta[COMP4_BANK1_MARKER_OFFSET:COMP4_BANK1_MARKER_OFFSET + 16] = b"DX3867 V3.32    "
        beta_versions = list(stock_versions)
        beta_versions[4] = "3.32"
        dat_mismatched = pack(
            [stock_images[0], stock_images[1], stock_images[2], bytes(c4_beta)],
            beta_versions,
            preserved_blocks=(stock_blocks[0], stock_blocks[1], stock_blocks[2], None),
        )
        _, mismatch_sim = simulate_radio_update(dat_mismatched, stock_state)
        self.assertFalse(mismatch_sim["post_boot_version_audit"]["passed"])
        self.assertTrue(mismatch_sim["post_boot_version_audit"]["flags"]["bank1_mismatch"])

        # Positive test: Coordinated Bank-0 + Bank-1 bump (Fields 4 & 5, comp4 0x01fff0 & 0xeffff0,
        # comp1 0x054460 & 0x05b5e8 & 0x05444f) with preserved comp1[0x09..0x10] == "3.31    ".
        c1_beta = bytearray(stock_images[0])
        c1_beta[0x041790:0x041794] = b"\x12\x34\x56\x78"  # simulated UI theme edit
        c1_beta[COMP1_AUDIT_BANK0_MARKER_OFFSET:COMP1_AUDIT_BANK0_MARKER_OFFSET + 16] = b"DX3867 V1.81    "
        c1_beta[COMP1_DISPLAY_BANK0_MARKER_OFFSET:COMP1_DISPLAY_BANK0_MARKER_OFFSET + 16] = b"DX3867 V1.81    "
        c1_beta[COMP1_AUDIT_BANK1_MARKER_OFFSET:COMP1_AUDIT_BANK1_MARKER_OFFSET + 16] = b"DX3867 V3.32    "
        c4_beta_full = bytearray(c4_beta)
        c4_beta_full[0x000000:0x000020] = b"MODIFIED_BANK0_ICON_PAYLOAD_1234"
        c4_beta_full[COMP4_BANK0_MARKER_OFFSET:COMP4_BANK0_MARKER_OFFSET + 16] = b"DX3867 V1.81    "
        beta_versions_full = list(beta_versions)
        beta_versions_full[3] = "1.81"
        dat_beta = pack(
            [bytes(c1_beta), stock_images[1], stock_images[2], bytes(c4_beta_full)],
            beta_versions_full,
            preserved_blocks=(None, stock_blocks[1], stock_blocks[2], None),
        )
        beta_state, forward_sim = simulate_radio_update(dat_beta, stock_state)
        self.assertEqual(forward_sim["dirty_flags"], [1, 0, 0, 1, 1, 0, 0])
        self.assertEqual(forward_sim["bank_dirty_mask"], "0x0c")
        self.assertEqual(forward_sim["preflash_md5_checked_components"], [1, 4])
        self.assertTrue(forward_sim["boot_block_untouched"])
        self.assertFalse(forward_sim["sub_cpu_updated"])
        self.assertFalse(forward_sim["dsp_updated"])
        self.assertTrue(forward_sim["extrom_updated"])
        self.assertTrue(forward_sim["comp4_stream_md5_verified"])
        self.assertTrue(forward_sim["post_boot_version_audit"]["passed"])
        self.assertEqual(beta_state.component1, bytes(c1_beta))
        self.assertEqual(beta_state.component4, bytes(c4_beta_full))
        # Sectors 0 (Bank 0), 2 (Bank 1 UI payload), and 0x77 (Bank 1 marker) should be programmed!
        self.assertEqual(forward_sim["extrom_sector_indices"], [0, 2, 0x77])

        # Negative test: Forgetting to update 0x05b5e8 (display renderer Bank-0 check) fails audit!
        bad_disp_c1 = bytearray(beta_state.component1)
        bad_disp_c1[COMP1_DISPLAY_BANK0_MARKER_OFFSET:COMP1_DISPLAY_BANK0_MARKER_OFFSET + 16] = b"DX3867 V1.80    "
        bad_disp_audit = post_boot_version_audit(
            RadioFlashState(
                component1=bytes(bad_disp_c1),
                component4=beta_state.component4,
                sub_version=beta_state.sub_version,
                dsp_version=beta_state.dsp_version,
            )
        )
        self.assertFalse(bad_disp_audit["passed"])
        self.assertTrue(bad_disp_audit["flags"]["display_bank0_mismatch"])

        # Rollback with official stock DAT restores every single byte of flash cleanly.
        rollback_state, rollback_sim = simulate_radio_update(stock_dat, beta_state)
        self.assertEqual(rollback_sim["dirty_flags"], [1, 0, 0, 1, 1, 0, 0])
        self.assertEqual(rollback_sim["preflash_md5_checked_components"], [1, 4])
        self.assertTrue(rollback_sim["boot_block_untouched"])
        self.assertTrue(rollback_sim["post_boot_version_audit"]["passed"])
        self.assertEqual(rollback_state.component1, stock_state.component1)
        self.assertEqual(rollback_state.component4, stock_state.component4)
        self.assertEqual(rollback_sim["extrom_sector_indices"], [0, 2, 0x77])

        # Negative test 3: Raising installed comp1[0x09..0x10] above "4.01    " blocks stock rollback!
        bad_floor_c1 = bytearray(beta_state.component1)
        bad_floor_c1[COMP1_MIN_FLOOR_OFFSET:COMP1_MIN_FLOOR_OFFSET + 8] = b"4.02    "
        bad_floor_state = RadioFlashState(
            component1=bytes(bad_floor_c1),
            component4=beta_state.component4,
            sub_version=beta_state.sub_version,
            dsp_version=beta_state.dsp_version,
        )
        with self.assertRaisesRegex(ValueError, "Stage 5"):
            simulate_radio_update(stock_dat, bad_floor_state)

    def test_pack_beta_cli_requires_risk_flag(self):
        proc = subprocess.run(
            [
                sys.executable,
                str(ROOT / "tools/id52_pack_beta.py"),
                "dummy.dat",
                "out.dat",
                "--patch",
                "dummy.json",
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("--accept-hardware-risk", proc.stderr)


if __name__ == "__main__":
    unittest.main()
