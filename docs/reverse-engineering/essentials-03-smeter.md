# Essentials 03 — S-Meter Pro (Issue #31)

> **Status:** Offline trace, bounded dual-VFO prototype (peak hold, relative signal history, RX duration), 1× native preview, and test suite complete (**OFFLINE ONLY — NOT FLASHABLE**). Displays relative S-meter segment units (`0..14`) only — never claims calibrated dBm.

## 1. Verified 1.26 & 1.27 Reverse-Engineering Trace

Reproduced across official original ID-52A/E **1.26** and **1.27** via [tools/ghidra/InspectId52Essentials.py](../../tools/ghidra/InspectId52Essentials.py) (`+8` byte code shift in 1.26; segment table `0x73e4` and y-shift table `0x5a960` are byte-identical in both releases).

### A. 14-Segment S-Meter Draw Primitive (`0xfff11cfa`–`0xfff11dec`)
- Reads segment geometry table `0xffe073e4` = `(8, 6, 8, 9, 8, 12)`:
  - Segments `0..4`: `8 × 6` px · Segments `5..9`: `8 × 9` px · Segments `10..13`: `8 × 12` px · `2 px` horizontal gap -> **`138 × 12` px** total at `x = 58..195`.
- Uses theme word `7` (`operator.meter-active`) for `seg < level` and word `6` (`operator.meter-idle`) otherwise.
- When `R2 == 1` (`0xfff11d73..0xfff11d7d`), forces segment `0` to idle even if `level > 0` (squelch-closed / blank-S0 indicator).

### B. Dual-VFO RAM Receive-Level Source & Dirty-Diff Loop (`0xfff1b741 -> 0xfff1b6b2`)
- Live operating display snapshot lives at RAM **`0x00ff8000`**; cached previous rendered snapshot lives at **`0x00ff8a38`** (stride **`0x0a38` = 2,616 bytes**).
- Dual-Watch mode bit is **`bit 6` of `0x00ff8008`**:
  - **Single VFO (`bit 6 == 0`):** S-meter packed byte at **`0x00ff8073`** (left-of-meter flags/MUTE at **`0x00ff8072`**).
  - **Dual Watch (`bit 6 == 1`, per-band stride `0xb4 = 180` bytes):**
    - **VFO A (`band = 0`):** S-meter byte **`0x00ff8127`** (flags **`0x00ff8126`**).
    - **VFO B (`band = 1`):** S-meter byte **`0x00ff81db`** (flags **`0x00ff81da`**).
- **Exact Bit Layout of the Packed S-Meter Byte (`0xfff1b6c1`–`0xfff1b73e`):**
  - `bits 7..4` (`(byte & 0xf0) >> 4`): **relative level `0..14` (`0..0x0e`)** passed as `R1` to `0xfff11cfa`.
  - `bit 3` (`(byte >> 3) & 1`): **squelch / segment-0 blanking flag** passed as `R2`.
  - `bits 2..1` (`byte & 0x06`): **meter active/visible gate** (`TST #0x6`; `0` = meter hidden/idle).
- **RX Start / End Event Condition:** `rx_active = active_visible and (not squelch_seg0_blank) and (level > 0)`.

## 2. Bounded Memory & Timing Budget

Implemented in [src/id52mod/smeter_pro.py](../../src/id52mod/smeter_pro.py), tested in [tests/test_smeter_pro.py](../../tests/test_smeter_pro.py), and runnable via:

```sh
python3 tools/id52_essentials.py smeter --history 32 --out work/preview
```

| Resource | Requirement (Dual VFO, `history_len = 32`) | Notes |
|---|---|---|
| Ring buffer storage | `32` bytes/VFO (`uint8_t[32]`, values `0..14`) | Fixed-size circular buffer, **0 bytes dynamic heap** |
| Per-VFO counters/state | `16` bytes/VFO (`head`, `level`, `peak`, `flags`, `3× uint32_t` timestamps/durations) | Tracks peak hold, decay, RX duration, and last RX duration independently per VFO |
| **Total static RAM** | **`96` bytes** (`48` bytes × 2 VFOs; max `160` bytes at `history_len = 64`) | Easily fits in static BSS once free RAM map is verified |
| Sample & redraw cadence | `100 ms` (`10 Hz`) recommended; peak hold `2000 ms`, decay `250 ms/step` | Redraws strictly bounded to `(58, y-3, 195, y+34)` + right text `(204..314)`, never overlapping Dual Watch divider `(0, 184, 319, 185)` |
| Units policy | **Relative S-segments (`0..14`, uncalibrated)** | Calibrated dBm is explicitly withheld without RF signal-generator calibration curves |

- **Native integration blockers:** Free RX RAM allocation window, exact UI task tick period (ms), and non-interference with Band Scope / Memory / DR sub-layouts must be verified on hardware before native code injection is considered (gated on UI-07).
