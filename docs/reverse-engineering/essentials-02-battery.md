# Essentials 02 — Battery Pro (Issue #30)

> **Status:** Offline trace, voltage-only compact readout prototype, 1× native preview, and test suite complete (**OFFLINE ONLY — NOT FLASHABLE**). Factory calibration, charging control, and battery protection remain completely untouched.

## 1. Verified 1.26 & 1.27 Reverse-Engineering Trace

Reproduced across official original ID-52A/E **1.26** and **1.27** via [tools/ghidra/InspectId52Essentials.py](../../tools/ghidra/InspectId52Essentials.py) (`+8` byte code shift in 1.26; tables at `0x3a58c`–`0x3a664` and `0x3d94c` are byte-identical in both releases).

### A. Voltage Information Screen (`0xfff15f86`–`0xfff163f0`)
- **Power-Source Header (`0xfff15f86`):** Reads source enum `[R1]` and indexes bilingual string descriptors at `0xffe3a150 + 0x450/0x468/0x480` (`No Battery:`, `Li-ion Battery:`, `Dry Battery:`, `External:`).
- **Large Battery Gauge (`0xfff15fdc`):** Draws gauge roles `430–435` (`0x1ae..0x1b3`), treating `0x4[R6] == 0xff` as absent battery.
- **Exact Numeric Voltage Formatter (`0xfff1610e`–`0xfff16231`):**
  - Voltage is stored as an **unsigned 8-bit integer in tenths of a volt (`decivolts`, `0.1 V` resolution)** at `0x6[R6]` (battery) and `0x10[R6]` (external DC).
  - **`0x7[R6] != 0`** (when `[R6] == 1` Li-ion): renders `"Charging"` / `"充電中"` (`0xffe3a150 + 0x438`).
  - **`0xFF` (`255`)**: renders `"HI Voltage"` (`0xffe3a150 + 0x49c`, `0x3a5ec`).
  - **`0x00` (`0`)**: renders `" ---V"` (`0xffe5a392`, width template `".000V"` at `0xffe5a398`).
  - **`1..254` (`0.1 V`–`25.4 V`)**: exact integer `DIVU #0xa` formatting into fixed 5-byte ASCII `" 7.8V"` / `"13.8V"` (width template `"00.0V"` at `0xffe5a39e`).
- **Pack Selector Labels (`0xfff16233`):** Reads `0x8[R1]` (`1` = `BP-271`/`BP-272`, `2` = `BP-307`) via `0xffe3a150 + 0x4cc/0x4e4/0x4fc`.

### B. Status-Strip Battery Icon Dispatcher (`0xfff16599`–`0xfff165c9`)
- Compares upper nibble (`bits 7..4`, `SHLR #0x4`) of live status byte `[R2]` against cached `[R3]` (event-driven dirty redraw).
- Dispatches `0..7` through `0xfff11a61` using table `0xffe3d94c` into geometry slot `0xffe159a8 + 0x120 = (3, 1, 36, 22)`:
  `0=blank (445)`, `1=empty (121)`, `2=one (122)`, `3=two (123)`, `4=three (124)`, `5=blue/ext (126)`, `6=bolt/chg (127)`, `7=low (125)`.

## 2. Why Voltage-Only Is Retained (Percentage Estimation Investigation)

Stock firmware stores only `0.1 V` decivolts and coarse icon thresholds — **no chemistry-calibrated state-of-charge (`%`) table** exists in `component1.bin`. Because Li-ion open-circuit voltage (`BP-271`, `BP-272`, `BP-307`) exhibits a flat mid-discharge plateau and drops sharply under TX load, and AA dry cells (`BP-273` case) follow a completely different curve, displaying an unmeasured `%` figure would be misleading. **Battery Pro therefore retains a voltage-only readout** (`percentage_supported = False`) until real per-pack discharge curves are measured on hardware.

## 3. Collision-Free Geometry, Cadence & Prototype

Implemented in [src/id52mod/battery_pro.py](../../src/id52mod/battery_pro.py), tested in [tests/test_battery_pro.py](../../tests/test_battery_pro.py), and runnable via:

```sh
python3 tools/id52_essentials.py battery --decivolts 78 --pack BP-272 --out work/preview
```

- **Verified non-overlapping slots (`0x159a8`):**
  - Primary status-strip slot: `(40, 2, 72, 21)` (`33 × 20` px) between stock Battery `(3, 1, 36, 22)` and `VOX` `(74, 1, 108, 22)` when `USB-COM` `(40, 1, 69, 22)` is inactive.
  - Automatic fallback slot: `(242, 26, 298, 42)` (`57 × 17` px) on the operating top row when `USB-COM` is active, clear of `ATT` and `rec-small` `(302, 26, 317, 41)`.
- **Update cadence (`BatteryMonitor`):** Suppresses `±0.1 V` redraw jitter within `cadence_ms = 1000 ms`, while immediately redrawing on urgent state transitions (`low`, `charging`, `hi-voltage`, `external`, or slot change).
- **Native integration blocker:** Reading the live decivolt byte directly from the Sub CPU / ADC telemetry struct inside the main operating refresh loop (without entering the `Voltage` info screen) requires tracing the Sub CPU telemetry poller and verifying refresh latency on hardware under UI-07.
