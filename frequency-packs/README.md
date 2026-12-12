# Frequency Packs · Russia

An offline catalog and compiler for the **original ID-52A/E**. The first snapshot has 156 named listings in 11 groups. They yield **131 national tunings** or **154 with Moscow and Moscow Oblast**. The combined binary is 2,855 bytes. The JSON master, compiler and reference reader work independently of the radio. Firmware integration is queued for the next beta.

## Build and inspect

Use Python 3.10+ from the repository root. No third-party packages, firmware image or network access are required. Each build creates a new directory.

```sh
python3 tools/id52_frequency_packs.py validate
python3 tools/id52_frequency_packs.py build --out work/ru
python3 tools/id52_frequency_packs.py build --region RU-MOW --region RU-MOS --out work/moscow
python3 tools/id52_frequency_packs.py verify work/moscow/channels.i52f
python3 tools/id52_frequency_packs.py build --group air --group fm --group dstar --region RU-MOW --region RU-MOS --out work/local
```

RU is always selected. Repeat `--region` to add regional entries and `--group` to restrict the result. The binary contains compact RX records. The companion `manifest.json` holds the corresponding entries, aliases, group/region codes, attributions and SHA-256 digests. Nothing writes to the radio or edits an existing memory or settings file.

## What is in [ru.json](ru.json)

Snapshot reviewed 2026-12-12. The source of each row is `sources[channel.source].url`. The `ref` field identifies the channel, published row ID, callsign or service. Dates indicate document checks. Directory status and published frequencies cannot establish current local reception.

