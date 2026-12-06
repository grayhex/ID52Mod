# Companion Scanner Tools (`ST-01` – `ST-07`)

Host-side, strictly offline companion tools for the **original Icom ID-52A / ID-52E** (verified against official 1.26/1.27 `component1.bin` microSD paths and original ID-52A/E manuals; **not** ID-52 PLUS). These tools require **zero native firmware modifications**, never write to radio hardware, never alter TX/calibration settings, and run locally using Python 3.10+ stdlib + Pillow.

---

## Module & Task Matrix

| Task | Module | Tests | Purpose |
|---|---|---|---|
| **ST-01** | [src/id52mod/companion_io.py](../src/id52mod/companion_io.py) | [tests/test_companion_io.py](../tests/test_companion_io.py) | Stock capability inventory + read-only parsers & lossless round-trip writers for QSO/RX log CSV (`ID-52/QsoLog`, `ID-52/RxLog`), memory/repeater CSV (`ID-52/Csv`), NMEA-0183 GPS logs (`ID-52/Gps`, strict `*XX` XOR checksum verification), and VoiceRec WAV header inspection (`ID-52/VoiceRec`). |
| **ST-02** | [src/id52mod/studio.py](../src/id52mod/studio.py) | [tests/test_studio.py](../tests/test_studio.py) | **ID52 Studio / RF Activity Center**: deterministic import, exact deduplication, conservative timestamp linking for WAV clips and GPS fixes, incomplete-session marking, per-frequency hit/duration/first-last-seen aggregation, filters, lossless CSV export, and zero-CDN local HTML dashboard. |
| **ST-03** | [src/id52mod/channelbook.py](../src/id52mod/channelbook.py) | [tests/test_channelbook.py](../tests/test_channelbook.py) | **ChannelBook & RX Profiles**: offline channel catalog with search, favorites, tags, categories, `temporary`/`permanent` avoid states, scan groups (`00..25`), named RX profiles, diff preview, stock ID-52A/E validation (`500` regular channels, `100`/group, `76–108` / `108–174` / `225–479 MHz`, allowed RX modes & steps), and compatible CS-52 CSV subset export keeping TX fields untouched. |
| **ST-04** | [src/id52mod/channelbook.py](../src/id52mod/channelbook.py) | [tests/test_channelbook.py](../tests/test_channelbook.py) | **Location-Aware Channel Planning**: WGS-84 coordinate validation, Haversine radius filtering from imported NMEA GPS logs or manual `(lat, lon)`, nearest-wins deduplication, profile suggestion, and stock memory-slot preview (`used / 500`, per-group counts). No auto-retuning or radio writes. |
| **ST-05** | [src/id52mod/studio.py](../src/id52mod/studio.py) | [tests/test_studio.py](../tests/test_studio.py) | **Replay & Discovery Review**: newest-first WAV playback index explicitly flagging stock WAVs that lack frequency metadata (never fabricating frequency), offline discovery report comparing observed logs against a `ChannelBook` ranked by hit count & duration, and safe promotion to favorites. |
| **ST-06** | [src/id52mod/civ_telemetry.py](../src/id52mod/civ_telemetry.py) | [tests/test_civ_telemetry.py](../tests/test_civ_telemetry.py) | **Read-Only CI-V Telemetry Feasibility**: original ID-52A/E command/capability matrix (default address `0xA6`), 5-byte LSB-first BCD frequency & mode/squelch/S-meter codecs, strict read-only allowlist hard-blocking PTT (`0x1C`), retuning (`0x05`–`0x08`/`0x0E`), settings writes (`0x14`/`0x16`/`0x1A`), and undocumented commands, mocked transport with latency/missing-sample measurement, and automatic fallback to imported ST-01 logs. |
| **ST-07** | [src/id52mod/audio_tools.py](../src/id52mod/audio_tools.py) | [tests/test_audio_tools.py](../tests/test_audio_tools.py) | **Host-Side Audio Tools**: pure-Python PCM WAV reader & synthetic signal generator, AF Scope (peak/RMS/dBFS/envelope/dominant AF tone), Hann-windowed spectrogram, 50-tone EIA CTCSS Goertzel SNR detector (`67.0–254.1 Hz`), Pillow PNG visualizer, and explicit AF signal-path caveats (no raw discriminator or RF I/Q assumed). |

