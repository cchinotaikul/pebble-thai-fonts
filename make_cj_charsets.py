"""
Regenerate lang/cn.txt and lang/jp.txt.

Only needed if you want to change how many characters the pack covers -- the
generated lists are committed, so a normal build does not run this.

The split is the whole design of the CJ side of this pack. PebbleOS draws one
bitmap per codepoint, and Chinese and Japanese disagree about the shape of a lot
of shared Han codepoints (直 骨 每 令 ...), so every shared codepoint has to be
given to one language or the other. Here:

  cn.txt  the top CN_COUNT Chinese characters by frequency, plus the shared CJ
          punctuation -- these get mainland Chinese shapes
  jp.txt  the kanji in the top JP_COUNT Japanese characters that are NOT already
          in cn.txt, plus kana -- these get Japanese shapes

So Chinese reads correctly everywhere, Japanese reads correctly except on the
shared characters, where it sees Chinese shapes. They stay recognisable; they
just look slightly foreign.

Each list also names its font chain: the pixel font first, the outline font as
the fallback for characters the pixel font has not drawn yet.
"""
import os

from fontTools.ttLib import TTFont

CN_COUNT = 3500
JP_COUNT = 3000

DATA_DIR = 'data'
SOURCE_DIR = 'ttf/source'

# Codepoints not tied to either frequency list.
PUNCTUATION = list(range(0x3000, 0x3020)) + list(range(0xFF01, 0xFF61))
KANA = list(range(0x3041, 0x3100))

# Two pixel fonts, then an outline font as the last resort. Ark Pixel is still
# filling in its coverage; Cubic 11 happens to have almost exactly the
# characters Ark Pixel is missing, and being a pixel font it renders with the
# same stroke consistency, so it catches the gaps without a visible change of
# texture. Noto is left on the end for the one or two characters neither has.
CHAINS = {
    'cn': (['ArkPixelCN', 'Cubic11CN', 'NotoSansSC'],
           ['ark-pixel-12px-proportional-zh_cn.ttf', 'Cubic_11.ttf', 'NotoSansSC[wght].ttf']),
    'jp': (['ArkPixelJP', 'Cubic11JP', 'NotoSansJP'],
           ['ark-pixel-12px-proportional-ja.ttf', 'Cubic_11.ttf', 'NotoSansJP[wght].ttf']),
}


def covered(filenames):
    """Every codepoint at least one font in this chain can actually draw."""
    seen = set()
    for name in filenames:
        path = os.path.join(SOURCE_DIR, name)
        if not os.path.exists(path):
            raise SystemExit(
                f'{path} not found -- see the "Rebuilding the CJ fonts" section '
                f'of README.md for where to download the source fonts.')
        for table in TTFont(path, lazy=True)['cmap'].tables:
            seen.update(table.cmap.keys())
    return seen


def read_list(name, count):
    chars = []
    with open(os.path.join(DATA_DIR, name), encoding='utf-8') as f:
        for line in f:
            if line.startswith('#'):
                continue
            for ch in line.strip():
                if ch not in chars:
                    chars.append(ch)
    return chars[:count]


def wrap(chars, per=48):
    return '\n'.join(''.join(chars[i:i + per]) for i in range(0, len(chars), per))


cn_freq = read_list('hanzi-frequency.txt', CN_COUNT)
jp_freq = read_list('kanji-frequency.txt', JP_COUNT)
in_chinese = set(cn_freq)

groups = {
    'cn': cn_freq + [chr(c) for c in PUNCTUATION],
    'jp': [c for c in jp_freq if c not in in_chinese] + [chr(c) for c in KANA],
}

headers = {
    'cn': (f'#Simplified Chinese: frequency ranks 1-{CN_COUNT} (Jun Da, Modern Chinese\n'
           f'#character frequency list) plus shared CJK punctuation and fullwidth forms.\n'
           f'#Shared Han codepoints live here, so they get mainland Chinese shapes.\n'),
    'jp': (f'#Japanese: the kanji in the aozora top {JP_COUNT} that are NOT in cn.txt, so\n'
           f'#they keep Japanese shapes, plus hiragana and katakana.\n'
           f'#Source: https://scriptin.github.io/kanji-frequency/\n'),
}

for key, chars in groups.items():
    fonts, filenames = CHAINS[key]
    have = covered(filenames)
    # Unassigned codepoints in the kana block, and the odd rare character that
    # slipped into a frequency list, have no glyph in any of these fonts. Left in
    # they would each cost a wildcard box on screen for nothing.
    kept = [c for c in chars if ord(c) in have]
    dropped = [c for c in chars if ord(c) not in have]
    path = f'lang/{key}.txt'
    with open(path, 'w', encoding='utf-8') as f:
        f.write(headers[key])
        f.write(f'#font:{",".join(fonts)}\n')
        f.write(wrap(kept) + '\n')
    print(f'{path}: {len(kept)} characters'
          + (f'  (dropped {len(dropped)} with no glyph: '
             f'{" ".join(hex(ord(c)) for c in dropped)})' if dropped else ''))
