# Chinese and Japanese support

This document covers the CJ (Chinese, Japanese) extension of the Thai language
pack. The Thai side is documented in the main `README.md`; everything here is
about the Han, kana and CJK punctuation glyphs added on top of it.

**Status (15 Dec 2026):** built, and confirmed on a Pebble Time 2 at all three
notification text sizes (Small, Default, Large) and on a Pebble 2 Duo, after
slot 004 was retuned for it (see the slot table). Added to this repo in
December 2026 as `cj-thai-langpack.pbl`, alongside the Thai-only pack.

## What's in it

- **3,628 Chinese entries:** the 3,500 most frequent simplified characters (Jun
  Da's Modern Chinese frequency list) plus shared CJK punctuation and fullwidth
  forms. Listed in `lang/cn.txt`.
- **1,520 Japanese entries:** the kanji in the aozora top 3,000 that the Chinese
  list does not already cover, plus hiragana and katakana. Listed in
  `lang/jp.txt`.
- Filled into the ten Gothic slots, **001-010**. The display slots 011-020 carry
  Thai only.
- Pack size **2,976,687 bytes (about 3.0 MB)**, against 71 KB for Thai alone.
  For reference, pebble-lang-gen's own EN_JP_TH example is 2.7 MB.
- Korean and Traditional Chinese are not targeted, though the Japanese-only
  kanji happen to cover a share of Traditional forms.

## One codepoint, one bitmap

PebbleOS draws a single bitmap per codepoint. Chinese and Japanese disagree
about the shape of many shared Han codepoints (直 骨 每 令 and several hundred
others), and there is no way to give one codepoint two shapes.

So the split is explicit. Every shared codepoint lives in `lang/cn.txt` and gets
mainland Chinese shapes; only the kanji that are Japanese-*only* live in
`lang/jp.txt` and get Japanese shapes. Chinese reads correctly everywhere.
Japanese reads correctly except on the shared characters, where it sees Chinese
shapes -- recognisable, slightly foreign-looking. Swapping the priority is a
small change in `make_cj_charsets.py`.

## The notification text-size setting picks different slots

PebbleOS does not scale one font for the notification text-size setting; it
switches which slots it draws from, in title/body pairs. On the Pebble Time 2:

| Text size | Title | Body |
|---|---|---|
| Small | 004 GOTHIC_18_BOLD | 006 GOTHIC_24_BOLD |
| Default | 006 GOTHIC_24_BOLD | 007 GOTHIC_28 |
| Large | 008 GOTHIC_28_BOLD | 009 GOTHIC_36 |

So a slot left unfilled or badly tuned shows up only on the settings that use
it. (The Small body was first read off photos as slot 005; the firmware source
and a later photo of bold body text at Small both show 006.) That is
why the problems below were found one setting at a time, and why any future
change needs testing at all three sizes.

Gothic 36 (009/010) is new to the Pebble Time 2. There is no Renaissance `.pbff`
for it, so its metrics were measured off photos of the watch: 2px stems (3px
bold), and the cap sitting on the bottom of the line box exactly as at 14, 18,
24 and 28px.

## Why pixel fonts, at every size

An outline font rasterised to 1 bit cannot hold a 2px stroke reliably at these
sizes. Its design stroke lands near 1.5px, and whether a given stroke rounds to
1 or to 2 depends on where it falls on the pixel grid -- so a character comes
out with most strokes at 2px and one or two at 1px. That is the most visible
rendering defect there is: a thin stroke among thick ones reads as a faint or
broken line, where a thick stroke among thin ones reads as part of the design.
On the watch it showed up as the top bar of 王, then the top bars of 庆 and 床
and the left stem of 忠.

Measured over 150 characters:

| approach | glyphs with all straight strokes equal |
|---|---|
| Noto Sans SC, autohinted, wght 500 at 20px | about 2% |
| Noto Sans SC, unhinted, best weight at a 2px target | 16% |
| Noto Sans SC, unhinted, best weight at a 1px target | 66% |
| **Ark Pixel at 22-24px** | **no thin strokes at all** |

Raising the pixel size does not rescue the outline font, because its stroke
scales up with it. Dropping to 1px works but leaves the CJ far lighter than the
Latin and Thai beside it.

A pixel font cannot fail this way: its strokes are whole pixels by construction,
so scaling it multiplies every stroke by the same factor and none can round
down. But only some scales are clean. Measured for Ark Pixel:

- clean (no thin strokes): 12, 18, 21-24, 30, 33-36px
- mixed: 13-17, 19-20, 25-29px

Never pick a CJ size by percentage. `make_cj_fonts_json.py` measures every
size it writes and warns if one would produce a thin stroke.

## The slot table

| Slot | Latin face | Latin stem | CJ font px | CJ body | CJ stroke |
|---|---|---|---|---|---|
| 001 | Gothic 14 | 1px | 12 | 11px | 1px |
| 002 | Gothic 14 bold | 2px | 12 | 11px | 1px |
| 003 | Gothic 18 | 1px | 12 | 11px | 1px |
| 004 | Gothic 18 bold | 2px | 15 | 14px | mixed 1-2px |
| 005 | Gothic 24 | 1px | 18 | 17px | 2px |
| 006 | Gothic 24 bold | 2px | 18 | 17px | 2px |
| 007 | Gothic 28 | 2px | 24 | 22px | 2px |
| 008 | Gothic 28 bold | 3px | 24 + dilate | 23px | 3px |
| 009 | Gothic 36 | 2px | 24 | 22px | 2px |
| 010 | Gothic 36 bold | 3px | 30 | 28px | 3px |

Where the CJ stroke differs from the Latin stem, it is because no clean option
exists: a 2px Han stroke needs a 17px body, which does not fit a 14px box (002),
and the smallest clean 2px size is 18px, used for 005 against a 1px Latin. Both
were checked on the watch and accepted.

Slot 004 is the one slot with no clean option at all, and it accepts mixed
strokes. It is the notification title on the Pebble 2 Duo's Small and Default
settings (and the Time 2's Small). At 18px, the only size near it with an even
2px stroke, its CJ was 17px against an 11px Latin cap, about 1.55x, and read as
too tall on the Duo. At 12px it is the right height but 1px, too light next to
the bold Latin. Every size between mixes 1px and 2px, and no thickening of the
12px glyphs survives: plain dilation closes a counter in 40% of characters, and
gap-preserving variants clog the dense ones (忠's top box turns solid). 15px was
picked by eye from mock-ups as the compromise: 14px of body, about 1.27x the
cap, with roughly 45% of straight strokes at 2px and 38% at 1px.
`tools/packcheck.py` lists the slot under `ACCEPTED_THIN` so the report notes
this instead of failing.

The CJ in the large slots is taller than the Latin next to it, at about 1.2x
the cap height. That is deliberate, and it is the Thai trade in reverse: Thai is
set smaller than the Latin to fit its mark stacks; Han is set larger to have
room for its strokes.

Headings (006) sit a clear size below the body (007). At 22px the Han was so
close to the body's 24px that a heading with no Latin or Thai in it did not read
as a heading, and it was wide enough to wrap onto a second line. 18px is a clear
step down, 18% narrower, and still holds the 2px stroke.

## Three fonts per character

Each character list names a *chain* of fonts, and `build.py` takes each glyph
from the first font in the chain that actually has it:

```
#font:ArkPixelCN,Cubic11CN,NotoSansSC
```

- **Ark Pixel** (12px design grid) is the primary font. It is still filling in
  coverage: it lacks 150 of the Chinese and 182 of the Japanese characters.
- **Cubic 11** is a second pixel font that covers 149 and 181 of those. Being a
  pixel font, it scales the same way and holds the same strokes, so the gaps fill
  without a visible change of texture.
- **Noto Sans SC/JP** sits last, for the one or two characters neither pixel
  font has. It is only ever asked for 1px strokes, where rounding has nowhere to
  go wrong, with its wght chosen by measurement (`pick_weight()` sweeps 100-800
  and scores the share of straight strokes at the target width, penalising any
  thinner). Diagonals are excluded from that measurement, since a 1-bit diagonal
  is a staircase whose runs are 1-2px at any weight.

Subsetting a variable font resets its default instance to the axis minimum, so
`build.py` always sets `wght` explicitly; a variable font with no `wght` in its
variant renders at Thin.

## Hinting is per font

Forcing FreeType's autohinter is what made the Thai stems consistent. On Han it
does the opposite: three or four horizontal strokes compete for the same few
pixel rows, the hinter snaps some to 2px and leaves the rest at 1px. So hinting
is now set per font (`Font.set_hinting()`, `"hinting"` in `lang/fonts.json`).
Thai and Latin keep `auto`; CJ uses `none`.

## Reaching 3px: dilation

Gothic 28 bold and Gothic 36 bold have 3px stems. The pixel fonts only draw a
native 3px stroke at 30px and up -- which fits the 36px box (010 uses Ark Pixel
at 30px) but not the 28px one.

Slot 008 gets there by **dilation**: every set pixel is ORed into its right,
lower and lower-right neighbours, turning a uniform 2px bitmap into a uniform
3px one, at 23px of body. The older `fauxbold` cannot do this, because it only
widens horizontally and so leaves horizontal strokes thin.

Dilation is only safe where counters survive it. At 24px it closes no counters
across a 150-character sample; at 18px or 12px it closes 40%. So it is set per
size group and checked, never applied wherever 3px is wanted.

Dilation must not touch the glyph's advance. A dilated glyph grows into its side
bearing; widening the advance instead breaks combining marks, which carry an
advance of zero on purpose. This shipped once: Thai tone marks (◌่ ◌้ and the
rest) each walked the pen forward a pixel, and a syllable like วันที่ยุ่ง, with
five marks, drifted visibly off its base letters. The same dilation is used on
the Thai side for slots 002 and 004; see section 5 of `README.md`. There, an
opt-in `dilate_advance` gives spacing letters their pixel back while keeping
the marks in place; the CJ slots don't use it, since Han has wide side
bearings to grow into.

## Sitting on the Latin baseline

Han characters have no ascender or descender, so they cannot be positioned the
way a Latin or Thai font is. `make_cj_fonts_json.py` reads the cap top and cap
height of `H` from each slot's Renaissance `.pbff`, works out where that slot's
Latin baseline falls, and records a per-slot `shift` that drops the CJ bitmaps
onto exactly that line. Gothic 36, with no `.pbff`, is assumed to follow the
same rule as every measured size: cap bottom on the bottom of the line box.

The pipeline forces each font's `height + offset` to equal the slot's line box,
which leaves pixel height as the only lever on vertical position. `shift` is a
separate one-pixel-resolution nudge in `glyph_bits_ttf`. Dilation lifts its
glyph a row as it grows downward, so the bottom ink row, and therefore the
shift, is unaffected.

## Changes to the upstream pipeline

On top of the Thai work, `build.py` and `utils/fontgen.py` gained:

1. **Font chains.** `#font:` takes a comma-separated list, and each glyph comes
   from the first font in the list that has it.
2. **Mixed pixel heights per slot.** Fonts in one slot must share a *line box*,
   not a height; the packed header height is the tallest font in the slot.
3. **Priority order.** `"priority"` in `lang/fonts.json` sets which font gets
   first refusal on a shared codepoint.
4. **`wght` per variant** for variable fonts (`Font.set_weight`).
5. **`shift` per variant**, a baseline nudge (`Font.set_baseline_shift`).
6. **`hinting` per font** (`Font.set_hinting`): `auto`, `native` or `none`.
7. **`dilate` per variant** (`Font.set_dilate`).
8. The Thai mark raise is skipped for fonts marked `"script": "cj"`.

With the CJ entries removed from `lang/fonts.json`, this code builds the
published Thai-only pack byte-for-byte.

## Rebuilding

The committed subsets in `ttf/*subset.ttf` are enough for a normal build:

```
pip install freetype-py fonttools --break-system-packages
python make_fonts_json.py      # Thai slot table
python make_cj_fonts_json.py  # CJ slot table; slow, several minutes
python build.py                # writes build/langpack.pbl
python tools/packcheck.py report build/langpack.pbl
```

`make_cj_fonts_json.py` is slow because it renders the sample at 29 weights
per outline-font slot. Both generators regenerate the committed
`lang/fonts.json` byte-for-byte, so re-running them is safe.

To change the character set, fetch the full source fonts first (about 60 MB,
not committed):

```
bash scripts/fetch_source_fonts.sh
python make_cj_charsets.py    # regenerates lang/cn.txt and lang/jp.txt
python make_cj_ttf.py         # subsets the source fonts into ttf/
```

`CN_COUNT` and `JP_COUNT` at the top of `make_cj_charsets.py` set the coverage.
`scripts/source_fonts.sha256` holds the checksums of the source fonts that
reproduce the committed subsets exactly (verified 14 Dec 2026); if the fetch
script prints different sums, upstream has changed a font.

Sources, all SIL OFL 1.1:
[Noto Sans SC](https://github.com/google/fonts/tree/main/ofl/notosanssc),
[Noto Sans JP](https://github.com/google/fonts/tree/main/ofl/notosansjp),
[Ark Pixel](https://github.com/TakWolf/ark-pixel-font) (release 2026.02.27,
12px proportional, `zh_cn` and `ja`),
[Cubic 11](https://github.com/ACh-K/Cubic-11).

## Known limitations

- **Slots 011-020 have no CJ.** They are the display faces (Bitham, Roboto
  Condensed, Droid Serif) used by watchfaces, not notifications, so a watchface
  that prints CJ shows wildcard boxes. Filling them would add roughly 2 MB.
- **Slot 002 has 1px CJ** against 2px bold Latin. Nothing clean fits a 14px box.
- **Slot 004 has mixed 1px/2px CJ strokes**, by choice; see the slot table.
- **Titles are wider than before.** A test title rendered at 166px of the 200px
  screen at the Small setting, so long mixed-script titles wrap a word sooner.
- **Only 007/008/009 are an exact doubling** of Ark Pixel's 12px grid. At 18px
  the odd diagonal or dot compresses by a pixel; straight strokes are unaffected.
- **The stock Latin at Gothic 36 is itself flawed** (the bowl of `a` and the
  spine of `s` merge into blobs). This is the firmware font, not this pack: the
  pack ships no Latin glyphs, and Renaissance has no 36px size. Left alone.

## Pebble 2 Duo

Tested on hardware in December 2026. The first test found the notification
title (slot 004) too tall in Chinese and cramped in Thai on the Small and
Default settings; slot 004 was then retuned (15px CJ, and `dilate_advance` for
the Thai), and the result looked fine on the watch. Checked against the
PebbleOS source (coredevices/PebbleOS, 14 Dec 2026), the same `.pbl` is valid
on both watches, and no new sizes are needed:

- **Same slot numbering.** The language-pack resource list is defined once, in
  the base resource map (`pebble/resources/normal/base/resource_map.json`,
  `"lang"`), and neither the Duo's board (asterix) nor the Time 2's (obelix)
  overrides it. The Gothic 36 slots (009/010) were added to that shared list
  in commit e61256b (June 2026), which every current firmware line (4.27.x,
  4.30.x, 4.48.x) contains.
- **No model check.** The firmware's language-pack service does not check
  which watch a pack was built for.
- **Same fonts, smaller subset.** The Duo uses the same Gothic system fonts at
  the same pixel sizes, so every glyph renders pixel for pixel as on the Time 2.
  Its screen is 144px wide at 175 ppi (Time 2: 200px at 202 ppi), so text is
  about 15% larger physically and lines wrap sooner.

What does change is the text-size mapping. Each platform has a default content
size (`s_platform_default_content_sizes` in `pebble/src/shell/system_theme.c`):
Medium on the Duo (flint), Large on the Time 2 (emery). The setting moves one
step either side of it. The notification card's fonts per content size
(`pebble/src/shell/system_theme_style.c`, and since December 2026
`s_notification_styles` in `notification_layout.c`) then give:

| Setting | Duo title | Duo body | Time 2 title | Time 2 body |
|---|---|---|---|---|
| Small | 004 GOTHIC_18_BOLD | **003 GOTHIC_18** | 004 GOTHIC_18_BOLD | 006 GOTHIC_24_BOLD |
| Default | 004 GOTHIC_18_BOLD | 006 GOTHIC_24_BOLD | 006 GOTHIC_24_BOLD | 007 GOTHIC_28 |
| Large | 006 GOTHIC_24_BOLD | 007 GOTHIC_28 | 008 GOTHIC_28_BOLD | 009 GOTHIC_36 |

The Duo never uses Gothic 36 in notifications. Its Default and Large settings
use the same slot pairs as the Time 2's Small and Default, which are already
approved. **Its Small setting is the only new case:** the body comes from slot
003, which no notification on the Time 2 uses. Slot 003's CJ is Ark Pixel at
12px, the same height as the Latin capitals (11px ink against an 11px `H`;
every other body slot is about 1.2x), while the title above it, slot 004, has
14px CJ, so the body's CJ is expected to look a little small next to the
title. It looked fine in a first round of testing on the Duo but has not had a
dedicated check. If it ever needs a fix, that is a retune of slot 003 only,
which the Time 2 would not notice in notifications.

**Resolved discrepancy.** The table near the top of this document first gave
the Time 2's Small body as slot 005 (GOTHIC_24), read off photos. The firmware
source gives GOTHIC_24_BOLD (slot 006), both in the September 2026 code and
now, and a photo of the Time 2 at Small (December 2026) shows bold body text,
so 006 is right and the table has been corrected. Both slots were filled and
tuned, which is why it made no visible difference.