---

## Read-Only CI-V Capability Matrix (`ST-06`)

Default original ID-52A/E CI-V address: **`0xA6`** (host controller `0xE0`).

| Command | Sub | Function | Read-Only Mode | Notes |
|---|---|---|---|---|
| `0x03` | — | Read operating frequency | **Allowed** | 5-byte LSB-first BCD in Hz; reports active MAIN band. |
| `0x04` | — | Read operating mode | **Allowed** | Mode byte (`0x02` AM, `0x05` FM, `0x06` WFM, `0x17` DV) + filter byte (`0x02` narrow). |
| `0x15` | `0x01` | Read squelch status | **Allowed** | `0x00` closed / `0x01` open; Dual-Watch SUB attribution requires hardware verification. |
| `0x15` | `0x02` | Read relative S-meter | **Allowed** | 2-byte BCD `0000..0255` uncalibrated relative units (never dBm). |
| `0x19` | `0x00` | Read transceiver ID | **Allowed** | Returns configured CI-V address (`0xA6`). |
| `0x05`, `0x06`, `0x07`, `0x08`, `0x0E` | — | Retune / VFO / memory / scan control | **Hard-blocked** | Raises `CivWriteBlockedError`. |
| `0x14`, `0x16`, `0x1A` | `*` | Levels / settings / memory writes | **Hard-blocked** | Raises `CivWriteBlockedError`. |
| `0x1C` | `0x00` | Transmit / PTT control | **Hard-blocked** | Raises `CivWriteBlockedError`; TX commands strictly prohibited. |
| Any other | `*` | Undocumented commands | **Hard-blocked** | Default-deny allowlist. |

---

## Audio Signal-Path Limitations (`ST-07`)

- **AF Only:** Analyzes demodulated audio from local PCM WAV recordings or documented USB audio captures. **No raw discriminator tap, baseband IF, or RF I/Q access is assumed or claimed.**
- **Nyquist & Voice Bandpass:** Maximum observable frequency is `sample_rate_hz / 2`. Stock transceiver voice audio filters (~300–3000 Hz) may attenuate sub-audible CTCSS tones (`67.0–254.1 Hz`) on speaker/VoiceRec recordings; `detect_ctcss_tone()` therefore reports SNR and returns `None` cleanly instead of forcing false positives.

---

## Quick CLI Usage (`tools/id52_companion.py`)

All subcommands support `--synthetic` for deterministic offline testing without personal recordings or hardware:

```sh
# ST-01: Inspect a copied local ID-52 microSD directory (read-only)
python3 tools/id52_companion.py inventory /path/to/local/ID-52

# ST-02: Build offline ID52 Studio HTML & CSV activity report
python3 tools/id52_companion.py studio --synthetic --out work/companion/studio

# ST-03: Validate, search, and export a CS-52-compatible ChannelBook subset
python3 tools/id52_companion.py channelbook --synthetic --export-csv work/companion/subset.csv

# ST-04: Plan nearby channels within 40 km from imported GPS log (or --lat / --lon)
python3 tools/id52_companion.py plan-location --synthetic --radius-km 40

# ST-05: Compare observed logs against a ChannelBook catalog (Discovery review)
python3 tools/id52_companion.py discovery --synthetic

# ST-06: Exercise read-only mocked CI-V poller or ST-01 log fallback
python3 tools/id52_companion.py civ-poll --count 3 --freq-mhz 145.5
python3 tools/id52_companion.py civ-poll --fallback

# ST-07: Generate AF Scope + Spectrogram + CTCSS visualization PNG
python3 tools/id52_companion.py audio-analyze --synthetic --out work/companion/audio --theme night
```

Keep any personal owner logs, recordings, and generated outputs inside the ignored `work/` directory — never commit personal recordings or vendor blobs to Git.
