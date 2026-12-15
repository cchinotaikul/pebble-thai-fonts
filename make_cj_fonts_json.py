"""
Add the CJ entries to lang/fonts.json.

Run this after make_fonts_json.py (which writes the Thai entry). The two scripts
touch different entries in the same file, so order matters only in that both must
have run at least once.

The core problem this solves is stroke weight consistency. An outline font
rasterised to 1 bit at 18-24px cannot hold a 2px stroke reliably: its design
stroke lands somewhere near 1.5px, and whether a given stroke rounds to 1 or 2
depends on where it happens to fall on the pixel grid. That produces characters
with one visibly thin bar among thick ones -- the most obvious rendering defect
there is. Measured over 150 characters, no combination of size and weight gets
past about 16% of glyphs having all their straight strokes the same width, and
raising the pixel size does not help, because the stroke scales up with it.

Pixel fonts do not have this problem. Their strokes are defined in whole pixels,
so at a multiple of their design size every stroke scales by the same factor and
none of them can round down: Ark Pixel at 22-24px draws every straight stroke at
exactly 2px.

So the large slots use pixel fonts scaled up rather than outline fonts at their
natural size, which is also why the CJ there is taller than the Latin next to it
-- the same trade as on the Thai side, in the other direction. Noto stays on the
end of the chain for the one or two characters no pixel font has, and is only
ever asked for 1px strokes, where rounding has no room to go wrong.
"""
import json
import sys

import freetype

sys.path.insert(0, '.')
from utils.fontgen import HINTING_MODES, load_pbff_file

# Han glyphs are rendered with hinting off. Forcing the autohinter -- which is
# what fixes Thai stroke consistency -- snaps some strokes of a character to 2px
# and leaves neighbours at 1px, so 王 comes out with a visibly thin top bar.
CJ_HINTING = 'none'

# slot: (line box, size group, renaissance pbff, Latin stem width in px)
#
# The notification text-size setting picks a PAIR of slots rather than
# scaling one font. On the Pebble Time 2:
#
#   Small    title 004 GOTHIC_18_BOLD   body 006 GOTHIC_24_BOLD
#   Default  title 006 GOTHIC_24_BOLD   body 007 GOTHIC_28
#   Large    title 008 GOTHIC_28_BOLD   body 009 GOTHIC_36
#
# so a slot left unfilled or badly tuned only shows up on the settings that use
# it. The Pebble 2 Duo uses different pairs; see docs/CJ.md.
# Leaving them empty is why CJ came out as wildcard boxes on that setting while
# Thai and Latin rendered.
#
# There is no Renaissance .pbff at 36px to measure, so its stem widths were read
# off a photo of the watch instead: Gothic 36 regular is 2px, and bold follows
# the 28px pair at 3px.
SLOTS = {
    "001": (14, 'small', "14", 1),
    "002": (14, 'small', "14_bold", 2),
    "003": (18, 'small', "18", 1),
    "004": (18, 'bold_small', "18_bold", 2),
    "005": (24, 'large', "24", 1),
    "006": (24, 'large', "24_bold", 2),
    "007": (28, 'larger', "28", 2),
    "008": (28, 'bold_larger', "28_bold", 3),
    "009": (36, 'largest', None, 2),
    "010": (36, 'bold_largest', None, 3),
}

