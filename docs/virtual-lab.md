# P0.3 — ID52 Virtual Lab (Offline Interactive Simulation Harness)

> **Important boundary:** ID52 Virtual Lab is a **behavioral event/state simulation harness** — **NOT** Renesas RX CPU emulation and **NOT** a live radio interface. All telemetry, keys, SD, GPS, battery, and dual-VFO RX events are simulated locally offline.

## Integrated Subsystems

[src/id52mod/virtual_lab.py](../src/id52mod/virtual_lab.py) unites all six Essentials prototypes and the Scanner Pro prototypes in a single deterministic state machine with 1× `320 × 280` preview rendering:

1. **Quick Menu Pro** (`quick_menu_pro.py`) — context-filtered custom menu reacting live to SD/GPS/recording state.
2. **Battery Pro** (`battery_pro.py`) — cadence-gated compact voltage readout, low-battery alerts, and USB-COM fallback slot.
3. **S-Meter Pro** (`smeter_pro.py`) — dual-VFO (`A`/`B`) relative `0..14` peak hold, cadence-invariant decay, history sparkline, and RX duration.
4. **Instant Replay Lite** (`instant_replay.py`) — read-only completed-WAV selection, missing/full SD handling, and automatic `paused-for-rx` yield when live RX arrives on either VFO.
5. **Custom Keys** (`custom_keys.py`) — short/long press dispatch, lock-mode enforcement (`Normal` / `No SQL` / `No VOL` / `ALL`), and protected critical keys (`PTT`, `PWR`, `LOCK`, `BACK`, etc.).
6. **Radio Profiles** (`radio_profiles.py`) — deterministic apply & exact rollback across `Everyday`, `Airband`, `Travel`, `Outdoor`, and `D-STAR`, preserving protected TX/calibration fields untouched.
7. **SC-02 RF Event Log & SC-03 Smart Scan** (`rf_event_log.py`, `smart_scan.py`) — captures RX events automatically into the bounded 32-byte ring and renders Quick Groups (`Link 1/2/3`).

## Quick Usage

```sh
# Run deterministic cross-feature demo replay and export 1x preview + transcript
python3 tools/id52_virtual_lab.py demo --out work/virtual-lab-demo --font /path/to/Inter-SemiBold.otf

# Launch loopback-only (127.0.0.1) interactive browser harness
python3 tools/id52_virtual_lab.py serve --port 8766 --font /path/to/Inter-SemiBold.otf
```
