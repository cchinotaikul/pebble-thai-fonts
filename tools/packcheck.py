"""
Inspect and verify Pebble language packs (.pbl) built by this repo.

Parses each packed font resource the way PebbleOS reads it, so every check
here is a check on what the watch will actually draw, not on the source fonts.

Usage, from the repo root:

    python tools/packcheck.py compare A.pbl B.pbl
        Resource-by-resource byte comparison. The 4-byte build timestamp in
        the pack manifest always differs, so it is ignored.

    python tools/packcheck.py report build/langpack.pbl
        Per-slot glyph counts, header height, stroke-width consistency for
        Thai and CJ, combining-mark advances, and whether any Latin leaked in.

    python tools/packcheck.py glyph build/langpack.pbl 008 王
        Print one glyph's bitmap and metrics as ASCII art.

    python tools/packcheck.py render build/langpack.pbl out.png
        Render sample lines from every Gothic slot (001-010) to a PNG.
        Latin is drawn from pbff/renaissance where that size exists; it is
        only a placement guide, because the pack itself ships no Latin.
"""

import io
import struct
import sys
from collections import Counter
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))

from utils.pbpack import ResourcePack

# Resource 000 is the translation catalogue; 001-020 are the font slots.
FONT_SLOTS = [f'{i:03d}' for i in range(1, 21)]

# Latin stem width of the stock firmware font in each Gothic slot. 001-008 are
# measured from pbff/renaissance; 009/010 (Gothic 36, new on the Pebble Time 2)
# were measured off photos of the watch, since no .pbff exists at that size.
LATIN_STEM = {'001': 1, '002': 2, '003': 1, '004': 2, '005': 1,
              '006': 2, '007': 2, '008': 3, '009': 2, '010': 3}

# Designed CJ stroke width per slot. It differs from the Latin stem where no
# clean option exists: 001-003 and 002 sit in 14-18px boxes where a 2px Han
# stroke cannot fit, and 005 uses an 18px pixel font, whose only clean stroke
# is 2px, against a 1px Latin. Both were checked on the watch and accepted.
CJ_TARGET = {'001': 1, '002': 1, '003': 1, '004': 2, '005': 2,
              '006': 2, '007': 2, '008': 3, '009': 2, '010': 3}

# Slots where thin CJ strokes are a deliberate, accepted trade-off, with the
# largest thin share allowed. Slot 004 has no clean option (2px Han is only even
# at 18px, which read as too tall), so it uses Ark Pixel at 15px with mixed 1px
# and 2px strokes; see 'bold_small' in make_cj_fonts_json.py. Above the limit
# here, or thin strokes in any other slot, still fails the report.
ACCEPTED_THIN = {'004': 0.45}

# Line box per Gothic slot, and the Renaissance reference file where one exists.
GOTHIC = {'001': (14, '14'), '002': (14, '14_bold'), '003': (18, '18'),
          '004': (18, '18_bold'), '005': (24, '24'), '006': (24, '24_bold'),
          '007': (28, '28'), '008': (28, '28_bold'), '009': (36, None),
          '010': (36, None)}

# Which notification role each Gothic slot plays on the Pebble Time 2, per
# text-size setting (S/D/L = Small/Default/Large). Slot 006 is both the Small
# body and the Default title. The Pebble 2 Duo's roles are in docs/CJ.md.
ROLE = {'004': 'S title', '006': 'S body/D title', '007': 'D body',
        '008': 'L title', '009': 'L body'}

THAI_SAMPLE = ('กรุณามาให้ตรงเวลาสวัสดีปีใหม่ประชุมพรุ่งนี้ครับผมงานบ้านเมือง'
               'อากาศดีขอบคุณมากนะโรงเรียนหนังสือประเทศไทยเดินทางปลอดภัย')
CJ_SAMPLE = '王明日会議国田口中三十時間電話庆忠床警醒書読語海直骨令'

# Thai combining marks: above vowels, below vowels, tone marks and other signs.
# Each must keep an advance of 0, or the pen walks forward once per mark.
THAI_MARKS = (chr(0x0e31) + ''.join(chr(c) for c in range(0x0e34, 0x0e3b))
              + ''.join(chr(c) for c in range(0x0e47, 0x0e4f)))


