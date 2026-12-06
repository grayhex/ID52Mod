# Firmware update flow, DAT validation, and boot recovery audit

This report documents the firmware update execution path, DAT container validation, trailer (`38 67`) and header fields 1–7 semantics, codec key derivation, and resident boot-block recovery behavior on the original Icom ID-52A/ID-52E.

All conclusions below are derived from offline headless Ghidra disassembly (`RX:BE:32:RXv2`, base `0xffe00000`) of official releases **1.26** and **1.27**, cross-checked against **1.25**. No modified firmware was generated or flashed.

## Executive go/no-go summary

| Strategic gate | Verdict | Disassembly evidence |
|---|---|---|
| **1. Cryptographic authenticity checks** | **Absent** (on traced Main CPU update path) | Every validation in `0xffeac862`, `0xffeacc3f`, `0xffead94e`, and `0xffeadd1b` uses static `memcmp` constants (`33 88 66 77`, `38 67`, edition tag, ASCII version floor) and unkeyed RFC 1321 **MD5** (`0xffe72cbe`/`0xffe72ce1`/`0xffe72d59`) over each component's stored bytes. Whole-image scans of `component1.bin` find zero SHA-1 `K0..K3`, SHA-256 `H0`/`K0`, AES S-box, or XTEA constants. *(Sub CPU and DSP internal mask/boot ROMs remain outside `component1.bin`.)* |
| **2. DAT trailer (`38 67`) and header fields 5–7** | **Resolved** | The trailer `38 67` is **not** a checksum: `0xffeac862` seeks to `EOF - 2` and `0xffeac780` compares the last two bytes with `memcmp` against the static constant `38 67` at `0xffe034b4` (packed-decimal model ID `3867` for `DX3867`). Header fields 4, 5, 6, and 7 map in exact order to four 128 KiB-aligned banks in 16 MiB external NOR flash (`0x05000000`–`0x05fbffff`), ending at `0x0501fff0`, `0x05effff0`, `0x05f9fff0`, and `0x05fbfff0` respectively, resolving the earlier Field 6 vs. Field 7 ambiguity. |
| **3. Resident recovery bootloader** | **Partial (power-loss bank-copy resume only; NO owner SD/USB recovery)** | The top 8 KiB flash block (`0xffffe000`–`0xffffffff`, `DX3867 V0.10-000`, byte-identical across 1.25/1.26/1.27) checks `0xffdffff0`–`0xffdfffff` (top 16 bytes of the lower 2 MiB staging bank) against 16 × `0xff` at `0xffffe89f`. If non-`0xff`, it copies a 948-byte RAM flasher (`0xfffff3e0`–`0xfffff793` → `0x0007d300`) to resume copying `0xffc00000` → `0xffe00000`, erases `0xffdf8000`, and triggers software reset (`SWRR = 0xa501`). Once `0xffdf8000` is erased, reset unconditionally calls `0xffe00430`. There is **no** SD-card driver, USB/UART downloader, or key-combo recovery menu in `0xffffe000`–`0xffffffff`. |

## Verified official inputs

All inputs were verified against the [release manifests](../../manifests) prior to disassembly.

| Release | DAT SHA-256 | Decoded `component1.bin` SHA-256 | `component1` header (`0xffe00000`–`0xffe0002b`) |
|---|---|---|---|
| 1.25 | `279a326de2b301ee66a7ebc4b20e30c90e0ee457bca76efd57e373ebae766567` | `4c99cc624510924276468eb47908f620df686a2f2e4921e044931d6b9115836d` | `1.25-000` / `3.31    ` / `CTCSS AGC` / `DX3867 V3.81    ` |
| 1.26 | `34be0c4eeb755e3c42dc4822c1b94e566327359fe30a4704f353075ee19dc8f2` | `0f79d26ad3f407f67f7f6624cc4c5509bcf39a7a301bf24eff2e6e4fc858a5c9` | `1.26-000` / `3.31    ` / `CTCSS AGC` / `DX3867 V3.91    ` |
| 1.27 | `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce` | `75bee0f8cd4ee512d83a22c27ad9d9881ac40e5c4abab40137bcb2902783a1ad` | `1.27-000` / `3.31    ` / `CTCSS AGC` / `DX3867 V4.01    ` |

