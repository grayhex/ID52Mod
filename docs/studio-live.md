# P1 — ID52 Studio Live (Read-Only USB CI-V Telemetry)

> **Safety boundary:** Strictly **READ-ONLY** CI-V queries (`0x03`, `0x04`, `0x15 0x01`, `0x15 0x02`, `0x19 0x00`) on unmodified stock ID-52A/E firmware. All PTT (`0x1C`), retuning (`0x05`–`0x08`/`0x0E`), settings writes (`0x14`/`0x16`/`0x1A`), and undocumented commands are hard-blocked with `CivWriteBlockedError` **before any byte reaches the serial port**.

## 1. Architecture (`SerialCivTransport` + `LiveTelemetrySession`)

- **[src/id52mod/civ_telemetry.py](../src/id52mod/civ_telemetry.py):**
  - `SerialCivTransport`: optional `pyserial` USB serial transport (`4800`/`9600`/`19200` baud, default `19200`, radio address `0xA6`, host `0xE0`) with defense-in-depth `assert_readonly_command()`, automatic CI-V echo-back discarding, per-frame read timeouts, and automatic reconnect after USB disconnects (`disconnect_count`, `reconnect_count`, `timeout_count`, `echo_frames_discarded`).
  - Tested deterministically offline via `FakeSerialPort` in [tests/test_studio_live.py](../tests/test_studio_live.py).
- **[src/id52mod/studio_live.py](../src/id52mod/studio_live.py) & [tools/id52_studio_live.py](../tools/id52_studio_live.py):**
  - Integrates `CivTelemetryPoller` with `ChannelBook`, `RfEventLogger` (SC-02), CSV export, and a loopback-only (`127.0.0.1`, zero external CDN) live dashboard.
  - Falls back cleanly to imported ST-01 microSD logs (`--fallback`) whenever live transport is absent.

## 2. Offline Mock Verification

```sh
# 1. Run deterministic read-only benchmark on mocked transport
python3 tools/id52_studio_live.py benchmark --samples 20 --out work/live-mock-benchmark.json

# 2. Launch loopback-only live dashboard (127.0.0.1) in mock mode
python3 tools/id52_studio_live.py serve --port-http 8767
```

## 3. Owner-Run Stock-Radio Test Procedure (Unmodified ID-52A/E)

Prerequisite: install optional `pyserial` (`pip install pyserial`) and connect an unmodified original ID-52A/E via USB data cable (`SET -> Connectors -> USB Serialport Function -> CI-V`, `CI-V Address = A6`, `CI-V Baud Rate = 19200`, `CI-V USB Port = Unlink from [REMOTE]` or `Link`).

1. **Latency & completeness baseline (read-only):**
   ```sh
   python3 tools/id52_studio_live.py benchmark --port COM5 --baud 19200 --samples 50 --out work/stock-radio-benchmark.json
   ```
   Verify `readonly_commands_only: true`, `writes_sent: 0`, and inspect `latency_ms` (`min`/`avg`/`p95`/`max`), `completeness_pct`, and `echo_frames_discarded`.
2. **Dual-Watch MAIN vs SUB receiver attribution check:**
   - Enable Dual Watch with Band A (`MAIN`) on a quiet VHF frequency and Band B (`SUB`) receiving an active local signal (e.g., weather/repeater).
   - Run `python3 tools/id52_studio_live.py serve --port COM5 --baud 19200` and observe `Frequency`, `Mode`, `Squelch`, and `Relative S-Meter`.
   - Swap `MAIN` to Band B on the radio front panel (never via software) and record whether `0x03`/`0x04`/`0x15` follow `MAIN` only or report `SUB` activity. Log the observed result in `docs/RESEARCH_LOG.md`.
3. **Disconnect/reconnect resilience check:** unplug and replug the USB cable during polling and confirm `disconnect_count` / `reconnect_count` increment cleanly without hanging or writing invalid frames.
