# Reusing the Japanese display choice for Russian

The [ID-52A/E Advanced Manual](https://www.icomjapan.com/support/manual/3412/), pages 12-13 and 12-28, distinguishes three settings. **SPEECH Language** controls spoken announcements. **System Language** enables the double-byte character path when set to Japanese. **Display Language** becomes visible in that system mode and selects the English or Japanese UI strings. The existing Japanese display branch can use the Cyrillic glyphs identified in the [font study](localization.md). In the stock flow, Japanese must be selected for both system and display language to use this branch.

## Shared option records

The verified 1.26 and 1.27 component 1 images contain these records at identical file offsets. The last column is a raw field. Its differing value alone does not establish a third locale.

| Setting | Record | Option pointer field | Setting field at +0x2c | Raw byte at +0x3c |
|---|---:|---:|---:|---:|
| SPEECH Language | `0x2bd84` | `0x2bdac` | `0x0003d6b1` | 1 |
| Display Language | `0x2e6f4` | `0x2e71c` | `0x0003d684` | 1 |
| System Language | `0x2e738` | `0x2e760` | `0x0003d6ba` | 2 |

All three pointers reference `0xffe29d70`, component 1 offset `0x29d70`. That area contains English and Japanese label pairs `["English", "Japanese", "英語", "日本語"]`. The two words immediately after that pair point to `Date` and `GPS Information`. Extending the table in place would consume neighboring records. Changing its existing Japanese labels would also rename the speech option. Separating the display choices from speech requires proving space for a replacement option table and tracing the two display callers.

## Bounded Russian label patch

The Night Amber recipe now includes six substitutions in independently referenced Japanese UI label spans. The option directory, the English labels, the speech record, the stored settings fields and executable code remain outside the edit ranges. The native selector still reads **Japanese**. Selecting the Japanese display branch on the experimental decoded input is the intended route to the partial Russian strings. This route has been checked against the manual and static records, with bitmap previews rendered offline.

| UI title | JP pointer word | Original string offset | Capacity with NUL | Replacement |
|---|---:|---:|---:|---|
| Backlight | `0x2dfa4` | `0x57a83` | 13 | Подсв. |
| Background Color | `0x2e13c` | `0x57b2a` | 7 | Фон |
| Contrast | `0x2e180` | `0x57b3a` | 13 | Контр. |
| Display Language | `0x2e714` | `0x57daa` | 9 | Язык |
| System Language | `0x2e758` | `0x57dc3` | 13 | Сис. яз |
| Opening Picture | `0x20cc4` | `0x53751` | 17 | Заставка |

In both verified components, each Japanese span has one aligned pointer to its start and no aligned pointer into its interior. Each replacement uses Shift-JIS, adds a NUL and zero-fills only the rest of the original span. The [operator trace](operator.md#russian-text) lists 11 additional verified titles for Quick and scope settings. Russian labels that exceed these spans require shorter wording or a separately verified relocation.

## Reproduce the offline selector

Unpack a verified official release and run the following command using fresh private output storage. Open the generated `index.html`. Use Up/Down to move, Enter to confirm and Escape to restore the previous highlight. The prototype switches between English and Russian, including the language-menu title. It stores no radio setting.

```sh
python3 tools/id52_research.py language-menu \
  "$lab/original/component1.bin" "$lab/original/component4.bin" "$lab/language"
```

The generated `language-records.json` includes the stock records and prototype choices. The [Night Amber patch review](../night-amber.md) also writes `labels.json` and `labels.png` showing the actual six byte-level substitutions. The two-option prototype models the desired future name and the byte patch provides the partial Russian display path. Renaming the native selector while preserving speech remains a separate step.
