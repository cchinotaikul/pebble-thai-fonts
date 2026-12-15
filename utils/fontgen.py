# Source: https://gist.github.com/medicalwei/c9fdcd9ec19b0c363ec1

import argparse
from enum import Enum
from typing import Any
import freetype
import os
import re
import struct
import sys
import itertools
import json
from math import ceil

from utils.io import LinedFileReader

sys.path.append(os.path.join(os.path.dirname(__file__), '../'))
# import generate_c_byte_array

MIN_CODEPOINT = 0x20
MAX_2_BYTES_CODEPOINT = 0xffff
MAX_EXTENDED_CODEPOINT = 0x10ffff
FONT_VERSION_1 = 1
FONT_VERSION_2 = 2
WILDCARD_CODEPOINT = 0x25AF  # White vertical rectangle ▯

# Thai above-base marks, split by the level they occupy.
# PebbleOS does no OpenType shaping, so the GPOS mark-to-mark rules that
# normally lift a level-2 mark clear of a level-1 mark never run and the
# two collide. The raise below bakes that lift into the bitmaps instead.
THAI_LEVEL1 = frozenset({0x0E31, 0x0E34, 0x0E35, 0x0E36, 0x0E37, 0x0E47, 0x0E4D})
THAI_LEVEL2 = frozenset({0x0E48, 0x0E49, 0x0E4A, 0x0E4B, 0x0E4C, 0x0E4E})
ELLIPSIS_CODEPOINT = 0x2026  # …

FT_MONO_BASE = (freetype.FT_LOAD_RENDER | freetype.FT_LOAD_MONOCHROME
                | freetype.FT_LOAD_TARGET_MONO)

# Forcing the autohinter is what made Thai stems come out a consistent width.
# It does the opposite to Han: with three or four horizontal strokes competing
# for the same few pixel rows, the hinter snaps some to 2px and leaves others at
# 1px, which reads as a glyph with one visibly thin stroke. See HINTING_MODES.
FT_MONO_FLAGS = FT_MONO_BASE | freetype.FT_LOAD_FORCE_AUTOHINT

HINTING_MODES = {
    'auto': FT_MONO_FLAGS,
    'native': FT_MONO_BASE,
    'none': FT_MONO_BASE | freetype.FT_LOAD_NO_HINTING,
}

HASH_TABLE_SIZE = 255
OFFSET_TABLE_MAX_SIZE = 128
MAX_GLYPHS_EXTENDED = HASH_TABLE_SIZE * OFFSET_TABLE_MAX_SIZE
MAX_GLYPHS = 256
OFFSET_SIZE_BYTES = 4


def grouper(n, iterable, fillvalue=None):
    """grouper(3, 'ABCDEFG', 'x') --> ABC DEF Gxx"""
    args = [iter(iterable)] * n
    return itertools.zip_longest(*args, fillvalue=fillvalue)


def hasher(codepoint, num_glyphs):
    return (codepoint % num_glyphs)


def bits(x):
    data = []
    for i in range(8):
        data.insert(0, int((x & 1) == 1))
        x = x >> 1
    return data

def load_pbff_file(path: str) -> dict[int, dict[str, Any]]:
    """
    Source: https://github.com/pebble-dev/renaissance/blob/master/lib/pbff.py
    
    Copyright (c) 2017 jneubrand, MIT License
    """

    glyphs = {}
    with open(path, 'r') as fh:
        f1 = LinedFileReader(fh)
        glyphs = {}
        while not f1.empty():
            line = f1.next()

            r = re.match(r'^\s*$/', line)
            if r:
                continue

            r = re.match(r'^line-height (\d+)$', line)
            if r:
                # self.line_height = int(r.group(1))
                continue

            r = re.match(r'^version (\d+)$', line)
            if r:
                # self.version = int(r.group(1))
                continue

            r = re.match(r'^fallback (\d+)$', line)
            if r:
                # self.fallback_codepoint = int(r.group(1))
                continue

            r = re.match(r'^glyph (\d+)', line)
            if r:
                glyph_codepoint = int(r.group(1))
                data = []
                # 3rd capture group should accept negative numbers, such as -1
                r = re.match(r'^(\s*)(-+|\.)\s*(-?\d+)$', f1.next())
                if r:
                    negativeLeft = len(r.group(1))
                    advance = 0 if r.group(2) == '.' else len(r.group(2))
                    top = int(r.group(3))
                    r = re.match(r'^([ #]*)$', f1.peek())
                    while r:
                        f1.next()
                        data += [[True if x == '#' else False
                                for x in r.group(1)]]
                        r = re.match(r'^([ #]*)$', f1.peek())
                    first_enabled = None
                    last_enabled = 0
                    for bmpline in data:
                        idx = 0
                        for char in bmpline:
                            if char and (first_enabled is None or idx < first_enabled):
                                first_enabled = idx
                            if char and idx > last_enabled:
                                last_enabled = idx
                            idx += 1
                    for bmpline in data:
                        while len(bmpline) <= last_enabled:
                            bmpline += [False]
                    data = [x[first_enabled:] for x in data]
                    if first_enabled is None:
                        left = 0
                        width = 0
                        height = 0
                    else:
                        left = first_enabled - negativeLeft
                        width = last_enabled - first_enabled + 1
                        height = len(data)
                    glyphs[glyph_codepoint] = {
                        'top': top,
                        'data': data,
                        'left': left,
                        'width': width,
                        'height': height,
                        'advance': advance
                    }
                else:
                    print(f'glyph_codepoint {glyph_codepoint}')
                    print(f'path {path}')
                    raise Exception('Invalid data')
        return glyphs


