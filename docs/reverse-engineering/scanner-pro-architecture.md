# Scanner Pro Unified Architecture — Beta 6 / 6.5 / 7 Alignment (Official 1.27)

> **Scope:** Authoritative architectural contract aligning **Scanner Pro (Beta 6 / 6.5 / 7)** with the **ID-52 PLUS comparative firmware study** ([id52-plus-portability.md](../research/id52-plus-portability.md), [#58](https://github.com/grayhex/ID52Mod/issues/58)) and follow-up issues [#61](https://github.com/grayhex/ID52Mod/issues/61)–[#65](https://github.com/grayhex/ID52Mod/issues/65).
>
> **Target:** Original **Icom ID-52A / ID-52E (`1.27`)** only. All native routines remain strictly non-RF, non-TX, non-calibration, non-boot-block (`0xFFFFE000`–`0xFFFFFFFF` untouched), gated by the Boot `[SQL]` Safe Mode kill-switch, and 100% reversible to stock `1.27`.

---

## 1. Architectural Principles

1. **Preserve Original Scanner Pro Functionality & UX:** Keep the established Scanner Pro user flow (*configure start -> pick source -> scan -> hold -> skip or save -> resume*) with dedicated **Scanner (`11`)** and **RF Log (`12`)** top-level Main Menu apps (`ID52Mod` settings last at `13`), clean non-duplicate `[QUICK]` shortcuts (`Quick Save` + `Theme Switch` + GPS-OFF filtering), and Beta 7 UX-05..UX-08 tools.
2. **Single Spectrum Engine (SC-06 + #62):** Integrate **#62 Memory Scope + Waterfall (MR / DR)** directly into **SC-06 Spectrum Pro** as a unified spectrum engine with two channel-source adapters (**VFO Span** and **MR/DR Memory List**), rather than building a parallel spectrum subsystem.
3. **Single RF Coordinator:** Unify scan/sweep arbitration, Band A / Band B RF receiver ownership, read-only MR/DR channel table access, and Hold/Resume state transitions under one control block in internal SRAM (`0x0005F000`–`0x0005F0FF`).
4. **Strict Sweep Isolation for RF Log / Discovery (SC-02):** Internal RSSI sweep measurements (Band Scope, Memory Scope, Spectrum Pro, where `0x0003D738` bit `0 == 1`) must **never** be logged as real RX events in SC-02 RF Event Log / Discovery or increment `MOD_OFF_SM_RX_HITS`, while real RX after stopping Continuous Scope (`0x0003D738 == 2`) logs normally.
5. **Pre-Qualification Bug Fix (#61):** Port the verified PLUS `1.12` **Scan / Sub Band Mute** bug fix (`0xFFEFAC60`) in **Beta 6.5**, *before* final Beta 6 hardware qualification, so Dual Watch + Scan audio muting is rock-solid prior to Beta 7 scanner work.
6. **Beta 7.2 Implementation Complete (Offline Verified, Hardware Qualification Pending):** Beta 7.2 (`52E12772.dat`, Bank `1.93`/`3.44`, **46 Safe Mode gated hooks**) builds on Beta 7.1 with: (a) Ghidra-verified physical **VOL** fix replacing stale `0x00FF895F` with live Band A/B getter `0xFFE8BBA2` + **Hook #45** (`0xFFEB33AC`, physical VOL knob completion) + **Hook #46** (`0xFFE8A510`, universal main UI loop clocked by hardware timer counter `[0x0004BA19]` as the single unified ~4 Hz timebase for VOL expiry, Scanner Pro refresh, moving `SWP` cue, and RF Log duration ticks), (b) Band B A-only MR filtering on `DIAL` (`fn_b7_mr_ch_ok`), separate `SWP` vs. honest live `RX` S-meter, and RF Log localized `NEW`/`TOP` (`НОВ`/`ТОП`), and (c) **Frequency Packs RX-only catalog source** (`I52F v1`, 154 RU+MOW+MOS records in `2,855 B` `.rodata` at `0xFFFCC4FC`, runtime IEEE CRC-32 validation, Band B `A_ONLY` exclusion, zero VFO retune per Gate #3 PTT proof at `0xFFEAFBA6..0xFFEAFD4A`, zero user-memory writes).

---

## 2. Unified SC-06 Spectrum Pro + #62 Memory Scope Architecture (Beta 7)

Instead of maintaining separate VFO Band Scope and MR/DR Memory Scope renderers or buffers, **SC-06 Spectrum Pro** owns one pipeline with two interchangeable **Channel Source Adapters**:

```mermaid
flowchart LR
    subgraph Sources["Channel Source Adapters"]
        VFO["VFO Span Source\n(Center / Fixed 31/41 bins)"]
        MRDR["MR/DR Memory Source (#62)\n(41 x 4 B {group, pad, ch_idx})"]
    end

    subgraph Coord["Unified Scan / Sweep Coordinator (SRAM 0x0005F000)"]
        ARB["RF Receiver Arbiter\n(Band A / Band B + Dual Watch / AM-B limits)"]
        HOLD["Hold / Resume & Skip Controller\n(0x0003D66B Pause Timer, 0xFFE72333 Temp Skip)"]
        SWLOCK["Sweep Exclusion Guard\n(MOD_OFF_SWEEP_LOCK bit0=A, bit1=B)"]
    end

    subgraph Buffers["Shared Stock + Mod Buffers"]
        RSSI["Stock RSSI Bars\n(0x0004BDA3)"]
        WF["Stock Waterfall Ring\n(40 x 123 B = 4,920 B @ 0xFFEB5A1C)"]
        RFLOG["SC-02 RF Event Log\n(128 x 32 B @ 0x0005F100)"]
    end

    subgraph Render["Single SC-06 Renderer (Beta 7)"]
        SPEC["Spectrum + Peak Markers +\nChannel Name Overlay + Waterfall"]
    end

    VFO --> ARB
    MRDR --> ARB
    ARB --> SWLOCK
    SWLOCK -. "blocks sweep RSSI" .-> RFLOG
    ARB --> RSSI
    ARB --> WF
    RSSI --> SPEC
    WF --> SPEC
    HOLD --> ARB
```

### Hardware Constraints Enforced by the Arbiter (Verified on ID-52 `1.27` & PLUS)
- **Band B AM / AM-N Hardware Block (`0xFFEB1D0E`):** Stock hardware forbids AM/AM-N (Airband) on Band B (`band == 1 && mode in {3, 4}`). When sweeping AM/Airband channels or during Dual Watch, the arbiter uses the **main receiver** with brief audio mute — matching stock ID-52 PLUS hardware behavior with zero RF-path modification.
- **WFM Exclusion:** Broadcast WFM (`mode == 2`) is excluded from Spectrum / Memory Scope sweeps.
- **Single Waterfall & RSSI Backing Store:** Both VFO Span and MR/DR Memory Scope write into the stock **`40 × 123 B = 4,920 B`** extended-RAM waterfall ring (`0xFFEB5A1C`) and stock **`0x0004BDA3`** RSSI bar array. No duplicate 4.9 KiB waterfall buffer is allocated in internal SRAM.

---

## 3. Unified Scan / Sweep Ownership, MR/DR Access & Hold/Resume Contract

| Subsystem | Owner State (`MOD_OFF_SWEEP_LOCK` / `MOD_OFF_SCAN_HOLD`) | Receiver Access | RF Log (`fn_rflog_on_rx`) |
|---|---|---|---|
| Normal RX / Stock Scan | `sweep_lock == 0` | Stock MAIN/SUB scheduler (with **#61** fixed `0xFFEFAC60`) | **Enabled** — logs true carrier open (`[R6] & 0x06`) |
| UX-01 Dedicated Scan Screen (`HOLD`) | `MOD_OFF_SCAN_HOLD = 1` (saves/restores stock `0x0003D66B` Pause Timer) | Stock receiver holds active signal; `[ENT]`/`RIGHT` toggles Hold/Resume, `Skip` calls `0xFFE72333`, `Save` opens `0xD3` (`0xFFEA19C7`) | **Enabled** — continues tracking duration & peak of held signal |
| Stock Band Scope / Beta 7 SC-06 & #62 Sweep | `MOD_OFF_SWEEP_LOCK` sets bit `0` (Band A) and/or bit `1` (Band B) for sweep duration | Arbiter temporarily steps swept receiver; never alters TX or calibration state | **Suppressed** — `fn_rflog_on_rx` returns immediately while swept band bit is set |
| UX-04 RF Discovery (`Quick Save`) | `sweep_lock == 0`, reads selected record from `0x0005F100` | Stages selected record (`freq_hz`, `mod_mode`) into `0x0004B29F` via `0xFFEA19C7` + `0xFFEA11E8` + `0xFFEA0FAA`, pushes stock `0xD3` (`Write to New CH`) | Read-only consumer of SC-02 ring |

### MR / DR Channel Access Contract
- All Scanner Pro screens (UX-01 Scan, UX-02 Quick Save, Beta 7 UX-05 Channel Browser & SC-06/#62 Memory Scope) access MR/DR channels exclusively through verified stock getters/helpers (`0xFFE98A2B` freq, `0xFFE98BF1` mod_mode, `0xFFE98693` opmode, `0xFFE98D1B` group, `0xFFE98CC3` ch, `0xFFEA19C7` MW staging, `0xFFEA11E8` band normalizer).
- Writes to persistent memory happen **only** through stock confirmed UI dialogs (`0xD3` `Write to New CH`, `0xFFEA0FAA`), never silently from background hooks.

---

## 4. Centralized Resource Ownership (SRAM, Flash, Hooks & Shared Buffers)

All native allocations are enforced by automated assertions in `src/id52mod/native_rx.py` and tracked in [resource-budget.md](resource-budget.md).

### 4.1 Internal Static SRAM Map (`0x0005F000`–`0x0006FFFF`, 68 KiB Verified Free)
| Address Range | Size | Owner / Milestone | Contents |
|---|---:|---|---|
| `0x0005F000`–`0x0005F07F` | 128 B | **Core Control Block (Beta 4–7)** | Magic (`"ID52"`), Safe Mode, menu/list state, Battery Pro, S-Meter Pro, Scan Hold, RF Log cursors, **`MOD_OFF_SWEEP_LOCK` (`+0x43`)**, D-STAR GW & Fast RX Pic toggles (`+0x44`, `+0x45`), **`MOD_OFF_CFG_MEMSCOPE` (`+0x4E`)**, **`MOD_OFF_MEMSCOPE_ACT` (`+0x4F`)** |
| `0x0005F080`–`0x0005F0FF` | 128 B | **Active — Beta 7 Scan/Sweep Coordinator** | Smart Scan Quick Group preset (`All`/`Link 1..3`/`Fav`), Temp Avoid count & tick, Scanner Pro scroll top, Channel Browser / Freq Editor / Tone Panel / Instant Replay state, Memory Scope pan tracking |
| `0x0005F100`–`0x000600FF` | 4,096 B | **SC-02 RF Event Log Ring (Beta 6+)** | `128 × 32 B` circular discovery log (`0 B` heap, active-slot eviction protection, sweep-isolated) |
| `0x00060100`–`0x000603FF` | 768 B | **Active — Beta 7 SC-06 Spectrum Pro + #62 Memory Scope** | `2 × (41 × 4 B)` MR/DR channel-slot table (`328 B`) + `2 × (41 × 4 B)` DR cached frequencies (`328 B`) + per-bin peak markers (`82 B`) |
| `0x00060400`–`0x0006FFFF` | 64,512 B (63.0 KiB) | **Free Static SRAM Headroom** | Beta 8–9 growth (GPS groups, Favorites, Monitor history) |

### 4.2 Internal Flash (`0x1A0000`–`0x1EFFFF`, 320 KiB Window)
- **`.text` slot (`0xFFFA0000`–`0xFFFA7FFF`, 32 KiB):** Owned exclusively by `_assemble_beta4_code()` (`native_rx.py` + `beta7_scanner.py` + `beta7_packs.py`). All 46 Beta 7.2 hooks use `24,520 B` (`8,248 B` free inside the 32 KiB `.text` slot).
- **`.rodata` (`0xFFFA8000`+):** PackBits-16 RLE assets, UI tables, Beta 7 metadata strings, the aligned `8 KiB` zero-fill block for **#63b Faster Share Picture RX Display**, and the `2,855 B` compiled `I52F v1` RU+MOW+MOS Frequency Pack (`0xFFFCC4FC`). Automated guard enforces `>= 128 KiB` free Flash inside `0x1A0000`–`0x1EFFFF` (`141,764 B = 138.4 KiB` free in Beta 7.2) and zero writes at or above `0x1F0000` (56 KiB safety margin below boot block `0x1FE000`).

### 4.3 Shared Stock Buffer Ownership
| Stock Buffer | Address | Owner / Access Rule |
|---|---|---|
| Memory Write Staging Buffer | `0x0004B29F` (`0x39` B) + `0x00044E96` | Written **only** by `fn_quick_save_band` immediately before pushing stock `0xD3`, followed by `0xFFEA11E8` + `0xFFEA0FAA` |
| Band Control Struct | `0x0003F1F0` (`stride 0x78`) | Read-only check (`+0x3D` bit 2) in **#61** `fn_sub_mute_fix` |
| Sub-Band Mute Status | `0x0004F0B8` | Updated exclusively by **#61** `fn_sub_mute_fix` (`0xFFEFAC60`) using exact PLUS `1.13` semantics |
| Scope RSSI Bars & Waterfall | `0x0004BDA3` & `0xFFEB5A1C` (`4,920 B`) | Owned exclusively by stock Band Scope + Beta 7 unified **SC-06 Spectrum Pro (#62)** |

---

## 5. Issue & Milestone Mapping (Zero Duplication)

| Issue / Track | Target Milestone | Integration Decision |
|---|---|---|
| **#61** Scan / Sub Band Mute fix (PLUS `1.12`) | **Beta 6.5** *(pre-Beta 6 HW qualification)* | Implemented natively at `0xFFEFAC60` with Safe Mode bypass |
| **#63** D-STAR `ON (GW)` & Faster Share Picture RX (PLUS `1.10`) | **Beta 6.5** *(immediate low-effort wins)* | Native RX-only hooks at `0xFFEDD621` & `0xFFF36E7B`/`0xFFF36F9F`/`0xFFF37084`, togglable in `ID52Mod` |
| **#62** Memory Scope + Waterfall (MR / DR) | **Beta 7** *(merged into SC-06 Spectrum Pro)* | **Implemented in Beta 7 (`1.92`/`3.43`):** MR/DR channel-source adapter (`0xFFEB6164` / `0xFFEB5BFF` / `0xFFEB5FAB` / `0xFFEFC84C` / `0xFFF0B718` / `0xFFF0B770`) + real sweep lock (`0xFFEB59A0`) — offline verified, hardware qualification pending |
| **#64** Order-preserving Repeater CSV import/merge | **Companion Track (P1)** | Host-first in `ChannelBook` / `ID52 Studio` (avoids `~200 KiB` ExtRAM & PLUS `1.10` gateway bug) |
| **#65** PLUS UX extras (Screen Saver, All Repeaters, `MAIN (B)` key) | **Beta 9** *(UX-13 / UX-14 / UX-15)* | Folded into Beta 9 Everyday UX (no separate parallel UX track) |

---

## 6. Everyday Scanner Workflow Comparison: Stock ID-52 `1.27` vs. Scanner Pro (Beta 7.1)

| Scenario | Stock ID-52 `1.27` | Scanner Pro (Beta 7.1) | Gain |
|---|---|---|---|
| **Configure start freq/CH + switch source (VFO/BND/PRG/MR/Link) + Start** | `V/M` + dial + hold `[SCAN]` + scroll Scan Type + `[ENT]` (**5–8 actions, 2–3 screens**) | Turn **Dial** (live start freq or MR name) + Row 1 `[ENT]`/`[LEFT]` source + Row 0 `[ENT]` (**3 actions, 1 screen**) | **~2× fewer steps, 0 screen jumps** |
| **Signal found → Hold indefinitely without changing saved Pause/Resume timers** | `MENU -> SET -> Scan -> Pause/Resume Timer -> HOLD -> CLR×4` + restore after (**12+ actions, mutates settings**) | Row 2 `[ENT]` (`Hold Signal` — zero-mutation virtual HOLD, Dial locked) (**1 action, 0 setting edits**) | **~12× fewer steps, zero mutation** |
| **Skip noisy carrier → later cancel all Temp Skips** | `[QUICK] -> Temp Skip Set` (3–4 actions); cancel via `[QUICK] -> Temp Skip Cancel` (4–5 actions) | Row 3 `[ENT]` (`Temp Skip`), `[LEFT]` (`Temp Skip Cancel`) (**1 action each, visible count**) | **3–4× fewer steps** |
| **Save found signal to Memory → return & resume scanning** | Stop scan + `[QUICK] -> Memory Write -> Write to New CH` + save + restart scan from scratch (**8–10 actions**) | Row 4 `[ENT]` (`Save Ch`, auto-holds) → confirm `0xD3` → `[CLR]` returns to Row 2 (`Resume`) → `[ENT]` (**3–4 actions, keeps Hold & resumes**) | **~2.5× fewer steps, zero lost context** |
| **Review recent hits & save an earlier signal** | Not available on stock ID-52 | Row 5 `[ENT]` (`RF Log`) → highlight hit → `[ENT]` (`0xD3` pre-filled with freq/mode) (**3 actions**) | **Net-new capability** |
