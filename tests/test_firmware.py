import hashlib
import json
from pathlib import Path
import random
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.analysis import compare, inspect_component
from id52mod.codecs import autokey_encode, compress, deobfuscate, decompress
from id52mod.container import MAX_DECODED_SIZE, read_source, unpack


def synthetic_container(payloads=None, *, trailer=b"\x38\x67"):
    if payloads is None:
        payloads = [bytes([index]) * 8 for index in range(1, 5)]
    # Independent Autokey calculation with literal-only flags.
    blocks = []
    for payload in payloads:
        previous = 42
        stored = bytearray()
        for index, value in enumerate(b"\xff" + payload):
            stored.append(value ^ ((previous + index - 0xBD) % 256))
            previous = value
        blocks.append(stored)
    header = bytes.fromhex("33886677") + b"1.00    " * 7
    header += b"".join(struct.pack(">II", len(block), 8) for block in blocks)
    return header + b"".join(block + hashlib.md5(block).digest() for block in blocks) + trailer


class CodecTests(unittest.TestCase):
    def test_autokey_known_vector(self):
        stored = bytes.fromhex("9202c4cb")
        plain = b"\xff\x41\x42\x43"
        self.assertEqual(deobfuscate(stored), (plain, 42))
        self.assertEqual(autokey_encode(plain, 42), stored)

    def test_autokey_rejects_empty_input(self):
        with self.assertRaisesRegex(ValueError, "Empty Autokey"):
            deobfuscate(b"")

    def test_lzss_literal_and_overlap(self):
        self.assertEqual(decompress(b"\x07ABC\xee\xf6", 12), b"ABCABCABCABC")

    def test_lzss_wraparound(self):
        self.assertEqual(
            decompress(b"\xffabcdefgh\xffijklmnop\x03qr\xfe\xf1", 22),
            b"abcdefghijklmnopqrqrqr",
        )

    def test_lzss_rejects_invalid_streams(self):
        for stream, size, message in [
            (b"", 1, "Truncated LZSS flag"),
            (b"\x01", 1, "Truncated literal"),
            (b"\x00\xee", 3, "Truncated match"),
            (b"\x00\xee\xf0", 2, "Match exceeds declared length"),
            (b"\xffab", 1, "Unconsumed compressed bytes"),
            (b"\x00", 0, "Unexpected output size"),
            (b"\x00", MAX_DECODED_SIZE + 1, "Unexpected output size"),
        ]:
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    decompress(stream, size)

    def test_experimental_roundtrip(self):
        random_bytes = random.Random(127).randbytes(18000)
        for data in [b"\0", b"01234567", b"012345678", b"A" * 10000,
                     b"abc" * 10000, random_bytes, random_bytes[:4096] * 5]:
            with self.subTest(size=len(data)):
                stream = compress(bytearray(data))
                self.assertEqual(stream[0], 0xFF)
                recovered, feedback = deobfuscate(autokey_encode(stream, 197))
                self.assertEqual(feedback, 197)
                self.assertEqual(recovered, stream)
                self.assertEqual(decompress(recovered, len(data)), data)
        self.assertLess(len(compress(b"A" * 10000)), 2000)


