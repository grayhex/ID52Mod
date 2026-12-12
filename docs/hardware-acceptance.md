# UI-07 — Hardware Acceptance Gate & Recovery Plan

> **Current Status:** **EXPERIMENTAL LOCAL BETA 8.1 (`52E12781.dat`, Bank `1.95`/`3.46`, 1.27 UI + 46 SAFE-MODE-GATED NATIVE RX HOOKS — OWNER HARDWARE QUALIFICATION PENDING).**  
> Source, tests, documentation, and derived manifests live in Git; official firmware and locally built beta `.dat` images stay strictly in ignored `work/` (never committed to Git or PRs). Flashing modified firmware onto a physical transceiver is solely at the hardware owner's risk after reviewing Section 1 below. UI-only builds (`tools/id52_pack_beta.py` without `--native-beta4`) remain compatible with both `1.26` and `1.27`.

---

## 1. Hard risk disclosure & vendor recovery reality

Before any physical original **Icom ID-52A / ID-52E** (not ID-52 PLUS) is tested with modified UI resources, the owner must acknowledge the verified firmware update and boot-block architecture documented in [firmware-update.md](reverse-engineering/firmware-update.md) and [update-recovery.md](reverse-engineering/update-recovery.md):

1. **No owner-accessible SD/USB rescue bootloader:** Headless disassembly of the resident 8 KiB boot block (`0xffffe000`–`0xffffffff` across official 1.25, 1.26, and 1.27) confirms that the Main CPU boot block performs only normal application jump (`0xffffe2ed -> 0xffe00430`) and power-loss resume of an interrupted staging-bank commit (`0xffc00000 -> 0xffe00000`). There is **no** hidden key-combination SD/USB firmware recovery loader in `0xffffe000`–`0xffffffff`.
2. **Official vendor repair route:** The original ID-52A/E Advanced Manual (printed page **16-4**, PDF page **252**) states that a power interruption or corrupted update renders the transceiver inoperable and requires **out-of-warranty Icom distributor service repair**.
3. **Update integrity boundary:** On the Main CPU update path, `52E127.dat` uses per-component unkeyed MD5 checks (`0xffe72cbe`/`0xffe72ce1`/`0xffe72d59`) and static header/trailer constants (`38 67` at `0xffe034b4`) rather than a public-key signature on `component1`/`component4`. This increases responsibility on the owner: a malformed patch or interrupted flash will not be caught by a recovery menu after boot.
4. **Scope guarantee of ID52Mod beta builds (`tools/id52_pack_beta.py`):**
   - `component2.bin` (Sub CPU ARM Cortex-M0+ STM32L0xx) and `component3.bin` (TI TMS320C55x DSP) are preserved **verbatim** as stock stored blocks and skipped during flashing (`dirty[1] = 0`, `dirty[2] = 0`).
   - All RF/TX limits, calibration (`Adj:`), diode-matrix handling (`Mat:`), squelch/audio DSP, EEPROM/ICF compatibility strings (`0xffe033f4`, `0xffe53291`, `0xffe53d3e`), minimum-version floor (`0xffe00009` = `"3.31    "`), edition tag (`0xffe00012` = `"CTCSS AGC\0"`), and the entire resident 8 KiB boot block (`0xffffe000`–`0xffffffff`) are **byte-for-byte untouched**.
   - **UI-only builds (default, `1.26` and `1.27`):** `0` executable code changes; only the verified UI spans (`3,678` edits including Theme 0 Ramp 33 for Daylight Band Scope edge labels, the isolated 48-byte `English / Russian` option table at `0x18fe00`, the `34.2 KiB` relocated Russian UI string pool at `0x190000`, and Opening Picture `img 414`) plus coordinated Bank-0/Bank-1 version markers are modified.
   - **Native Beta 4 builds (`--native-beta4`, strictly `1.27` only):** adds 15 verified non-RF/non-TX UI/system hook sites (`BSR.A`/`BRA.A` into `900 bytes` of RXv2 `.text` at `0xFFFA0000` + `244,772 bytes` of `.rodata` / Tile 11 / PackBits-16 RLE stub screens at `0xFFFA1000..0xFFFDCC23`), gated by the **Boot `[BACK]` Safe Mode kill-switch** (`0x0005F004`) so pressing/holding `[BACK]` at power-on bypasses 100% of custom native hooks back to pure stock code. See [native-beta4-foundation.md](reverse-engineering/native-beta4-foundation.md).
   - **Bank-0 & Bank-1 version markers:**
     - **Bank 0 (`1.80` → `1.81` Beta 1, `1.82` Beta 2, `1.83` Beta 3, `1.84` Beta 4):** DAT header Field 4 (`0x1c..0x23`), `component4.bin` Bank-0 marker (`0x01fff0..0x01ffff`), `component1.bin` `post_boot_version_audit` marker (`0x054460..0x05446f`), and `component1.bin` `0xfff2b921` display-renderer marker (`0x05b5e8..0x05b5f7`).
     - **Bank 1 (`3.31` → `3.32` Beta 1, `3.33` Beta 2, `3.34` Beta 3, `3.35` Beta 4):** DAT header Field 5 (`0x24..0x2b`), `component4.bin` Bank-1 marker (`0xeffff0..0xefffff`), and `component1.bin` `post_boot_version_audit` marker (`0x05444f..0x05445e`).
   - **Essentials QOL (#29–#34) scope note:** Battery Pro, Quick Menu Pro, S-Meter Pro, Instant Replay Lite, Custom Keys, and Radio Profiles remain offline prototypes pending Beta 4 native foundation hardware acceptance. See [docs/essentials-status.md](essentials-status.md).

---

## 1.5 Beta Hardware Readiness & Local Build Verification

All offline readiness prerequisites are implemented and verified:

1. **Owner authorization ([AGENTS.md](../AGENTS.md)):** Experimental local UI-only beta `.dat` packing in ignored `work/` is explicitly enabled.
2. **Verified DAT container repacker (`src/id52mod/container.py`):** `pack()` implements deterministic Okumura LZSS compression (with conservative 4078-byte window bound and `0xFF` first-flag anchor), header-sum Autokey feedback matching Main CPU disassembly, per-component MD5, `38 67` trailer, verbatim stored-block reuse for unchanged components 2 & 3, and automatic `unpack()` round-trip self-verification. Verbatim repacking of official `52E127.dat` matches byte-for-byte.
3. **Coordinated Bank-0/Bank-1 markers & radio-exact updater/rollback simulation (`src/id52mod/beta_firmware.py`):** `build_beta_dat()` enforces strict spatial bounds (all `component4.bin` UI edits inside Bank 0 `0x000000`–`0x01fff0` and Bank 1 `0x020000`–`0xeffff0`, zero boot-block/header/RF changes), then runs a radio-exact simulation of **both**:
   - **Forward install** (`52E127.dat` → beta `.dat`): confirms `dirty == [1, 0, 0, 1, 1, 0, 0]`, `bank_dirty_mask == 0x0c` (Banks 0 & 1 only), `preflash_md5_checked_components == [1, 4]`, `0` boot-block bytes modified, exact chunked LZSS/Autokey/MD5 verification, and `post_boot_version_audit` + `0xfff2b921` display Bank-0 check = `0` mismatches.
   - **Stock rollback** (beta `.dat` → unmodified `52E127.dat`): confirms `check_min_version` passes (`"4.01    " >= "3.31    "`), `dirty == [1, 0, 0, 1, 1, 0, 0]`, Banks 0 & 1 restore every modified sector, final flash state matches stock `52E127.dat` **bit-for-bit**, and `post_boot_version_audit` + `0xfff2b921` display check = `0` mismatches.

### Local build command (output stays in ignored `work/beta/`)

Beta 4 (`52E127B4.dat`) bumps Bank 0 to `1.84` and Bank 1 to `3.35` so it upgrades cleanly over **stock `1.27` (`1.80`/`3.31`), Beta 1 (`1.81`/`3.32`), Beta 2 (`1.82`/`3.33`), or Beta 3 (`1.83`/`3.34`)** in a single flash while keeping direct bit-for-bit rollback to unmodified stock `52E127.dat`:

```sh
python3 tools/id52_pack_beta.py work/input/52E127.dat work/beta/52E127B4.dat \
  --font work/assets/Inter-SemiBold.otf \
  --profile current \
  --bank0-version 1.84 \
  --bank1-version 3.35 \
  --beta-label "beta 4" \
  --native-beta4 \
  --accept-hardware-risk

# Independently verify round-trip unpack of the generated beta DAT:
python3 tools/id52_unpack.py work/beta/52E127B4.dat work/beta/unpacked_b4
```

### Observed hardware test log

| Build | Date | Bank 0 / Bank 1 | Observed hardware status | Notes |
|---|---|---|---|---|
| **Beta 1** (`52E127B1.dat`) | 2026-12-06 | `1.81` / `3.32` | **Booted on physical ID-52**; UI-07 acceptance failed with defects logged in [Issue #48](https://github.com/grayhex/ID52Mod/issues/48) | First on-device boot confirmed; exposed half-height selected row stripe, stock cyan/blue selected icon boxes & text ramps, and confusing `Japanese`-labeled two-step language switch. |
| **Beta 2** (`52E127B2.dat`) | 2026-12-06 | `1.82` / `3.33` | **Booted on physical ID-52; Russian switching confirmed** | Confirmed `English / Russian` selector & selected rows; prompted [Issue #50](https://github.com/grayhex/ID52Mod/issues/50) for full menu translation, updated mockups, and splash version banner. |
| **Beta 3** (`52E127B3.dat`) | 2026-12-07 | `1.83` / `3.34` | **ACCEPTED on physical ID-52A/E by owner** (`SHA-256 f9de9626...`) | Confirmed 10 redesigned Main Menu icons, operating screen, splash banner (`1.27 mod by grayhex beta 3`), and complete 1,305-string Russian UI. Owner logged two visual polish requests (smaller Russian Settings font & light Daylight Band Scope backdrop). |
| **Beta 4** (`52E127B4.dat`) | 2026-12-07 | `1.84` / `3.35` | **Boot & native RX execution confirmed on physical ID-52A/E** | Confirmed native RXv2 execution; refined `[SQL]` Safe Mode, FM Radio, and Russian fonts in Beta 4.5 / 4.9. |
| **Beta 5 Final** (`52E12750.dat`) | 2026-12-07 | `1.89` / `3.40` | **Hardware tested on physical ID-52E** (`SHA-256 353fbbc4…`) | Confirmed Main Menu List, Essentials (Battery Pro, S-Meter Pro, Radio Profiles), and Retro FM Radio Mode (`0xFFF1CD23`). |
| **Beta 6.5** (`52E12765.dat`) | 2026-12-07 | `1.91` / `3.42` | **Hardware tested on physical ID-52A/E (pinned reference `SHA-256 3fc8a555c019ed6200de1aaafd9f13ede18cfd96619d37a0a2eed8ad646e8793`)** | Confirmed real Scanner Pro start/stop/range/Hold/Resume, big live freq digits, #61 Sub Band Mute fix, #63 D-STAR `ON (GW)` & Fast RX Pic, 13-item Main Menu, compact Font 0 submenus, and zero-Kanji `0xD3` Quick Save. |
| **Beta 7** (`52E12770.dat`) | 2026-12-08 | `1.92` / `3.43` | **Owner tested Beta 7.1; DIAL/VOL defects logged** (`docs/operator-ux.md`) | Unified Sweep Coordinator (`0xFFEB59A0` + `0x0003D738`), SC-06 + `#62` MR/DR Memory Scope & Waterfall, SC-03 Smart Scan Quick Groups, UX-05..07, SC-05 Voice Player shortcut. |
| **Beta 7.2** (`52E12772.dat`) | 2026-12-12 | `1.93` / `3.44` | **Hardware confirmed working by owner on physical ID-52A/E** (`SHA-256 8222484b…`) | Fixed physical VOL (`0xFFE8BBA2` + Hook #45 `0xFFEB33AC`) & unified hardware tick (`[0x0004BA19]` + Hook #46 `0xFFE8A510`), dual-band DIAL filter, separate `SWP` cue, RF Log `NEW`/`TOP`, and Frequency Packs browse. |
| **Beta 8.0** (`52E12780.dat`) | 2026-12-12 | `1.94` / `3.45` | **Owner flashed & logged 3 UX findings** (`SHA-256 e8edcd3d…`) | Confirmed boot; owner reported buried Scanner Pro rows, missing native MR frequency packs, and truncated/garbled glyphs in empty stock Memory CH folders — all addressed in Beta 8.1. |
| **Beta 8.1** (`52E12781.dat`) | 2026-12-12 | `1.95` / `3.46` | **Offline verified ONLY (`218/218` unit tests, Ghidra 11.3.2 `46/46 hooks / 0 bad bytes / text=30,420 B`, JS BYOF bit-exact OFF & ON, `1.94/3.45 -> 1.95/3.46` & stock `1.27` rollback sim; default OFF SHA-256 `4c137f4c…`, owner preload ON SHA-256 `4d636835…`); NOT YET FLASHED OR TESTED ON PHYSICAL HARDWARE** | 18-item Main Menu promoting all new apps to top-level items (ID52Mod always last) + 8-row Scanner Pro; native stock MR Frequency Packs loader (154 ch across groups `00..10`, paced 4 ch/tick, empty-only auto-preload toggleable via web/CLI `preload_packs_mr` OFF by default + manual idempotent `Load to MR`); fixes all 16-byte split Shift-JIS Memory folder glyphs; RLE4 upgrade yields `157.6 KiB` free Flash. |

---

## 2. Mandatory entry criteria (before flashing hardware)

Every item below must pass before inserting the microSD card into a physical transceiver:

- [ ] **Model match:** Confirm the physical radio is an **original ID-52A or ID-52E** (not ID-52A PLUS / ID-52E PLUS), currently running verified stock firmware **1.26** or **1.27**.
- [ ] **Offline UI-06 & simulation sign-off:** `tools/id52_pack_beta.py` completes with `ui_regression_passed: true` (`10/10` UI-06 checks, including `selected_row_coherence`), `forward_post_boot_audit_passed: true`, `rollback_restored_stock_exact: true`, and `boot_block_untouched: true` in the `.audit.json` report.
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

### Phase C — Menus, selected list rows, Russian display branch & speech isolation
1. **Selected list rows (both themes):** Open `MENU -> SET` and `SET -> Display` in both **White** (Daylight / Teal) and **Black** (Night / Amber). Verify full-height smooth teal/amber selection highlight across the entire row (icon, text, and right chevron) with zero half-height split, zero residual stock cyan/royal-blue icon boxes, and crisp high-contrast text without cyan/blue halos.
2. **3×3 Main Menu:** Navigate all 10 Phosphor Duotone tiles across both themes; verify 1 px normal / 2 px selected card borders and centered English & Russian labels.
3. **English display branch:** Confirm stock English menus and settings remain completely intact (`Display Language = English`).
4. **Russian partial display branch (two-step native switch, no reboot required):**
   - Open `MENU -> SET -> Display -> System Language` and select **`Russian`** (this unlocks the `Display Language` item directly above it — stock firmware hides `Display Language` whenever `System Language == 0`).
   - Still inside `SET -> Display`, move up one row to `Display Language` and select **`Russian`** (`Русский` once active). The UI switches immediately without rebooting, and the setting persists across power cycles.
   - Verify all 97 patched Russian titles across `SET` (confirming matching list row & header pairs including `Спектр` and `Позыв.`), Quick Menu (`TX реч.`, `Все SKIP+`/`Все SKIP-`, `Play папка`/`Play файлы`), Scan, DR, Display, Sounds, Time, SD Card, Bluetooth, Recording, and Band Scope render cleanly without clipping or missing glyphs.
   - **Recovery back to English:** In `SET -> Экран` (`Display`), select `Язык` (`Display Language`) -> **`English`** (and optionally `Сис. яз` -> **`English`**). Both `English` choices remain in plain ASCII so you can always recover even if Cyrillic glyphs are unfamiliar.
5. **Speech isolation:** Open `SET -> SPEECH -> SPEECH Language` and confirm it still shows stock `English` / `Japanese` and spoken announcements remain completely untouched.

### Phase D — Controls, recordings & settings persistence
1. **Physical controls:** Verify every key and encoder: `DIAL`, `MAIN/BAND`, `QUICK`, `MENU`, `BACK`, `V/M`, `CALL/DR`, `SCAN`, `SCOPE`, `LOCK`, volume, squelch, softkeys (`QUICK`/`PTT`/`ENT`).
2. **Voice recording & playback:** Start, pause, stop, and play back a microSD QSO recording; confirm `rec-small`, transport icons (`408–411`), and speaker `ON`/`MUTE` icons render cleanly and WAV files play back normally on PC.
3. **Settings persistence:** Change theme, backlight, and language; power off for 30 seconds; power on and verify all settings persist. Test `SD Card -> Save Setting` and `Load Setting` round-trip.

### Phase E — Untouched normal RF & radio operation
Confirm zero regression on untouched subsystems (components 2 & 3 and all RF/DSP code are unmodified):
1. **Receive:** FM/NFM, AM airband, WFM broadcast (`FM RADIO` / `FM РАДИО` header), and D-STAR DV reception across VHF/UHF.
2. **Transmit (into 50 Ω dummy load):** FM & DV PTT key-up, power levels (`SLO`/`LOW1`/`LOW2`/`MID`/`HIGH`), audio modulation, and TX timer/safety behavior.
3. **Peripherals:** GPS cold/warm fix and logging, microSD read/write, Bluetooth audio/data, and USB serial/CI-V communication.

### Phase F — Beta 4 / 4.5 Native RX Foundation, `[SQL]` Safe Mode, Scope Fix, FM Radio UI & Russian Fonts (1.27 only)
*Note: Beta 4 (`52E127B4.dat`) cold boot and native `ID52Mod` / `Мод` RX execution were confirmed working on physical ID-52A/E hardware on 2026-12-07. Beta 4.5 (`52E12745.dat`, Bank `1.85`/`3.36`) addresses all Beta 4 hardware findings:*

1. **Normal boot & splash:** Power on normally (do NOT hold `[SQL]`); confirm splash reads `1.27 mod by grayhex beta 4.5`.
2. **Band Scope overlap fix & Daylight backdrop:** Switch to **White** (`Daylight / Teal`), enable **Dual Watch + No-Waterfall Band Scope** (and also test 31-bin/41-bin + Waterfall). Confirm the spectrum bars **no longer bleed through** edge frequencies (`434.093` / `434.281`), the waterfall background is light, and **Black** (`Night / Amber`) remains crisp.
3. **Redesigned FM Radio UI (both Daylight & Night, RU & EN):**
   - Open FM Radio (`MENU -> FM-радио` or `QUICK -> <<FM радио Вкл>>`).
   - Confirm top status strip (`Y = 0..23`) stays intact, bottom date/clock clutter is gone, top-left pill shows `FM РАДИО` / `FM RADIO`, top-right `ATT` toggles cleanly, the vintage tabletop radio illustration renders centered, `101.2 MHz` is compact & centered, and the 12-bar ascending stepped signal meter animates smoothly with signal strength.
   - Turn the **VOL** knob and verify the volume bar appears cleanly without corrupting the frequency and restores the 12-bar signal meter when dismissed.
4. **Font 0 Inter Cyrillic & unclipped Russian status strings:**
   - Power off briefly and confirm **`Выключение...`** renders cleanly (no truncation to `Выключ`, clean Inter `ч`).
   - Plug in external DC/USB charger and confirm **`Зарядка`** renders unclipped (no `Зар...`).
   - Inspect `SET` menus (`14.5 pt` Font 3 Russian, baked into firmware font tables) and confirm clean phrasing with zero awkward abbreviations.
5. **11th Main Menu tile (`ID52Mod` / `Мод`) & Native Apps Hub stub:**
   - Confirm `ID52Mod` / `Мод` opens `ID52Mod 1.27 beta 4.5`, arrow keys are frozen while open, `[CLR]` (`VFO/MHz CLR CALL`) or `[ENT]` returns cleanly to Main Menu, and `[MENU]` closes cleanly.
6. **Boot `[SQL]` Safe Mode kill-switch (side squelch button under PTT):**
   - Power off completely.
   - Hold side **`[SQL]`** while powering on (or press `[SQL]` as the very first button after boot).
   - Press `MENU` and confirm **only the 10 stock items** appear (no 11th `ID52Mod` tile) AND FM Radio shows the **stock** FM Radio UI — proving 100% bypass to stock code and guaranteed access to `SET -> SD Card -> Firmware Update`.
   - Power cycle normally (without `[SQL]`) and confirm Normal Mode returns immediately.

### Phase G — Beta 7.1 Hardware Acceptance & Receive-Only Scan Benchmark (`52E12770.dat`, Bank `1.92`/`3.43`, 44 Hooks)

**Open field report · Beta 7.1.** The owner experienced missing VOL feedback, an apparently inactive main dial and confusing layout on this version. Record the installed hash before comparing against the follow-up. The filename and markers also match Beta 7. Use the [Neon 4 input trace and scenario matrix](operator-ux.md). Keep the 7.1 and follow-up results on separate rows.

| Build SHA / model / band / entry | Control and starting state | Stock value before → after | First visible change / ms | Overlay expiry / focus | Pass or evidence |
|---|---|---|---|---|---|
| 7.1 / hash pending | Scanner DIAL and VOL | Unknown | Feedback missing per owner | Unknown | Open |
| 7.2 / `8222484b…` (pending HW) | Both bands (A & B): DIAL, VOL (`00`/`01`/`18`/`39`), Hold, Save return, RF Log, Freq Packs (RX-only browse), Safe Mode | Pending physical test | Pending physical test | Pending physical test | Offline verified only; hardware test pending |

*Reference baseline: Beta 6.5 (`52E12765.dat`, SHA-256 `3fc8a555c019ed6200de1aaafd9f13ede18cfd96619d37a0a2eed8ad646e8793`). Build Beta 7.1 via `python3 tools/id52_release.py build work/input/52E127.dat --release-id beta-7 --font work/assets/Inter-SemiBold.otf --out work/release_b7 --prev-beta-dat work/release_b65/52E12765.dat --accept-hardware-risk`.*

1. **Direct upgrade & Safe Mode check:** Flash `52E12770.dat` over Beta 6.5 (or stock `1.27`), confirm splash banner reads `1.27 mod by grayhex beta 7`, verify `[SQL]` Safe Mode bypasses all **44 hooks** cleanly back to pure stock 10-item Main Menu, stock `[QUICK]`, and stock Band Scope.
2. **Main Menu & `[QUICK]` GPS-OFF Filtering:**
   - Confirm `Scanner (11)` and `RF Log (12)` remain top-level Main Menu apps (`13 = ID52Mod`), and **`[QUICK]` no longer contains duplicate Scanner/RF Log entries** (keeps `Quick Save` top + `Theme Switch` bottom).
   - Set `SET -> GPS -> GPS Set -> GPS Select` to **`OFF`**: open `[QUICK]` in both VFO/MR and DR modes and confirm GPS-only items (`GPS Position`, `GPS Information`, `<<GPS Logger Only>>`) are hidden, cursor never drifts, and items after them still execute accurately.
   - Switch `GPS Select` to **`Internal GPS`** (even before first satellite lock) and **`Manual`**: confirm all GPS items immediately reappear in `[QUICK]`.
3. **Scanner Pro Everyday Workflow, Main Dial, Volume Overlay & Honest S-Meter:**
   - Open `Scanner (11)` in Ready state: confirm **zero** `"ОЖИДАНИЕ"`/`"IDLE"` banner and **zero** `"S:xx PK:xx"` text; top-right pill shows active source (`VFO ALL` / `MR ALL`), S-meter bar is cleanly cleared (`0`), and 5 visible daily actions show a crisp right-edge scrollbar + `1/10 v` counter.
   - **Dial in Ready state:** in VFO, turn Main Dial CW/CCW and verify start frequency tunes by stock step (respecting active band edge in `VFO BND` and wrapping inside `Pxx` bounds in `PRG Pxx`); in MR, turn Main Dial CW/CCW and verify start channel steps through programmed channels showing the real 16-char MR channel name (`MGG-CC <Name>`) before launching scan.
   - **Follow-up navigation:** from the first row in Ready use Right to edit VFO frequency or browse MR. Check the first detent in both directions, Cancel without retune, group 99 ↔ 00, RF Log return and normal stock menu operation. Check 6.25, 8.33 and 12.5 kHz labels where supported.
   - **Volume:** check persistent VOL against the stock display at 00, 01, 18 and 39 on A and B. Change volume without pressing another key. Check that the bar appears, expires, and restores hints and focus. Measure expiry in seconds, since the current timeout is expressed in status ticks.
   - **Active scan → Signal → Hold → Skip/Save → Resume:** launch scan (`Start Scan`), verify S-meter stays cleared (`0`) while stepping and Dial flips scan direction UP/DOWN without changing source; when a signal opens squelch, verify live S-meter animates and RF Log increments; press `Hold Signal` and confirm Dial is locked, user Pause/Resume timers (`SET -> Scan`) are untouched, and `Save Ch (0xD3)` returns directly to `Resume Scan`.
4. **Unified Sweep Coordinator & RF Log After Stopping Scope:**
   - Open `RF Log (12)` and clear/note current entry count.
   - Run **VFO Band Scope** and **MR/DR Memory Scope** Continuous sweep for 30 s: confirm **0 false sweep-generated entries** during active sweeping.
   - **Stop** Continuous Scope (leaving scope screen open in stopped continuous mode `0x3D738 == 2`) and receive a real signal: confirm the real signal **IS logged** in `RF Log (12)`.
5. **SC-06 + #62 MR/DR Memory Scope & Waterfall (Center & Fixed modes, both themes, EN & RU):**
   - Switch Band A to **MR** (with programmed channels) and press `[SCOPE]`: confirm 31-bin (Dual Watch) and 41-bin (Single Band) centered channel spectrum, shared waterfall scrolling, **`MGG-CC`** edge labels in **both Center and Fixed** modes, and turning the main dial **both UP and DOWN** shifts bars AND waterfall history synchronously in the correct direction with the active channel staying centered.
   - Switch to **DR** repeater mode and press `[SCOPE]`: confirm **real neighbor DR repeaters** populate left and right of center with **`DR XXX`** / **`---`** edge labels and bidirectional waterfall panning.
   - Switch sources (MR -> VFO or DR -> MR) and toggle `ID52Mod -> Scope & UI -> Memory Scope MR/DR` OFF->ON: confirm stale waterfall history resets cleanly.
   - **Hardware boundary check:** Confirm WFM (`mode == 2`) and **Band B AM / Airband** (`band == 1 && mode in {3, 4}`) channels are cleanly skipped without hang or audio glitch (`0xFFEB1D0E` gate).
6. **SC-03 Real MR Group Link Presets, UX-05..07 & Guarded Voice Player:**
   - On Row 1 (`Scan Source`), press `[LEFT]` to cycle real stock MR Group Link presets (`All` / `MR LNK1` G00..03 / `MR LNK2` G04..07 / `MR LNK3` G08..11) and verify returning to `All` restores the owner's original MR Group Link mask; verify `Temp Skip` (`[ENT]`) & `Temp Avoid Cancel` (`[LEFT]` -> `0xFFE72333`).
   - Verify **Channels (`UX-05`)**, **Freq Edit (`UX-06`)** (`OUT OF BAND` refusal, zero-mutation `[CLR]` Cancel, `[ENT]` Apply), **RX Tone/SQL (`UX-07`)** (read-only inspection), and **Voice Player (`SC-05`)** (`NO SD CARD` / `REC ACTIVE` guards + clean launch to stock Voice Player `0xFFEAA56E`).
7. **Controlled Receive-Only Scan Benchmark (Beta 6.5 vs. Beta 7.1):**
   - Prepare a fixed 50-channel MR group (`G00`, squelch closed, no active carriers, no antenna or 50 Ω dummy load, receive-only).
   - Time 3 full scan loops with stopwatch (or CI-V read-only monitor) under 4 conditions: (a) Single-Band MR Scan, (b) Dual Watch + `#61` Sub Band Mute active, (c) Single-Band MR Scan with microSD Voice Recording active, (d) 41-bin MR Memory Scope continuous sweep cycle time. Record channels/sec and sweep latency in `docs/RESEARCH_LOG.md`.

---

## 4. Abort & rollback procedure

If **any** check in Phases A–F shows visual corruption, clipped critical status, unexpected reboot, or erratic behavior:

1. **Do not** attempt repeated power cycles during an update or write operations.
2. **If a native Beta 4.5 hook behaves unexpectedly:** power cycle while holding side **`[SQL]`** (under PTT) to engage **Safe Mode** (100% pure stock code execution), then proceed directly to `MENU -> SET -> SD Card -> Firmware Update`.
3. Insert the prepared microSD card containing the unmodified official Icom `52E127.dat` (or `52E126.dat`).
3. **Note on rolling back Bank 1 (`component4.bin`):** If a beta build bumped header Field 5 above `"3.31    "` (e.g., to `"3.32    "` to force Bank 1 flashing), verify that official `52E127.dat` (`Field 5 = "3.31    "`) is **not** rejected by `check_min_version` (`0xffeacbd3`, which requires `incoming[0x24..0x2b] >= installed[0x09..0x10]` — keep `comp1[0x09..0x10]` at `"3.31    "` or verify downgrade eligibility offline before ever testing a bumped Field 5!).
4. Run the standard `MENU -> SET -> SD Card -> Firmware Update` procedure on full battery + external DC power to restore 100% factory firmware.
5. Reload the owner's saved `.icf` settings backup (`SET -> SD Card -> Load Setting`) and log the observed failure mode (exact screen, theme, language, and firmware release) in `docs/RESEARCH_LOG.md` before any further attempt.
