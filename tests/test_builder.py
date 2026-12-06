import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod import builder
from id52mod.container import digest, unpack
from id52mod.resources import Raster
from test_firmware import synthetic_container

REAL_RUN_PROCESS = builder.run_process


class BuilderTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "official fixture.dat"
        self.source.write_bytes(synthetic_container())
        _, self.manifest = unpack(self.source.read_bytes())
        for mocked in (
            patch("id52mod.builder.references", return_value={"1.27": self.manifest}),
            patch("id52mod.builder.doctor", return_value={"fixture": True}),
            patch("id52mod.ui_patch.read_fonts", return_value=("1.27", [])),
            patch("id52mod.ui_patch.Layout.images", [Raster(0, 2, 2)]),
            patch("id52mod.builder.run_process", side_effect=self.run_stage),
        ):
            mocked.start()
            self.addCleanup(mocked.stop)

    def run_stage(self, arguments, log, cancel):
        from PIL import Image

        if cancel.is_set():
            raise builder.BuildCancelled()
        if str(arguments[0]).endswith("artwork.py"):
            output = Path(arguments[arguments.index("--out") + 1])
            output.mkdir()
            Image.new("RGB", (2, 2), "#cc8811").save(output / "replacement.png")
            builder.write_json(output / "recipe.json", {"edits": [
                {"selector": {"kind": "image", "id": 0, "preserve": []}, "png": "replacement.png"}]})
        else:
            output = Path(arguments[-1])
            (output / "resources").mkdir(parents=True)
            (output / "resources/index.html").write_text("Fixture review")
        log.write_text("Fixture stage\n")

    def run_build(self, name="output", **kwargs):
        return builder.build(self.source, self.root / "font fixture.otf", self.root / name, **kwargs)

    def test_build_uses_real_patch_validation_reversal_and_preserves_input(self):
        report = self.run_build()
        self.assertTrue(all(report["verification"].values()))
        self.assertEqual(self.source.read_bytes(), synthetic_container())
        for number in (2, 3):
            self.assertEqual((self.root / f"output/original/component{number}.bin").read_bytes(),
                             (self.root / f"output/edited/component{number}.bin").read_bytes())
        self.assertEqual(report["modified_spans"][0]["size"], 8)
        repeated = self.run_build("second")
        for name in ("patch.json", "edited/component1.bin", "edited/component4.bin"):
            self.assertEqual(report["output_sha256"][name], repeated["output_sha256"][name])

    def test_failure_and_cancellation_remove_only_owned_outputs(self):
        with patch("id52mod.builder.run_process", side_effect=ValueError("fixture failure")):
            with self.assertRaisesRegex(ValueError, "fixture failure"):
                self.run_build()
        self.assertFalse((self.root / "output").exists())
        cancel = threading.Event()
        def progress(stage, **detail):
            if stage == "Generating artwork":
                cancel.set()
        with self.assertRaises(builder.BuildCancelled):
            self.run_build(cancel=cancel, progress=progress)
        self.assertFalse((self.root / "output").exists())
        existing = self.root / "existing"
        existing.mkdir()
        (existing / "keep.txt").write_text("keep")
        with self.assertRaisesRegex(ValueError, "already exists"):
            self.run_build("existing")
        self.assertEqual((existing / "keep.txt").read_text(), "keep")
        self.assertTrue(self.source.exists())

    def test_modified_source_bad_options_and_manifest_mismatch_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "independent profile"):
            self.run_build(profile="menu+operator")
        self.source.write_bytes(self.source.read_bytes()[:-1] + b"X")
        with self.assertRaisesRegex(ValueError, "Unsupported or modified"):
            self.run_build()
        self.source.write_bytes(synthetic_container())
        reference = self.manifest | {"trailer_hex": "abcd"}
        with patch("id52mod.builder.references", return_value={"1.27": reference}):
            with self.assertRaisesRegex(ValueError, "complete decoded manifest"):
                self.run_build()
        self.assertFalse((self.root / "output").exists())

    def test_actual_subprocess_is_terminated_on_cancel(self):
        cancel = threading.Event()
        cancel.set()
        # Bypass the fixture stage adapter to exercise real process cleanup.
        original = REAL_RUN_PROCESS
        with self.assertRaises(builder.BuildCancelled):
            original(["-c", "import time; time.sleep(30)"], self.root / "child.log", cancel)

    def test_non_ui_change_and_nonreproducible_artwork_are_rejected(self):
        with self.assertRaisesRegex(ValueError, "outside UI"):
            builder.unchanged_outside(b"abcd", b"abXd", [], "component2")
        original = builder.create_patch
        calls = 0
        def changed(layout, replacements):
            nonlocal calls
            report = original(layout, replacements)
            calls += 1
            if calls == 2:
                report["release"] = "unexpected"
            return report
        with patch("id52mod.builder.create_patch", side_effect=changed):
            with self.assertRaisesRegex(ValueError, "Repeated artwork"):
                self.run_build()
        self.assertFalse((self.root / "output").exists())