class ContainerTests(unittest.TestCase):
    def test_unpack_and_manifest(self):
        raw = synthetic_container()
        images, report = unpack(raw)
        self.assertEqual([bytes(image) for _, image in images],
                         [bytes([index]) * 8 for index in range(1, 5)])
        self.assertEqual(report["input_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertEqual(report["header_versions"], ["1.00"] * 7)
        self.assertEqual(report["trailer_hex"], "3867")
        self.assertEqual([entry["offset"] for entry in report["components"]], [92, 117, 142, 167])
        for (_, data), entry in zip(images, report["components"]):
            self.assertEqual(entry["decoded_sha256"], hashlib.sha256(data).hexdigest())
            self.assertTrue(entry["lzss_consumed_all_bytes"])
            self.assertTrue(entry["autokey_roundtrip"])

    def test_unknown_trailers_are_reported(self):
        for trailer in [b"", b"\x00", b"abc"]:
            with self.subTest(trailer=trailer):
                self.assertEqual(unpack(synthetic_container(trailer=trailer))[1]["trailer_hex"],
                                 trailer.hex())

    def test_invalid_headers_and_lengths(self):
        raw = synthetic_container()
        for damaged, message in [
            (raw[:91], "DAT signature"),
            (b"\x00" + raw[1:], "DAT signature"),
            (raw[:4] + b"\xff" + raw[5:], "Invalid ASCII"),
            (raw[:60] + b"\0" * 4 + raw[64:], "Invalid component length"),
            (raw[:60] + b"\xff" * 4 + raw[64:], "Invalid component length"),
            (raw[:64] + b"\xff" * 4 + raw[68:], "unexpected output size"),
            (raw[:-3], "Invalid component length"),
        ]:
            with self.subTest(message=message):
                with self.assertRaisesRegex(ValueError, message):
                    unpack(damaged)

    def test_corruption_detected_in_each_component(self):
        raw = synthetic_container()
        for index in range(4):
            offset = 92 + index * 25
            damaged = raw[:offset] + bytes([raw[offset] ^ 1]) + raw[offset + 1:]
            with self.subTest(index=index):
                with self.assertRaisesRegex(ValueError, f"Component {index + 1}: MD5 mismatch"):
                    unpack(damaged)

    def test_zip_entry_count_and_size(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "input.zip"
            for names in [[], ["one.dat", "two.DAT"]]:
                with zipfile.ZipFile(path, "w") as archive:
                    for name in names:
                        archive.writestr(name, b"")
                with self.assertRaisesRegex(ValueError, "exactly one DAT"):
                    read_source(path)
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("nested/ONLY.DAT", b"firmware")
                archive.writestr("directory.dat", b"ignored text")
            with self.assertRaisesRegex(ValueError, "exactly one DAT"):
                read_source(path)
            with zipfile.ZipFile(path, "w") as archive:
                archive.writestr("directory.dat/", b"")
                archive.writestr("nested/ONLY.DAT", b"firmware")
            self.assertEqual(read_source(path), b"firmware")
            with patch("id52mod.container.MAX_DAT_SIZE", 3):
                with self.assertRaisesRegex(ValueError, "input size limit"):
                    read_source(path)
                path = Path(temp) / "input.dat"
                path.write_bytes(b"firmware")
                with self.assertRaisesRegex(ValueError, "input size limit"):
                    read_source(path)

    def test_compare_changed_and_unchanged_components(self):
        left = unpack(synthetic_container())
        right = unpack(synthetic_container([b"abcdefgh", b"\x02" * 8, b"\x03" * 8, b"\x04" * 8]))
        result = compare(left, right)
        self.assertEqual([value["decoded_equal"] for value in result["components"]],
                         [False, True, True, True])
        self.assertEqual(result["components"][0]["positional_byte_differences_including_extra_bytes"], 8)
        self.assertEqual(result["right"]["trailer_hex"], "3867")

    def test_inspect_aligned_words(self):
        data = bytes.fromhex("ffe00008") * 2 + b"Opening Picture\0"
        report = inspect_component(data, ["Opening Picture"], 0xFFE00000)
        self.assertEqual(report["references"], [{
            "text": "Opening Picture", "offset": 8, "candidate_address": 0xFFE00008,
            "aligned_word_offsets": [0, 4],
        }])


class CliTests(unittest.TestCase):
    def run_tool(self, name, *arguments):
        return subprocess.run([sys.executable, ROOT / "tools" / name, *arguments],
                              capture_output=True, text=True)

    def test_legacy_cli_accepts_dat_and_zip(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            raw = synthetic_container()
            dat = root / "input.dat"
            dat.write_bytes(raw)
            archive = root / "input.zip"
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.write(dat, "nested/input.DAT")
            for source, folder in [(dat, "dat"), (archive, "zip")]:
                output = root / folder
                run = self.run_tool("id52_unpack.py", source, output)
                self.assertEqual(run.returncode, 0, run.stderr)
                self.assertEqual(json.loads(run.stdout), json.loads((output / "manifest.json").read_text()))
                self.assertEqual((output / "component4.bin").read_bytes(), b"\4" * 8)

    def test_legacy_cli_corruption_has_no_output_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            raw = synthetic_container()
            source = root / "input.dat"
            source.write_bytes(raw[:94] + bytes([raw[94] ^ 1]) + raw[95:])
            output = root / "output"
            run = self.run_tool("id52_unpack.py", source, output)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("MD5 mismatch", run.stderr)
            self.assertFalse(output.exists())

    def test_verify_cli_detects_a_manifest_mismatch(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "input.dat"
            raw = synthetic_container()
            source.write_bytes(raw)
            reference = root / "reference.json"
            expected = unpack(raw)[1]
            reference.write_text(json.dumps(expected, sort_keys=True))
            run = self.run_tool("id52_research.py", "verify", source, reference)
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertEqual(json.loads(run.stdout)["components"], 4)
            expected["trailer_hex"] = "0000"
            reference.write_text(json.dumps(expected))
            run = self.run_tool("id52_research.py", "verify", source, reference)
            self.assertNotEqual(run.returncode, 0)
            self.assertIn("Reference manifest mismatch", run.stderr)
            self.assertIn("trailer_hex", run.stderr)


if __name__ == "__main__":
    unittest.main()