# Pixel heights per size group, and the stroke width to aim for. The pixel fonts
# get whichever multiple of their own design grid fits the slot. These numbers
# are verified rather than assumed: the script measures the rendered strokes and
# warns if a table entry would produce a thin one.
#
# Noto is the fallback and always draws at 1px, so it is sized to sit level with
# the pixel fonts rather than to match them in weight, which it cannot do.
#
# Only some scales are clean. A pixel font holds its stroke width at whole
# multiples of its design size and at a few sizes in between, and turns mixed at
# the rest -- Ark Pixel at 18px, 21px and 22-24px has no thin strokes at all,
# while 19px and 20px leave a quarter of them at 1px. The sizes below are chosen
# from that measured set, not by picking a percentage.
#
# Box 24 is a size below box 28 rather than a hair below it, so a heading reads
# as a heading even in a line with no Latin or Thai in it to give the scale away.
# Both land at about 1.2x the Latin cap height in their slot.
#
# 'dilate' grows the rendered bitmap by one pixel in both directions. It is how
# the 3px slots are reached: the pixel fonts only draw a native 3px stroke at
# 30px and up, which does not fit in a 28px line box, but dilating a uniform 2px
# bitmap gives a uniform 3px one at 23px of body. Dilation is only safe where
# the counters survive it -- at 24px it closes none, at 18px it closes 40% --
# so it is set per size group here rather than applied wherever 3px is wanted.
HEIGHTS = {
    'small':        {'ark': 12, 'cubic': 11, 'noto': 12, 'stroke': 1},
    # Slot 004, GOTHIC_18_BOLD, is the notification title on the Pebble 2 Duo's
    # Small and Default settings and the Pebble Time 2's Small. It has no clean
    # option. 2px Han strokes stay even only at 18px, which is 17px of body
    # against an 11px Latin cap (1.55x) and read as too tall on the Duo; 12px is
    # the right height but 1px and too light next to the 2px bold Latin; every
    # size between mixes 1px and 2px, and thickening 12px glyphs to 2px clogs the
    # dense characters. 15px is the compromise the user picked by eye: 14px of
    # body (1.27x), with about 46% of straight strokes at 2px and 38% at 1px.
    # The thin-stroke warning for this group is therefore expected.
    'bold_small':   {'ark': 15, 'cubic': 15, 'noto': 14, 'stroke': 2},
    'large':        {'ark': 18, 'cubic': 18, 'noto': 16, 'stroke': 2},
    'larger':       {'ark': 24, 'cubic': 24, 'noto': 20, 'stroke': 2},
    'bold_larger':  {'ark': 24, 'cubic': 24, 'noto': 20, 'stroke': 2, 'dilate': True},
    'largest':      {'ark': 24, 'cubic': 24, 'noto': 20, 'stroke': 2},
    'bold_largest': {'ark': 30, 'cubic': 30, 'noto': 24, 'stroke': 3},
}

FONTS = {
    "ArkPixelCN": ("ArkPixel12-zh_cn-subset.ttf", "cn", 'ark', 1),
    "ArkPixelJP": ("ArkPixel12-ja-subset.ttf", "jp", 'ark', 1),
    "Cubic11CN": ("Cubic11-cn-subset.ttf", "cn", 'cubic', 2),
    "Cubic11JP": ("Cubic11-jp-subset.ttf", "jp", 'cubic', 2),
    "NotoSansSC": ("NotoSansSC-CJsubset.ttf", "cn", 'noto', 3),
    "NotoSansJP": ("NotoSansJP-CJsubset.ttf", "jp", 'noto', 3),
}

WEIGHT_RANGE = range(100, 801, 25)

# Vertical alignment is measured off one full-height ideograph. The Chinese and
# Japanese lists share no characters by construction, so each needs its own.
REFERENCE_CHARS = {'cn': '国因回田', 'jp': '團圓齢曜'}

# How many characters to measure over. They are taken evenly across the font's
# own list, which is in frequency order, so the sample spans both the simple
# high-frequency characters and the dense rare ones.
SAMPLE_SIZE = 150

# A straight run shorter than this is a serif or a joint, not a stroke.
MIN_STROKE_LENGTH = 4


