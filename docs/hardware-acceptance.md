# UI-07 — Hardware Acceptance Gate & Recovery Plan

> **Current Status:** **EXPERIMENTAL LOCAL UI-ONLY BETA ENABLED (OWNER RISK).**  
> Source, tests, documentation, and derived manifests live in Git; official firmware and locally built beta `.dat` images stay strictly in ignored `work/` (never committed to Git or PRs). Flashing modified firmware onto a physical transceiver is solely at the hardware owner's risk after reviewing Section 1 below.

---

## 1. Hard risk disclosure & vendor recovery reality

Before any physical original **Icom ID-52A / ID-52E** (not ID-52 PLUS) is tested with modified UI resources, the owner must acknowledge the verified firmware update and boot-block architecture documented in [firmware-update.md](reverse-engineering/firmware-update.md) and [update-recovery.md](reverse-engineering/update-recovery.md):

1. **No owner-accessible SD/USB rescue bootloader:** Headless disassembly of the resident 8 KiB boot block (`0xffffe000`–`0xffffffff` across official 1.25, 1.26, and 1.27) confirms that the Main CPU boot block performs only normal application jump (`0xffffe2ed -> 0xffe00430`) and power-loss resume of an interrupted staging-bank commit (`0xffc00000 -> 0xffe00000`). There is **no** hidden key-combination SD/USB firmware recovery loader in `0xffffe000`–`0xffffffff`.
2. **Official vendor repair route:** The original ID-52A/E Advanced Manual (printed page **16-4**, PDF page **252**) states that a power interruption or corrupted update renders the transceiver inoperable and requires **out-of-warranty Icom distributor service repair**.
3. **Update integrity boundary:** On the Main CPU update path, `52E127.dat` uses per-component unkeyed MD5 checks (`0xffe72cbe`/`0xffe72ce1`/`0xffe72d59`) and static header/trailer constants (`38 67` at `0xffe034b4`) rather than a public-key signature on `component1`/`component4`. This increases responsibility on the owner: a malformed patch or interrupted flash will not be caught by a recovery menu after boot.
4. **Scope guarantee of ID52Mod UI beta builds (`tools/id52_pack_beta.py`):**
   - `component2.bin` (Sub CPU ARM Cortex-M0+ STM32L0xx) and `component3.bin` (TI TMS320C55x DSP) are preserved **verbatim** as stock stored blocks and skipped during flashing (`dirty[1] = 0`, `dirty[2] = 0`).
   - All executable code in `component1.bin`, RF/TX limits, calibration (`Adj:`), diode-matrix handling (`Mat:`), squelch/audio DSP, EEPROM/ICF compatibility strings (`0xffe033f4`, `0xffe53291`, `0xffe53d3e`), minimum-version floor (`0xffe00009` = `"3.31    "`), edition tag (`0xffe00012` = `"CTCSS AGC\0"`), and the entire resident 8 KiB boot block (`0xffffe000`–`0xffffffff`) are **byte-for-byte untouched**.
   - The **only** bytes modified outside the `1,117` verified UI spans are the coordinated Bank-0 and Bank-1 version-marker locations required so the stock updater flashes both Bank 0 (native images `0–37` and Frequency Font 2) and Bank 1 (native images `38–841`, Fonts `0–7`, and remaining frequency glyphs) without triggering a post-boot version warning or display blanking:
     - **Bank 0 (`1.80` → `1.81`):** DAT header Field 4 (`0x1c..0x23`), `component4.bin` Bank-0 marker (`0x01fff0..0x01ffff`), `component1.bin` `post_boot_version_audit` marker (`0x054460..0x05446f`), and `component1.bin` `0xfff2b921` display-renderer marker (`0x05b5e8..0x05b5f7`). Because `dirty[3] = 1`, `verify_dat_md5s` (`0xffeacc3f`) also pre-verifies Component 4's full MD5 **before** starting any flash erase.
     - **Bank 1 (`3.31` → `3.32`):** DAT header Field 5 (`0x24..0x2b`), `component4.bin` Bank-1 marker (`0xeffff0..0xefffff`), and `component1.bin` `post_boot_version_audit` marker (`0x05444f..0x05445e`).