`component1` is mapped at `0xffe00000`–`0xffffffff` (big-endian data, word-swapped 32-bit instruction fetches). `component4` is mapped at `0x05000000`–`0x05ffffff` (16 MiB external parallel/NOR flash). The lower 2 MiB of internal RX code flash (`0xffc00000`–`0xffdfffff`) acts as the Main CPU staging bank.

## End-to-end call graph

```mermaid
flowchart TD
    Menu["Menu record 0xffe20a2c<br/>'Firmware Update' (0xffe535da)"]
    Menu --> Exec["Menu handler 0xffeaad1a / 0xffeaad08<br/>-> 0xffeaad1e: build 'C:\\ID-52\\' + file<br/>in 0x4b433, set state 0x4b3f8 = 0x58"]
    Exec --> UI["UI state machine 0xffea81d8<br/>(states 0x56..0x5b)"]
    UI -- "State 0x58: queue cmd 0x31<br/>(0xfff71feb)" --> SDVal["SD worker 0xfff75313 (1.26: +8)<br/>-> 0xffeac862 validate_dat_header_trailer"]
    SDVal -- "Pass -> dialog 0x65<br/>User confirms -> state 0x5a" --> UI2["State 0x5a: queue cmd 0x32<br/>(0xfff72004)"]
    UI2 --> SDMD5["SD worker 0xfff75318 (1.26: +8)<br/>-> 0xffeacc3f verify_dat_md5s"]
    SDMD5 -- "Pass -> state 0x5b<br/>0xffea834b" --> Start["0xffeacffb start_firmware_update<br/>Copy mode flags 0xffe03456 -> 0x404<br/>Set 0x40c = 1"]
    Start --> Poll["Main loop 0xffeb8cc8<br/>-> 0xffead080 poll_update_ready<br/>Wait idle, set 0x40c = 2"]
    Poll --> Shut["Shutdown 0xffeb8de8 -> 0xffeb8ee8<br/>-> 0xffead14f run_firmware_update"]
    Shut --> C1["0xffead94e stage_main_cpu_comp1<br/>Autokey + LZSS + MD5 -> 0xffc00000..0xffdfffff"]
    C1 --> CopyRAM["0xffeadc39: copy 0xfffff3e0..0xfffff793<br/>(0x3b4 bytes) -> RAM 0x0007d300"]
    CopyRAM --> C2["0xffe6539b update_sub_cpu_comp2<br/>Autokey + LZSS + MD5 (0xffeadd1b) -> UART"]
    C2 --> C3["0xffe8f60b update_dsp_comp3<br/>Autokey + LZSS + MD5 (0xffeadd1b) -> SPI flash"]
    C3 --> C4["0xffe80ca3 update_extrom_comp4<br/>Autokey + LZSS + MD5 (0xffeadd1b) -> 0x05000000"]
    C4 --> Commit["0xffead47a -> RAM 0x0007d300<br/>-> 0x0007d3b3 copy 0xffc00000 -> 0xffe00000<br/>-> erase 0xffdf8000 -> SWRR 0xa501"]
```

## Cross-release address table

Core update functions (`0xffeac780`–`0xffeaddf6`), MD5, Autokey, LZSS, component updaters, and the entire 8 KiB boot block occupy the **exact same addresses** in 1.26 and 1.27; only the SD worker dispatcher and `memcmp` shift by `+8` bytes in 1.26.

