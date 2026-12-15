"""
Build lang/fonts.json for the Thai pack.

Each Pebble font slot gets a Thai weight chosen to match the stroke width of
the stock Latin bitmap font in that same slot (measured from the Renaissance
.pbff files: 1px stems at Gothic 14/18/24 regular, 2px at their bold and at
Gothic 28 regular, 3px at Gothic 28 bold).

Heights are then set so the Thai cap height matches the sizes already
approved on-device, stepping down if the mark stack would otherwise reach
into the descenders of the line above.

The Gothic slots are not all used at once. PebbleOS switches which slots it
draws notifications from with the notification text-size setting, in
title/body pairs. On the Pebble Time 2 (the Pebble 2 Duo's are in docs/CJ.md):

    Small    title 004 GOTHIC_18_BOLD   body 006 GOTHIC_24_BOLD
    Default  title 006 GOTHIC_24_BOLD   body 007 GOTHIC_28
    Large    title 008 GOTHIC_28_BOLD   body 009 GOTHIC_36

so a slot tuned badly only shows up on the settings that use it. Slots 002, 004, 009 and
010 were retuned after testing Small and Large on the watch.
"""

import json
import sys

import freetype

sys.path.insert(0, '.')
from utils.fontgen import FT_MONO_FLAGS, Font, FontType, THAI_LEVEL1, THAI_LEVEL2

# slot: (line box, target Thai cap height, weight file[, pixel height[, dilate]])
#
# A fourth element pins the pixel height instead of deriving it from the cap
# target. A fifth, if True, dilates the rendered glyphs by one pixel -- see
# Font.set_dilate() in utils/fontgen.py. A dilated slot also gets
# dilate_advance (Font.set_dilate_advance()): each letter is a pixel wider after
# dilating, and without a pixel more advance that pixel comes out of the gap to
# the next letter, which on the Pebble 2 Duo read as cramped. Combining marks
# keep their zero advance and are pulled back the same pixel, so they stay
# exactly where they sat over their base letters.
SLOTS = {
    # Gothic system fonts -- weight matched to the Latin stem width.
    "001": (14, 6, "NotoSansThaiCond-Light.ttf"),
    # The bold slots below Gothic 24 sit next to a 2px bold Latin, but Thai at
    # 11-14px has no weight that renders a consistent 2px stroke: measured at
    # 14px, Bold puts only 52% of straight strokes on 2px and leaves 35% at 1px,
    # and 15px fixes that but pushes the common tone marks flush against the
    # top of the line box. Regular at these sizes is a uniform 1px, so it is
    # dilated to a uniform 2px instead, at the same size and mark geometry.
    # Slot 004 is the notification title on the Small text-size setting.
    "002": (14, 6, "NotoSansThaiCond-Regular.ttf", None, True),
    "003": (18, 8, "NotoSansThaiCond-Light.ttf"),
    "004": (18, 8, "NotoSansThaiCond-Regular.ttf", None, True),
    "005": (24, 11, "NotoSansThaiCond-Light.ttf"),
    "006": (24, 11, "NotoSansThaiCond-Regular.ttf"),
    "007": (28, 12, "NotoSansThaiCond-Medium.ttf"),
    "008": (28, 12, "NotoSansThaiCond-SemiBold.ttf"),
    # Gothic 36 is the notification BODY on the Large text-size setting. Its
    # stems were measured off a photo of the watch at 2px (3px for bold), as
    # there is no Renaissance .pbff at 36px. Medium at 27px put only 38% of
    # straight strokes on 2px and most of the rest at 3px; Regular at 28px puts
    # 90% there, and SemiBold at 28px puts 80% on the bold slot's 3px against
    # Bold's 30%. Both heights are pinned, since 28px is where the strokes line
    # up and 27px is not.
    "009": (36, 16, "NotoSansThaiCond-Regular.ttf", 28),
    "010": (36, 16, "NotoSansThaiCond-SemiBold.ttf", 28),
    # Display fonts -- weight follows the name of the Latin face they replace.
    "011": (18, 8, "NotoSansThaiCond-Light.ttf"),
    "012": (30, 13, "NotoSansThaiCond-Bold.ttf"),
    "013": (34, 14, "NotoSansThaiCond-Light.ttf"),
    "014": (34, 14, "NotoSansThaiCond-Medium.ttf"),
    "015": (42, 18, "NotoSansThaiCond-Bold.ttf"),
    "016": (42, 18, "NotoSansThaiCond-Light.ttf"),
    "017": (42, 18, "NotoSansThaiCond-Medium.ttf"),
    "018": (21, 8, "NotoSansThaiCond-Regular.ttf"),
    "019": (49, 22, "NotoSansThaiCond-Bold.ttf"),
    "020": (28, 12, "NotoSansThaiCond-Bold.ttf"),
}


def cap_height(path, size):
    face = freetype.Face('ttf/' + path)
    face.set_pixel_sizes(0, size)
    face.load_glyph(face.get_char_index(ord('ก')), FT_MONO_FLAGS)
    return face.glyph.bitmap.rows


def size_for_cap(path, target, lo=7, hi=48):
    best = lo
    for size in range(lo, hi + 1):
        if cap_height(path, size) <= target:
            best = size
    return best


def headroom(path, box, height):
    """Blank rows left above the tallest tone mark once it has been raised."""
    font = Font(FontType.TTF, 'ttf/' + path, '', height, 32640, False)
    font.set_heightoffset(box - height)
    font.compute_thai_mark_raise(0)
    best = 99
    for codepoint in THAI_LEVEL2:
        gindex = font.face.get_char_index(codepoint)
        if gindex == 0:
            continue
        font.face.load_glyph(gindex, FT_MONO_FLAGS)
        top = (height - font.face.glyph.bitmap_top + (box - height)
               - font.thai_mark_raise.get(codepoint, 0))
        best = min(best, top)
    return best


variants = {}
print(f"{'slot':>5s} {'box':>4s} {'weight':>10s} {'px':>3s} {'cap':>4s} "
      f"{'head':>5s} {'need':>5s}")
for slot, spec in sorted(SLOTS.items()):
    box, target_cap, ttf = spec[:3]
    pinned = spec[3] if len(spec) > 3 else None
    dilate = spec[4] if len(spec) > 4 else False
    # The line above descends about box/6 into this line.
    need = round(box / 6)
    if pinned is not None:
        height = pinned
    else:
        height = size_for_cap(ttf, target_cap)
        while height > 7 and headroom(ttf, box, height) < need:
            height -= 1
    variants[slot] = {
        "ttf": ttf,
        "height": height,
        "offset": box - height,
        "bold": False,
    }
    if dilate:
        variants[slot]["dilate"] = True
        variants[slot]["dilate_advance"] = True
    weight = ttf.replace('NotoSansThaiCond-', '').replace('.ttf', '')
    print(f"{slot:>5s} {box:4d} {weight:>10s} {height:3d} "
          f"{cap_height(ttf, height):4d} {headroom(ttf, box, height):5d} {need:5d}")

spec = json.load(open('lang/fonts.json'))
spec[0]['variants'] = variants
json.dump(spec, open('lang/fonts.json', 'w'), indent=4)
print("\nlang/fonts.json written")