def sample_chars(script):
    chars = []
    with open(f'lang/{script}.txt', encoding='utf-8') as f:
        for line in f:
            if not line.startswith('#'):
                chars.extend(line.strip())
    return chars[::max(1, len(chars) // SAMPLE_SIZE)]


def render(face, ch):
    gindex = face.get_char_index(ord(ch))
    if gindex == 0:
        return None
    face.load_glyph(gindex, HINTING_MODES[CJ_HINTING])
    bitmap = face.glyph.bitmap
    if bitmap.rows == 0 or bitmap.width == 0:
        return None
    return [[1 if bitmap.buffer[r * bitmap.pitch + (c >> 3)] & (0x80 >> (c & 7)) else 0
             for c in range(bitmap.width)] for r in range(bitmap.rows)]


def straight_strokes(grid):
    """
    Thickness of every straight horizontal and vertical stroke in a glyph.

    Diagonals are ignored on purpose. A diagonal drawn in 1 bit is a staircase,
    so its local run lengths are 1 or 2 whatever the weight, and counting those
    buries the signal. What the eye picks up is a straight stroke thinner than
    the other straight strokes beside it.
    """
    height, width = len(grid), len(grid[0])
    found = []

    def depth(row, col, step_row, step_col):
        """How far the ink continues from this pixel in one direction."""
        n = 0
        while True:
            r, c = row + (n + 1) * step_row, col + (n + 1) * step_col
            if not (0 <= r < height and 0 <= c < width) or not grid[r][c]:
                return n
            n += 1

    for r in range(height):
        c = 0
        while c < width:
            if grid[r][c]:
                start = c
                while c < width and grid[r][c]:
                    c += 1
                if c - start >= MIN_STROKE_LENGTH:
                    mid = (start + c) // 2
                    # Measured at the midpoint, and only from the stroke's top
                    # edge, so each stroke is counted once.
                    if depth(r, mid, -1, 0) == 0:
                        found.append(1 + depth(r, mid, 1, 0))
            else:
                c += 1

    for c in range(width):
        r = 0
        while r < height:
            if grid[r][c]:
                start = r
                while r < height and grid[r][c]:
                    r += 1
                if r - start >= MIN_STROKE_LENGTH:
                    mid = (start + r) // 2
                    if depth(mid, c, 0, -1) == 0:
                        found.append(1 + depth(mid, c, 0, 1))
            else:
                r += 1
    return found


def grow(grid):
    """One pixel wider and taller, in both directions -- what `dilate` does."""
    height, width = len(grid), len(grid[0])
    out = [[0] * (width + 1) for _ in range(height + 1)]
    for r in range(height):
        for c in range(width):
            if grid[r][c]:
                out[r][c] = out[r][c + 1] = out[r + 1][c] = out[r + 1][c + 1] = 1
    return out


def enclosed_regions(grid):
    """Count the counters -- the enclosed background regions -- in a glyph."""
    height, width = len(grid), len(grid[0])
    seen = [[False] * width for _ in range(height)]
    stack = [(r, c) for r in range(height) for c in (0, width - 1) if not grid[r][c]]
    stack += [(r, c) for c in range(width) for r in (0, height - 1) if not grid[r][c]]
    for r, c in stack:
        seen[r][c] = True
    regions = 0
    while True:
        while stack:
            r, c = stack.pop()
            for dr, dc in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nr, nc = r + dr, c + dc
                if (0 <= nr < height and 0 <= nc < width
                        and not grid[nr][nc] and not seen[nr][nc]):
                    seen[nr][nc] = True
                    stack.append((nr, nc))
        remaining = [(r, c) for r in range(height) for c in range(width)
                     if not grid[r][c] and not seen[r][c]]
        if not remaining:
            return regions
        regions += 1
        seen[remaining[0][0]][remaining[0][1]] = True
        stack = [remaining[0]]


def counters_closed(face, script):
    """Share of characters that lose a counter when dilated."""
    lost = total = 0
    for ch in sample_chars(script):
        grid = render(face, ch)
        if grid is None:
            continue
        total += 1
        lost += enclosed_regions(grow(grid)) < enclosed_regions(grid)
    return lost / max(total, 1)


def stroke_profile(face, script, target, dilate=False):
    """(share of strokes at the target width, share thinner than it)."""
    widths = []
    for ch in sample_chars(script):
        grid = render(face, ch)
        if grid is not None:
            widths.extend(straight_strokes(grow(grid) if dilate else grid))
    if not widths:
        return 0.0, 1.0
    return (sum(1 for w in widths if w == target) / len(widths),
            sum(1 for w in widths if w < target) / len(widths))


def open_face(ttf, height, wght=None):
    face = freetype.Face('ttf/' + ttf)
    if wght is not None:
        face.set_var_design_coords([wght])
    face.set_pixel_sizes(0, height)
    return face


def pick_weight(ttf, script, height, target):
    """
    The wght whose straight strokes land on `target` most consistently.

    Consistency is what is scored, not average width: a rendering that mixes 1px
    and 2px strokes hits a 1.5px average perfectly and still looks broken. A
    stroke thinner than the target is the defect being avoided, so it is
    penalised rather than merely not rewarded.
    """
    best = None
    for wght in WEIGHT_RANGE:
        on_target, thin = stroke_profile(open_face(ttf, height, wght), script, target)

        rank = on_target - 2 * thin
        if best is None or rank > best[0]:
            best = (rank, wght, on_target, thin)
    return best[1], best[2], best[3]


def latin_baseline(pbff_name, box):
    """
    Row index of the Latin baseline in this slot, measured from the box top.

    In every Renaissance size that ships with a .pbff, the cap sits exactly on
    the bottom of the line box (14/18/24/28 all measure cap_top + cap_height ==
    box), with descenders hanging below it. Slots with no .pbff to measure --
    Gothic 36 -- are assumed to follow that same rule.
    """
    if pbff_name is None:
        return box
    cap = load_pbff_file(f'pbff/renaissance/{pbff_name}.pbff')[ord('H')]
    return cap['top'] + cap['height']


def reference_ink(face, script):
    for ch in REFERENCE_CHARS[script]:
        gindex = face.get_char_index(ord(ch))
        if gindex:
            face.load_glyph(gindex, HINTING_MODES[CJ_HINTING])
            return face.glyph.bitmap.rows, face.glyph.bitmap_top
    raise Exception(f'no {script} reference ideograph in this font')


spec = json.load(open('lang/fonts.json'))
spec = [entry for entry in spec if entry['name'] not in FONTS]
warnings = []

print(f"{'slot':>5s} {'box':>4s} {'font':>11s} {'px':>3s} {'want':>5s} {'wght':>5s} "
      f"{'on target':>10s} {'thin':>6s} {'body':>5s} {'cap':>4s} {'shift':>6s}")

for font_name, (ttf, script, kind, priority) in FONTS.items():
    variants = {}
    for slot, (box, group, pbff, latin_stem) in sorted(SLOTS.items()):
        sizes = HEIGHTS[group]
        height = sizes[kind]
        dilate = sizes.get('dilate', False) and kind != 'noto'
        if height > box:
            continue
        # Noto can only be trusted at 1px, whatever the slot asks for, and is
        # never dilated -- dilating a bitmap that already mixes 1px and 2px
        # strokes just turns it into one that mixes 2px and 3px.
        target = 1 if kind == 'noto' else sizes['stroke'] + (1 if dilate else 0)
        if kind == 'noto':
            wght, on_target, thin = pick_weight(ttf, script, height, target)
        else:
            wght = None
            on_target, thin = stroke_profile(open_face(ttf, height), script, target,
                                             dilate)
            if dilate:
                closed = counters_closed(open_face(ttf, height), script)
                if closed > 0.005:
                    warnings.append(f'{font_name} at {height}px dilated: closes a '
                                    f'counter in {closed:.1%} of characters')
        if thin > 0.005:
            warnings.append(f'{font_name} at {height}px: {thin:.1%} of straight '
                            f'strokes come out thinner than {target}px')
        rows, top = reference_ink(open_face(ttf, height, wght), script)
        # No adjustment for dilation here: it grows the glyph a row downward and
        # lifts the whole thing a row to compensate, so the bottom ink row -- the
        # only thing the shift is measured against -- does not move.
        baseline = latin_baseline(pbff, box)
        # Bottom ink row as the pipeline would place it, then the nudge needed to
        # put that row immediately above the Latin baseline.
        shift = (box - top + rows - 1) - (baseline - 1)
        variants[slot] = {
            "ttf": ttf,
            "height": height,
            "offset": box - height,
            "bold": False,
            "shift": shift,
        }
        if dilate:
            variants[slot]["dilate"] = True
        if wght is not None:
            variants[slot]["wght"] = wght
        cap = ('n/a' if pbff is None
               else load_pbff_file(f'pbff/renaissance/{pbff}.pbff')[ord('H')]['height'])
        print(f"{slot:>5s} {box:4d} {font_name:>11s} {height:3d} {target:4d}px "
              f"{str(wght or '-'):>5s} {on_target:9.0%} {thin:5.1%} "
              f"{rows:5d} {str(cap):>4s} {shift:6d}")

    spec.append({
        "name": font_name,
        "script": "cj",
        "hinting": CJ_HINTING,
        "priority": priority,
        "variants": variants,
    })

json.dump(spec, open('lang/fonts.json', 'w'), indent=4)
print("\nlang/fonts.json updated with the CJ entries")
for warning in dict.fromkeys(warnings):
    print('  WARNING:', warning)