---

## 1.5 Beta Hardware Readiness & Local Build Verification

All offline readiness prerequisites are implemented and verified:

1. **Owner authorization ([AGENTS.md](../AGENTS.md)):** Experimental local UI-only beta `.dat` packing in ignored `work/` is explicitly enabled.
2. **Verified DAT container repacker (`src/id52mod/container.py`):** `pack()` implements deterministic Okumura LZSS compression (with conservative 4078-byte window bound and `0xFF` first-flag anchor), header-sum Autokey feedback matching Main CPU disassembly, per-component MD5, `38 67` trailer, verbatim stored-block reuse for unchanged components 2 & 3, and automatic `unpack()` round-trip self-verification. Verbatim repacking of official `52E127.dat` matches byte-for-byte.
3. **Coordinated Bank-0/Bank-1 markers & radio-exact updater/rollback simulation (`src/id52mod/beta_firmware.py`):** `build_beta_dat()` enforces strict spatial bounds (all `component4.bin` UI edits inside Bank 0 `0x000000`–`0x01fff0` and Bank 1 `0x020000`–`0xeffff0`, zero boot-block/header/RF changes), then runs a radio-exact simulation of **both**:
   - **Forward install** (`52E127.dat` → beta `.dat`): confirms `dirty == [1, 0, 0, 1, 1, 0, 0]`, `bank_dirty_mask == 0x0c` (Banks 0 & 1 only), `preflash_md5_checked_components == [1, 4]`, `0` boot-block bytes modified, exact chunked LZSS/Autokey/MD5 verification, and `post_boot_version_audit` + `0xfff2b921` display Bank-0 check = `0` mismatches.
   - **Stock rollback** (beta `.dat` → unmodified `52E127.dat`): confirms `check_min_version` passes (`"4.01    " >= "3.31    "`), `dirty == [1, 0, 0, 1, 1, 0, 0]`, Banks 0 & 1 restore every modified sector, final flash state matches stock `52E127.dat` **bit-for-bit**, and `post_boot_version_audit` + `0xfff2b921` display check = `0` mismatches.

### Local build command (output stays in ignored `work/beta/`)

```sh
python3 tools/id52_pack_beta.py work/input/52E127.dat work/beta/52E127B1.dat \
  --font work/assets/Inter-SemiBold.otf \
  --profile current \
  --bank0-version 1.81 \
  --bank1-version 3.32 \
  --accept-hardware-risk

# Independently verify round-trip unpack of the generated beta DAT:
python3 tools/id52_unpack.py work/beta/52E127B1.dat work/beta/unpacked_check
```

---

## 2. Mandatory entry criteria (before flashing hardware)

Every item below must pass before inserting the microSD card into a physical transceiver:

- [ ] **Model match:** Confirm the physical radio is an **original ID-52A or ID-52E** (not ID-52A PLUS / ID-52E PLUS), currently running verified stock firmware **1.26** or **1.27**.
- [ ] **Offline UI-06 & simulation sign-off:** `tools/id52_pack_beta.py` completes with `ui_regression_passed: true` (`9/9` UI-06 checks), `forward_post_boot_audit_passed: true`, `rollback_restored_stock_exact: true`, and `boot_block_untouched: true` in the `.audit.json` report.
- [ ] **Independent unpack check:** `python3 tools/id52_unpack.py <beta.dat> <outdir>` succeeds cleanly with `trailer_hex: "3867"`, `autokey_roundtrip: true`, `lzss_consumed_all_bytes: true`, and byte-identical `component2.bin` / `component3.bin`.
- [ ] **Complete owner backup:** Save all radio settings, memories, repeater lists, and callsigns to a known-good microSD card (`SET -> SD Card -> Save Setting`) and copy the backup off-card per [backup-restore.md](backup-restore.md).
- [ ] **Stock rollback media ready:** Keep an unmodified official Icom `52E127.dat` (verified SHA-256 `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce`, or `52E126.dat` for 1.26) in the microSD `/ID-52/` folder ready for immediate rollback if any defect appears.
- [ ] **Uninterrupted power:** Use a freshly charged battery **plus** regulated external DC power (do not rely on a low battery or loose USB cable).

