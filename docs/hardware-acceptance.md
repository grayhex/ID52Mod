# UI-07 — Hardware Acceptance Gate & Recovery Plan

> **Current Status:** **OFFLINE ONLY — NOT FLASHABLE.**  
> ID52Mod publishes offline analysis tools, reversible decoded-component patches, and 1× pixel-exact review galleries only. Do **not** generate or flash modified DAT files onto a transceiver until an owner explicitly reviews the recovery risks below and separately authorizes a controlled hardware test path.

---

## 1. Hard risk disclosure & vendor recovery reality

Before any physical original **Icom ID-52A / ID-52E** (not ID-52 PLUS) is ever tested with modified UI resources, the owner must acknowledge the verified firmware update and boot-block architecture documented in [firmware-update.md](reverse-engineering/firmware-update.md) and [update-recovery.md](reverse-engineering/update-recovery.md):

1. **No owner-accessible SD/USB rescue bootloader:** Headless disassembly of the resident 8 KiB boot block (`0xffffe000`–`0xffffffff` across official 1.25, 1.26, and 1.27) confirms that the Main CPU boot block performs only normal application jump (`0xffffe2ed -> 0xffe00430`) and power-loss resume of an interrupted external-NOR bank copy. There is **no** hidden key-combination SD/USB firmware recovery loader in `0xffffe000`–`0xffffffff`.
2. **Official vendor repair route:** The original ID-52A/E Advanced Manual (printed page **16-4**, PDF page **252**) states that a power interruption or corrupted update renders the transceiver inoperable and requires **out-of-warranty Icom distributor service repair**.
3. **Update integrity boundary:** On the Main CPU update path, `52E127.dat` uses per-component unkeyed MD5 checks (`0xfff21933`) and static header/trailer constants (`38 67` at `0xffe034b4`) rather than a public-key signature on `component1`/`component4`. This increases responsibility on the owner: a malformed patch or interrupted flash will not be caught by a recovery menu after boot.
4. **Scope guarantee of ID52Mod UI patches:** The verified `current` patch (`1,117` edits, `506/842` rasters, `97` Russian titles) modifies **only** decoded UI spans inside `component1.bin` and `component4.bin`:
   - `component2.bin` (Sub CPU ARM Cortex-M0+ STM32L0xx) and `component3.bin` (TI TMS320C55x DSP) are copied **byte-for-byte untouched**.
   - All executable code in `component1.bin`, RF/TX limits, calibration (`Adj:`), diode-matrix handling (`Mat:`), squelch/audio DSP, bootloader (`0xffffe000`–`0xffffffff`), and update-check routines are **byte-for-byte untouched** (verified automatically by `unchanged_non_ui_bytes` in [ui06-regression-review.md](reverse-engineering/ui06-regression-review.md)).

---

## 1.5 Beta Hardware Readiness Status (Current Blockers Before Any Flashable `.dat`)

While the **offline UI patch** passes all `9/9` automated UI-06 regression checks on both official **1.26** and **1.27** (`1,117` reversible edits, `506/842` rasters, `0` partial duplicates, `0` half-patched theme pairs, `0` collapsed distinct pairs, `154` passing unit tests), **three critical blockers** currently prevent producing a flashable beta `.dat` image:

