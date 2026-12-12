from copy import deepcopy
import csv
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zlib

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from id52mod import frequency_packs as fp
from id52mod.companion_io import parse_memory_csv
import id52_frequency_packs as cli

MASTER = ROOT / "frequency-packs/ru.json"


class FrequencyPacks(unittest.TestCase):
    def setUp(self):
        self.doc = fp.load_catalog(MASTER)
        self.rows = fp.select(self.doc, ["RU-MOW", "RU-MOS"])

    def test_master_and_regions(self):
        self.assertEqual(MASTER.read_text(encoding="utf-8"), fp.catalog_text(self.doc))
        self.assertEqual(fp.validate(self.doc), 0)
        self.assertEqual({r["region"] for r in fp.select(self.doc)}, {"RU"})
        self.assertEqual({r["region"] for r in fp.select(self.doc, ["RU-MOW"])}, {"RU", "RU-MOW"})
        self.assertEqual(set(self.doc["groups"]), {r["group"] for r in self.doc["channels"]})
        for group, lo, count, step in (("lpd", 433075000, 69, 25000), ("pmr", 446006250, 8, 12500)):
            self.assertEqual([r["hz"] for r in fp.select(self.doc, groups=[group])],
                             [lo + step * n for n in range(count)])
        with self.assertRaises(ValueError):
            fp.select(self.doc, ["unknown"])
        with self.assertRaises(ValueError):
            fp.select(self.doc, groups=["air"])

    def test_aliases_are_searchable_without_double_scanning(self):
        matches = [r for r in self.rows if r["hz"] == 433500000]
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["aliases"][0]["source"], "iaru")
        uhf = fp.select(self.doc, groups=["uhf"])
        self.assertIn("U280 CALL", {r["name"] for r in uhf})
        self.doc["channels"].append(deepcopy(self.doc["channels"][0]))
        self.assertEqual(fp.validate(self.doc), 1)
        self.doc["channels"].reverse()
        self.assertEqual(fp.select(self.doc, ["RU-MOS", "RU-MOW"]), self.rows)
        self.doc["channels"][0]["name"] = "OTHER"
        with self.assertRaisesRegex(ValueError, "conflicting"):
            fp.validate(self.doc)

    def test_invalid_input_fails_closed(self):
        for key, value in (("hz", 145.5), ("hz", 27000000), ("hz", 174005000),
                           ("hz", 480000000), ("hz", 1000000000), ("hz", 433075001),
                           ("mode", "AM"), ("mode", "DMR"), ("name", "АБВ"), ("name", "=1+1"),
                           ("name", "12345678901234567"), ("group", "other"), ("source", "bad"),
                           ("purpose", ""), ("region", None), ("tx", True)):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                bad = deepcopy(self.doc)
                bad["channels"][0][key] = value
                fp.validate(bad)
        with self.assertRaises(ValueError):
            fp.object_without_duplicates([("hz", 1), ("hz", 2)])

    def test_binary_round_trip(self):
        blob = fp.encode(self.doc, self.rows)
        self.assertEqual(blob[:6], b"I52F\x01\x0b")
        self.assertLess(len(blob), 28 * len(self.rows) + 17)
        decoded = fp.decode(blob, self.doc)
        for row, item in zip(self.rows, decoded, strict=True):
            for key in ("hz", "name", "mode", "region", "group"):
                self.assertEqual(item[key], row[key])
            self.assertTrue(item["flags"] & fp.RX_ONLY)
            self.assertEqual(bool(item["flags"] & fp.A_ONLY), row["group"] in ("air", "river"))
        self.assertEqual(next(r for r in decoded if r["hz"] == 433500000)["groups"], ["lpd", "uhf"])

    def test_corruption_and_unsafe_flags(self):
        blob = fp.encode(self.doc, self.rows)
        for bad in (b"", blob[:-1], blob + b"\x00", blob[:-4] + bytes(4)):
            with self.assertRaises(ValueError):
                fp.decode(bad, self.doc)
        # Recompute CRC to exercise structural checks separately from transport damage.
        for offset, value in ((0, 0), (4, 2), (5, 0), (16, 255), (18, 0),
                              (19, 255), (20, 0), (21, 255), (22, 1)):
            body = bytearray(blob[:-4])
            body[offset] = value
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                fp.decode(body + fp.CRC.pack(zlib.crc32(body)), self.doc)

    def test_native_csv_capacity_and_precision(self):
        data = fp.memory_csv(self.doc, self.rows, 70)
        self.assertEqual(data.count(b"\r\n"), len(self.rows) + 1)
        header, parsed = parse_memory_csv(data.decode("ascii"))
        self.assertEqual(tuple(header), fp.MEMORY_HEADER)
        self.assertEqual(len(header), 21)
        self.assertEqual(len(parsed), len(self.rows))
        rows = list(csv.DictReader(io.StringIO(data.decode("ascii"))))
        self.assertEqual(len({(r["Group No"], r["CH No"]) for r in rows}), len(rows))
        self.assertTrue(all(r["Dup"] == "OFF" and r["Offset"] == "0.000000" for r in rows))
        self.assertEqual(next(r["Frequency"] for r in rows if r["Name"] == "PMR 01"), "446.006250")
        with self.assertRaises(ValueError):
            fp.memory_csv(self.doc, self.rows, 90)
        for count in (101, 1001):
            with self.assertRaises(ValueError):
                fp.memory_csv(self.doc, [self.rows[0]] * count)

    def test_reviewed_delta(self):
        old = self.doc["channels"][0]
        changes = {"remove": [old], "add": [dict(old, purpose="Новое описание")]}
        updated = fp.apply_changes(self.doc, changes)
        self.assertNotEqual(updated, self.doc)
        with self.assertRaises(ValueError):
            fp.apply_changes(updated, changes)
        with self.assertRaises(ValueError):
            fp.apply_changes(self.doc, {"add": [old]})
        with self.assertRaises(ValueError):
            fp.apply_changes(self.doc, {"groups": self.doc["groups"]})

    def test_review_snapshots(self):
        self.doc["channels"] = [r for r in self.rows if r["name"] in ("UUDD ATIS", "RD3ANL B")]
        with tempfile.TemporaryDirectory() as tmp:
            air, dv = Path(tmp) / "air.csv", Path(tmp) / "nodes.xml"
            air.write_text("id,airport_ident,type,frequency_mhz\n56756,UUDD,ATIS,128.3\n")
            dv.write_text('<root><repeater active="yes" call="RD3ANL  B"><qrg>434.6875</qrg>'
                          '<shift>5</shift></repeater></root>')
            self.assertEqual(fp.audit_sources(self.doc, airports=air, dstar=dv), [])
            dv.write_text("<root/>")
            air.write_text("id,airport_ident,type,frequency_mhz\n56756,UUDD,ATIS,128.4\n")
            self.assertEqual(len(fp.audit_sources(self.doc, airports=air, dstar=dv)), 2)

    def test_build_offline(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "new"
            self.assertEqual(cli.main(["build", "--out", str(out), "--region", "RU-MOS"]), 0)
            self.assertEqual(cli.main(["verify", str(out / "channels.i52f")]), 0)
            self.assertFalse((out / "Memory.csv").exists())
            manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
            self.assertTrue(manifest["rx_only"])
            self.assertIn("iaru", manifest["sources"])
