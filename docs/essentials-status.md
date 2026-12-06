# Essentials QOL Audit Matrix & Native Integration Plan (#29–#34, #48)

> **Important distinction:** Beta 1 (`52E127B1.dat`, PR #47) and Beta 2 (`52E127B2.dat`, Issue #48) are **strictly UI-only data builds** (zero executable code injected into `component1.bin`). None of the six Essentials QOL features (`#29–#34`) are present in the radio's native menus yet — their absence on physical hardware is expected, not a broken menu entry.

---

## 1. Honest status matrix (audited against Beta 1 `52E127B1.dat` & Beta 2 `52E127B2.dat`)

| Feature | Issue | Offline Python prototype & RE trace | Native radio integration (Beta 1 / Beta 2) | Hardware-tested | On-radio navigation today |
|---|---:|---|---|---|---|
| **Quick Menu Pro** | [#29](https://github.com/grayhex/ID52Mod/issues/29) | Complete (`src/id52mod/quick_menu_pro.py`, `tools/id52_essentials.py quick-menu`, `tools/id52_virtual_lab.py`) | **Not integrated** (UI-only beta) | No | Stock `QUICK` menu only (Russian labels active in Russian display branch) |
| **Battery Pro** | [#30](https://github.com/grayhex/ID52Mod/issues/30) | Complete (`src/id52mod/battery_pro.py`, voltage-only `0.1 V` readout, collision-free geometry) | **Not integrated** (UI-only beta) | No | Stock `QUICK -> Voltage` or `MENU -> SET -> Others -> Information -> Voltage` |
| **S-Meter Pro** | [#31](https://github.com/grayhex/ID52Mod/issues/31) | Complete (`src/id52mod/smeter_pro.py`, dual-VFO `0..14` relative segments + peak hold) | **Not integrated** (UI-only beta) | No | Stock 14-segment S-meter (recolored in Daylight / Teal & Night / Amber) |
| **Instant Replay Lite** | [#32](https://github.com/grayhex/ID52Mod/issues/32) | Complete (`src/id52mod/instant_replay.py`, read-only newest completed `.wav` index) | **Not integrated** (UI-only beta) | No | Stock `MENU -> Voice Recorder -> Play Files` (`Play файлы` in Russian) |
| **Custom Keys** | [#33](https://github.com/grayhex/ID52Mod/issues/33) | Complete (`src/id52mod/custom_keys.py`, non-TX allowlist, short/long press state machine) | **Not integrated** (UI-only beta) | No | Stock external/BT key settings only (`SET -> Connectors / Bluetooth`) |
| **Radio Profiles** | [#34](https://github.com/grayhex/ID52Mod/issues/34) | Complete (`src/id52mod/radio_profiles.py`, 5 non-TX presets + rollback) | **Not integrated** (UI-only beta) | No | Stock `MENU -> SET -> SD Card -> Save/Load Setting` (`.icf` files) |

---

## 2. Why native Essentials were NOT mixed into the Beta 2 UI bugfix build

1. **Zero-code-change boot safety:** Beta 1 (`52E127B1.dat`) booted cleanly on a physical original ID-52 on the first attempt specifically because it modified **zero** executable RX instructions. Because the resident 8 KiB boot block (`0xffffe000`–`0xffffffff`) has **no** owner-accessible SD/USB rescue bootloader ([firmware-update.md](reverse-engineering/firmware-update.md)), mixing unvalidated executable RX code patches into the UI/language bugfix release would create avoidable brick risk.
2. **Per-feature native integration blockers (verified by Ghidra traces):**
   - **Battery Pro (#30 — recommended Phase 1 first native target):** The voltage-info formatter (`0xfff1610e`, `0.1 V` decivolts) and status-strip battery icon dispatcher (`0xfff16599`, slot `(3, 1, 36, 22)`) are traced, and `0xfff8fe00+` has verified unreferenced `0xFF` flash slack. **Precise blocker:** locating the live RAM decivolt source updated during the normal operating loop (without entering the `Voltage` screen) and verifying a register-clean RX hook point + `Smalight OS` stack headroom inside the status-strip refresh task.
   - **Quick Menu Pro (#29 — Phase 2 candidate):** Master Quick Menu table (`0xffe1b8f4`, 208 × 60-byte records) is traced. **Precise blocker:** EEPROM/FRAM settings checksum layout for user-editable order is untraced; a fixed compile-time non-TX reorder or a verified read-only shortcut entry requires tracing the screen-stack bridge (`0xffe922f0` vs `SET`-tree stack).
   - **S-Meter Pro (#31 — Phase 3 candidate):** Live Dual-VFO S-meter bytes (`0x00ff8073`, `0x00ff8127`, `0x00ff81db`) and 14-segment primitive (`0xfff11cfa`) are traced (`96` bytes static RAM needed). **Precise blocker:** verifying a provably free 96-byte static RAM window in `0x00000000–0x0007ffff` (not aliased by RTOS task stacks or DMA buffers) and measuring UI task tick cadence on hardware.
   - **Instant Replay Lite (#32 — gated):** Requires tracing FATFS directory-enumeration cache and safe `Play Files` screen-stack entry with pre-selected newest `.wav` without colliding with active recording or RX.
   - **Custom Keys (#33 — gated):** External HM-75LS / BT keys already persist in `.icf` (`0x0003d6d2..0x0003d6f7`), but front-panel long-press remapping requires checksummed settings storage and main key-matrix hook timing proof.
   - **Radio Profiles (#34 — gated):** Requires tracing every side-effecting post-write callback (`record[+0x1c]` / `0xffe77148`) plus EEPROM commit (`0xffe89b03`) so applying a preset refreshes LCD/audio/scan state safely without corrupting `.icf` compatibility.

---

## 3. Next reproducible experiment (after Beta 2 UI/language passes on hardware)

Once the owner confirms Beta 2 (`52E127B2.dat`) passes UI & Russian language checks on hardware, the first bounded native experiment in a **separate, owner-authorized PR** should be **Phase 1: Read-Only Battery Pro Voltage Readout**:

1. **Offline Ghidra trace (`InspectBatteryLiveSource.py`):** Trace the Sub CPU UART telemetry parser that writes the battery decivolt byte read by `0xfff1610e` (`0x6[R6]`), prove whether that RAM byte is updated continuously during normal operating display, and verify register liveness + stack depth at the status-strip battery icon draw caller (`0xfff16599`).
2. **Isolated RX verification (`src/id52mod/rx_toolkit.py`):** Assemble the minimal read-only RX stub (GCC `8.3.0.202405-GNURX-ELF` big-endian) into verified `0xfff8ff00+` slack, confirm every callee-saved register (`R6–R13`) is preserved, confirm `0` writes outside the verified `(40, 2, 72, 21)` / `(242, 26, 298, 42)` framebuffer rect, and confirm `0` RF/TX/EEPROM side effects.
3. **Separate owner-approved hardware beta:** Ship as a single isolated toggle/build only after passing full forward-install and stock-rollback simulations.