1. **Repository offline-phase policy ([AGENTS.md](../AGENTS.md)):** The repository is currently locked to the offline phase (`OFFLINE ONLY — NOT FLASHABLE`). Generating a flashable `.dat` requires the owner to explicitly lift the offline-phase restriction in `AGENTS.md` first.
2. **Component 4 Bank 1 `"3.31    "` skip & `post_boot_version_audit` marker trap ([firmware-update.md](reverse-engineering/firmware-update.md)):** All 506 patched UI rasters and 414 Inter glyphs live in `component4.bin` Bank 1 (`0x020000`–`0xefffff`). The on-radio validator `0xffeac862` **skips flashing Bank 1** whenever DAT header Field 5 matches the currently installed 8 bytes at `0x05effff8` (`"3.31    "`). Conversely, changing Field 5 without coordinating BOTH the Bank 1 marker at `0x05effff0` (`"DX3867 V..."`) AND `component1.bin`'s embedded marker at `0xffe5444f` (checked by `0xffead7c2` `post_boot_version_audit`) and `0xffe00009` (`check_min_version`) will cause a post-boot version mismatch or update rejection. Current UI patches intentionally do not alter version/update markers.
3. **No verified DAT container repacker (`pack()`) in the codebase yet:** `src/id52mod/container.py` currently implements read-only `unpack()` only. Before any hardware beta is generated, an offline container packer (Okumura LZSS compressor + header-sum Autokey feedback + per-component MD5 + `38 67` trailer + full round-trip `pack() -> id52_unpack.py` verification suite) must be implemented and verified offline against official 1.26 & 1.27 images.

---

## 2. Mandatory entry criteria (before any hardware test)

Every item below must pass before an owner authorizes a hardware test build:

- [ ] **Model match:** Confirm the physical radio is an **original ID-52A or ID-52E** (not ID-52A PLUS / ID-52E PLUS), currently running verified stock firmware **1.26** or **1.27**.
- [ ] **Offline UI-06 sign-off:** Local Builder completes with `ui_regression_audit: true` and `0` failures in `regression-report.json` on the exact matching release (`1.26` or `1.27`), with visual review of all four 1× 10-state `state-gallery-bank-*.png` boards, `state-gallery.html`, and `review/resources/index.html`.
- [ ] **Complete owner backup:** Save all radio settings, memories, repeater lists, and callsigns to a known-good microSD card (`SET -> SD Card -> Save Setting`) and copy the backup off-card per [backup-restore.md](backup-restore.md).
- [ ] **Stock rollback media ready:** Keep an unmodified official Icom `52E127.dat` (or `52E126.dat`, verified against `manifests/52E127.json` / `manifests/52E126.json`) in the microSD `ID-52` folder ready for immediate rollback if any defect appears.
- [ ] **Uninterrupted power:** Use a freshly charged battery **plus** regulated external DC power (do not rely on a low battery or loose USB cable).
- [ ] **Separate DAT-packaging & Bank-1 marker approval:** Lift the offline phase in `AGENTS.md`, verify `pack() -> unpack()` round-trip byte equality, stored MD5s, `38 67` trailer, and Bank-1 dirty-flag / `post_boot_version_audit` marker handling offline before touching hardware.

---

## 2.5 Installation Procedure (Only After All Entry Criteria & DAT Packer Gate Pass)

> **Do not run this procedure until a verified beta `.dat` has passed all Section 2 entry criteria.**

1. **Back up everything first:** Format/verify a reliable microSD card inside the radio, run `MENU -> SET -> SD Card -> Save Setting`, and copy the entire `ID-52/` folder (`.icf` backup + logs) to your PC per [backup-restore.md](backup-restore.md).
2. **Stage BOTH official stock and verified beta `.dat` files:** Copy the unmodified official `52E127.dat` (verified SHA-256 `e89a917dc934fcb975f1021babf449006901f464fd0816d8a2c564403b67c9ce`) AND the verified beta `.dat` (distinct 8.3-safe filename, verified via `tools/id52_unpack.py` round-trip) into `/ID-52/` on the microSD card.
3. **Connect dual power:** Attach a fully charged BP-272 battery **and** regulated external DC power (`10.0–16.0 V DC` via DC jack). Remove any active TX microphone/PTT trigger.
4. **Flash via stock updater:**
   - Open `MENU -> SET -> SD Card -> Firmware Update`.
   - Read precautions -> select `[YES]`.
   - When prompted to save settings backup -> select `[YES]`.
   - Select the verified beta `.dat` file -> confirm `[YES]`.
   - **Do NOT touch power, battery, DC plug, or microSD card** until the radio finishes programming all dirty banks, reboots automatically, and displays the main operating screen.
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
