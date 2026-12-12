"""Tests for Issue #54: release registry, zero-proprietary .id52patch, and JS BYOF PoC parity."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.beta_firmware import COMP1_BOOT_BLOCK_OFFSET
from id52mod.byof_patch import apply_byof_patch, create_byof_patch, parse_byof_patch
from id52mod.container import digest, extract_stored_blocks, pack, unpack
from id52mod.release_config import get_release_entry, load_registry, validate_registry
from id52mod.release_pipeline import build_release_bundle


def _make_synthetic_dat_pair():
    """Build a synthetic 4-component ID-52 DAT pair (stock & modified) with realistic layout."""
    c1_stock = bytearray(b"\x55" * 0x200000)
    c1_stock[COMP1_BOOT_BLOCK_OFFSET:] = b"\xAA" * 0x2000
    c2_stock = bytes([0x11, 0x22, 0x33, 0x44] * 1024)
    c3_stock = bytes([0x77, 0x88, 0x99, 0x00] * 1024)
    c4_stock = bytearray(b"\x33" * 0x40000)

    stock_versions = ["1.27", "1.00", "1.00", "1.80", "3.31", "1.00", "1.00"]
    stock_dat = pack(
        [
            ("component1.bin", bytes(c1_stock)),
            ("component2.bin", c2_stock),
            ("component3.bin", c3_stock),
            ("component4.bin", bytes(c4_stock)),
        ],
        stock_versions,
        verify=True,
    )

    c1_mod = bytearray(c1_stock)
    c1_mod[0x1000:0x1040] = b"ID52MOD_UI_TEXT_SPAN" + bytes(range(44))
    c1_mod[0x1A0000:0x1A0080] = bytes((i * 7) & 0xFF for i in range(128))
    c4_mod = bytearray(c4_stock)
    c4_mod[0x00100:0x00180] = bytes((i * 13) & 0xFF for i in range(128))
    c4_mod[0x20000:0x20100] = bytes((i * 3 + 5) & 0xFF for i in range(256))

    stock_blocks = [b for b, _ in extract_stored_blocks(stock_dat)]
    mod_versions = ["1.27", "1.00", "1.00", "1.86", "3.37", "1.00", "1.00"]
    mod_dat = pack(
        [
            ("component1.bin", bytes(c1_mod)),
            ("component2.bin", c2_stock),
            ("component3.bin", c3_stock),
            ("component4.bin", bytes(c4_mod)),
        ],
        mod_versions,
        preserved_blocks=(None, stock_blocks[1], stock_blocks[2], None),
        verify=True,
    )
    return stock_dat, mod_dat


class TestReleaseEngineering(unittest.TestCase):
    def test_centralized_registry_schema_and_current_release(self):
        reg, current = get_release_entry()
        self.assertEqual(reg["schema"], 1)
        self.assertEqual(current["id"], "beta-8.1")
        self.assertEqual(current["base_release"], "1.27")
        self.assertTrue(current["native_beta4"])
        self.assertEqual(current["bank0_version"], "1.95")
        self.assertEqual(current["bank1_version"], "3.46")
        self.assertEqual(current["safe_mode_key"], "SQL")

        # Negative test: historical native release IDs cannot be rebuilt from current Beta 6 overlay
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, "Historical native release"):
                build_release_bundle(
                    Path(tmp) / "fake.dat",
                    Path(tmp) / "fake.otf",
                    Path(tmp) / "out",
                    release_id="beta-4.9",
                    accept_hardware_risk=True,
                )

        # Negative test: reject native_beta4 on 1.26
        bad = json.loads(json.dumps(reg))
        bad["official_sources"]["1.26"]["native_rx_supported"] = True
        with self.assertRaises(ValueError):
            validate_registry(bad)

    def test_byof_patch_roundtrip_zero_proprietary_and_safety_guards(self):
        stock_dat, mod_dat = _make_synthetic_dat_pair()
        patch_bytes, header = create_byof_patch(
            stock_dat,
            mod_dat,
            mod_version="beta 4.9",
            release="1.27",
            native_rx_enabled=True,
            safe_mode_key="SQL",
        )
        # Compact & zero unmodified stock bytes (0x55/0x33/0xAA fill not stored!)
        self.assertLess(len(patch_bytes), 4096)
        self.assertGreaterEqual(header["edit_count"], 4)
        self.assertLessEqual(header["total_patched_bytes"], 64 + 128 + 128 + 256)
        parsed_hdr, records = parse_byof_patch(patch_bytes)
        self.assertEqual(parsed_hdr["target_dat_sha256"], digest(mod_dat))
        self.assertTrue(all(comp_idx in (0, 3) for comp_idx, _, _ in records))

        # Python apply reproduces mod_dat bit-for-bit
        rebuilt, info = apply_byof_patch(stock_dat, patch_bytes)
        self.assertEqual(rebuilt, mod_dat)
        self.assertTrue(info["bit_exact_match"])

        # Wrong source DAT is rejected immediately
        wrong_src = bytearray(stock_dat)
        wrong_src[-1] ^= 0x01
        with self.assertRaises(ValueError):
            apply_byof_patch(bytes(wrong_src), patch_bytes)

        # Boot block modification is strictly refused during patch creation
        c1_bad = bytearray(b"\x55" * 0x200000)
        c1_bad[COMP1_BOOT_BLOCK_OFFSET:] = b"\xBB" * 0x2000
        bad_dat = pack(
            [
                ("component1.bin", bytes(c1_bad)),
                ("component2.bin", bytes([0x11, 0x22, 0x33, 0x44] * 1024)),
                ("component3.bin", bytes([0x77, 0x88, 0x99, 0x00] * 1024)),
                ("component4.bin", b"\x33" * 0x40000),
            ],
            ["1.27", "1.00", "1.00", "1.86", "3.37", "1.00", "1.00"],
            verify=True,
        )
        with self.assertRaises(ValueError):
            create_byof_patch(stock_dat, bad_dat, mod_version="bad", release="1.27")

    def test_browser_js_byof_patcher_bit_exact_parity_with_python(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("Node.js not available on PATH for JS BYOF parity test")
        stock_dat, mod_dat = _make_synthetic_dat_pair()
        patch_bytes, _ = create_byof_patch(
            stock_dat,
            mod_dat,
            mod_version="beta 4.9",
            release="1.27",
            native_rx_enabled=True,
            safe_mode_key="SQL",
        )
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            src_p = tdir / "stock.dat"
            pat_p = tdir / "test.id52patch"
            out_p = tdir / "out_js.dat"
            src_p.write_bytes(stock_dat)
            pat_p.write_bytes(patch_bytes)
            js_module = (ROOT / "web" / "byof-poc" / "id52_patcher.js").as_uri()
            script = (
                f"import fs from 'node:fs';\n"
                f"import {{ applyId52Patch }} from {json.dumps(js_module)};\n"
                f"const stock = fs.readFileSync({json.dumps(str(src_p))});\n"
                f"const patch = fs.readFileSync({json.dumps(str(pat_p))});\n"
                f"const res = await applyId52Patch(stock, patch);\n"
                f"fs.writeFileSync({json.dumps(str(out_p))}, res.outputDat);\n"
                f"console.log(JSON.stringify({{ sha: res.outputSha256, ok: res.bitExactMatch }}));\n"
            )
            proc = subprocess.run(
                [node, "--input-type=module", "-e", script],
                capture_output=True,
                text=True,
                check=True,
            )
            js_res = json.loads(proc.stdout.strip())
            self.assertTrue(js_res["ok"])
            self.assertEqual(js_res["sha"], digest(mod_dat))
            self.assertEqual(out_p.read_bytes(), mod_dat)

    def test_byof_optional_preload_packs_mr_flag_roundtrip(self):
        """Beta 8.1: Optional preload_packs_mr flag toggles a single verified byte in both Python & JS BYOF patchers."""
        stock_dat, mod_off_dat = _make_synthetic_dat_pair()
        # Construct synthetic ON variant differing ONLY at component1 offset 0x1A0010 (0x00 -> 0x01)
        stock_imgs, _ = unpack(stock_dat)
        stock_blocks = [b for b, _ in extract_stored_blocks(stock_dat)]
        off_imgs, off_manifest = unpack(mod_off_dat)
        off_versions = off_manifest["header_versions"]
        c1_on = bytearray(off_imgs[0][1])
        flag_off = 0x1A0000  # synthetic c1_mod[0x1A0000] == 0x00 (default_byte)
        c1_on[flag_off] = 0x01
        mod_on_dat = pack(
            [
                ("component1.bin", bytes(c1_on)),
                ("component2.bin", stock_imgs[1][1]),
                ("component3.bin", stock_imgs[2][1]),
                ("component4.bin", off_imgs[3][1]),
            ],
            off_versions,
            preserved_blocks=(None, stock_blocks[1], stock_blocks[2], None),
            verify=True,
        )
        patch_bytes, hdr = create_byof_patch(
            stock_dat,
            mod_off_dat,
            mod_version="beta 8.1",
            release="1.27",
            native_rx_enabled=True,
            safe_mode_key="SQL",
            optional_features={
                "preload_packs_mr": {
                    "component": 0,
                    "offset": flag_off,
                    "default_byte": 0,
                    "enabled_byte": 1,
                    "enabled_component1_sha256": digest(bytes(c1_on)),
                    "enabled_dat_sha256": digest(mod_on_dat),
                    "enabled_dat_size": len(mod_on_dat),
                }
            },
        )
        self.assertIn("preload_packs_mr", hdr["optional_features"])

        # Python apply: OFF matches mod_off_dat, ON matches mod_on_dat bit-for-bit!
        rebuilt_off, info_off = apply_byof_patch(stock_dat, patch_bytes, preload_packs_mr=False)
        self.assertEqual(rebuilt_off, mod_off_dat)
        self.assertFalse(info_off["preload_packs_mr"])
        rebuilt_on, info_on = apply_byof_patch(stock_dat, patch_bytes, preload_packs_mr=True)
        self.assertEqual(rebuilt_on, mod_on_dat)
        self.assertTrue(info_on["preload_packs_mr"])

        # Node.js parity check for BOTH OFF and ON!
        node = shutil.which("node")
        if node:
            with tempfile.TemporaryDirectory() as tmp:
                tdir = Path(tmp)
                src_p = tdir / "stock.dat"
                pat_p = tdir / "opt.id52patch"
                src_p.write_bytes(stock_dat)
                pat_p.write_bytes(patch_bytes)
                js_module = (ROOT / "web" / "byof-poc" / "id52_patcher.js").as_uri()
                script = (
                    f"import fs from 'node:fs';\n"
                    f"import {{ applyId52Patch }} from {json.dumps(js_module)};\n"
                    f"const stock = fs.readFileSync({json.dumps(str(src_p))});\n"
                    f"const patch = fs.readFileSync({json.dumps(str(pat_p))});\n"
                    f"const rOff = await applyId52Patch(stock, patch, {{ preloadPacksMr: false }});\n"
                    f"const rOn = await applyId52Patch(stock, patch, {{ preloadPacksMr: true }});\n"
                    f"console.log(JSON.stringify({{ offSha: rOff.outputSha256, onSha: rOn.outputSha256, offFlag: rOff.preloadPacksMr, onFlag: rOn.preloadPacksMr }}));\n"
                )
                proc = subprocess.run(
                    [node, "--input-type=module", "-e", script],
                    capture_output=True,
                    text=True,
                    check=True,
                )
                js_res = json.loads(proc.stdout.strip())
                self.assertEqual(js_res["offSha"], digest(mod_off_dat))
                self.assertEqual(js_res["onSha"], digest(mod_on_dat))
                self.assertFalse(js_res["offFlag"])
                self.assertTrue(js_res["onFlag"])


if __name__ == "__main__":
    unittest.main()
