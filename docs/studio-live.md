# P1 — ID52 Studio Live (Read-Only CI-V Telemetry)

> **Safety & offline-phase boundary:** Strictly **READ-ONLY** CI-V queries (`0x03`, `0x04`, `0x15 0x01`, `0x15 0x02`, `0x19 0x00`). All PTT (`0x1C`), retuning (`0x05`–`0x08`/`0x0E`), settings writes (`0x14`/`0x16`/`0x1A`), extra payload bytes, and concatenated/embedded frames (`0xFD` before end or interior `0xFE 0xFE`) are hard-blocked with `CivWriteBlockedError` via `validate_readonly_query_frame()` before a single byte is emitted. Per `AGENTS.md`, **real hardware USB serial access (`--port` / default `pyserial`) is disabled during the offline phase** and deferred until the repository offline restriction is explicitly lifted.

## 1. Architecture (`SerialCivTransport` + `LiveTelemetrySession`)

- **[src/id52mod/civ_telemetry.py](../src/id52mod/civ_telemetry.py):**
  - `validate_readonly_query_frame()`: validates the entire outgoing CI-V frame, rejects embedded `0xFD` / `0xFE 0xFE` / unexpected payload bytes, and returns canonical rebuilt query bytes.
  - `SerialCivTransport`: offline-tested CI-V serial state machine (`4800`/`9600`/`19200` baud, configurable `radio_addr` default `0xA6`, host `0xE0`) with CI-V echo-back discarding, read timeouts, and automatic reconnect via an injected `port_factory` (`FakeSerialPort` in [tests/test_studio_live.py](../tests/test_studio_live.py)). The default live `pyserial` backend raises `RuntimeError` during the offline phase.
- **[src/id52mod/studio_live.py](../src/id52mod/studio_live.py) & [tools/id52_studio_live.py](../tools/id52_studio_live.py):**
  - Propagates custom `--radio-addr` (e.g., `0xA4`) uniformly to both transport and `CivTelemetryPoller`.
  - Measures RX event durations using an injected monotonic clock (`time.monotonic` by default; deterministic controlled clocks in tests) rather than fixed per-poll increments.
  - Strictly separates `--fallback-log PATH` (imports an owner CSV via `read_csv_text_strict()` supporting UTF-8-SIG and CP932 with `source="imported_log_fallback"`) from `--demo-fallback` (explicitly labeled `source="synthetic_demo_fallback"`), populating dashboard `latest_sample`, benchmark output, and `/api/export.csv` from the same records.

## 2. Offline Verification

```sh
# 1. Run deterministic read-only benchmark on mocked transport (including custom --radio-addr)
python3 tools/id52_studio_live.py benchmark --radio-addr 0xA4 --samples 20 --out work/live-mock-benchmark.json

# 2. Launch loopback-only live dashboard (127.0.0.1) in mock mode
python3 tools/id52_studio_live.py serve --port-http 8767

# 3. Inspect a real ST-01 CSV log or explicit synthetic demo fallback
python3 tools/id52_studio_live.py benchmark --fallback-log path/to/qsolog.csv
python3 tools/id52_studio_live.py benchmark --demo-fallback
```

## 3. Deferred Hardware Test Procedure (Only After Offline Phase Is Lifted)

Live `--port` hardware serial opening is intentionally blocked while the repository remains in the offline phase (`AGENTS.md`). Once the offline restriction is lifted and optional `pyserial` is enabled, verify unmodified original ID-52A/E hardware (`SET -> Connectors -> USB Serialport Function -> CI-V`, `19200` baud) for:
1. Read-only latency & completeness baseline (`readonly_commands_only: true`, `writes_sent: 0`).
2. Dual-Watch MAIN vs SUB receiver attribution (confirming whether `0x03`/`0x04`/`0x15` follow `MAIN` only or report `SUB` activity).
3. USB cable disconnect/reconnect recovery (`disconnect_count` / `reconnect_count`).