class FontType(Enum):
    TTF = 1
    PBFF = 2
    MERGED = 3


class Font:
    def __init__(self,
                 font_type: FontType,
                 ttf_path: str,
                 pbff_path: str,
                 height: int,
                 max_glyphs: int,
                 legacy=False):
        self.version = FONT_VERSION_2
        self.type = font_type
        self.ttf_path = ttf_path
        self.pbff_path = pbff_path
        self.max_height = int(height)
        self.legacy = legacy
        if self.ttf_path != '':
            self.face = freetype.Face(self.ttf_path)
            self.face.set_pixel_sizes(0, self.max_height)
            self.name = self.face.family_name + b'_' + self.face.style_name
        if self.pbff_path != '':
            self.pbff_glyphs: dict[int, dict[str, Any]] = load_pbff_file(pbff_path)
            self.pbff_glyphs_list = list(self.pbff_glyphs.items())
            self.pbff_glyphs_list_cursor_index = 0
        self.wildcard_codepoint = WILDCARD_CODEPOINT
        self.number_of_glyphs = 0
        self.table_size = HASH_TABLE_SIZE
        self.tracking_adjust = 0
        self.regex = None
        self.codepoints = range(MIN_CODEPOINT, MAX_EXTENDED_CODEPOINT)
        self.codepoint_bytes = 2
        self.max_glyphs = max_glyphs
        self.glyph_table = []
        self.hash_table = [0] * self.table_size
        self.offset_tables = [[] for _ in range(self.table_size)]
        self.heightoffset = 0
        self.fauxbold = False
        self.thai_mark_raise = {}
        self.baseline_shift = 0
        self.load_flags = FT_MONO_FLAGS
        self.dilate = False
        self.dilate_advance = False

    def set_dilate(self, enabled):
        """
        Grow every stroke by one pixel, right and down.

        This is the only way to reach a 3px Han stroke inside a 28px line box:
        the pixel fonts only draw 3px at 30px and up, which does not fit. Applied
        to an already-uniform 2px bitmap it gives a uniform 3px one, because
        every stroke grows by the same amount -- unlike the existing fauxbold,
        which only widens horizontally and so leaves horizontal strokes thin.

        Only safe on bitmaps that are uniform to begin with, and only where the
        counters are wide enough to survive it. Verified per slot by
        make_cj_fonts_json.py, which refuses to write a dilated variant that
        closes a counter.
        """
        self.dilate = bool(enabled)

    def set_dilate_advance(self, enabled):
        """
        Give each dilated spacing glyph one more pixel of advance.

        Dilation widens a glyph by a pixel. Without this, the extra pixel comes
        out of the gap to the next letter, which reads as cramped in tightly
        spaced scripts like Thai. Glyphs with an advance of zero (combining
        marks) are never changed, since an advance there would walk the pen
        forward once per mark and push the marks off their base letters.
        """
        self.dilate_advance = bool(enabled)

    def set_hinting(self, mode):
        """
        'auto' forces FreeType's autohinter (right for Thai and Latin),
        'none' disables hinting entirely (right for Han -- see HINTING_MODES),
        'native' uses the font's own instructions if it still has any.
        """
        if mode is None:
            return
        if mode not in HINTING_MODES:
            raise KeyError(f'unknown hinting mode {mode!r}; '
                           f'expected one of {sorted(HINTING_MODES)}')
        self.load_flags = HINTING_MODES[mode]

    def set_baseline_shift(self, rows):
        """
        Move every glyph in this font up by `rows` pixels.
        The pipeline forces height + offset to equal the slot's line box, which
        leaves the pixel height as the only lever on vertical position. CJ
        glyphs sit on the baseline rather than hanging from the line top, so
        they need a sub-pixel-height nudge to land on the same baseline as the
        Latin bitmap font in that slot.
        """
        self.baseline_shift = int(rows)

    def set_weight(self, wght):
        """
        Pick a weight off a variable font's wght axis.
        Subsetting a variable font resets its default instance, so any variable
        TTF must have this called explicitly or it renders at the axis minimum.
        """
        if wght is None or self.type != FontType.TTF:
            return
        try:
            self.face.set_var_design_coords([wght])
        except Exception as exc:
            raise Exception(
                f'{self.ttf_path} has no variable axis to set wght={wght} on') from exc
        self.face.set_pixel_sizes(0, self.max_height)

    def compute_thai_mark_raise(self, clearance=1):
        """
        Work out, at this pixel size, how far each level-2 mark must rise to
        clear the tallest level-1 mark. clearance is the blank rows left
        between them.
        """
        if self.type != FontType.TTF:
            return
        flags = (FT_MONO_FLAGS if not self.legacy else freetype.FT_LOAD_RENDER)
        level1_top = None
        for codepoint in THAI_LEVEL1:
            gindex = self.face.get_char_index(codepoint)
            if gindex == 0:
                continue
            self.face.load_glyph(gindex, flags)
            top = self.face.glyph.bitmap_top
            if level1_top is None or top > level1_top:
                level1_top = top
        if level1_top is None:
            return
        for codepoint in THAI_LEVEL2:
            gindex = self.face.get_char_index(codepoint)
            if gindex == 0:
                continue
            self.face.load_glyph(gindex, flags)
            glyph_bottom = self.face.glyph.bitmap_top - self.face.glyph.bitmap.rows + 1
            target_bottom = level1_top + 1 + clearance
            wanted = max(0, target_bottom - glyph_bottom)
            # Never lift a mark past the top of the line box, or it will clip
            # or bleed into the line above.
            headroom = self.max_height - self.face.glyph.bitmap_top + self.heightoffset
            self.thai_mark_raise[codepoint] = min(wanted, max(0, headroom))

    def set_tracking_adjust(self, adjust):
        self.tracking_adjust = adjust

    def set_heightoffset(self, offset):
        self.heightoffset = offset

    def set_fauxbold(self, fauxbold):
        self.fauxbold = fauxbold

    def set_regex_filter(self, regex_string):
        if regex_string != ".*":
            try:
                self.regex = re.compile(str(regex_string), re.UNICODE)
            except Exception:
                raise Exception("Supplied filter argument was not a valid regular expression.")
        else:
            self.regex = None

    def set_codepoint_list(self, list_path):
        with open(list_path, "r", encoding="utf-8") as codepoints_file:
            codepoints_json = json.load(codepoints_file)
            self.codepoints = [int(cp) for cp in codepoints_json["codepoints"]]

    def is_supported_glyph(self, codepoint):
        return (self.face.get_char_index(codepoint) > 0 or (codepoint == self.wildcard_codepoint))
    
    def get_first_char(self) -> tuple[int, int]:
        if self.type == FontType.TTF:
            (codepoint, gindex) = self.face.get_first_char()
            return int(codepoint), gindex
        else:
            self.pbff_glyphs_list_cursor_index = 1
            try:
                codepoint = self.pbff_glyphs_list[self.pbff_glyphs_list_cursor_index][0]
            except IndexError:
                return 0, 0
            gindex = 1
            return codepoint, gindex
        
    def get_next_char(self, codepoint, gindex) -> tuple[int, int]:
        if self.type == FontType.TTF:
            (codepoint, gindex) = self.face.get_next_char(codepoint, gindex)
            return int(codepoint), gindex
        else:
            self.pbff_glyphs_list_cursor_index += 1
            try:
                codepoint = self.pbff_glyphs_list[self.pbff_glyphs_list_cursor_index][0]
            except IndexError:
                self.pbff_glyphs_list_cursor_index = 0
                return 0, 0
            gindex = self.pbff_glyphs_list_cursor_index
            return codepoint, gindex
    
    def glyph_bits_pbff(self, codepoint) -> bytes:
        def get_bytes(bits):
            while len(bits):
                item = 0
                for x in range(8):
                    item <<= 1
                    item += bits.pop(7 - x)
                yield item

        glyph = self.pbff_glyphs[codepoint]
        glyph_header = struct.pack('<BBbbb',
                                   glyph['width'],
                                   glyph['height'],
                                   glyph['left'],
                                   glyph['top'],
                                   glyph['advance'])
        bits = sum(glyph['data'], [])
        try:
            assert len(bits) == glyph['width'] * glyph['height']
        except AssertionError as ae:
            print(f'codepoint {codepoint} in {self.pbff_path} has wrong number of bits or dimensions, check Space paddings in it')
            raise ae
        while (len(bits) % 32):
            bits = bits + [False]
        glyph_packed = []
        for byte in get_bytes(bits):
            glyph_packed.append(struct.pack('<B', byte))

        return glyph_header + b''.join(glyph_packed)

    def glyph_bits_ttf(self, gindex, codepoint=None):
        flags = (freetype.FT_LOAD_RENDER if self.legacy else self.load_flags)
        self.face.load_glyph(gindex, flags)
        bitmap = self.face.glyph.bitmap
        advance = self.face.glyph.advance.x / 64  # Convert 26.6 fixed float format to px
        advance += self.tracking_adjust
        width = bitmap.width
        if self.fauxbold:
            width += 1
        if self.dilate:
            width += 1
        fauxbold_additional_byte = (bitmap.width % 8 == 0)
        height = bitmap.rows
        if self.dilate:
            height += 1
            # NOTE: the advance is deliberately NOT touched here. A dilated
            # glyph is one pixel wider, but it grows into its side bearing --
            # widening the advance instead breaks combining marks, which carry
            # an advance of zero on purpose. Giving a Thai tone mark an advance
            # of 1 walks the pen forward once per mark, so a syllable with a
            # stack of them drifts several pixels right of its base letters.
            # The one exception is set_dilate_advance(), which widens only
            # glyphs that already advance the pen.
            if self.dilate_advance and int(advance) > 0:
                advance += 1
        left = self.face.glyph.bitmap_left
        if self.dilate and self.dilate_advance and int(advance) == 0:
            # The letter before this zero-advance mark now advances one pixel
            # further, so pull the mark back by the same pixel to keep it where
            # it sat over its base letter before.
            left -= 1
        bottom = self.max_height - self.face.glyph.bitmap_top + self.heightoffset
        bottom -= self.baseline_shift
        if self.dilate:
            bottom -= 1
        if codepoint is not None:
            bottom -= self.thai_mark_raise.get(codepoint, 0)
        pixel_mode = self.face.glyph.bitmap.pixel_mode

        glyph_structure = ''.join((
            '<',  # little_endian
            'B',  # bitmap_width
            'B',  # bitmap_height
            'b',  # offset_left
            'b',  # offset_top
            'b'   # horizontal_advance
        ))
        glyph_header = struct.pack(glyph_structure, width, height, left, bottom, int(advance))

        glyph_bitmap = []

        if pixel_mode == 1 and self.fauxbold:  # faux bold monochrome font, 1 bit per pixel
            for i in range(bitmap.rows):
                row = []
                previousbyte = 0
                for j in range(bitmap.pitch):
                    byte = bitmap.buffer[i * bitmap.pitch + j] | previousbyte
                    fauxboldbyte = byte | byte >> 1
                    row.extend(bits(fauxboldbyte))
                    previousbyte = byte << 8  # shift 8 bits for next
                if fauxbold_additional_byte:
                    byte = previousbyte
                    fauxboldbyte = byte | byte >> 1
                    row.extend(bits(fauxboldbyte))
                glyph_bitmap.extend(row[:width])
        elif pixel_mode == 1:  # monochrome font, 1 bit per pixel
            for i in range(bitmap.rows):
                row = []
                for j in range(bitmap.pitch):
                    row.extend(bits(bitmap.buffer[i * bitmap.pitch + j]))
                glyph_bitmap.extend(row[:bitmap.width])
        elif pixel_mode == 2:  # grey font, 255 bits per pixel
            for val in bitmap.buffer:
                glyph_bitmap.extend([1 if val > 127 else 0])
        else:
            raise Exception("Unsupported pixel mode: {}".format(pixel_mode))

        if self.dilate:
            # The rows above were unpacked at the source size; grow them into
            # the one-larger box the header was already written for.
            source_width = bitmap.width
            grown = [0] * (width * height)
            for r in range(bitmap.rows):
                for c in range(source_width):
                    if glyph_bitmap[r * source_width + c]:
                        for dr in (0, 1):
                            for dc in (0, 1):
                                grown[(r + dr) * width + (c + dc)] = 1
            glyph_bitmap = grown

        glyph_packed = []
        for word in grouper(32, glyph_bitmap, 0):
            w = 0
            for index, bit in enumerate(word):
                w |= bit << index
            glyph_packed.append(struct.pack('<I', w))

        return glyph_header + b''.join(glyph_packed)

    def fontinfo_bits(self):
        return struct.pack('<BBHHBB',
                           self.version,
                           self.max_height,
                           self.number_of_glyphs,
                           self.wildcard_codepoint,
                           self.table_size,
                           self.codepoint_bytes)

    def bitstring(self):
        btstr = self.fontinfo_bits()
        btstr += b''.join(self.hash_table)
        for table in self.offset_tables:
            btstr += b''.join(table)
        btstr += b''.join(self.glyph_table)
        return btstr
