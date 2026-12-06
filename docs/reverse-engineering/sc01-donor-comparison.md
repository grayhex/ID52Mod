# SC-01 — Scanner Primitives & IC-R15 Donor Comparison

> **Status:** Complete offline static comparison & Ghidra trace on verified official binaries. Zero proprietary donor code copied; cross-model flashing is strictly impossible and prohibited.

## 1. Verified Input Hashes

| Model & Release | Filename | Size (bytes) | DAT SHA-256 |
|---|---|---:|---|
| Original ID-52E **1.26** | `52E126.dat` | `8,875,900` | `34be0c4eeb755e3c42dc4822c1b94e566327359fe30a4704f353075ee19dc8f2` |
| Original ID-52E **1.27** | `52E127.dat` | `8,875,891` | `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce` |
| Official IC-R15 **1.02E** | `R15E102.dat` | `7,675,411` | `f2cf3c4dc03fdc5f2351a1aa69e66f7e0d3907834ceee83b9dc8b216b77b3a8c` |

Decoded private IC-R15 1.02E component hashes (kept in ignored `work/decoded/r15-102/`, never committed):
- `component1.bin` (`0x1f8000` = `2,064,384` B): SHA-256 `5381e8b052c105c71b438364a72f4540ced1b14d3e3f7931ee9cdf0eccc59c0e`
- `component2.bin` (`0x1000000` = `16,777,216` B): SHA-256 `a2fdd423b019b34ba7def3c0b85941e62fedfd2dac9a133525948b74535b8bfa`

---

## 2. Structural Comparison Matrix (Exact Byte Observations)

| Dimension | Original ID-52E (`1.26` / `1.27`) | Official IC-R15 (`1.02E`) | Evidence & Verdict |
|---|---|---|---|
| **DAT Magic & Header** | `33 88 66 77`, 7 ASCII version fields (`4.01`, `3.02-E00`, `3.61-000`, `1.80`, `3.31`, `1.00`, `1.00`), 4 `(stored, decoded)` pairs (`0x5c` header) | `44 33 22 22`, 3 ASCII version fields (`3.12`, `1.50`, `3.03`), 2 `(stored, decoded)` pairs (`0x2c` header) | Distinct container schemas; **not interchangeable**. |
| **Autokey & LZSS Codec** | Autokey constant `0xBD` + Okumura 4 KiB LZSS (`0xFEE` ring) | Autokey constant `0xEA` (`iv = 0x44` / `0x88`) + identical Okumura 4 KiB LZSS (`0xFEE` ring) | Shared LZSS algorithm family, distinct per-model Autokey constant. |
| **Integrity / Authenticity** | 16-byte unkeyed MD5 per component + 2-byte trailer `38 67` | **256-byte** block after comp1 (`0x12c688`), **256-byte** block after comp2 (`0x751c11`), 2-byte trailer `43 22` (`0x751d11`), + **256-byte** trailing block (`0x751d13..0x751e13`) | IC-R15 adds three 256-byte (RSA-2048-sized) blocks; exact verification algorithm in R15's excluded upper 32 KiB boot block is **unknown** from the DAT alone. |
| **Main CPU & Endianness** | Renesas RX **Big-Endian** (`DX3867 V4.01` at `0x1c`), `0x200000` (2 MiB incl. 8 KiB resident boot), 232/256 default RTE vectors (`0xffe9f3a3`) at `0x30` | Renesas RX **Big-Endian** (`RX4322 V3.12` at `0x1c`), `0x1f8000` (2,016 KiB; upper 32 KiB boot block omitted), 232/256 default RTE vectors (`0xffebeef7`) at `0x30` | **First 15 bytes of startup at `0x430` (`6afdb87f210e7d0e30e2fbfbfdffe0...`) are byte-identical** — confirms shared Icom RX Big-Endian BSP/RTOS lineage. |
| **Co-Processors** | Component 2 ARM Cortex-M Sub CPU (`32 KiB`) + Component 3 TI TMS320C55x D-STAR DSP (`256 KiB`) | **Absent** (2 components total; receiver-only platform) | Different multi-chip hardware; no binary portability. |
| **External 16 MiB NOR** | `component4.bin`: `DX3867 V1.80` (`0x01fff0`), `V3.31` (`0xeffff0`), `V1.00` (`0xf9fff0`, `0xfbfff0`); `3,500/4,096` non-`0xFF` 4 KiB pages (`14,000 KiB`) | `component2.bin`: `RX4322 V1.50` (`0x19fff0`), `V3.03` (`0xfbfff0`); `2,130/4,096` non-`0xFF` 4 KiB pages (`8,520 KiB`) | Both use RGB565BE and share the `0xa534` (`#a4a5a4`) strip matte, but only **1 of 2,130** non-`0xFF` 4 KiB pages is byte-identical. |
| **Strings & FATFS Paths** | `19,086` ASCII strings (`C:\ID-52\RxLog`, `QsoLog`, `VoiceRec`, `Csv\ScanEdge`, `Gps`, `Setting`) | `16,394` ASCII strings (`5,368` exact matches with ID-52; `C:\IC-R15\...` even retains vestigial `QsoLog`, `Csv\RptList`, `VoiceTx\voicetx.wav` strings) | Confirms shared Icom codebase fork; IC-R15 strips TX/D-STAR and adds receiver-focused scanner UX. |
| **VoiceRec WAV `LIST/INFO`** | Template at `0x008a45` (`RIFF..WAVEdata..fmt dataLISTID-52 Voice Recorder Data`) & `0x063cad` (`ICMT`, `ICRD`, `ISFT`, `---.-----`, `TX`, `RX`) | Template at `0x0076a0` (`IC-R15 Voice Recorder Data`) & `0x060577` (`ICMT`, `ICRD`, `ISFT`, `---.-----`, no `TX`) | Shared VoiceRec writer architecture; placeholder `---.-----` confirms why frequency metadata may be absent or unpopulated in recordings. |

