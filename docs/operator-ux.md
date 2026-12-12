# Operator UX review and Neon 4 handoff

The owner tested **Beta 7.1**, reported generally stable operation, no visible volume feedback, an apparently inert main dial and an awkward scanner hierarchy. Keep [#62](https://github.com/grayhex/ID52Mod/issues/62) open. The field report supersedes the earlier assumption that simulated control events established usability. The tested radio's exact DAT hash is unknown. Use `94bd080` as the **source** reference. Both Beta 7 and 7.1 use `52E12770.dat` and 1.92/3.43.

> **Beta 7.2 offline status (`52E12772.dat`, Bank `1.93`/`3.44`, 46 hooks, SHA-256 `8222484b1546fd048128749156efe625d2bf26ffc9aa5c906b272a8654395853`):** Headless Ghidra 11.3.2 tracing identified why Beta 7.1 `VOL` was invisible on Screen `0x001` (`0x00FF895F` is a stale display-snapshot byte, `0xFFF168C7` never runs on Screen `0x001`, and `0xFFEB33AC` did not trigger a menu repaint). Beta 7.2 switches to stock live Band A/B volume getter `0xFFE8BBA2`, hooks physical VOL knob completion at `0xFFEB33AC` (Hook #45), hooks the universal main UI loop `0xFFE8A510` driven by hardware timer counter `[0x0004BA19]` (Hook #46) as the single unified ~4 Hz timebase across all screens, adds Band B A-only MR filtering on DIAL, separates the moving `SWP` cue from the live `RX` S-meter, replaces RF Log `REC` with localized `NEW`/`TOP` (`НОВ`/`ТОП`), and adds RX-only browse Frequency Packs (`I52F v1`, 154 RU+MOW+MOS entries, zero VFO retune per Gate #3 PTT proof at `0xFFEAFBA6..0xFFEAFD4A`). **Physical hardware verification on ID-52A/E remains pending** — all device checkboxes below stay open until confirmed on a physical radio.

## What to try locally

Open [operator.html](../design/ui-concepts/operator.html) from a checkout. It runs offline with synthetic samples. Choose a view, switch language and theme, use the on-screen keys or arrow keys, Enter, Escape, brackets for DIAL, +/- for VOL, Q for QUICK and R for a simulated signal. The mouse wheel over the LCD also turns DIAL. Navigation tabs reset the scenario. Saving is simulated.

1. Turn DIAL once, press →, move a digit, turn DIAL and cancel. Check that the original frequency is retained. Apply a valid change on the second attempt.
2. Select Source with ↓ and switch to MR with →. Return to the top with ↑. Press → to browse, ←/→ to switch groups, DIAL to move and ENT to choose.
3. Start with ENT. Reverse with DIAL, simulate RX, hold with ENT, try both knobs, select Save, cancel and resume. The selected row must remain visible and the frequency must stay locked during Hold.
4. Compare QUICK with GPS off/on, pause Scope and inspect channel labels. Compare dual watch with Scanner at native size.

The **native patch** retains five visible rows and ten actions. It adds a permanent numeric VOL field, precise TS labels, direction feedback, contextual hints, direct input/browse from the first row, rotary list navigation and focus repairs. The **design study** proposes three large actions per state, a separate sweep indicator, a larger frequency line, and alternative dual-watch, log, scope, channel and QUICK layouts. Its examples omit some sources, scan limits and device states. Never map the sample data, simulated timing, hard-coded meter levels or save logic into firmware.

## #62 · Next implementation order

### P0.1 · Trace both controls before adding features

- [ ] Record model, actual SHA-256, band, language/theme, entry route and short video with knob and LCD visible. Repeat on the same VFO and volume in stock operating view and Scanner. Distinguish an audio change without visual feedback from a missing audio change. Compare displayed frequency with the value after leaving Scanner.
- [ ] Trace one detent in each direction from the stock dispatcher through `0xFFEB280C` (screen test), `0xFFEB281A` (R1 = 2/3), `fn_mm_dial`, the existing getter readback, `fn_refresh_scanner`, menu paint and `fn_draw_scan_live`. Check `STUB_OPEN` 1 and 2, subpage 7 and MAIN A/B. If the branch is missed, find the actual menu caller first. If events arrive, distinguish unchanged readback from a skipped paint. Avoid adding a second handler for the same detent.
- [ ] Compare VOL on both bands at 00, 01, 18 and 39 with the stock volume window. Observe `0x00FF895F`, status hook cadence, menu paints and last painted value separately. If the byte is stale, follow the writer from stock VOL. If the callback stalls in the menu, use a proven menu refresh source. The numeric field needs a paint and valid data. The transient bar still needs clock ticks. Measure time to first paint and expiry.
- [ ] Use local, optional counters or debugger traces, remove diagnostics from normal builds. Capture one row per detent with input, route, before/after, first visible frame, any double-step and focus after return. Run ten CW then ten CCW, slow and fast, both bands, including the first detent after entry. Proposed target is exactly one step per slow detent and feedback within 150 ms. Preserve stock behavior in Safe Mode and outside custom pages.

### P0.2 · Make Scanner readable at a glance

Use the following **target** mapping for the contextual design. Keep all existing actions reachable through a secondary list before replacing the native ten-row hub. Give signal acquisition priority over background hints. Restore focus by action identity. A fresh signal must never turn a pending key press into a save or skip.

| State | Primary line and meter | DIAL | First actions | Exit |
|---|---|---|---|---|
| Ready VFO / PRG | Frequency, step and range, meter clear | Stock step, respect edges | Start, source, input | CLR returns to caller |
| Ready MR | Group/channel and name with frequency | Programmed channel | Start, source, channels | CLR cancels browsing without tuning |
| Sweeping | Direction and live frequency, separate moving sweep cue | Direction | Stop, direction, log | Stop once, keep source |
| Paused on RX | Frequency and live signal only while valid | Locked | Hold, skip once, save | Receiver resume policy stays intact |
| Held | Explicit lock, retain last tuning | Locked | Resume, skip once, save | Save/cancel returns to the same context |

- [ ] Fit 320 × 280. Prototype bands are header y=0..30, identity/frequency/signal 31..141, actions 144..246 and hints 249..279. Align the decimal point and baseline, reserve units and VOL, check 7-digit values, 6.25/8.33/12.5 kHz and longest MR names. Use supported glyphs. Prove native raster bounds with stock fonts before transplanting CSS sizes.
- [ ] Move a temporary volume indicator away from the focused action and preserve the permanent value. On the radio, distinguish stale samples from silence. Clear meter on stop, label sweep activity separately and never animate synthetic signal strength.
- [ ] Test Ready → Run → RX → Hold → Save/Cancel → Resume → Stop plus edge reversal, empty Pxx, full MR and missing SD. Record focus, previous page and steps before/after. The immediate shortcut costs one Right press instead of six/seven Down presses plus ENT from row zero.

### P1 · Remaining Beta 7 workflows

- [ ] **Channel browser and editor.** The previous FAV/REC labels changed a byte without filtering. This patch navigates MR groups 00–99 directly. Check sparse/empty groups, names, SKIP, end wrap, Cancel and invalid frequency without mutation. Restore optional Favorites only with real membership, explicit storage and empty states. Verify the supported groups on device separately from FM broadcast memories.
- [ ] **Quick Groups and Temp Avoid.** Show the actual link selection and how to restore the previous mask. The avoid counter increments on requests and clears on cancel. Verify expiry and repeated skips before displaying a count of active exclusions. Test switching MAIN mid-session.
- [ ] **RF Log.** The REC sort abbreviation can imply recording. Use localized Recent/Top, keep a separate recording state and preserve selection after new hits, wrap, sort and MW cancel. Both scanner paint and status code advance `MOD_OFF_SCAN_TICK`. Establish one measured time source before labeling durations in seconds. Compare a timed signal with scanner open/closed.
- [ ] **Memory Scope.** Keep the stock VFO waterfall. Demonstrate the added MR/DR behavior with identifiable neighbors, 31/41 bins, both pan directions and Fixed/Center. Clear history on source change, distinguish stopped from active, verify no false log entries and normal logging after stop. Verify WFM and Band B AM exclusions independently.
- [ ] **Tone and replay.** Label inspection as read-only, preserve band context and show a useful reason for unavailable actions. Test no card, recording, empty card and return from the stock player. Describe the present action as opening Voice Player. Instant playback remains pending.

## Review across the rest of the interface

This is a source and generated-gallery review of major workflows. Findings about stock controls describe interaction costs or test risks. Per-screen physical validation remains open. See [Phase G](hardware-acceptance.md#phase-g--beta-71-hardware-acceptance--receive-only-scan-benchmark-52e12770dat-bank-192343-44-hooks) and [the research log](RESEARCH_LOG.md).

| Area and evidence | Change or verification for the first release | Owner |
|---|---|---|
| Dual watch, single band, FM, DR. Stock operating screens must share limited space with status and transient audio controls. | Use the dual-watch study's stable MAIN rail and aligned digits. Test MAIN B, long names, DV callsigns, SQL/VOL, record and low battery together. Preserve warning visibility over optional BT/GPS/SD details. Keep dedicated FM controls legible. | #65 |
| Main menu list/grid, Essentials and About. More actions exist than fit in the original grid. | Verify all 13 actions are reachable or provide an explicit route to List. Restore page and selection after exiting an app. Updated stale QUICK help in this patch. Verify icon-to-action matching for FM, Picture and Scope. | #62 / #65 |
| QUICK and GPS. Static shortcuts compete with context-specific actions. | Keep one route to Scanner and Log in Main Menu. Verify stock GPS disabled, internal searching, valid fix, stale fix and external/manual position separately. Maintain focus by action when rows disappear. The prototype toggle illustrates the two extremes. | #62 / #68 |
| Stock group selection and tuning. Nested lists hide the cost of changing starting point. | Keep the stock route intact. Use direct Right access in Scanner. Test return from stock scan selection, editor, keyboard, Quick Save and full memory in both languages. Never silently commit a dial preview. | #62 |
| Spectrum, recording and scan labels. The Russian title clipped in the gallery. The recording and channel fixtures displayed unrelated actions. | Shorter title and corrected fixtures in this patch. Compare real menu labels, selected/unselected rows, recording and GPS status with each locale. Generated examples alone cannot establish stock behavior. | #62 / #65 |
| D-STAR, repeater lists, pictures and history. Long identities can hide the action or destination. | Keep FROM/TO visible, retain group and cursor after details, show no match and no fix distinctly. Preview CSV conflicts before accepting replacements. Test GW, picture reception and interrupted SD access. | #68 / #65 |
| Nearby and Monitor. A stale position or stale signal can appear current. | Show age/source and manual group fallback. Give Monitor a one-key exit, last-active marker and time window. Reuse measured events, keep relative units, verify missing SD. | #68 |
| SET, language, profiles, custom keys and sleep. A changed option can affect other screens. | Preview changed settings and their previous values before applying a profile. Restore focus on cancel, expose reset, wake without consuming a second command. Test EN/RU System and Display separately, speech, long strings and disabled rows. | #65 |
| Errors, confirmation, startup, recovery and release. | Verify selected button, effect of CLR, unsupported states and stock warning visibility across both themes. Exercise Safe Mode, return to stock, recording and receive regression. Pin tested SHA and keep private builds off Pages. | #69 |

Milestones after [Beta 7](https://github.com/grayhex/ID52Mod/issues/62) are [Beta 8](https://github.com/grayhex/ID52Mod/issues/68), [Beta 9](https://github.com/grayhex/ID52Mod/issues/65) and [RC](https://github.com/grayhex/ID52Mod/issues/69). For each view collect EN/RU × Night Amber/Daylight Teal at native size, empty/normal/error states and a short physical input sequence. Keep separate columns for prototype, native test and device result.