---

## 2.5 Installation Procedure

1. **Back up everything first:** Format/verify a reliable microSD card inside the radio, run `MENU -> SET -> SD Card -> Save Setting`, and copy the entire `ID-52/` folder (`.icf` backup + logs) to your PC per [backup-restore.md](backup-restore.md). Record current versions from `MENU -> SET -> Others -> Information -> Version`.
2. **Stage BOTH official stock and verified beta `.dat` files:** Copy the unmodified official `52E127.dat` (verified SHA-256 `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce`) AND the verified beta `.dat` (8.3-safe filename, e.g., `52E127B1.dat`) into `/ID-52/` on the microSD card.
   - Verify on PC that the file copied onto the microSD card matches the exact SHA-256 reported by `tools/id52_pack_beta.py` (safely eject the card afterwards).
3. **Connect dual power:** Attach a fully charged BP-272 battery **and** regulated external DC power (`10.0–16.0 V DC` via DC jack). Remove any active TX microphone/PTT trigger.
4. **Flash via stock updater:**
   - Open `MENU -> SET -> SD Card -> Firmware Update`.
   - Read precautions -> select `[YES]`.
   - When prompted to save settings backup -> select `[YES]`.
   - Select `52E127B1.dat` -> confirm `[YES]`.
   - **Do NOT touch power, battery, DC plug, or microSD card** while the radio verifies MD5, stages Main CPU, programs changed ExtROM Bank-1 sectors, commits Main CPU, and reboots automatically (typically 1–3 minutes).
5. **Run Phases A–E below** in order (receive-only first, then 50 Ω dummy load for Phase E TX checks).

---

## 3. Owner-approved hardware validation plan

Execute tests in strict order on a **50 Ω dummy load** (for any TX check) or receive-only first. Stop and roll back to stock official firmware immediately upon any unexpected reboot, display corruption, or freeze.

### Phase A — Boot, stability & theme banks
1. **Cold boot & splash:** Power on normally; verify clean startup with no hangs, flickering, or watchdog resets. Power-cycle 3 times.
2. **Daylight / Teal (`White`):** Open `SET -> Display -> Background Color -> White`. Inspect viewing angles, backlight levels `1–4`, and contrast steps.
3. **Night / Amber (`Black`):** Switch to `Background Color -> Black`. Confirm crisp amber/obsidian legibility in dark conditions with no color-key bleed (`0xf81f`, `0x0000`, `0xffff` artifacts) or haloing.

### Phase B — Operating screens (all 10 UI-06 states)
Verify zero clipping, clean Inter digit baselines, and legible icons across both themes:
1. **Single VFO:** Main frequency (`145.500` / `433.500`), S-meter active/idle bars, `MAIN`/`VFO` chips, bottom clock.
2. **Dual Watch (A MAIN & B MAIN):** Active Band A (`Y=184` divider) + active Band B (`Y=119` divider, `TSQL` indicator), compact mode chip, band-switch (`MAIN/BAND`) transitions.
3. **Memory (MR):** Channel name (stock Font 0, Ramp 1), channel number, `D-` / `D+` duplex & `TSQL` indicators, `MR` chip.
4. **D-STAR / DR:** `TO` & `FROM` frames, all 5 `TO` icon variants (idle & selected), Font 0 names, Font 4 `CQCQCQ`, Font 1 `439.200`, Font 3 callsign.
5. **Band Scope (31-bin, 41-bin & No-Waterfall):** 31-bin and 41-bin bars, 40-row waterfall heat palette (dark/light bank match), live vertical sweep cursor (`scope.sweep`), 4-edge focus border (`scope.border`), `[F]`/`[S]` badges, UP/LEFT/RIGHT color-keyed tuning arrows, edge frequency labels.
6. **Active Scan:** Blinking decimal point during sweep, `SKIP`/`PSKIP` (Ramp 2), `ATT`, `A⚡`, S-meter `MUTE` badge.
7. **Alert / Status states:** Low-battery red icon (`#9e1f19` Day / `#e85444` Night), GPS searching/receive/fix icons, Bluetooth, SD idle/mounted, VOX/USB-COM, and active voice recording red dot (`rec-small` at `(302, 26)`).