### IC-R15 Scanner UX Concepts (Clean-Room Design References Only)

Observed in IC-R15 `component1.bin` UI string tables (absent in stock ID-52):
- **Auto MW SCAN** (`Auto MW SCAN`, `Auto MW SCAN Memory Clear`, `A-MW SCAN Mch Clear`) -> informs **SC-02** bounded RF Event Log & Conventional Discovery.
- **Group Link 1 / 2 / 3**, **Favorite Mode**, **Favorite Select Mode**, **Select Category/Group**, **SKIP Select Mode**, **Set Temp SKIP / Cancel Temp SKIP** -> informs **SC-03** Smart Scan / Quick Groups.

---

## 3. Traced Stock ID-52A/E Scan Primitives (Verified on 1.26 & 1.27)

Headless Ghidra probe: [tools/ghidra/InspectId52ScannerPrimitives.py](../../tools/ghidra/InspectId52ScannerPrimitives.py) run on `id52-v127` and `id52-v126` (`rc = 0` on both).

### Settings Records & Global RAM Base (`0x0003BBD4`)

Disassembly confirms stock scanner settings are indexed relative to RAM base **`0x0003BBD4`** (`+0x1A6A..+0x1B80`), which also explains the negative result of 0 direct 32-bit literals to individual addresses like `0x0003d66b`.

| Setting | Record VA | Option Table VA | RAM Address (`0x0003BBD4 + off`) | Verified Options |
|---|---:|---:|---:|---|
| **Pause Timer** | `0xffe2b1d4` | `0xffe29dd0` | `0x0003d66b` (`+0x1a97`) | `2sec`..`20sec` (2 s steps), `HOLD` |
| **Resume Timer** | `0xffe2b218` | `0xffe29e28` | `0x0003d6b8` (`+0x1ae4`) | `0sec`..`5sec`, `HOLD` |
| **Temporary Skip Timer** | `0xffe2b25c` | `0xffe29ea0` | `0x0003d670` (`+0x1a9c`) | `5min`, `10min`, `15min`, `While Scanning`, `While Powered ON` |
| **Program Skip** | `0xffe2b2a0` | `0xffe29d50` | `0x0003d672` (`+0x1a9e`) | `OFF`, `ON` |
| **SKIP (per-channel)** | `0xffe2f6a0` | `0xffe2acb8` | `0x00044e8c` | `OFF`, `SKIP`, `PSKIP` |
| **RX REC Condition** | `0xffe2c1c4` | `0xffe2a118` | `0x0003d6a1` | `Always`, `Squelch Auto` |
| **REC Operation** | `0xffe2c24c` | `0xffe2a128` | `0x0003d6b4` | `A/B Separate`, `A/B Link` |
| **QSO Log / RX History Log** | `0xffe2defc` / `0xffe2df40` | `0xffe29d50` | `0x0003d6c5` / `0x0003d678` | `OFF`, `ON` |

### Quick Menu Scan / Skip / Recorder Handlers (`shift = 0` in 1.26 & 1.27)

