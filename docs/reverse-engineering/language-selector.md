# Reusing the Japanese display choice for Russian

The [ID-52A/E Advanced Manual](https://www.icomjapan.com/support/manual/3412/), pages 12-13 and 12-28, distinguishes three settings. **SPEECH Language** controls spoken announcements. **System Language** enables the double-byte character path when set to Japanese. **Display Language** becomes visible in that system mode and selects the English or Japanese UI strings. The existing Japanese display branch can use the Cyrillic glyphs identified in the [font study](localization.md). In the stock flow, Japanese must be selected for both system and display language to use this branch.

## Shared option records

The verified 1.26 and 1.27 component 1 images contain these records at identical file offsets. The last column is a raw field. Its differing value alone does not establish a third locale.

| Setting | Record | Option pointer field | Setting field at +0x2c | Raw byte at +0x3c |
|---|---:|---:|---:|---:|
| SPEECH Language | `0x2bd84` | `0x2bdac` | `0x0003d6b1` | 1 |
| Display Language | `0x2e6f4` | `0x2e71c` | `0x0003d684` | 1 |
| System Language | `0x2e738` | `0x2e760` | `0x0003d6ba` | 2 |

All three pointers reference `0xffe29d70`, component 1 offset `0x29d70`. That area contains English and Japanese label pairs `["English", "Japanese", "英語", "日本語"]`. The two words immediately after that pair point to `Date` and `GPS Information`. Extending the table in place would consume neighboring records. Changing its existing Japanese labels would also rename the speech option.

### Exact 68-byte settings record structure & isolation / relocation feasibility

Inspecting the 68-byte (`0x44`) settings descriptor records at `0x2bd84` (`SPEECH Language`), `0x2e6f4` (`Display Language`), and `0x2e738` (`System Language`) together with exhaustive code-literal scans across both 1.26 and 1.27 ([tools/ghidra/InspectId52PalettesAndMenus.py](../../tools/ghidra/InspectId52PalettesAndMenus.py)) establishes:

| Field offset | Meaning | `SPEECH Language` (`0x2bd84`) | `Display Language` (`0x2e6f4`) | `System Language` (`0x2e738`) |
|---:|---|---|---|---|
| `+0x14` | English title pointer | `0xffe5720f` (`SPEECH Language`) | `0xffe57d99` (`Display Language`) | `0xffe57db3` (`System Language`) |
| `+0x20` | Japanese title pointer | `0xffe5721f` (`スピーチ言語`) | `0xffe57daa` (`表示言語`) | `0xffe57dc3` (`システム言語`) |
| `+0x28` | Option-table pointer | `0xffe29d70` | `0xffe29d70` | `0xffe29d70` |
| `+0x2c` | RAM setting byte address | `0x0003d6b1` | `0x0003d684` | `0x0003d6ba` |
| `+0x3c` | Setting flags / mode word | `0x01000000` | `0x01000000` | `0x02000000` |

1. **Zero direct code literals:** Across the entire executable code space (`0xffe80000`–`0xfff90000`) of both 1.26 and 1.27, there are **0** direct 32-bit references to `0xffe29d70`, `0xffe2bd84`, `0xffe2e6f4`, `0xffe2e738`, `0x0003d6b1`, `0x0003d684`, or `0x0003d6ba`. In data space (`0xffe00000`–`0xffe80000`), `0xffe29d70` is referenced **exclusively** by the three `+0x28` option-table pointer fields (`0x2bdac`, `0x2e71c`, `0x2e760`).
2. **Candidate erased `0xFF` flash space in `component1.bin`:** Offset `0x18fdcc`–`0x1fd800` (`449,076` bytes, `VA 0xfff8fdcc`–`0xffffd800`, below the `0xffffe000` resident boot block) is pure `0xFF` erased flash in both 1.26 and 1.27, with `0` direct 32-bit literals observed in the main `0xffe80000`–`0xfff90000` code scan. Because startup/data (`0xffe00430`–`0xffe80000`), resident boot (`0xffffe000`–`0xffffffff`), and computed/table-based flash-layout checks must also be audited before writing outside original string spans, treat `0xfff8fdcc`–`0xffffd800` as a **candidate relocation area pending full cross-image audit and hardware validation** rather than a proven-unreferenced region.
3. **Pointer-only design for selector isolation & longer Russian strings:**
   - **Isolating `Display Language` from `SPEECH Language`:** Once the relocation range passes full cross-image and hardware checks, writing a 4-pointer option table (`["English", "Russian", "Английский", "Русский"]`) into candidate `0xfff8fdcc+` space and repointing **only** `0x2e71c` (`Display Language +0x28`) would isolate the display selector label without touching `0x2bdac` (`SPEECH Language`), `0x2e760` (`System Language`), RAM storage (`0x0003d684`, two-value `0/1` validation preserved), or executable code.
   - **Safe relocation for longer Russian titles:** Because the menu renderer (`0xfff121d7 -> 0xfff10fae`) dereferences each 32-bit big-endian string pointer and clips horizontally to `rect.right`, longer NUL-terminated Shift-JIS strings can be relocated once the target flash window is verified end-to-end by updating only their single aligned pointer word.
4. **Hardware gate:** The default offline `current` recipe currently keeps all 95 Russian substitutions strictly **in-place within original byte capacities** (zero pointer relocation, zero flash-slack writes) until pointer relocation and selector renaming are validated on physical hardware under [UI-07](../hardware-acceptance.md).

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