| Group | Listings | Scope and evidence |
|---|---:|---|
| lpd | 69 | LPD433 equipment grid 01–69 from [RadioScanner](https://www.radioscanner.ru/bands/document100/). CH 69 is the 434.775 MHz receive slot. |
| pmr | 8 | First eight analogue PMR446 positions from [ECC Decision (15)05](https://docdb.cept.org/download/1491), first carrier 446.00625 MHz and 12.5 kHz spacing. Conservative RU subset. |
| river | 16 | Selected 300/336 MHz simplex channels from [the inland waterways workbook](https://www.radioscanner.ru/bands/files/document121/sea_freq.xls), first sheet. Cross-checked with [RadioScanner](https://www.radioscanner.ru/bands/document54/). CH 22 follows the workbook and correction at 336.050 MHz. The tables are historical. Recheck local waterway assignments. |
| marine | 19 | Selected international simplex voice channels from [ITU-R M.1084-5](https://www.itu.int/dms_pubrec/itu-r/rec/m/R-REC-M.1084-5-201203-I!!PDF-E.pdf). DSC, AIS and data channels excluded. |
| vhf, uhf | 14 + 2 | [IARU Region 1 VHF Handbook](https://www.iaru-r1.org/wp-content/uploads/2021/03/VHF_Handbook_V9.01.pdf), V32–V45, U272 and U280. U272 and U280 share tunings with LPD 14 and 18. |
| sat | 2 | [AMSAT](https://www.amsat.org/fm-satellite-frequency-summary/) downlinks for SO-50 and AO-123. Check [recent reports](https://www.amsat.org/status/) before a pass. |
| satcom | 3 | Public [ARISS](https://www.ariss.org/contact-the-iss.html) voice, FM repeater and SSTV audio downlinks from the ISS. Availability depends on schedule and pass. Nominal centers only. No Doppler tracking or image decoder. |
| air | 13 | [OurAirports](https://ourairports.com/data/) civil AM subset. Vnukovo (UUWW) is in Moscow. Sheremetyevo (UUEE) and Domodedovo (UUDD) are in Moscow Oblast. Secondary directory, unsuitable for navigation. |
| fm | 5 | RepeaterBook individual RX listings for Moscow, Serpukhov, Domodedovo and Dubna. Links and any known update dates are in the master. Some cards date to 2015–2017, one lacks a valid revision date. Reconfirm locally. |
| dstar | 5 | [D-STAR.SU](https://cloud.dstar.su/portal/#download) active duplex entries in Moscow including Zelenograd. QRG only. No zero-shift hotspots or inactive nodes. |

All frequency values are integer Hz. Short channel and group names are printable ASCII restricted to 16 characters for the stock display. The Russian purpose text stays in the UTF-8 master and manifest. This is a listening reference. An allocation, activity report or directory listing grants no permission to transmit. SATCOM here is limited to publicly documented, receivable amateur services. Unsupported modes, commercial satellite data, HF, L-band, 23 cm and military services are outside this catalog.

## Optional Icom memory CSV

```sh
python3 tools/id52_frequency_packs.py build --region RU-MOW --region RU-MOS --icom-csv --first-group 70 --out work/icom
```

**Ordinary memory CSV cannot enforce receive-only operation.** The binary is the interface for the future independent RX source. CSV is an optional interchange route. Check the destination in CS-52 against a backup first. Existing slots may be replaced. No import is automated. The file contains no user-derived settings, repeater uplinks or routing. Duplex and tones are off. Inactive compatibility fields use defaults. An unused Canceller Frequency field is empty.

- [Icom specifications](https://www.icomjapan.com/lineup/products/ID-52A/) and [advanced manual](https://www.icomjapan.com/support/manual/3412/), chapters 9 and 12. Regular memory supports 1,000 channels total, groups and slots 00–99. Group number is first-group + code − 1. Selected groups keep their numbers even if others are omitted. Gaps are expected.
- Comma separator, decimal point, six fractional MHz digits, ASCII, CRLF, 21 fields in native order. Confirmed using official 1.27 DAT SHA-256 `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce`. In decoded component 1 read 21 consecutive 8-byte descriptors at file offset `0x516B8`. Each begins with a big-endian string VA (subtract `0xFFE00000`), then length and zero-based ordinal. The associated token pool includes `FM-N`, `DV` and `6.25kHz`. Hardware/CS-52 import and re-export are still required to qualify the inactive defaults and locale handling.
- Exact duplicates collapse. Different names or purposes within a single region/group/Hz/mode key require review. Cross-group matches share one tuning and retain every source as a manifest alias. The binary uses a group mask. CSV has one group per memory, so the lowest selected code owns that slot. Use `--group uhf` for a dedicated UHF CSV.
- Pack v1 admits a conservative subset of FM, FM-N, DV and 25 kHz civil AM. A-only includes civil air and river. The nominal receiver windows are A 108–174 and 225–479 MHz, B 137–174 and 375–479 MHz. Broadcast presets are separate. No rounding of an unsupported frequency is permitted. Step labels describe available tuning increments. PMR carrier centers use the 6.25 kHz grid.

## Review and update

Download the current public files into a private work directory when updating. Audit is read-only and compares the selected published records with their latest snapshots. New candidates require human review. Review the other plan links and directory dates manually.

```sh
curl -fL 'https://davidmegginson.github.io/ourairports-data/airport-frequencies.csv' -o work/air.csv
curl -fL 'https://tracker.dstar.su/api/essence.php?mark=1&format=ircddb-net-v2&band=CB' -o work/dstar.xml
python3 tools/id52_frequency_packs.py audit --airports work/air.csv --dstar work/dstar.xml
```

A missing/changed airport ID, service, center or missing active duplex match returns status 1. Invalid input returns status 2. For the initial review, both files matched all curated entries. Their SHA-256 values were `c6215954b9bcf1a05f9ae0ad47f1323beaf39f5654ddf676d0fbb5953ad822a4` and `7b018ee44703a10690432c47f54abcc979482b869d5fd01d5a6eb5165b1515cd`.

A change file is a JSON object with optional `remove` and `add` arrays of complete channel objects, plus `sources`, `regions` and `groups` dictionaries using the master schema. Copy the full old row into `remove` and its corrected version into `add`. Include the reviewed source metadata and date. The tool rejects stale removals, reassigned group/region codes and duplicate rows. New regions use a stable, unused code. Keep the candidate separate until the diff has been reviewed.

```sh
python3 tools/id52_frequency_packs.py update work/changes.json --out work/ru-next.json
python3 tools/id52_frequency_packs.py --catalog work/ru-next.json validate
git diff --no-index frequency-packs/ru.json work/ru-next.json
python3 -m unittest discover -s tests -p test_frequency_packs.py -v
```

## I52F v1 and firmware handoff

The reference implementation is [frequency_packs.py](../src/id52mod/frequency_packs.py). All integers are unsigned big-endian. Fixed offsets permit indexed reads without heap allocation.

| Byte range | Contents |
|---|---|
| 0–11 | `>4sBBHI` magic I52F, version 1, stride 11, record count u16, pool length u32 (v1 limit 65,535) |
| 12 onward | N × `>IHBBBH` Hz u32, group mask u16 (bit code−1), region u8, mode u8 (0 FM, 1 FM-N, 2 AM, 3 DV), flags u8, pool-relative name offset u16 |
| After records | Shared ASCII pool, NUL-terminated strings up to 16 bytes excluding terminator |
| Final 4 bytes | CRC-32 as in zlib over all preceding bytes. Detects corruption only. |

Flags bit 0 is mandatory RX-only. Bit 1 is mandatory for A-only ranges. All other bits are zero. Version 1 has 16 group bits and up to 255 region codes. Treat the master codebook as append-only. A new interpretation requires a version bump. Never trust a record until the size, CRC, codes, band, mode, flags and name bounds have passed validation. A valid checksum alone conveys no trust.

### Beta 8.1 firmware integration (Top-Level App + Native Stock MR Loader & Optional Preload — offline verified; hardware test pending)

1. **Embedded `I52F v1` catalog (`src/id52mod/beta7_packs.py`):** Beta 8.1 (`52E12781.dat`, Bank `1.95`/`3.46`) embeds the compiled RU + RU-MOW + RU-MOS pack (**154 unique records, `2,855 B`** at `0xFFFC7548`, SHA-256 `e7fc3b581fa4c98cc35bccff4cc7805b0ac95ef10d321a118c5a159eb5b179a5`) in `.rodata` with full runtime IEEE CRC-32 (`0xEDB88320`) and per-record validation (`fn_b7_pack_validate`).
2. **Top-level Main Menu → `Freq Packs` / `Частоты` (Slot 11, Subpage 13):**
   - **Stage 0:** Select Region (`RU`, `+MOW`, `+MOS`, `ALL RU`), run manual idempotent **`Load to MR (00..10)` / `Загрузить в MR`** (Row 1), or enter any of 11 groups (`ALL` + `LPD 433`..`D-STAR`) with live band-filtered counts.
   - **Stage 1 (Live RX Listening & Fast Channel Switching):** Immediately tunes the selected pack channel on the active VFO via verified stock receive APIs (`0xFFE98B90` + `0xFFE98E98` + `0xFFEB31A6` + `0xFFF05D74`, double-gated by stock `0xFFE6D673` band range & `0xFFEB1D0E` Band B AM/WFM checks). Turn **`DIAL`** or press **`UP`/`DOWN`** for 1-step live channel switching; press **`LEFT`/`RIGHT`** to jump across non-empty groups; press **`[ENT]`** to toggle **Hands-Free Pack Group Scan**; press **`[CLR]`** to restore the original `(opmode, freq_hz, mod_mode)` cleanly.
3. **Native Stock MR Loader & Optional First-Boot Preload (`Groups 00..10`):**
   - Uses Ghidra-verified stock `1.27` MR APIs (`0xFFE9D02C` write new, `0xFFE9BA58` freq cache, `0xFFE9BB29` mode cache, `0xFFE9EDC2` group name, `0xFFE9C717` count sync), paced at **4 channels per 4 Hz tick** (~10 s total, zero UI freeze / WDT risk) so all 154 channels live natively in stock `[V/M]` Memory groups `00: LPD 433` .. `10: D-STAR` with full stock dial surfing and **Memory Scope + Waterfall**.
   - **OFF by default for safety:** Standard Web BYOF and CLI builds set `preload_packs_mr = 0` (`0` automatic MR writes). Users with empty memories can opt in via the **Web Builder checkbox** or CLI `tools/id52_release.py apply ... --preload-packs-mr` (verified via `.id52patch` `optional_features.preload_packs_mr`); even when enabled, first-boot preload runs **only if MR groups `00..10` are completely empty**, skips duplicate frequencies, preserves custom non-blank group names, and is 100% bypassed in Boot `[SQL]` Safe Mode.
4. **Stock RF/TX/PTT safeguards preserved:** Zero RF, TX, PTT (`0xFFEAFBA6`), calibration, or transmit-limit code is modified. Stock hardware TX band limits and stock `SET -> Function -> PTT Lock` remain 100% intact.
5. **Offline vs. hardware status:** Runtime CRC/record validation, Band B `A_ONLY` exclusion, live RX tuning, paced MR preload/manual idempotency/non-empty guard/Safe Mode (`tests/test_native_beta4.py`), Python & browser JS optional BYOF parity (`tests/test_release_pipeline.py`), Ghidra `46/46 hooks / 0 bad bytes / text=30,420 B`, and upgrade/rollback simulations are verified offline. Physical on-device testing of Beta 8.1 (`52E12781.dat`, default OFF `4c137f4c…` / owner preload ON `4d636835…`) remains pending.
