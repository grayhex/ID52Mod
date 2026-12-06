# UI-04: Menu label ownership, icon prefixes, and Russian localization

This trace documents the UI-04 expansion of verified Japanese-branch Russian display labels across original ID-52A/E releases **1.26** and **1.27** (`17 -> 97` fixed-size substitutions). The [release manifests](../../manifests) record the verified DAT and decoded component SHA-256 hashes. Mapped component 1 addresses begin with `0xffe` or `0xfff` (`file_offset = va - 0xffe00000`). All 32-bit pointers and words are big-endian. Every traced pointer slot, target string address, and string span is byte-identical between 1.26 and 1.27; traced code in 1.26 shifts by `+8` bytes relative to 1.27.

## Menu-record structure and icon-prefix preservation

Component 1 stores localized menu strings in three verified record families:

1. **Menu-node headers and icon-prefixed list items (`0x26d50..0x28550`):** Each node carries four string pointers:
   - `+0x00`: English screen header (e.g. `0x27574` -> `"DISPLAY"`)
   - `+0x04`: English list item with a leading 1-byte icon index `0x01..0x18` (e.g. `0x27578` -> `"\x0bDisplay"`)
   - `+0x0c`: Japanese screen header (e.g. `0x27580` -> `"ディスプレイ設定"`)
   - `+0x10`: Japanese list item with the same leading 1-byte icon index (e.g. `0x27584` -> `"\x0bディスプレイ設定"`)
   The settings list renderer at `0xfff1e231..0xfff1e27d` draws icon role `icon_index + 0x100` (normal) or `+ 0x11a` (selected) via `0xfff117b4`, then calls `0xfff090bc` to select the row text style (`240 px` horizontal budget with `36 px` icon and `12 px` chevron; `260 px` text-only). In [`src/id52mod/ui_labels.py`](../../src/id52mod/ui_labels.py), `resolve_label()` checks whether the stock string begins with a control byte `0x01..0x1f` and advances `start` by 1 byte so the icon-index byte is **never modified**.
2. **Quick-menu records (`0x1c200..0x1f400`, stride `0x3c`):** Adjacent `(English_ptr, Japanese_ptr)` pairs for operating, scan, recording, FM Radio, memory, GPS, and DR actions.
3. **Settings-item records (`0x20900..0x20a40` and `0x2b200..0x30500`, stride `0x44`):** English pointer at `+0x00`, Japanese pointer at `+0x0c` (for SD Card, Band Scope, Display, Sounds, Time, D-STAR / DR, and Audio items).

## Ownership, byte-budget, and pixel-width gates

Every one of the **97** entries in `LABEL_POINTERS` satisfies all five automated gates on both 1.26 and 1.27:

1. **Verified pointer ownership:** 95 entries have unique aligned 32-bit pointer ownership (`count == 1`), and two `SET` pair entries were explicitly verified by binary context inspection so every `SET` list row and opened section header agree in language:
   - `set.scope.item` (`0x26da4 -> 0xffe54b01`, `"\x18スコープ設定"`, preserving leading `0x18` icon byte): the only extra 4-byte hit `0xffe54b09` at `0x72e48` lies inside the RX machine-code / high-entropy region (`0x72e38..0x72e5c`) and points into the **second byte** of the 2-byte Shift-JIS katakana character `プ` (`0x83 0x76`), confirming it is a coincidental code pattern rather than a string pointer.
   - `set.callsign.hdr` (`0x26f20 -> 0xffe54c27`, `"コールサイン"`): all three aligned pointers (`0x26f20`, `0x28420`, `0x28480`) are `"CALL SIGN"` menu/editor headers paired with `"CALL SIGN"` / `"CALL SIGN:"`, so translating `0x54c27` to `"Позыв."` keeps both the `SET` root entry (`set.callsign.item`) and all Call Sign headers semantically consistent.
2. **Exact Shift-JIS byte budget:** `len(russian.encode("shift_jis")) + 1 <= slot_size` (excluding any preserved leading `0x01..0x1f` icon-prefix byte), padded with NUL bytes to the exact original span.
3. **Zero missing glyphs:** Validated against both native 4-bpp UI fonts (`Font 3` `21 px` and `Font 4` `27 px`), all rendered with baseline-locked Inter 4.1 SemiBold masks (`examples/night-amber/typography.py`).
4. **Horizontal clipping budget:** Every Russian string measures `<= 119 px` in Font 3 (`operator_ui.py` enforces `<= 240 px` for icon+text rows).
5. **Untouched boundaries:** English strings, speech-language options, and the shared system/display language selector names remain completely untouched (`selector renaming` and `longer-string relocation` stay gated out of scope; users select the stock Japanese display/system language branch).

## Summary of verified UI-04 label groups (97 total)

| Group | Count | Sample keys & Russian substitutions |
|---|---:|---|
| Display & System (existing) | 6 | `display.backlight` (`Подсв.`), `display.background` (`Фон`), `display.contrast` (`Контр.`), `display.language` (`Язык`), `system.language` (`Сис. яз`), `opening-picture` (`Заставка`) |
| Band Scope Quick & Setup (existing) | 11 | `scope.quick.open` (`Спектр`), `scope.setup.waterfall` (`Водопад`), `scope.setup.waterfall-speed` (`Темп строк`), `scope.setup.fix-center` (`Центр FIX`) |
| Settings (`SET`) root headers & icon items | 30 | `set.tone.*` (`DUP/Тон`), `set.scan.*` (`Сканер`), `set.scope.*` (`Спектр`), `set.callsign.*` (`Позыв.`), `set.speech.*` (`Речь`), `set.log.*` (`Журнал`), `set.display.*` (`Дисплей`), `set.sounds.*` (`Звуки`), `set.time.*` (`Часы`), `set.bluetooth.*` (`BT опции`), `set.others.*` (`Ещё`) |
| Quick Menu (Operating, Scan, Rec, FM, DR, Mem) | 24 | `quick.tx-power` (`Мощн.`), `quick.voice-tx` (`TX реч.`, 11 B / 66 px), `quick.skip-all-on` / `off` (`Все SKIP+` / `Все SKIP-`), `quick.play-folder` / `files` (`Play папка` / `Play файлы`), `quick.temp-skip-set` (`Пропуск`), `quick.temp-skip-clr` (`Сброс SKIP`), `quick.rec-start` (`Запись`), `quick.fm-open` (`FM радио`), `quick.manage-mem` (`Память`) |
| SD Card, Display, Sounds, Time, DR & Audio | 26 | `sd.format` (`Формат`), `display.dim-bright` (`Яркость`), `display.rx-cs` (`RX позывной`), `display.open-msg` (`Приветствие`), `display.single-band` (`1 диапазон`), `sounds.scan-beep` (`Тон сканера`), `time.auto-off` (`Автовыкл`), `dr.rpt1-cs` (`Репитер 1`), `audio.fm-save` (`Эконом FM`) |

## Reproduce

Follow the [pinned Ghidra setup](ghidra.md) with verified official ID-52A/E 1.26 and 1.27 unpacked under `$lab/v126` and `$lab/v127`:

```sh
mkdir -p "$lab/projects"
for version in 126 127; do
  "$GHIDRA_DIR/support/analyzeHeadless" "$lab/projects" "id52-ui04-$version" \
    -import "$lab/v$version/component1.bin" \
    -loader BinaryLoader -loader-baseAddr 0xffe00000 \
    -processor RX:BE:32:RXv2 -noanalysis \
    -scriptPath "$PWD/tools/ghidra" -postScript InspectId52MenuLabels.py "$version"
done
```
