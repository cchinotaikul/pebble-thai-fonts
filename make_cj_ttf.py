"""
Cut the four CJ source fonts down to the characters this pack actually uses.

Full CJ fonts are 10-18 MB each and no repo needs to carry that to produce a
few thousand bitmaps. Run this after changing lang/cn.txt or lang/jp.txt.

Put the source fonts in ttf/source/ first -- see README.md for the download
links. The subsets it writes into ttf/ are the ones lang/fonts.json refers to,
and they are committed, so a normal build does not need this script.

The Noto files stay variable: lang/fonts.json picks a wght per slot to match the
stroke weight of the Latin bitmap font in that slot, the same way the Thai side
picks a named weight file. Note that subsetting resets a variable font's default
instance to the axis minimum, which is why build.py always sets wght explicitly.
"""
import os

from fontTools import subset

SOURCE_DIR = 'ttf/source'

JOBS = [
    ('NotoSansSC[wght].ttf', 'lang/cn.txt', 'ttf/NotoSansSC-CJsubset.ttf'),
    ('NotoSansJP[wght].ttf', 'lang/jp.txt', 'ttf/NotoSansJP-CJsubset.ttf'),
    ('ark-pixel-12px-proportional-zh_cn.ttf', 'lang/cn.txt', 'ttf/ArkPixel12-zh_cn-subset.ttf'),
    ('ark-pixel-12px-proportional-ja.ttf', 'lang/jp.txt', 'ttf/ArkPixel12-ja-subset.ttf'),
    ('Cubic_11.ttf', 'lang/cn.txt', 'ttf/Cubic11-cn-subset.ttf'),
    ('Cubic_11.ttf', 'lang/jp.txt', 'ttf/Cubic11-jp-subset.ttf'),
]


def characters(path):
    chars = set()
    with open(path, encoding='utf-8') as f:
        for line in f:
            if not line.startswith('#'):
                chars.update(line.strip())
    return ''.join(sorted(chars))


for source, charlist, output in JOBS:
    source_path = os.path.join(SOURCE_DIR, source)
    if not os.path.exists(source_path):
        raise SystemExit(f'{source_path} not found -- see README.md, '
                         f'"Rebuilding the CJ fonts".')
    subset.main([
        source_path,
        '--text=' + characters(charlist),
        '--output-file=' + output,
        # PebbleOS runs no shaping engine, so every OpenType layout table in
        # these fonts is dead weight in a file this size.
        '--layout-features=',
        '--no-hinting',
        '--drop-tables+=DSIG',
        '--name-IDs=*',
        '--recalc-bounds',
    ])
    print(f'{output}  {os.path.getsize(output) / 1024:.0f} KB')