- **Active band helper:** `0xffeaf503` (returns `0` = Band A / `1` = Band B)
- **Scan mode helper:** `0xffe98693` (returns `0` / `1` / `2`)
- **SKIP toggle (`0x1c2e8`):** `0xffe93524` -> `0xfff04907`
- **Temp Skip Set (`0x1c414`):** `0xffe94e6b`
- **Temp Skip Cancel (`0x1c450`):** `0xffe94ed0` -> reads per-band flag `0x0003bbd4 + band + 0x1a9f` (`0x0003d673/74`)
- **Adds to SKIP MR Group (`0x1c4c8`):** `0xffe94fc5` -> reads `0x0003bbd4 + band + 0x1a6a` (`0x0003d63e/3f`)
- **PRIO Watch (`0x1c504`):** `0xffe95226` -> reads per-band flag `0x0003bbd4 + band + 0x1a9a` (`0x0003d66e/6f`)
- **Edge Select (`0x1c0cc`):** `0xffe95a1d` -> reads `0x0003bbd4 + 0x1aa1` (`0x0003d675`)
- **`<<REC Stop>>` (`0x1c810`):** `0xffe9654d` -> calls recorder stop helper `0xffee3e52(0)`
- **SD CSV log writer (`1.27` `0xfff6c189`, `+8` in `1.26`):** dispatches `R8 == 0` -> `C:\ID-52\RxLog` (`0xffe647a4`) vs `C:\ID-52\QsoLog` (`0xffe647b3`), reads RTC (`0xfff6d351`), converts BCD year `+ 2000`.

### Unknowns & Native Gate
- Exact RTOS task priorities, scan-step dwell timing on hardware, and FATFS mutex ownership during concurrent RX + SD writes remain **unverified without hardware instrumentation**. Native integration stays gated behind UI-07.

---

## 4. Deep Ghidra Comparative RE: IC-R15 `1.02E` Call Graph & Base Address (`InspectR15ComparativeRe.py`)

Importing `work/decoded/r15-102/component1.bin` into a private headless Ghidra project (`RX:BE:32:RXv2`) and running [tools/ghidra/InspectR15ComparativeRe.py](../../tools/ghidra/InspectR15ComparativeRe.py) established four exact architectural facts:

1. **Verified IC-R15 load base = `0xFFE08000` (not `0xFFE00000`):** Startup disassembly at file offset `0x430` (`VA 0xFFE08430`) executes:
   `CLRPSW I` -> `MOV.L #0xffe08030, R14` -> `MVTC R14, INTB`. Because `component1.bin` is `0x1F8000` bytes (`2 MiB - 32 KiB`), `0xFFE08000 + 0x1F8000 = 0x100000000` — confirming that IC-R15 omits the **lower 32 KiB** (`0xFFE00000`–`0xFFE07FFF`) from its DAT image rather than the upper boot region.
2. **Identical 68-byte (`0x44`) Settings record stride & 60-byte (`0x3C`) Quick Menu stride:**
   - Settings pointers in IC-R15: `Pause Timer` (`0xffe30210`), `Resume Timer` (`0xffe30254`, delta `= 0x44`), `Auto MW SCAN` (`0xffe30324`), `CI-V Address` (`0xffe3082c`) — matching ID-52's exact `0x44` record stride.
   - Quick Menu pointers in IC-R15: `Set Temp SKIP` (`0xffe29fa8`), `Cancel Temp SKIP` (`0xffe29fe4`, delta `= 0x3C`), `Favorite Mode` (`0xffe29abc`), `Add to Favorites` (`0xffe29e04` / `0xffe2be5c` / `0xffe2c30c`), `SKIP Select Mode` (`0xffe2a7a0`) — matching ID-52's exact `0x3C` record stride.
   - `Group Link 1 / 2 / 3` labels sit consecutively in a 3-pointer table at `0xffe536e8`, `0xffe536ec`, `0xffe536f0`.
3. **Call-graph density & shared FATFS logger idioms:** `5,281` distinct `BSR.A` call targets in IC-R15 main code; SD path builders (`C:\IC-R15\RxLog` `0xffe681e0` -> `0xfff350d3` using `SMOVF`/`SUNTIL.B`/`SMOVU`, `C:\IC-R15\VoiceRec` `0xffe68200` -> 4 call sites `0xfff364b5`..`0xfff392c2`) mirror the ID-52 FATFS string-copy architecture while retaining vestigial code references to `C:\IC-R15\QsoLog` (`0xfff39589`, `0xfff3cf6c`, `0xfff41d40`, `0xfff43122`).
4. **Additional donor models (`ID-50`, `ID-52 PLUS`, `IC-R30`):** Official firmware binaries for `ID-50`, `ID-52 PLUS`, and `IC-R30` are **not present in local `work/input/`** and remain **pending owner-supplied official DAT inputs** (never assumed from branding or manuals).

