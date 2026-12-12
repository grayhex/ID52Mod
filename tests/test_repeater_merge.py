"""Tests for Beta 8 (#68 / #64): Order-preserving Repeater List CSV import & merge."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.repeater_merge import (
    MAX_REPEATER_ENTRIES,
    MAX_REPEATER_GROUPS,
    merge_repeater_csv_files,
    merge_repeater_csv_texts,
)

HEADER = (
    "Group No,Group Name,Name,Sub Name,Repeater Call Sign,Gateway Call Sign,"
    "Frequency,Dup,Offset,Mode,TONE,Repeater Tone,RPT1USE,Position,Latitude,Longitude,UTC Offset,SKIP"
)


class TestRepeaterMerge(unittest.TestCase):
    def test_preserves_user_order_skip_gateway_and_appends_new_deterministically(self):
        user_csv = "\r\n".join([
            HEADER,
            "1,Moscow,Moscow North,MOW-N,R2AAR  B,R2AAR  G,439.200000,DUP-,7.600000,DV,OFF,88.5Hz,YES,Exact,55.800000,37.600000,+3:00,SKIP",
            "1,Moscow,Zelenograd,ZEL,R2ABZ  B,R2ABZ  G,438.925000,DUP-,7.600000,DV,OFF,88.5Hz,YES,Exact,55.980000,37.200000,+3:00,OFF",
        ]) + "\r\n"

        # Upstream changes gateway & SKIP (must NOT overwrite user!), updates Latitude, and adds 1 new entry
        upstream_csv = "\r\n".join([
            HEADER,
            "5,Russia,Zelenograd New,ZEL,R2ABZ  B,WRONG  G,438.925,DUP-,7.600000,DV,OFF,88.5Hz,NO,Exact,55.990000,37.210000,+3:00,SKIP",
            "1,Moscow,Moscow North,MOW-N,R2AAR  B,BADGW  G,439.200000,DUP-,7.600000,DV,OFF,88.5Hz,YES,Exact,55.800000,37.600000,+3:00,OFF",
            "2,SPb,Saint Petersburg,SPB,R1AAR  B,R1AAR  G,438.500000,DUP-,7.600000,DV,OFF,88.5Hz,YES,Exact,59.930000,30.330000,+3:00,OFF",
        ]) + "\r\n"

        merged, report = merge_repeater_csv_texts(user_csv, upstream_csv)
        self.assertTrue(report.ok)
        self.assertEqual(report.matched_count, 2)
        self.assertEqual(report.added_count, 1)
        self.assertEqual(report.final_count, 3)
        self.assertEqual(report.final_group_count, 2)

        rows = list(csv.DictReader(io.StringIO(merged)))
        # User ordering strictly preserved: R2AAR first, R2ABZ second, newly appended R1AAR third
        self.assertEqual([r["Repeater Call Sign"] for r in rows], ["R2AAR  B", "R2ABZ  B", "R1AAR  B"])
        # Gateway callsigns, SKIP, Group No, and RPT1USE preserved from user!
        self.assertEqual(rows[0]["Gateway Call Sign"], "R2AAR  G")
        self.assertEqual(rows[0]["SKIP"], "SKIP")
        self.assertEqual(rows[1]["Gateway Call Sign"], "R2ABZ  G")
        self.assertEqual(rows[1]["SKIP"], "OFF")
        self.assertEqual(rows[1]["Group No"], "1")
        self.assertEqual(rows[1]["RPT1USE"], "YES")
        # Non-protected upstream metadata (Latitude) updated cleanly
        self.assertEqual(rows[1]["Latitude"], "55.990000")
        # Gateway/SKIP conflicts surfaced explicitly
        conflict_fields = {(c.key, c.field, c.resolution) for c in report.conflicts}
        self.assertIn(("R2AAR B|439.200000|DV", "Gateway Call Sign", "kept_user"), conflict_fields)
        self.assertIn(("R2AAR B|439.200000|DV", "SKIP", "kept_user"), conflict_fields)
        self.assertIn(("R2ABZ B|438.925000|DV", "Gateway Call Sign", "kept_user"), conflict_fields)

        # Idempotent rerun: merging merged output with same upstream yields 0 added & identical CSV
        merged2, report2 = merge_repeater_csv_texts(merged, upstream_csv)
        self.assertEqual(report2.added_count, 0)
        self.assertEqual(report2.matched_count, 3)
        self.assertEqual(merged2, merged)

    def test_ambiguous_duplicate_matches_and_group_disambiguation(self):
        user_csv = "\r\n".join([
            HEADER,
            "1,North,Site A,A,R2DUP  B,R2DUP  G,439.100000,DUP-,7.600000,DV,OFF,88.5Hz,YES,None,,,+3:00,OFF",
            "2,South,Site B,B,R2DUP  B,R2DUP  G,439.100000,DUP-,7.600000,DV,OFF,88.5Hz,YES,None,,,+3:00,SKIP",
        ]) + "\r\n"
        # Group 2 resolves unambiguously; Group 9 is ambiguous and surfaced rather than silently mutated
        upstream_csv = "\r\n".join([
            HEADER,
            "2,South,Site B,B,R2DUP  B,R2DUP  G,439.100000,DUP-,7.600000,DV,OFF,88.5Hz,YES,Exact,55.1,37.1,+3:00,OFF",
            "9,Other,Site X,X,R2DUP  B,R2DUP  G,439.100000,DUP-,7.600000,DV,OFF,88.5Hz,YES,Exact,56.0,38.0,+3:00,OFF",
        ]) + "\r\n"

        merged, report = merge_repeater_csv_texts(user_csv, upstream_csv)
        self.assertEqual(report.matched_count, 1)
        self.assertEqual(report.added_count, 0)
        self.assertEqual(len(report.ambiguous), 1)
        self.assertEqual(report.ambiguous[0].user_indices, (0, 1))
        rows = list(csv.DictReader(io.StringIO(merged)))
        self.assertEqual(rows[1]["Latitude"], "55.1")
        self.assertEqual(rows[1]["SKIP"], "SKIP")

    def test_capacity_bounds_refuse_silent_truncation(self):
        user_rows = [HEADER] + [
            f"{(i % 50) + 1},Grp{(i % 50) + 1},R{i},S,R2{i:04d} B,R2{i:04d} G,{430.0 + i * 0.001:.6f},DUP-,7.6,DV,OFF,88.5Hz,YES,None,,,+3:00,OFF"
            for i in range(MAX_REPEATER_ENTRIES)
        ]
        upstream_rows = [
            HEADER,
            "1,Grp1,Overflow,O,R9OVER B,R9OVER G,439.975000,DUP-,7.6,DV,OFF,88.5Hz,YES,None,,,+3:00,OFF",
        ]
        _, report = merge_repeater_csv_texts("\r\n".join(user_rows), "\r\n".join(upstream_rows))
        self.assertFalse(report.ok)
        self.assertTrue(any("2500" in e for e in report.capacity_errors))

        # Group > 50 rejected
        bad_grp_up = "\r\n".join([
            HEADER,
            f"{MAX_REPEATER_GROUPS + 1},TooMany,X,X,R9GRP  B,R9GRP  G,439.500000,DUP-,7.6,DV,OFF,88.5Hz,YES,None,,,+3:00,OFF",
        ])
        _, grp_report = merge_repeater_csv_texts(
            HEADER + "\r\n1,G1,A,A,R1AAA  B,R1AAA  G,438.100000,DUP-,7.6,DV,OFF,88.5Hz,YES,None,,,+3:00,OFF\r\n",
            bad_grp_up,
        )
        self.assertFalse(grp_report.ok)
        self.assertTrue(any("1..50" in e for e in grp_report.capacity_errors))

    def test_utf8_cp932_bilingual_names_encoding_errors_and_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            u_path = tdir / "user_cp932.csv"
            up_path = tdir / "upstream_utf8.csv"
            out_path = tdir / "merged.csv"

            u_text = (
                HEADER + "\r\n"
                "1,東京,東京北,TKY,JP1YIU B,JP1YIU G,439.120000,DUP-,5.0,DV,OFF,88.5Hz,YES,None,,,+9:00,OFF\r\n"
            )
            up_text = (
                HEADER + "\r\n"
                "2,Москва,Москва Юг,MOW,R2MOS  B,R2MOS  G,439.300000,DUP-,7.6,DV,OFF,88.5Hz,YES,None,,,+3:00,OFF\r\n"
            )
            u_path.write_bytes(u_text.encode("cp932"))
            up_path.write_bytes(up_text.encode("utf-8-sig"))

            # Refuses overwriting input file
            with self.assertRaisesRegex(ValueError, "separate from original"):
                merge_repeater_csv_files(u_path, up_path, out_csv_path=u_path)

            # Explicit invalid encoding fails cleanly
            bad_path = tdir / "bad.csv"
            bad_path.write_bytes(b"\xff\xfe\x80\x81")
            with self.assertRaises(ValueError):
                merge_repeater_csv_files(bad_path, up_path)

            # CLI dry-run & real merge
            proc = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tools" / "id52_companion.py"),
                    "repeater-merge",
                    "--user-csv",
                    str(u_path),
                    "--upstream-csv",
                    str(up_path),
                    "--out",
                    str(out_path),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=True,
            )
            res = json.loads(proc.stdout)
            self.assertTrue(res["ok"])
            self.assertEqual(res["final_count"], 2)
            self.assertEqual(res["user_encoding"], "cp932")
            self.assertEqual(res["upstream_encoding"], "utf-8-sig")
            merged_content = out_path.read_text(encoding="utf-8")
            self.assertIn("東京北", merged_content)
            self.assertIn("Москва Юг", merged_content)


if __name__ == "__main__":
    unittest.main()
