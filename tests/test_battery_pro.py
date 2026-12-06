from importlib.util import find_spec
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from id52mod.battery_pro import (
    BatteryMonitor,
    BatteryReading,
    FRAME_SIZE,
    SLOT_OPERATING_TOP,
    SLOT_STATUS_STRIP,
    STATUS_BATTERY_RECT,
    STATUS_USB_COM_RECT,
    STATUS_VOX_RECT,
    VOLTAGE_BLANK,
    VOLTAGE_HI,
    compact_battery_readout,
    decode_status_nibble,
    format_stock_voltage,
    render_battery_pro_preview,
)


class BatteryProTests(unittest.TestCase):
    def test_stock_decivolt_formatter_matches_0xfff1610e_exact_format(self):
        self.assertEqual(format_stock_voltage(VOLTAGE_BLANK), " ---V")
        self.assertEqual(format_stock_voltage(VOLTAGE_HI), "HI Voltage")
        self.assertEqual(format_stock_voltage(78), " 7.8V")
        self.assertEqual(format_stock_voltage(138), "13.8V")
        self.assertEqual(format_stock_voltage(1), " 0.1V")
        self.assertEqual(format_stock_voltage(254), "25.4V")
        with self.assertRaises(ValueError):
            format_stock_voltage(-1)
        with self.assertRaises(ValueError):
            format_stock_voltage(256)

    def test_status_nibble_decoder_maps_all_eight_traced_roles(self):
        self.assertEqual(decode_status_nibble(0x40), (124, "three"))
        self.assertEqual(decode_status_nibble(0x50), (126, "blue"))
        self.assertEqual(decode_status_nibble(0x60), (127, "bolt"))
        self.assertEqual(decode_status_nibble(0x70), (125, "low"))
        with self.assertRaises(ValueError):
            decode_status_nibble(0x90)

    def test_compact_readout_states_bounds_and_voltage_only_policy(self):
        cases = (
            (BatteryReading(78, "li-ion", False, "BP-272", 4), "7.8V", "normal", SLOT_STATUS_STRIP),
            (BatteryReading(64, "li-ion", False, "BP-272", 7), "6.4V", "low", SLOT_STATUS_STRIP),
            (BatteryReading(82, "li-ion", True, "BP-272", 6), "CHG", "charging", SLOT_STATUS_STRIP),
            (BatteryReading(138, "external", False, "EXTERNAL", 5), "13.8V", "external", SLOT_STATUS_STRIP),
            (BatteryReading(VOLTAGE_HI, "external", False, "EXTERNAL", 5), "HI V", "hi-voltage", SLOT_STATUS_STRIP),
            (BatteryReading(VOLTAGE_BLANK, "none", False, "NONE", 0), "---V", "unavailable", SLOT_STATUS_STRIP),
            # USB-COM active shifts readout cleanly to top operating row without overlapping USB-COM.
            (BatteryReading(78, "li-ion", False, "BP-307", 4, usb_com_active=True),
             "7.8V", "normal", SLOT_OPERATING_TOP),
        )
        for reading, expected_text, expected_state, expected_bounds in cases:
            out = compact_battery_readout(reading)
            self.assertEqual(out.compact_text, expected_text)
            self.assertEqual(out.state, expected_state)
            self.assertEqual(out.bounds, expected_bounds)
            self.assertTrue(out.fits_bounds)
            self.assertFalse(out.percentage_supported)
            self.assertNotIn("%", out.compact_text)

        # Verify status-strip slot never overlaps battery or VOX slots, and top slot never overlaps USB-COM.
        self.assertGreater(SLOT_STATUS_STRIP[0], STATUS_BATTERY_RECT[2])
        self.assertLess(SLOT_STATUS_STRIP[2], STATUS_VOX_RECT[0])
        self.assertGreater(SLOT_OPERATING_TOP[1], STATUS_USB_COM_RECT[3])

    def test_monitor_enforces_update_cadence_and_urgent_state_transitions(self):
        monitor = BatteryMonitor(cadence_ms=1000)
        redraw, r0 = monitor.poll(BatteryReading(78, timestamp_ms=0))
        self.assertTrue(redraw)
        self.assertEqual(r0.compact_text, "7.8V")

        # Minor 0.1 V jitter before 1000 ms cadence is suppressed.
        redraw, _ = monitor.poll(BatteryReading(77, timestamp_ms=400))
        self.assertFalse(redraw)

        # After cadence elapses, updated voltage redraws.
        redraw, r1 = monitor.poll(BatteryReading(77, timestamp_ms=1100))
        self.assertTrue(redraw)
        self.assertEqual(r1.compact_text, "7.7V")

        # Urgent low-battery or charging transition redraws immediately even before cadence.
        redraw, r2 = monitor.poll(BatteryReading(64, status_nibble=7, timestamp_ms=1200))
        self.assertTrue(redraw)
        self.assertEqual(r2.state, "low")
        self.assertEqual(monitor.redraw_count, 3)

    @unittest.skipUnless(find_spec("PIL"), "requires Pillow")
    def test_preview_renders_native_320x280_for_both_themes_and_usb_fallback(self):
        for bank in (0, 1):
            for usb in (False, True):
                img = render_battery_pro_preview(
                    BatteryReading(78, "li-ion", False, "BP-272", 4, usb_com_active=usb),
                    bank=bank,
                )
                self.assertEqual(img.size, FRAME_SIZE)
                self.assertEqual(img.getpixel((0, 0)), (164, 165, 164) if bank == 0 else (57, 60, 57))


if __name__ == "__main__":
    unittest.main()
