"""ERS's slide 18 annotated with students per school-based FTE (484 / the bar's value).

Slide 18's bars are school-based FTE per student times PPS's 2026 average school size (484, slide 5), not FTE per
actual school: with each district's own average school size, District B's bar would need 116% of its total staff
(slide 6) to be school-based. So 484 / bar = students per school-based FTE.

    python -I analysis/annotate_slide18.py
writes data/raw/figures/slide18_students_per_fte.png, kept out of the repository since it is ERS's slide (needs data/raw/ers_deck/ from tools/fetch_ers_deck.py)
"""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import pymupdf as fitz
from PIL import Image, ImageDraw, ImageFont
from common import ROOT, RAW, DERIVED

E = json.load(open(os.path.join(ROOT, 'data', 'ers', 'ers_budget_benchmarking_fall_2026.json'), encoding='utf-8'))
s18 = E['slide18_school_based_fte_per_school']
size = E['slide5_selection']['avg_school_size'][0]  # PPS 2026 (484)
vals = s18['values']

SCALE = 3  # render at 330 dpi
doc = fitz.open(os.path.join(RAW, 'ers_deck', 'ers_budget_benchmarking_fall_2026.pdf'))
pix = doc[17].get_pixmap(dpi=110 * SCALE)
slide = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
W, H = slide.size

# find the bars: runs of non-white, non-black pixels on a row just above the axis
y_probe = int(670 * SCALE)
row = [slide.getpixel((x, y_probe)) for x in range(W)]
is_bar = [not (min(p) > 235 or max(p) < 60) for p in row]
runs, x = [], 0
while x < W:
    if is_bar[x]:
        x0 = x
        while x < W and is_bar[x]:
            x += 1
        if x - x0 > 40 * SCALE:
            runs.append((x0, x))
    x += 1
assert len(runs) == len(vals), f'found {len(runs)} bars, expected {len(vals)}: {runs}'

band = 172 * SCALE
out = Image.new('RGB', (W, H + band), 'white')
out.paste(slide, (0, 0))
d = ImageDraw.Draw(out)
F = lambda name, px: ImageFont.truetype(os.path.join(os.environ.get('WINDIR', 'C:/Windows'), 'Fonts', name), px * SCALE)
big, small, note, noteb = F('arialbd.ttf', 21), F('arial.ttf', 11), F('arial.ttf', 13), F('arialbd.ttf', 13)
INK, ACCENT = (20, 20, 20), (178, 34, 34)

for (x0, x1), v in zip(runs, vals):
    cx = (x0 + x1) / 2
    bar_rgb = slide.getpixel((int(cx), y_probe))
    ink = 'white' if sum(bar_rgb) < 400 else ACCENT
    y = 590 * SCALE
    d.text((cx, y), f'{size / v:.1f}', font=big, fill=ink, anchor='mm')
    d.text((cx, y + 22 * SCALE), 'students', font=small, fill=ink, anchor='mm')
    d.text((cx, y + 35 * SCALE), 'per FTE', font=small, fill=ink, anchor='mm')

y = H + 14 * SCALE
d.line([(40 * SCALE, H + 4 * SCALE), (W - 40 * SCALE, H + 4 * SCALE)], fill=(200, 200, 200), width=SCALE)
lines = [
    [('Annotation, not ERS: ', noteb, ACCENT), (f'the figures in the bars are students per school-based FTE = {size} / the bar value.', note, INK)],
    [(f'Each bar is school-based FTE per student × {size} (PPS\'s 2026 average school size, slide 5), not staff per actual school:', note, INK)],
    [('with each district\'s own average school size, District B\'s bar would need 116% of its total staff (slide 6) to be in schools.', note, INK)],
    [('Higher bar = more school staff per student. Bars are rounded to whole numbers, so each figure is within about 1%. Portland 2025 also uses 484', note, INK)],
    [('(its 2025 average school size was 493; with 493 it would be 10.3).', note, INK)],
    [('School-based FTE are all school-reported and school-on-central staff (slide 7), not only teachers.', note, INK)],
]
for parts in lines:
    x = 60 * SCALE
    for text, font, fill in parts:
        d.text((x, y), text, font=font, fill=fill)
        x += d.textlength(text, font=font)
    y += 24 * SCALE

dest = os.path.join(RAW, 'figures', 'slide18_students_per_fte.png')
os.makedirs(os.path.dirname(dest), exist_ok=True)
out.save(dest, optimize=True)
print(dest, out.size, [f'{size / v:.1f}' for v in vals])