def read_pack(path):
    """Return {resource id: bytes} for a .pbl, ids as '000', '001', ..."""
    with open(path, 'rb') as f:
        pack = ResourcePack.deserialize(f)
    return {f'{i:03d}': content for i, content in enumerate(pack.contents)}


class PackedFont:
    """One packed font resource, parsed as PebbleOS reads it."""

    HASH_ENTRY = struct.Struct('<BBH')

    def __init__(self, data):
        (self.version, self.max_height, self.num_glyphs, self.wildcard,
         self.table_size, self.codepoint_bytes) = struct.unpack('<BBHHBB', data[:8])
        pos = 8
        buckets = []
        for _ in range(self.table_size):
            _, size, offset = self.HASH_ENTRY.unpack(data[pos:pos + 4])
            buckets.append((size, offset))
            pos += 4
        entry = struct.Struct('<LL' if self.codepoint_bytes == 4 else '<HL')
        self.offsets = {}
        for size, offset in buckets:
            p = pos + offset
            for _ in range(size):
                codepoint, glyph_offset = entry.unpack(data[p:p + entry.size])
                self.offsets[codepoint] = glyph_offset
                p += entry.size
        self.glyph_region = pos + sum(s for s, _ in buckets) * entry.size
        self.data = data

    def glyph(self, ch):
        offset = self.offsets.get(ord(ch))
        if offset is None:
            return None
        p = self.glyph_region + offset
        width, height, left, top, advance = struct.unpack('<BBbbb', self.data[p:p + 5])
        bits = []
        for w in range((width * height + 31) // 32):
            (value,) = struct.unpack('<I', self.data[p + 5 + w * 4:p + 9 + w * 4])
            bits.extend((value >> i) & 1 for i in range(32))
        rows = [bits[r * width:(r + 1) * width] for r in range(height)]
        return {'rows': rows, 'width': width, 'height': height,
                'left': left, 'top': top, 'advance': advance}


def straight_strokes(grid, min_length=4):
    """
    Thickness of every straight horizontal and vertical stroke in a bitmap.

    Diagonals are ignored on purpose: a 1-bit diagonal is a staircase whose
    runs are 1-2px at any weight. What reads as a defect is a straight stroke
    thinner than the straight strokes beside it. Each stroke is measured once,
    at its midpoint, from its top (or left) edge.
    """
    if not grid or not grid[0]:
        return []
    h, w = len(grid), len(grid[0])
    found = []
    for r in range(h):
        c = 0
        while c < w:
            if grid[r][c]:
                start = c
                while c < w and grid[r][c]:
                    c += 1
                if c - start >= min_length:
                    mid = (start + c) // 2
                    if r == 0 or not grid[r - 1][mid]:
                        depth = 1
                        while r + depth < h and grid[r + depth][mid]:
                            depth += 1
                        found.append(depth)
            else:
                c += 1
    for c in range(w):
        r = 0
        while r < h:
            if grid[r][c]:
                start = r
                while r < h and grid[r][c]:
                    r += 1
                if r - start >= min_length:
                    mid = (start + r) // 2
                    if c == 0 or not grid[mid][c - 1]:
                        depth = 1
                        while c + depth < w and grid[mid][c + depth]:
                            depth += 1
                        found.append(depth)
            else:
                r += 1
    return found


def stroke_share(font, sample, target):
    """(share of straight strokes at target width, share thinner), or None."""
    tally = Counter()
    for ch in set(sample):
        g = font.glyph(ch)
        if g:
            tally.update(straight_strokes(g['rows']))
    total = sum(tally.values())
    if not total:
        return None
    return (tally.get(target, 0) / total,
            sum(v for k, v in tally.items() if k < target) / total)


def cmd_compare(a, b):
    pa, pb = read_pack(a), read_pack(b)
    ids = sorted(set(pa) | set(pb))
    differ = [i for i in ids if pa.get(i) != pb.get(i)]
    print(f'{len(ids)} resources; differing: {differ or "none"}')
    return 1 if differ else 0


def cmd_report(path):
    pack = read_pack(path)
    problems = 0
    print(f"{'slot':>4} {'role':<14} {'glyphs':>6} {'hdr':>3} {'stem':>4} "
          f"{'Thai':>5} {'CJ':>9}  notes")
    for slot in FONT_SLOTS:
        font = PackedFont(pack[slot])
        notes = []
        bad_marks = [f'◌{m}' for m in THAI_MARKS
                     if font.glyph(m) and font.glyph(m)['advance'] != 0]
        if bad_marks:
            notes.append('NONZERO MARK ADVANCE ' + ' '.join(bad_marks))
            problems += 1
        if font.glyph('a'):
            notes.append('Latin present (pack should ship none)')
            problems += 1
        thai = cj = stem_text = ''
        if slot in LATIN_STEM:
            stem = LATIN_STEM[slot]
            stem_text = f'{stem}px'
            t = stroke_share(font, THAI_SAMPLE, stem)
            thai = f'{t[0]:.0%}' if t else '-'
            target = CJ_TARGET[slot]
            c = stroke_share(font, CJ_SAMPLE, target)
            if c:
                cj = f'{c[0]:.0%}@{target}px'
                # A thin stroke among thick ones is the defect this project
                # spent most of its time removing, so any share of it is flagged.
                if c[1] > 0.02:
                    if c[1] <= ACCEPTED_THIN.get(slot, 0):
                        notes.append(f'CJ strokes thinner than {target}px: '
                                     f'{c[1]:.0%} (accepted, see ACCEPTED_THIN)')
                    else:
                        notes.append(f'CJ strokes thinner than {target}px: {c[1]:.0%}')
                        problems += 1
            else:
                cj = '-'
        print(f'{slot:>4} {ROLE.get(slot, ""):<14} {font.num_glyphs:>6} '
              f'{font.max_height:>3} {stem_text:>4} {thai:>5} {cj:>9}  '
              f'{"; ".join(notes)}')
    print('\nstem = Latin stem width. Thai = share of Thai straight strokes at that '
          'width.\nCJ = share of CJ straight strokes at the designed CJ width '
          '(see CJ_TARGET).')
    return 1 if problems else 0


def cmd_glyph(path, slot, ch):
    g = PackedFont(read_pack(path)[slot]).glyph(ch)
    if g is None:
        print('not in this slot')
        return 1
    print(f"{g['width']}x{g['height']} left={g['left']} top={g['top']} "
          f"advance={g['advance']}")
    for row in g['rows']:
        print('  ' + ''.join('#' if b else '.' for b in row))
    return 0


def cmd_render(path, out):
    from PIL import Image, ImageDraw
    from utils.fontgen import load_pbff_file

    scale, width = 3, 240
    pack = read_pack(path)
    lines = ['Meeting 15:30', '王さんと忠さん', '明天下午三点开会', 'ประชุมพรุ่งนี้']
    height = sum(18 + (box + 4) * len(lines) for box, _ in GOTHIC.values()) + 10
    img = Image.new('L', (width * scale, height * scale), 255)
    draw = ImageDraw.Draw(img)

    def plot(x, y, cells):
        for px, py in cells:
            img.paste(0, ((x + px) * scale, (y + py) * scale,
                          (x + px + 1) * scale, (y + py + 1) * scale))

    y = 4
    for slot, (box, pbff) in GOTHIC.items():
        font = PackedFont(pack[slot])
        latin = load_pbff_file(str(REPO / 'pbff/renaissance' / f'{pbff}.pbff')) if pbff else {}
        label = f'{slot}  box {box}px  {ROLE.get(slot, "")}'
        draw.text((4 * scale, y * scale), label, fill=110)
        y += 14
        for line in lines:
            x = 4
            for ch in line:
                if ch.isascii():
                    g = latin.get(ord(ch))
                    if g is None:
                        x += box // 4
                        continue
                    plot(x, y, [(g['left'] + c, g['top'] + r)
                                for r, row in enumerate(g['data'])
                                for c, on in enumerate(row) if on])
                    x += g['advance']
                else:
                    g = font.glyph(ch)
                    if g is None:
                        x += box // 2
                        continue
                    plot(x, y, [(g['left'] + c, g['top'] + r)
                                for r, row in enumerate(g['rows'])
                                for c, on in enumerate(row) if on])
                    x += g['advance']
            y += box + 4
        y += 4
    img.save(out)
    print('wrote', out)
    return 0


if __name__ == '__main__':
    commands = {'compare': cmd_compare, 'report': cmd_report,
                'glyph': cmd_glyph, 'render': cmd_render}
    if len(sys.argv) < 2 or sys.argv[1] not in commands:
        print(__doc__)
        sys.exit(2)
    sys.exit(commands[sys.argv[1]](*sys.argv[2:]))
