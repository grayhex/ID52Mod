from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tools"))

from id52mod.channelbook import (
    ChannelBook,
    ChannelEntry,
    ChannelProfile,
    haversine_km,
    plan_channels_by_location,
    validate_coordinates,
)
from id52mod.companion_io import (
    build_synthetic_memory_csv,
    build_synthetic_nmea_log,
    parse_memory_csv,
    parse_nmea_log,
    read_csv_text_strict,
)


class ChannelBookAndLocationTests(unittest.TestCase):
    def test_catalog_search_favorites_avoid_profiles_diff_and_safe_csv_export(self):
        book = ChannelBook.from_memory_csv(build_synthetic_memory_csv())
        self.assertEqual(len(book), 4)

        # Tag, favorite, and avoid mutations
        ids = [e.channel_id for e in book.entries]
        book.set_favorite(ids[0], True)
        book.set_avoid(ids[3], "temporary")
        book.define_profile(
            ChannelProfile(
                name="Airband Only",
                description="VHF AM aviation monitoring",
                include_categories=("airband",),
            )
        )
        air = book.select_profile("Airband Only")
        self.assertEqual([c.name for c in air], ["TOWER"])

        # Search filtering respects favorites & avoid states
        favs = book.search(favorites_only=True)
        self.assertEqual([c.name for c in favs], ["VHF CALL"])
        active = book.search(include_avoid=False)
        self.assertEqual(len(active), 3)
        self.assertEqual(book.clear_temporary_avoids(), 1)
        self.assertEqual(len(book.search(include_avoid=False)), 4)

        # Diff preview detects added/modified/removed cleanly
        proposed = ChannelBook.from_json(book.to_json())
        proposed.set_avoid(ids[1], "permanent")
        proposed.add(
            ChannelEntry(
                channel_id="new-weather",
                name="WX",
                frequency_mhz=162.550,
                mode="FM",
                step_khz=25.0,
                group_no=3,
                group_name="Weather",
                category="weather",
            )
        )
        diff = book.diff_against(proposed)
        self.assertEqual(diff.added, ("new-weather",))
        self.assertEqual(diff.removed, ())
        self.assertEqual(len(diff.modified), 1)
        self.assertEqual(diff.modified[0]["changes"]["avoid"], ("none", "permanent"))

        # Export compatible CSV preserves stock TX fields untouched & maps PSKIP
        exported = proposed.export_compatible_csv()
        _, parsed_back = parse_memory_csv(exported)
        by_name = {r.name: r for r in parsed_back}
        self.assertEqual(by_name["LOCAL RPT"].dup, "DUP-")
        self.assertAlmostEqual(by_name["LOCAL RPT"].offset_mhz, 0.6)
        self.assertEqual(by_name["LOCAL RPT"].skip, "PSKIP")
        self.assertEqual(by_name["WX"].dup, "OFF")

    def test_validation_rejects_out_of_band_and_invalid_modes_or_steps(self):
        bad = ChannelEntry(
            channel_id="bad-tx-range",
            name="OUT OF RANGE",
            frequency_mhz=850.0,  # outside ID-52A/E stock RX coverage
            mode="P25",           # unsupported mode
            step_khz=7.5,         # unsupported tuning step
            group_no=30,          # exceeds 0..25
        )
        book = ChannelBook([bad])
        issues = book.validate()
        self.assertGreaterEqual(len([i for i in issues if i.severity == "error"]), 4)
        with self.assertRaisesRegex(ValueError, "incompatible"):
            book.export_compatible_csv(strict=True)

    def test_alias_tx_headers_preserved_and_non_strict_export_enforces_capacity(self):
        # P1 regression: supported TX header aliases (Duplex, Offset(mhz), tx tone) must be preserved.
        alias_csv = (
            "Group No,Group Name,CH No,Name,Frequency,Duplex,Offset(mhz),TS,Mode,SKIP,Tone Type,tx tone,rx tone\n"
            "00,Repeaters,00,RPT ALIAS,145.725000,DUP-,0.600000,12.5kHz,FM,OFF,TONE,88.5Hz,123.0Hz\n"
        )
        book = ChannelBook.from_memory_csv(alias_csv)
        exported = book.export_compatible_csv()
        _, parsed = parse_memory_csv(exported)
        self.assertEqual(parsed[0].dup, "DUP-")
        self.assertAlmostEqual(parsed[0].offset_mhz, 0.6)
        self.assertEqual(parsed[0].tone_type, "TONE")
        self.assertAlmostEqual(parsed[0].rtone_hz, 88.5)
        self.assertAlmostEqual(parsed[0].ctcss_hz, 123.0)

        # P2 regression: non-strict export MUST still enforce <= 100 per group and <= 500 total.
        over_group = ChannelBook(
            [
                ChannelEntry(
                    channel_id=f"g0-{i}",
                    name=f"CH{i:03d}",
                    frequency_mhz=144.0 + i * 0.0125,
                    mode="FM",
                    group_no=0,
                )
                for i in range(105)
            ]
        )
        _, g_rows = parse_memory_csv(over_group.export_compatible_csv(strict=False))
        self.assertEqual(len(g_rows), 100)

        over_total = ChannelBook(
            [
                ChannelEntry(
                    channel_id=f"tot-{i}",
                    name=f"T{i:03d}",
                    frequency_mhz=144.0 + (i % 100) * 0.0125 + (i // 100) * 2.0,
                    mode="FM",
                    group_no=i // 90,
                )
                for i in range(520)
            ]
        )
        _, tot_rows = parse_memory_csv(over_total.export_compatible_csv(strict=False))
        self.assertEqual(len(tot_rows), 500)

    def test_location_planner_filters_deduplicates_and_uses_gps_or_manual_coords(self):
        # Moscow center ~ 55.7558, 37.6173; Sheremetyevo ~ 28 km away; St Petersburg ~ 634 km away
        book = ChannelBook.from_memory_csv(build_synthetic_memory_csv())
        # Add a duplicate frequency slightly farther away + a distant city + a coord-less channel
        book.add(
            ChannelEntry(
                channel_id="dup-vhf-call-farther",
                name="VHF CALL ALT",
                frequency_mhz=145.500,
                mode="FM",
                group_no=0,
                group_name="Local VHF",
                category="general",
                latitude=55.8000,
                longitude=37.6173,
            )
        )
        book.add(
            ChannelEntry(
                channel_id="spb-rpt",
                name="SPB RPT",
                frequency_mhz=145.650,
                mode="FM",
                group_no=4,
                group_name="SPB",
                category="repeater",
                latitude=59.9343,
                longitude=30.3351,
            )
        )
        book.add(
            ChannelEntry(
                channel_id="no-coords",
                name="GLOBAL SIMPLEX",
                frequency_mhz=145.525,
                mode="FM",
            )
        )

        # Plan using imported NMEA GPS log (ST-01 -> ST-04 pipeline)
        nmea = parse_nmea_log(build_synthetic_nmea_log())
        plan = plan_channels_by_location(book, gps_fixes=nmea.fixes, radius_km=40.0)
        self.assertEqual(plan.origin_source, "gps_log")
        self.assertFalse(plan.writes_to_radio)
        self.assertEqual(plan.skipped_without_coords, 1)
        self.assertEqual(plan.deduplicated_count, 1)
        matched_names = [e.name for e, _ in plan.matched_channels]
        self.assertIn("VHF CALL", matched_names)
        self.assertIn("TOWER", matched_names)
        self.assertNotIn("VHF CALL ALT", matched_names)  # farther duplicate dropped
        self.assertNotIn("SPB RPT", matched_names)       # 634 km > 40 km
        self.assertTrue(plan.memory_usage["fits_stock_memory"])
        self.assertEqual(plan.memory_usage["used_slots"], 4)

        # Coordinate validation and haversine sanity
        self.assertAlmostEqual(haversine_km(55.7558, 37.6173, 59.9343, 30.3351), 634.5, delta=5.0)
        with self.assertRaises(ValueError):
            validate_coordinates(95.0, 0.0)
        with self.assertRaises(ValueError):
            plan_channels_by_location(book, origin_lat=55.0, origin_lon=37.0, radius_km=-5.0)

    def test_cp932_non_latin_csv_preserved_and_invalid_encoding_rejected(self):
        import id52_companion

        cp932_csv = (
            "Group No,Group Name,CH No,Name,Frequency,DUP,Offset,TS,Mode,SKIP\n"
            "00,Tokyo,00,東京,145.500000,OFF,0.000000,20kHz,FM,OFF\n"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "tokyo_cp932.csv"
            out = root / "tokyo_out.csv"
            src.write_bytes(cp932_csv.encode("cp932"))

            # Strict auto-detection decodes CP932 cleanly without U+FFFD replacement.
            text, detected = read_csv_text_strict(src, encoding="auto")
            self.assertEqual(detected, "cp932")
            self.assertIn("東京", text)
            self.assertNotIn("\ufffd", text)

            # CLI channelbook export preserves 東京 verbatim.
            rc = id52_companion.main(["channelbook", "--csv", str(src), "--export-csv", str(out)])
            self.assertEqual(rc, 0)
            exported_text = out.read_text(encoding="utf-8")
            self.assertIn("東京", exported_text)
            self.assertNotIn("\ufffd", exported_text)

            # Explicitly requesting UTF-8 on CP932 bytes fails cleanly instead of corrupting names.
            with self.assertRaises(ValueError):
                read_csv_text_strict(src, encoding="utf-8-sig")
            with self.assertRaises(SystemExit):
                id52_companion.main(["channelbook", "--csv", str(src), "--encoding", "utf-8-sig"])

            # Invalid undecodable bytes fail cleanly even in auto mode.
            broken = root / "broken.csv"
            broken.write_bytes(b"Name,Frequency\n\x80\x81\x01,145.500\n")
            with self.assertRaises(ValueError):
                read_csv_text_strict(broken, encoding="auto")


if __name__ == "__main__":
    unittest.main()
