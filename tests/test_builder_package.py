import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("package_builder", ROOT / "tools/package_builder.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class SourceDistributionTests(unittest.TestCase):
    def test_source_zip_is_repeatable_and_keeps_notices(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            (root / "script.py").write_text("print('fixture')\n")
            (root / "LICENSE").write_text("Fixture notice\n")
            (root / "docs" / "media").mkdir(parents=True)
            (root / "docs" / "media" / "hero.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            with patch.object(module, "ROOT", root), patch.object(
                module.subprocess, "check_output", return_value=b"script.py\0LICENSE\0docs/media/hero.png\0"
            ):
                module.package(root / "first.zip")
                module.package(root / "second.zip")
                self.assertEqual((root / "first.zip").read_bytes(), (root / "second.zip").read_bytes())
                with zipfile.ZipFile(root / "first.zip") as archive:
                    self.assertEqual(
                        archive.namelist(),
                        ["ID52Mod/LICENSE", "ID52Mod/docs/media/hero.png", "ID52Mod/script.py"],
                    )
                with self.assertRaises(FileExistsError):
                    module.package(root / "first.zip")
            for forbidden in (b"component1.bin\0", b"extracted/image-001.png\0", b"beta5.id52patch\0"):
                with patch.object(module.subprocess, "check_output", return_value=forbidden):
                    with self.assertRaisesRegex(ValueError, "binary/research"):
                        module.package(root / "bad.zip")
            self.assertFalse((root / "bad.zip").exists())