### Phase C — Menus, Russian display branch & speech isolation
1. **3×3 Main Menu:** Navigate all 10 Phosphor Duotone tiles across both themes; verify 1 px normal / 2 px selected card borders and centered English & Russian labels.
2. **English display branch:** Confirm stock English menus and settings remain completely intact (`Display Language = English`).
3. **Russian partial display branch:** Set `System Language = Japanese` and `Display Language = Japanese`. Verify all 97 patched Russian titles across `SET` (confirming matching list row & header pairs including `Спектр` and `Позыв.`), Quick Menu (`TX реч.`, `Все SKIP+`/`Все SKIP-`, `Play папка`/`Play файлы`), Scan, DR, Display, Sounds, Time, SD Card, Bluetooth, Recording, and Band Scope render cleanly without clipping or missing glyphs.
4. **Speech isolation:** Trigger voice announcements (`SPEECH`) and confirm `SPEECH Language` remains untouched and functional.

### Phase D — Controls, recordings & settings persistence
1. **Physical controls:** Verify every key and encoder: `DIAL`, `MAIN/BAND`, `QUICK`, `MENU`, `BACK`, `V/M`, `CALL/DR`, `SCAN`, `SCOPE`, `LOCK`, volume, squelch, softkeys (`QUICK`/`PTT`/`ENT`).
2. **Voice recording & playback:** Start, pause, stop, and play back a microSD QSO recording; confirm `rec-small`, transport icons (`408–411`), and speaker `ON`/`MUTE` icons render cleanly and WAV files play back normally on PC.
3. **Settings persistence:** Change theme, backlight, and language; power off for 30 seconds; power on and verify all settings persist. Test `SD Card -> Save Setting` and `Load Setting` round-trip.

### Phase E — Untouched normal RF & radio operation
Confirm zero regression on untouched subsystems (components 2 & 3 and all RF/DSP code are unmodified):
1. **Receive:** FM/NFM, AM airband, WFM broadcast (`FM RADIO` / `FM РАДИО` header), and D-STAR DV reception across VHF/UHF.
2. **Transmit (into 50 Ω dummy load):** FM & DV PTT key-up, power levels (`SLO`/`LOW1`/`LOW2`/`MID`/`HIGH`), audio modulation, and TX timer/safety behavior.
3. **Peripherals:** GPS cold/warm fix and logging, microSD read/write, Bluetooth audio/data, and USB serial/CI-V communication.

---

## 4. Abort & rollback procedure

If **any** check in Phases A–E shows visual corruption, clipped critical status, unexpected reboot, or erratic behavior:

1. **Do not** attempt repeated power cycles during an update or write operations.
2. Insert the prepared microSD card containing the unmodified official Icom `52E127.dat` (or `52E126.dat`).
3. **Note on rolling back Bank 1 (`component4.bin`):** If a beta build bumped header Field 5 above `"3.31    "` (e.g., to `"3.32    "` to force Bank 1 flashing), verify that official `52E127.dat` (`Field 5 = "3.31    "`) is **not** rejected by `check_min_version` (`0xffeacbd3`, which requires `incoming[0x24..0x2b] >= installed[0x09..0x10]` — keep `comp1[0x09..0x10]` at `"3.31    "` or verify downgrade eligibility offline before ever testing a bumped Field 5!).
4. Run the standard `MENU -> SET -> SD Card -> Firmware Update` procedure on full battery + external DC power to restore 100% factory firmware.
5. Reload the owner's saved `.icf` settings backup (`SET -> SD Card -> Load Setting`) and log the observed failure mode (exact screen, theme, language, and firmware release) in `docs/RESEARCH_LOG.md` before any further attempt.