| Role | 1.27 | 1.26 | 1.25 |
|---|---:|---:|---:|
| `"Firmware Update"` string | `0xffe535da` | `0xffe535da` | `0xffe535da` |
| Menu descriptor record (`label`, `jp`, `exec`, `query`) | `0xffe20a2c` | `0xffe20a2c` | `0xffe20a2c` |
| Menu execute / query handlers | `0xffeaad1a` / `0xffeaad08` | `0xffeaad1a` / `0xffeaad08` | `0xffeaacd3` / `0xffeaacc1` |
| Menu implementation (`C:\ID-52\` + state `0x58`) | `0xffeaad1e` | `0xffeaad1e` | `0xffeaacd7` |
| UI update state machine (`0x4b3f8` = `0x56`..`0x5b`) | `0xffea81d8` | `0xffea81d8` | `0xffea818f` |
| UI call to `start_firmware_update` | `0xffea834b` | `0xffea834b` | `0xffea8304` |
| SD worker dispatch → `validate_dat_header_trailer` (cmd `0x31`) | `0xfff75313` | `0xfff7531b` | `0xfff75101` |
| SD worker dispatch → `verify_dat_md5s` (cmd `0x32`) | `0xfff75318` | `0xfff75320` | `0xfff75106` |
| Static constants `38 67` (trailer) / `33 88 66 77` (magic) | `0xffe034b4` / `0xffe034b6` | `0xffe034b4` / `0xffe034b6` | `0xffe034b4` / `0xffe034b6` |
| Wildcard edition tag `"P-SCAN ON\0"` | `0xffe54414` | `0xffe54414` | `0xffe54414` |
| `check_magic_and_trailer` | `0xffeac780` | `0xffeac780` | `0xffeac71c` |
| `check_sub_ver_cmp` / `check_sub_ver_eligible` | `0xffeac7b4` / `0xffeac7e1` | `0xffeac7b4` / `0xffeac7e1` | `0xffeac750` / `0xffeac77d` |
| `check_edition_tag` (`0xffe54414` / `0xffe00012`) | `0xffeac805` | `0xffeac805` | `0xffeac7a1` |
| `check_dsp_ver_cmp` | `0xffeac84d` | `0xffeac84d` | `0xffeac7e9` |
| `validate_dat_header_trailer` | `0xffeac862` | `0xffeac862` | `0xffeac7fe` |
| `verify_dat_md5s` | `0xffeacc3f` | `0xffeacc3f` | `0xffeacbdb` |
| `check_min_version` (`>= 0xffe00009`) | `0xffeacf8b` | `0xffeacf8b` | `0xffeacf27` |
| `start_firmware_update` | `0xffeacffb` | `0xffeacffb` | `0xffeacf97` |
| `poll_update_ready` (called from `0xffeb8cc8` / 1.25 `0xffeb8c60`) | `0xffead080` | `0xffead080` | `0xffead01c` |
| `run_firmware_update` (called from `0xffeb8ee8` / 1.25 `0xffeb8e80`) | `0xffead14f` | `0xffead14f` | `0xffead0eb` |
| `read_dat_header_table` (512-byte header parse) | `0xffead59c` | `0xffead59c` | `0xffead538` |
| `recheck_component_versions` | `0xffead713` | `0xffead713` | `0xffead6af` |
| `post_boot_version_audit` | `0xffead7c2` | `0xffead7c2` | `0xffead75e` |
| `stage_main_cpu_comp1` (`0xffc00000`–`0xffdfffff`) | `0xffead94e` | `0xffead94e` | `0xffead8ea` |
| `stream_comp_md5_autokey` (shared by components 2, 3, 4) | `0xffeadd1b` | `0xffeadd1b` | `0xffeadcb7` |
| `update_sub_cpu_comp2` / stream wrapper | `0xffe6539b` / `0xffe659b3` | `0xffe6539b` / `0xffe659b3` | `0xffe65397` / `0xffe659af` |
| `update_dsp_comp3` / stream wrapper | `0xffe8f60b` / `0xffe8f240` | `0xffe8f60b` / `0xffe8f240` | `0xffe8f5d8` / `0xffe8f20d` |
| `update_extrom_comp4` / stream wrapper / sector mask | `0xffe80ca3` / `0xffe80c1e` / `0xffe80c5a` | `0xffe80ca3` / `0xffe80c1e` / `0xffe80c5a` | `0xffe80c70` / `0xffe80beb` / `0xffe80c27` |
| `MD5_Init` / `MD5_Update` / `MD5_Final` / `MD5_Transform` | `0xffe72cbe` / `0xffe72ce1` / `0xffe72d59` / `0xffe72dd6` | identical | `-4` (`0xffe72cba`..) |
| `Autokey_Init` / `Autokey_Encrypt` / `Autokey_Decrypt` | `0xffe9f339` / `0xffe9f349` / `0xffe9f379` | identical | `0xffe9f306` / `0xffe9f316` / `0xffe9f346` |
| `LZSS_Init` / `LZSS_Decompress` | `0xffeb6bf7` / `0xffeb6c13` | identical | `0xffeb6b93` / `0xffeb6baf` |
| `bypass_flag_getter` (`0x4be14`, from `0x8c050` bit 5) | `0xffeb6dd7` | `0xffeb6dd7` | `0xffeb6d73` |
| Library `memcmp` | `0xfff8bb06` | `0xfff8bb0e` | `0xfff8b8f4` |
| Resident boot block (`DX3867 V0.10-000` at `0xfffffaf0`) | `0xffffe000`–`0xffffffff` | identical | identical |
| Reset vector (`0xfffffffc`) / staging check / RAM flasher copy | `0xffffe281` / `0xffffe89f` / `0xffffe8ee` | identical | identical |
| RAM flasher payload (`0x3b4` bytes → `0x0007d300`) | `0xfffff3e0`–`0xfffff793` | identical | identical |

## Complete DAT validation table

Every validation performed before and during flashing is tabulated below (1.26 and 1.27 share identical offsets in `0xffeac780`–`0xffeaddf6`).

| Stage | Function & call site (1.26 / 1.27) | Input inspected | Comparison / algorithm | Failure code / effect |
|---|---|---|---|---|
| 1. Header magic | `0xffeac8ce` → `0xffeac780` | DAT `[0x00..0x03]` (4 B) | `memcmp(buf, 0xffe034b6 ("33 88 66 77"), 4)` | `0xf2` (reject file); `0xed` on short read |
| 2. Header fields 1–7 & dirty flags | `0xffeac8d9`–`0xffeacb30` | DAT `[0x04..0x3b]` (7 × 8 B) | Initializes 7-byte dirty flag array at `0x071ffff2` to `[1,1,1,1,1,1,1]`. Compares fields 2–7 against installed Sub CPU (`0x4b21a`), DSP (`0x4bd50`), and external NOR flash markers (`0x0501fff8`, `0x05effff8`, `0x05f9fff8`, `0x05fbfff8`). Equal version clears that flag to `0` (skip). Field 2 also requires valid ASCII character set (`0xffebf094` vs. bitmap `0xffe03462`). | `0xed` on I/O error or invalid Field 2 characters; equal flags skip corresponding component/bank |
| 3. Component 1 prefix decode | `0xffeacb30`–`0xffeacbb7` | DAT `[0x5c..0x8d]` (first 50 B) | Computes `feedback = sum(field1[0..7]) & 0xff`, runs `Autokey_Init(0, feedback, 0x43)` → `Autokey_Decrypt` → `LZSS_Decompress` into `0x0701fed4` | `0xed` on short read |
| 4. Edition / region tag | `0xffeacbb7` → `0xffeac805` | Decoded `comp1[0x12..0x1b]` (10 B) | Bit 2: incoming == `0xffe54414` (`"P-SCAN ON\0"`); Bit 0: incoming == installed `0xffe00012` (`"CTCSS AGC\0"`); Bit 1: installed == `"P-SCAN ON\0"`. Fails if `(bit2 \| bit1 \| bit0) == 0`. | `0xf2` if `mask == 0` |
| 5. Minimum-version floor | `0xffeacbd3` → `0xffeacf8b` | Decoded `comp1[0x24..0x2b]` (8 B) | Unsigned bytewise compare (`0xffeacf5f`) against installed `0xffe00009` (`"3.31    "`). Requires `incoming >= installed`. **Bypassed** if `0xffeb6dd7()` (`0x4be14`, sampled at `0xffeb7e63` from MMIO `0x8c050` bit 5) is nonzero OR `(tag_mask & 0x6) != 0` (either side is `"P-SCAN ON"`). | `0xf2` if lexicographically lower |
| 6. DAT trailer | `0xffeacbe0`–`0xffeacc28` → `0xffeac780` | DAT `[EOF-2..EOF-1]` (2 B) | Seeks `SEEK_END` (`R3 = 2`), offset `-2` (`R2 = -2`), reads 2 B, calls `0xffeac780(magic_buf, trailer_buf)` → `memcmp(trailer_buf, 0xffe034b4 ("38 67"), 2)` | `0xf2` on mismatch; `0xed` on seek/short read |
| 7. Pre-flash per-component MD5 | `0xffeacc3f` (SD cmd `0x32`) | DAT `[0x3c..0x5b]` sizes + each stored component stream + trailing 16 B | For component `i` in `0..3`: if `0x071ffff2[i] == 0`, seeks past `stored_size[i] + 16`; else streams `stored_size[i]` bytes in 32 KiB chunks through RFC 1321 `MD5_Init`/`Update`/`Final` and checks trailing 16 B with `memcmp`. *(Note: for `i = 3`, this pre-check tests only `0x071ffff2[3]` — Bank 0 — whereas `0xffead14f` ORs `0x071ffff2[3..6]` and `0xffe80ca3` still checks Component 4's MD5 during flashing.)* | `0xed` on mismatch or I/O error |
| 8. Stream-time MD5 (Component 1) | `0xffead94e` (`0xffeadb89`–`0xffeadbd2`) | Component 1 stored stream + trailing 16 B | Re-computes MD5 over raw stored bytes while streaming into `0xffc00000`–`0xffdfffff`. On mismatch (`0xfd`), `0xffead2bc` immediately erases `0xffdf8000` (clearing the staging marker at `0xffdffff0`) and aborts. | `0xfd` → erases `0xffdf8000`, displays error screen |
| 9. Stream-time MD5 (Components 2, 3, 4) | `0xffeadd1b` (via `0xffe659b3`, `0xffe8f240`, `0xffe80c1e`) | Stored stream + trailing 16 B for Sub CPU, DSP, ExtROM | Same `MD5_Update`/`MD5_Final` + 16-byte `memcmp`. Component 2 also reads the edition string pointer at `comp2 + 0x1ffc` (`0x080010ac`, `"CTCSS AGC"`) in `0xffe658fc` → `0xffeacef2` to select a 1-byte UART command code (`0x63`/`0x1e`/`0x28`/`0x0a`), and wraps UART transfers in Autokey channel 1 + 16-bit byte sum (`0xffe65b90`). | Component-specific error code (`0xe0` remapped to `-0x39`/`-0x40`/`-0x45`), aborts before `0x0007d300` commit |

## Autokey and LZSS derivation from disassembly

Disassembly of `0xffe9f339` (`Autokey_Init`), `0xffe9f379` (`Autokey_Decrypt`), and all four component updaters removes the earlier heuristic assumption (inferring initial feedback from an assumed `0xff` first LZSS flag byte):

- `Autokey_Init(channel, feedback, counter)` stores `state[channel] = (feedback, counter)`.
- Every DAT component initializes `channel = 0` and **`counter = 0x43` (`67`)**, with `feedback` computed deterministically as the 8-bit sum of that component's 8-byte ASCII header version field(s):
  - **Component 1** (`0xffeacb74` & `0xffead970`): `sum(field1[0..7]) & 0xff` (`"4.01    "` → `0x43` = 67 in 1.27; `"3.91    "` → `0x4b` = 75 in 1.26).
  - **Component 2** (`0xffe65404` & `0xffe6593c`): `sum(field2[0..7]) & 0xff` (`"3.02-E00"` → `0x95` = 149).
  - **Component 3** (`0xffe8f654`): `sum(field3[0..7]) & 0xff` (`"3.61-000"` → `0x85` = 133).
  - **Component 4** (`0xffe80cc3`–`0xffe80cff`): `sum(field4[0..7] + field5[0..7] + field6[0..7] + field7[0..7]) & 0xff` (`"1.80    " + "3.31    " + "1.00    " + "1.00    "` → `0x0a` = 10).
- `Autokey_Decrypt` updates `plain = ((feedback + counter) & 0xff) ^ cipher`, `counter = (counter + 1) & 0xff`, `feedback = plain`, matching `tools/id52_unpack.py` exactly.
- `LZSS_Init` (`0xffeb6bf7`) zeroes `0xfef` bytes of the 4096-byte ring buffer and initializes the ring cursor to `0xfee`, confirming standard Okumura LZSS.

## Component 4 bank boundaries and header fields 4–7

`0xffead36e`–`0xffead3fe` constructs a 16-byte descriptor (`R6[0] = 0x00`, `R6[1] = 0x7f`, `R6[2] = bank_dirty_mask`) for the 16 MiB external NOR flash mapped at `0x05000000`–`0x05ffffff` (128 sectors × 128 KiB, programmed via AMD/CFI NOR commands). `0xffe80ca3` pre-erases each dirty bank's marker sector (`0x00`, `0x77`, `0x7c`, `0x7d`) before streaming so an interrupted write leaves the bank's `DX3867 V...` marker blank (`0xff`), which `0xffead7c2` (`post_boot_version_audit`) detects on the next boot.

| Header field | DAT offset | 1.26 / 1.27 value | Dirty bit (`R6[2]`) | NOR sectors (128 KiB) | File offset range (`component4.bin`) | Mapped address range | Marker address (`+8` compared) | Observed content |
|---|---:|---|---:|---|---|---|---|---|
| Field 4 | `0x1c` | `1.80    ` | bit 3 (`0x08`) | `0x00`..`0x00` (1) | `0x000000`–`0x01ffff` (128 KiB) | `0x05000000`–`0x0501ffff` | `0x0501fff0` (`DX3867 V1.80    `) | 13,620 non-`0xff` bytes: native UI images `0–37` (`0x000000`–`0x00319c`) and Frequency Font 2 (`0x00319c`–`0x00382c`); marker verified by `0xffead7c2` (`0xffe54460`) and display renderer `0xfff2b921` (`0xffe5b5e8`, blanks LCD framebuffer on mismatch) |
| Field 5 | `0x24` | `3.31    ` | bit 2 (`0x04`) | `0x01`..`0x77` (119) | `0x020000`–`0xefffff` (15,232 KiB) | `0x05020000`–`0x05efffff` | `0x05effff0` (`DX3867 V3.31    `) | 10,426,891 non-`0xff` bytes; native UI images `38–841`, Fonts `0–7` (53,915 glyph bitmaps), and Frequency Fonts `0, 1, 3–6` |
| Field 6 | `0x2c` | `1.00    ` | bit 1 (`0x02`) | `0x78`..`0x7c` (5) | `0xf00000`–`0xf9ffff` (640 KiB) | `0x05f00000`–`0x05f9ffff` | `0x05f9fff0` (`DX3867 V1.00    `) | 566,461 non-`0xff` bytes; indexed data bank (uint16 directory header) |
| Field 7 | `0x34` | `1.00    ` | bit 0 (`0x01`) | `0x7d`..`0x7d` (1) | `0xfa0000`–`0xfbffff` (128 KiB) | `0x05fa0000`–`0x05fbffff` | `0x05fbfff0` (`DX3867 V1.00    `) | 16 non-`0xff` bytes (empty `0xff` except its own 16-byte marker) |
| *(Unbanked)* | — | — | none | `0x7e`..`0x7f` (2) | `0xfc0000`–`0xffffff` (256 KiB) | `0x05fc0000`–`0x05ffffff` | none | 0 non-`0xff` bytes in DAT (untouched by updater; reserved/user area) |

> **Implication for UI-only updates:** Native images `0–37` and Frequency Font 2 live in Bank 0 (`0x000000`–`0x01ffff`), while native images `38–841` and all main fonts live in Bank 1 (`0x020000`–`0xefffff`). Updating both banks requires coordinating DAT Fields 4 & 5, external NOR markers `0x0501fff0` & `0x05effff0`, `post_boot_version_audit` markers `0xffe54460` & `0xffe5444f`, and display-renderer marker `0xffe5b5e8` (`0xfff2b921`, which clears the 320×280 framebuffer `0x2bc00` bytes if `0x0501fff0 != 0xffe5b5e8`), while keeping `0xffe00009` (`"3.31    "`) intact for clean rollback to stock `52E127.dat`.

## Resident boot block (`0xffffe000`–`0xffffffff`) and RAM flasher audit

The top 8 KiB of `component1.bin` (`0xffffe000`–`0xffffffff`) is byte-identical across official releases 1.25, 1.26, and 1.27 and carries its own version string `DX3867 V0.10-000` at `0xfffffaf0`.

### Boot execution sequence (`0xffffe281`–`0xffffe2f1`)

1. Initializes `ISP = 0x404`, `INTB = 0xfffffb00`, `EXTB = 0xffffff00`, `FPSW = 0x100`, and port configuration (`0xffffe3be`).
2. Reads MMIO `0x0008c280` bit 6 (`0xffffe2a5`–`0xffffe2ba`) and stores it at RAM `0x7d6b4` (`0xffffe3ab`). If bit 6 is `1`, `0xffffe2bb` calls `0xffffe864` → `0xffffe76f` (a second GPIO port/output configuration table) and **immediately returns to `0xffffe2bf`** — it does not enter any recovery mode or alter the boot target.
3. Initializes PLL/clocks (`0xffffe2f3`), clears RAM BSS ranges (`0xfffff39e`, `0xfffff38c`), initializes interrupt callback table at `0x7d6b8` (`0xffffecab`), enables interrupts (`PSW = 0x10000`), and calls **`0xffffe89f`** (staging-bank check).
4. **Unconditionally** executes `0xffffe2ed: BSR.A 0xffe00430` (application startup), followed by `0xffffe2f1: BRA.B 0xffffe2f1`.

### Staging-bank check (`0xffffe89f`) and RAM flasher (`0xfffff3e0` → `0x0007d300`)

`0xffffe89f` fills a 16-byte stack buffer with `0xff` and calls `memcmp` (`0xffffe873`) against **`0xffdffff0`–`0xffdfffff`** (the top 16 bytes of the lower 2 MiB staging bank, which includes the staged reset vector at `0xffdffffc`):

- **Normal boot (`0xffdffff0..0xffdfffff == 16 × 0xff`):** `0xffffe89f` returns immediately, and `0xffffe2ed` boots the main application at `0xffe00430`.
- **Interrupted-commit recovery (`0xffdffff0..0xffdfffff != 16 × 0xff`):** `0xffffe89f` sets GPIO lines (`0xffffe864`, `0x8c026`/`0x8c030`), copies the 948-byte (`0x3b4`) RAM-resident flasher from `0xfffff3e0`–`0xfffff793` to RAM `0x0007d300` (`0xffffe8ee`), initializes the RX FCU/FACI flash controller (`0xffffe20c`, copying 4 KiB FCU firmware `0xfefff000` → `0x007f8000` via `FCURAME` at `0x7fe054` and `FENTRYR` at `0x7fe084`), and calls RAM entry **`0x0007d348`**.
- **RAM flasher (`0x0007d300` active commit / `0x0007d348` boot resume → `0x0007d3b3`):**
  - Iterates `src = 0xffc00000` (`R7`) and `dst = 0xffe00000` (`R8`) across all 2 MiB: 32 KiB blocks (`0x8000`) from `0xffe00000` through `0xfffeffff`, switching to 8 KiB blocks (`0x2000`) at `0xffff0000` (`0x0007d3e7`).
  - For each block, compares `memcmp(dst, src, size)` (`0x0007d383`); identical blocks are **skipped**. Because `0xffffe000`–`0xffffffff` is identical across official 1.25/1.26/1.27, the resident boot block is untouched during normal updates.
  - **Caution on boot-block boundary:** `0x0007d442` (`erase_block`) validates `(addr - 0xffc00000) <= 0x3fe000`, which **includes `0xffffe000`** (`0xffc00000 + 0x3fe000 = 0xffffe000`). If a staged image modified any byte in `0xffdfe000`–`0xffdfffff`, `0x0007d3b3` would attempt to erase and rewrite the resident boot block itself (unless prevented by RX hardware lockbits/access windows on physical silicon, which cannot be verified offline).
  - After all blocks match/program successfully, `0x0007d42b` erases the last 32 KiB staging block **`0xffdf8000`–`0xffdfffff`** (restoring `0xffdffff0` to `0xff`), and `0x0007d330` / `0x0007d36b` unlocks `SYSTEM.PRCR` (`0x803fe`) and writes `0xa501` to `SYSTEM.SWRR` (`0x800c2`) for an immediate software reset.

### Recovery implication

- **Power loss during staging (`0xffead94e`) before `0xffdffff0` is written:** Active bank `0xffe00000` is untouched; radio boots normally.
- **Power loss during the final bank-to-bank copy (`0x0007d3b3`) before `0xffdf8000` is erased (provided `0xffffe000` is intact):** On next power-on, `0xffffe89f` sees non-`0xff` bytes at `0xffdffff0` and automatically finishes copying `0xffc00000` → `0xffe00000` and reboots.
- **Bad/crashing application committed to `0xffe00000` after `0xffdf8000` is erased:** The resident boot block unconditionally jumps to `0xffe00430` with **no** SD-card fallback, **no** key-combo updater, and **no** user recovery menu — matching the [Advanced Manual's distributor-repair guidance](update-recovery.md).

## Negative checks and distinct non-update code paths

1. **Crypto constant scan (`InspectId52FirmwareUpdate.py`):** Across the full 2 MiB `component1.bin` (both raw big-endian data and 32-bit word-swapped instruction stream) in 1.25, 1.26, and 1.27, MD5 IV `0x67452301`, `T[0] = 0xd76aa478`, and `T[63] = 0xeb86d391` appear exclusively in `0xffe72cbe`–`0xffe73500`, whereas SHA-1 `K0..K3` (`0x5a827999`, `0x6ed9eba1`, `0x8f1bbcdc`, `0xca62c1d6`), SHA-256 `H0`/`K0` (`0x6a09e667`, `0x428a2f98`), AES S-box (`0x637c777b`), and XTEA delta (`0x9e3779b9`) all have **0 hits**.
2. **`.icf` clone/settings hash (not firmware update):** A second occurrence of `33 88 66 77 38 67` at `0xffe0324a` is passed as a 6-byte MD5 prefix at `0xffe91737`, `0xffe91bc8`, and `0xffe91c49` inside the `.icf` settings/clone parser (`#MapRev=`, `#EtcData=`, `#CD=`, ASCII `38670001`). It is unrelated to `.dat` firmware updates.
3. **Factory/service direct flashers (inside application, not boot block):** `0xffe80e8e` (`C:\DX3867extrom.bin`) and `0xffe8f7c1` (`C:\DX3867dsp.bin`) are gated application-resident helpers for raw external-ROM and DSP flashing, not boot-block recovery loaders.

## Remaining unknowns

- **Sub CPU (`component2`, ARM Cortex-M) and DSP (`component3`) internal bootloaders:** While the Main CPU sends Component 2 over UART (`0xffe6539b`, `"ICOM3867S"`, Autokey channel 1 + 16-bit byte sum) and writes Component 3 directly to SPI flash (`0xffe8f60b`), any verification inside the Sub CPU's on-chip bootloader or DSP mask ROM has not been audited from hardware.
- **RX physical flash protection:** Whether RX64M/RX71M hardware lockbits or access windows protect `0xffffe000`–`0xffffffff` on physical silicon cannot be determined solely from the firmware image.
- **Exact RX MCU part number:** The FACI/FCU register map (`0x007fe010`–`0x007fe0e4`, 4 KiB FCU RAM at `0x007f8000` copied from `0xfefff000`, 4 MiB code flash `0xffc00000`–`0xffffffff` with 32 KiB / 8 KiB erase blocks) matches the Renesas RX64M / RX71M family; exact silicon markings require hardware inspection.

## Reproduce

Follow the [pinned Ghidra setup](ghidra.md) (JDK 21, Ghidra 11.3.2, `rx-proc-ghidra` v0.2.1). Verify official `52E125.dat`, `52E126.dat`, and `52E127.dat` against [manifests](../../manifests), unpack into private `lab/v125`, `lab/v126`, and `lab/v127`, and run:

```sh
mkdir -p "$lab/projects" "$lab/reports"
for version in 125 126 127; do
  "$GHIDRA_DIR/support/analyzeHeadless" "$lab/projects" "id52-fwupdate-$version" \
    -import "$lab/v$version/component1.bin" \
    -loader BinaryLoader -loader-baseAddr 0xffe00000 \
    -processor RX:BE:32:RXv2 -noanalysis \
    -scriptPath "$PWD/tools/ghidra" \
    -postScript InspectId52FirmwareUpdate.py "$version" "$lab/reports/fw_update_$version.json"
done

python3 -c '
import pathlib
d = pathlib.Path("'"$lab"'/v127/component1.bin").read_bytes()
pathlib.Path("'"$lab"'/boot_ram_flasher.bin").write_bytes(d[0x1ff3e0:0x1ff3e0+0x3b4])
'

"$GHIDRA_DIR/support/analyzeHeadless" "$lab/projects" "id52-ramflash" \
  -import "$lab/boot_ram_flasher.bin" \
  -loader BinaryLoader -loader-baseAddr 0x0007d300 \
  -processor RX:BE:32:RXv2 -noanalysis \
  -scriptPath "$PWD/tools/ghidra" \
  -postScript InspectId52RamFlasher.py "$lab/reports/ram_flasher.json"
```

Both scripts fail with a non-zero exception if any verified constant, call target, bank sector bound, boot-block flow, or negative crypto-constant assertion deviates from the documented behavior.
