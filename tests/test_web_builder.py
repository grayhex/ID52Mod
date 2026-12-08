"""Check the staged Pages payload and the browser build's release checks."""

import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_release_pipeline import _make_synthetic_dat_pair

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from package_web_builder import SITE_FILES, stage_site
from id52mod.byof_patch import create_byof_patch
from id52mod.container import digest
from id52mod.release_config import get_release_entry, load_registry


class WebBuilderTests(unittest.TestCase):
    def test_default_site_excludes_all_release_artifacts_and_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "site"
            stage_site(site)
            self.assertEqual(
                {p.name for p in site.iterdir()},
                set(SITE_FILES) | {".nojekyll", "catalog.json", "id52_patcher.js"},
            )
            catalog = json.loads((site / "catalog.json").read_text(encoding="utf-8"))
            self.assertFalse(catalog["enabled"])
            self.assertEqual(catalog["releases"], [])
            self.assertEqual(
                {s["version"]: s["sha256"] for s in catalog["sources"]},
                {version: source["dat_sha256"] for version, source in load_registry()["official_sources"].items()},
            )
            self.assertEqual(
                (site / "id52_patcher.js").read_bytes(),
                (ROOT / "web/byof-poc/id52_patcher.js").read_bytes(),
            )

    def test_explicit_release_manifest_and_browser_integrity(self):
        registry, entry = get_release_entry("beta-5")
        stock, target = _make_synthetic_dat_pair()
        registry["official_sources"]["1.27"]["dat_sha256"] = digest(stock)
        patch_bytes, _ = create_byof_patch(stock, target, mod_version=entry["label"], release="1.27")
        manifest = {
            "schema": 1,
            "format": "id52mod-release-manifest-v1",
            "release_id": entry["id"],
            "mod_version": entry["label"],
            "base_release": "1.27",
            "source": {"dat_sha256": digest(stock)},
            "hardware_status": "pending_hardware_test",
            "artifacts": {
                "patch_filename": entry["patch_filename"],
                "patch_size_bytes": len(patch_bytes),
                "patch_sha256": digest(patch_bytes),
                "output_dat_filename": entry["dat_filename"],
                "output_dat_size_bytes": len(target),
                "output_dat_sha256": digest(target),
            },
            "verification": dict.fromkeys((
                "byof_python_roundtrip_bit_exact", "forward_install_simulated",
                "stock_rollback_simulated_bit_exact", "boot_block_untouched",
                "components_2_3_verbatim", "ui_regression_passed",
            ), True),
        }
        with tempfile.TemporaryDirectory() as tmp, \
                patch("package_web_builder.load_registry", return_value=registry), \
                patch("package_web_builder.get_release_entry", return_value=(registry, entry)):
            root = Path(tmp)
            site = root / "site"
            (root / "stock.dat").write_bytes(stock)
            bundle_patch = root / entry["patch_filename"]
            bundle_patch.write_bytes(patch_bytes)
            manifest_path = root / "release-manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hardware-verified"):
                stage_site(site, [root])
            self.assertFalse(site.exists())

            manifest["hardware_status"] = "hardware_verified"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            bundle_patch.write_bytes(patch_bytes + b"x")
            with self.assertRaisesRegex(ValueError, "Patch does not match"):
                stage_site(site, [root])
            self.assertFalse(site.exists())

            bundle_patch.write_bytes(patch_bytes)
            stage_site(site, [root])
            catalog = json.loads((site / "catalog.json").read_text(encoding="utf-8"))
            self.assertTrue(catalog["enabled"])
            self.assertEqual(len(catalog["releases"]), 1)
            release = catalog["releases"][0]
            self.assertEqual((site / release["patchPath"]).read_bytes(), patch_bytes)
            self.assertEqual(list(site.rglob("*.dat")), [])

            node = shutil.which("node")
            if node:
                script = """
import assert from "node:assert/strict";
import fs from "node:fs/promises";
const [site, dir] = process.argv.slice(1).map(url => new URL(url));
const {buildFirmware, inspectFirmware, maxDatBytes} = await import(new URL("firmware.js", site));
const catalog = JSON.parse(await fs.readFile(new URL("catalog.json", site), "utf8"));
const release = catalog.releases[0];
const patch = await fs.readFile(new URL(release.patchPath, site));
const file = new File([await fs.readFile(new URL("stock.dat", dir))], "stock.dat");
const {bytes} = await inspectFirmware(file, catalog.sources);
await assert.rejects(inspectFirmware(new File(["wrong"], "fake.dat"), catalog.sources), /unknownFile/);
await assert.rejects(inspectFirmware({name: "big.dat", size: maxDatBytes + 1}, catalog.sources), /invalidFile/);
await assert.rejects(buildFirmware(bytes, patch.subarray(1), release), /invalidPatch/);
await assert.rejects(buildFirmware(bytes, patch, {...release, outputSize: 1}), /invalidOutput/);
const result = await buildFirmware(bytes, patch, release);
await fs.writeFile(new URL("result.dat", dir), result);
"""
                proc = subprocess.run(
                    [node, "--input-type=module", "-e", script, site.as_uri() + "/", root.as_uri() + "/"],
                    capture_output=True, text=True, timeout=30,
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertEqual((root / "result.dat").read_bytes(), target)
