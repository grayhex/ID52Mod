# P1 Research — Regional Configuration & Software-Only MARS Mod Feasibility (Issue #42)

> **Scope & Safety Boundary:** Strictly **read-only, offline architectural feasibility study** for the original Icom **ID-52A / ID-52E** (1.25 / 1.26 / 1.27; not ID-52 PLUS). Per [AGENTS.md](../../AGENTS.md) and [Issue #42](https://github.com/grayhex/ID52Mod/issues/42), this study **does not** remove or bypass transmit limits, modify calibration or protection logic, provide patch offsets/bytes for wide-banding, generate flashable firmware, or perform on-air tests.

---

## 1. Executive Verdict

| Question | Verdict | Basis |
|---|---|---|
| **Manufacturer-supported software regional switching** (via CS-52, `.icf`, CI-V, or stock menu) | **Unsupported** | Zero documented CI-V commands or `.icf`/CS-52 mechanisms change regional TX capability; stock cloning enforces model/region identity. |
| **Software-only wide-band / MARS equivalent via unofficial firmware modification** | **Architecturally plausible in principle, unverified, and strictly out of scope / blocked** | A single international Main CPU image (`52E127.dat`) serves both ID-52A (USA) and ID-52E (EUR) and carries multi-region band-edge tables alongside a hardware diode-matrix readout (`Mat:`). However, any firmware-level override is blocked by unrecoverable boot-block bricking risk, RF calibration/harmonic limits (`Adj:`), regulatory law, and repository policy (`AGENTS.md`). |

**Outcome:** **No software transmit-limit removal or wide-band patch is implemented.**

---

## 2. Verified Inputs & Public Sources

### Official firmware archives inspected locally (read-only)

| Release | Archive | DAT SHA-256 | Main CPU `component1.bin` SHA-256 | Sub CPU `component2.bin` SHA-256 | Container header edition tags |
|---|---|---|---|---|---|
| **1.25** | `52E125.dat` | `279a326de2b301ee...` (see `manifests/`) | Verified local baseline | `c405174d5613c04231fbbbd47494a2238d022fe4f3db4c09344223a830827e8f` | `fw3.81`, `3.02-E00`, `3.51-000`, `1.80`, `3.31`, `1.00`, `1.00` |
| **1.26** | `52E126.dat` | `34be0c4eeb755e3c42dc4822c1b94e566327359fe30a4704f353075ee19dc8f2` | `0f79d26ad3f407f67f7f6624cc4c5509bcf39a7a301bf24eff2e6e4fc858a5c9` | `c405174d5613c04231fbbbd47494a2238d022fe4f3db4c09344223a830827e8f` | `fw3.91`, `3.02-E00`, `3.61-000`, `1.80`, `3.31`, `1.00`, `1.00` |
| **1.27** | `52E127.dat` | `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce` | `75bee0f8cd4ee512d83a22c27ad9d9881ac40e5c4abab40137bcb2902783a1ad` | `c405174d5613c04231fbbbd47494a2238d022fe4f3db4c09344223a830827e8f` | `fw4.01`, `3.02-E00`, `3.61-000`, `1.80`, `3.31`, `1.00`, `1.00` |

### Public technical references reviewed

1. **Official Icom ID-52A / ID-52E Specifications & Support Portal (`icomjapan.com` / `icomamerica.com`):**
   - **ID-52A (USA):** TX `144–148 MHz` (guaranteed `144–148`), `430–450 MHz` (guaranteed `440–450`); RX A-Band `108–174` / `225–479 MHz`, B-Band `137–174` / `375–479 MHz`, WFM `88–108 MHz`.
   - **ID-52E (EUR):** TX `144–146 MHz` (guaranteed `144–146`), `430–440 MHz` (guaranteed `430–440`); identical RX coverage ranges (`108–174` / `225–479 MHz` A-Band; `137–174` / `375–479 MHz` B-Band).
   - Official international firmware download `52E127.zip` (`52E127.dat`, released 2024-12-23) is distributed for **both** ID-52A and ID-52E.
2. **Community hardware teardown:** GD5MUP, *Wide-Banding / MARS Mod for ID-52* (`radio.muppix.net/2025/08/wide-banding-mars-mod-for-id-52/`, 26 August 2025), reporting that modifying two surface-mount diodes on an ID-52E logic PCB altered its regional VHF/UHF transmit coverage without replacing RF amplifiers or filters.

---

## 3. Observed Evidence (Distinguishing Exact Bytes, Inferences & Unknowns)

### 3.1 Firmware-update edition tags vs actual regional configuration (**Observed**)

- The `"E"` in `52E125.dat` / `52E126.dat` / `52E127.dat` and in component 2's `"3.02-E00"` / `"1.01-E00"` header tag identifies the **Export / International firmware edition** shared across ID-52A and ID-52E units — **not** an EUR-only regional lock.
- Running the checked-in read-only script [`tools/inspect_regional_config.py`](../../tools/inspect_regional_config.py) on both decoded official **1.26** and **1.27** `component1.bin` produces **identical 4-byte-aligned** big-endian `u32` Hz literal counts (`aligned_u32_matches == unaligned_matches` for all 12 frequencies across both releases):
  - VHF edges: `144,000,000 Hz` (`37`), `146,000,000 Hz` (`15`), `148,000,000 Hz` (`5`).
  - UHF edges: `430,000,000 Hz` (`43`), `440,000,000 Hz` (`23`), `450,000,000 Hz` (`7`).
  - RX edges: `108 MHz` (`18`), `137 MHz` (`17`), `174 MHz` (`2`), `225 MHz` (`10`), `375 MHz` (`18`), `479 MHz` (`7`).
- **Competing explanations & caveat:** Matching 32-bit big-endian Hz literals in `component1.bin` **do not by themselves establish TX-limit table membership**. Individual occurrences can belong to default VFO initialization presets, program-scan band edges, repeater-offset/band-switching tables, display formatting constants, or RX band bounds. The conclusion that a single international image supports multiple regions rests primarily on Icom distributing the same `52E127.dat` package for both ID-52A (USA) and ID-52E (EUR), corroborated by the presence of the `Mat:` / `Adj:` diagnostic block and both EUR and USA band-edge constants in one image.
- Updating official firmware preserves the radio's regional identity because the update image does not overwrite the hardware strap state or factory adjustment area.

### 3.2 Hardware diode-matrix & calibration diagnostics (**Observed**)

- In both `1.26` and `1.27` decoded `component1.bin`, the version/diagnostic string block at `0x05b880` contains the exact sequence:
  - `MAIN Ver:`, `Adj:` (`0x05b89a`), **`Mat:` (`0x05b89f`)**, `SUB Ver:` (`0x05b8a4`), `DSP Ver:`, `Bluetooth:`.
- `Mat:` is Icom's standard service-mode readout of the hardware **diode-matrix** configuration word, and `Adj:` identifies the factory **adjustment/calibration** data.

### 3.3 Main CPU vs Sub CPU responsibilities (**Observed + Inferred**)

- **Main CPU (`component1.bin`, `2 MiB`, Renesas RX600 Big-Endian running `Smalight OS for RX600(BIG) Ver3.10` at `0x00000474`):**
  - Owns all multi-region frequency-plan tables, UI/menu/clone logic, `Mat:` / `Adj:` diagnostic presentation, and peripheral I/O (`0x00080000–0x000A0FFF`, including `S12AD` `0x00089000`, `CMT/RIIC` `0x00088000`, `PORT` `0x0008C000`, `USB0` `0x000A0000`).
- **Sub CPU (`component2.bin`, `32 KiB`, ARM Cortex-M0+ STM32L0xx, byte-identical across 1.23–1.27):**
  - Little-endian vector table (`SP = 0x20002000`, `Reset = 0x08001019`, `32` populated IRQs).
  - Literal-pool peripheral map corroborates **STM32L0xx** registers: IOPORT GPIO banks `GPIOB` (`0x50000400`, 19 refs), `GPIOC` (`0x50000800`, 10), `GPIOH` (`0x50001c00`, 7), `GPIOD` (`0x50000c00`, 6), `GPIOA` (`0x50000000`, 2), plus `RCC` (`0x40021000`, 10), `FLASH` (`0x40022000`, 8), `SPI1` (`0x40013000`, 6), `EXTI` (`0x40010400`, 5), `ADC1` (`0x40012400`, 4), `SYSCFG/COMP` (`0x40010000`, 3), `DMA1` (`0x40020000`, 3), `PWR` (`0x40007000`, 2), and timers (`TIM6/21/22`).
  - Contains **zero** frequency-plan tables and never changes across `1.23`–`1.27`. Its role is power supervision, low-power GPIO/ADC housekeeping, and SPI1 communication with the Main CPU.
- **Inference:** Regional transmit/receive capability enforcement is executed in software by the **RX600 Main CPU** (`component1.bin`) based on the hardware diode-matrix state (`Mat:`).
- **Open hardware unknown:** Without the complete ID-52A/E Service Manual schematic (`Section 10/11`) or physical board continuity tracing, it remains unverified whether the specific SMD configuration diodes described in the Muppix teardown are wired directly to RX600 Main CPU `PORT`/`S12AD` pins or sampled via STM32L0 Sub CPU `GPIOA..H`/`ADC1` and forwarded over `SPI1`.

---

## 4. Constraints Blocking Software-Only Wide-Banding

Even though the international `component1.bin` architecture interprets hardware diode straps in software, four independent constraints make any software-only transmit-limit removal **unsafe and out of scope**:

1. **No owner recovery bootloader (hard bricking risk):** As established in [firmware-update.md](firmware-update.md), the resident 8 KiB boot block (`0xffffe000–0xffffffff`) supports power-loss bank-copy resume only — there is **no** SD or USB emergency recovery loader. Any error flashing Main CPU code requires out-of-warranty Icom distributor repair.
2. **RF hardware & factory calibration (`Adj:`) boundaries:** Official specifications guarantee TX output power, modulation deviation, and harmonic/spurious suppression **only** inside the regional amateur bands (`144–146`/`430–440 MHz` EUR; `144–148`/`440–450 MHz` USA). Transmitting outside calibrated bands risks out-of-spec spurious emissions, PA overheating, and mismatch stress.
3. **Regulatory and safety-of-life compliance:** Transmit limits enforce national radio regulations (FCC Part 97/90, CE/ETSI, etc.) and prevent accidental transmission in protected spectrum such as VHF aviation (`108–137 MHz`), marine distress, and public-safety bands.
4. **Repository safety boundary ([AGENTS.md](../../AGENTS.md)):** ID52Mod is strictly **OFFLINE ONLY — NOT FLASHABLE** and explicitly excludes RF behavior, transmit limits, calibration, update authenticity, and safety mechanisms from modification work.

---

## 5. Reproduce (Strictly Read-Only & Offline)

Unpack verified official `52E126.dat` and `52E127.dat` into private local directories (`$lab/v126`, `$lab/v127`) using `tools/id52_unpack.py`, then run:

```sh
python3 tools/inspect_regional_config.py "$lab/v126/component1.bin" "$lab/v126/component2.bin" --out "$lab/regional-126.json"
python3 tools/inspect_regional_config.py "$lab/v127/component1.bin" "$lab/v127/component2.bin" --out "$lab/regional-127.json"
```

Verify that `component2` (`sha256`, `initial_sp`, `reset_vector`, `stm32l0_peripheral_literal_refs`, `frequency_literal_hits_any_endian == 0`), `rtos_banner_offset` (`0x000474`), `adj_label_offset` (`0x05b89a`), `mat_label_offset` (`0x05b89f`), and all 12 `frequency_literal_counts_be_u32` entries match identically across 1.26 and 1.27.

## 6. Recommended Next Research Steps (Strictly Read-Only & Receive-Only)

- Reuse the newly corroborated **Smalight OS for RX600(BIG) Ver3.10** (`0x00000474`) and **STM32L0xx Sub CPU** (`component2.bin`) architectural findings in [native-dev-toolkit.md](native-dev-toolkit.md) and [container-and-startup.md](container-and-startup.md) to complete RTOS task/stack ownership mapping for receive-only / UI research.
- Keep regional TX limits, `Adj:` calibration, and diode-matrix handling strictly read-only and unmodified.
