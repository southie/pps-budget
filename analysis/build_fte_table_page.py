"""A page tracing every number in the schools / staffing table back to ERS's slides.

The table (all from ERS's deck, nothing from public data):
  Schools                         = enrollment (slide 5) / average school size (slide 5)
  Average school size             = slide 5
  Students per school-based FTE   = 484 / slide 18 bar   (slide 18 = school-based FTE per student x 484, PPS 2026's
                                                          average school size; see the page for why)
  Students per L&M FTE            = enrollment / (L&M share (slide 10) x total FTE), where total FTE = slide 6 bar x
                                    enrollment / 39,805 (slide 6 is scaled to PPS 2026's enrollment), which simplifies
                                    to 39,805 / (L&M share x slide 6 bar)
  Ratio                           = students per L&M FTE / students per school-based FTE
                                  = school-based FTE per L&M FTE

    python -I analysis/build_fte_table_page.py
writes docs/ers-fte-table/index.html. Needs data/raw/ers_deck/ (tools/fetch_ers_deck.py): the notes on slides 5, 6, 10 and 18
are checked against the deck's text. The page holds no images of the slides (ERS's work); it links to the deck on PPS's
BoardBook. The page is self-contained.
"""
import html, json, os, re, statistics, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tools'))
import pymupdf
from PIL import Image, ImageDraw, ImageFont
from common import ROOT, RAW

OUT = os.path.join(ROOT, 'docs', 'ers-fte-table')
os.makedirs(OUT, exist_ok=True)
Z = 2.25  # render zoom: 960 x 540 pt -> 2160 x 1215 px

E = json.load(open(os.path.join(ROOT, 'data', 'ers', 'ers_budget_benchmarking_fall_2026.json'), encoding='utf-8'))
NAMES = ['Portland 2026', 'Portland 2025', 'Median', 'A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']
ENR = dict(zip(NAMES, E['slide5_selection']['enrollment_district_managed']))
SIZE = dict(zip(NAMES, E['slide5_selection']['avg_school_size']))
TOT = dict(zip(NAMES, E['slide6_total_fte_adjusted_to_pps_enrollment']['values']))
LM = dict(zip(E['slide10_pct_staff_leadership_management']['columns'], E['slide10_pct_staff_leadership_management']['values']))
B18 = dict(zip(E['slide18_school_based_fte_per_school']['columns'], E['slide18_school_based_fte_per_school']['values']))
DECK = E['url']
N0 = ENR['Portland 2026']      # 39,805: slide 6's bars are scaled to this enrollment
K = SIZE['Portland 2026']      # 484: slide 18's multiplier
ROWS = ['Portland 2026', 'Portland 2025', 'A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']
LETTERS = list('ABCDEFGH')
RANKED = ['Portland 2026'] + LETTERS

# ---------- the numbers ----------
V = {}
for n in ROWS:
    total = TOT[n] * ENR[n] / N0
    lm_fte = LM[n] * total
    sb_fte = B18[n] / K * ENR[n]
    V[n] = dict(enr=ENR[n], size=SIZE[n], tot_adj=TOT[n], lm=LM[n], bar=B18[n], total=total, lm_fte=lm_fte, sb_fte=sb_fte,
                schools=ENR[n] / SIZE[n], spsb=K / B18[n], splm=ENR[n] / lm_fte, ratio=(ENR[n] / lm_fte) / (K / B18[n]))
COLS = [  # key, header, decimals, calc id
    ('enr', 'Enrollment (district-managed)', 0, 'calc-enr'),
    ('schools', 'Schools', 0, 'calc-schools'),
    ('size', 'Average school size', 0, 'calc-size'),
    ('spsb', 'Students per school-based FTE', 1, 'calc-spsb'),
    ('splm', 'Students per L&M FTE', 0, 'calc-splm'),
    ('ratio', 'Ratio: school-based FTE per L&M FTE', 1, 'calc-ratio'),
]
MED = {k: statistics.median(V[n][k] for n in LETTERS) for k, *_ in COLS}

# ---------- proposed 2027-28: Portland 2026 less the superintendent's planned reductions (Oct 20, 2026 memo) ----------
P = json.load(open(os.path.join(ROOT, 'data', 'pps', 'budget_2027_28_reductions.json'), encoding='utf-8'))
ENR_F = P['enrollment_admr']['2027-28'] / P['enrollment_admr']['2026-27']
TL = P['top_line_fte']
T27 = P['reduction_targets']
R = P['pps_rates_2026_27']
LOAD = R['payroll_costs_thousands'] / sum(R['salaries_thousands'].values())  # benefits and payroll taxes per salary dollar
RATE = {t: R['salaries_thousands'][t] / R['fte'][t] * 1000 * (1 + LOAD) for t in R['fte']}
M13 = {k: dict(zip(E['slide13_lm_position_type_shares']['columns'], E['slide13_lm_position_type_shares'][k]))['Portland 2026']
       for k in ('exec_director', 'coordinator_manager', 'individual_contributor', 'sec_clerk_other_admin')}
LM_RATE = (M13['exec_director'] * RATE['administrator'] + (M13['coordinator_manager'] + M13['individual_contributor']) * RATE['nonrep']
           + M13['sec_clerk_other_admin'] * RATE['classified'])
SB_CUT, CO_CUT = TL['school_based'], TL['central_office']
LM_CUT = T27['central_office'] / LM_RATE           # the central office target, all in L&M, at the L&M cost per FTE
OPS_FTE = CO_CUT - LM_CUT                           # the rest of the 170: operations, which ERS leaves out
p26 = V['Portland 2026']
# The Portland 2027 proposed estimate (PPS's top-line 2027-28 reductions) is left off the page by default: it rests on
# announced targets, not released FTE. Set SHOW_PROPOSED = True to show it again (its row and calculation section).
SHOW_PROPOSED = False
PROP = {'Portland 2027 proposed': TL} if SHOW_PROPOSED else {}
enr27 = p26['enr'] * ENR_F
sb27, lm27 = p26['sb_fte'] - SB_CUT, p26['lm_fte'] - LM_CUT
V['Portland 2027 proposed'] = dict(enr=enr27, schools=p26['schools'], size=enr27 / p26['schools'], sb_fte=sb27, lm_fte=lm27,
                                   spsb=enr27 / sb27, splm=enr27 / lm27, ratio=sb27 / lm27)
PROPS = list(PROP)


def ordinal(i):
    return f"{i}{'th' if 10 <= i % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(i % 10, 'th')}"


LOW_FIRST = {'spsb'}  # students per school-based FTE: ranked lowest first (fewer students per school staff member = 1st)


def rank(k, n0='Portland 2026'):
    v = V[n0][k]
    if k in LOW_FIRST:
        return 1 + sum(V[n][k] < v - 1e-9 for n in LETTERS)
    return 1 + sum(V[n][k] > v + 1e-9 for n in LETTERS)


def fmt(x, d):
    from decimal import Decimal, ROUND_HALF_UP
    q = Decimal(str(x)).quantize(Decimal(1).scaleb(-d), rounding=ROUND_HALF_UP)
    return f'{q:,.{d}f}'


# ---------- slides ----------
doc = pymupdf.open(os.path.join(RAW, 'ers_deck', 'ers_budget_benchmarking_fall_2026.pdf'))
FONT = lambda name, px: ImageFont.truetype(os.path.join(os.environ.get('WINDIR', 'C:/Windows'), 'Fonts', name), int(px))
C = {'E': (230, 81, 0), 'S': (173, 20, 87), 'T': (106, 27, 154), 'L': (46, 125, 50), 'B': (13, 71, 161), 'X': (90, 90, 90)}
KEYS = {
    'E': 'District-managed enrollment (slide 5)',
    'S': 'Average school size (slide 5)',
    'T': 'Total FTE, scaled to Portland 2026 enrollment (slide 6)',
    'L': 'Share of staff in Leadership & Management (slide 10)',
    'B': 'School-based staff bar (slide 18)',
    'X': 'Context used in the calculations',
}


def render(i):
    pix = doc[i - 1].get_pixmap(matrix=pymupdf.Matrix(Z, Z))
    return Image.frombytes('RGB', (pix.width, pix.height), pix.samples)


def words(i):
    return doc[i - 1].get_text('words')


def pick(i, pattern, y0, y1, n=None, skip=()):
    """Words matching pattern with top between y0 and y1 (points), left to right, less the positions in skip
    (columns the table doesn't use: ERS's weighted Median, Portland 2021)."""
    w = sorted([t for t in words(i) if re.fullmatch(pattern, t[4]) and y0 <= t[1] <= y1], key=lambda t: t[0])
    if n is not None:
        assert len(w) == n, (i, pattern, [t[4] for t in w])
    return [t[:4] for k, t in enumerate(w) if k not in skip]


def wrap(d, text, font, width):
    out, line = [], ''
    for word in text.split(' '):
        t = (line + ' ' + word).strip()
        if line and d.textlength(t, font=font) > width:
            out.append(line); line = word
        else:
            line = t
    return out + [line]


def phrase(i, first, last, y0, y1):
    """Bounding box of a run of words from `first` to `last` on one line band."""
    w = [t for t in words(i) if y0 <= t[1] <= y1]
    w.sort(key=lambda t: (round(t[1]), t[0]))
    s = next(k for k, t in enumerate(w) if t[4] == first)
    e = next(k for k in range(s, len(w)) if w[k][4] == last)
    sel = w[s:e + 1]
    return (min(t[0] for t in sel), min(t[1] for t in sel), max(t[2] for t in sel), max(t[3] for t in sel))


def annotate(i, groups, legend):
    """The notes on slide i. groups: [(key, [rects in points], tag_side)], checked against the deck's text when built
    (pick asserts the counts); legend: [(key, text)]. annotate_image draws them on the slide for local use only."""
    return legend


def annotate_image(i, groups, legend):
    im = render(i)
    W, H = im.size
    f_tag, f_leg, f_legb = FONT('arialbd.ttf', 15 * Z), FONT('arial.ttf', 12.5 * Z), FONT('arialbd.ttf', 12.5 * Z)
    tmp = ImageDraw.Draw(Image.new('RGB', (10, 10)))
    wrapped = [(key, wrap(tmp, text, f_leg, W - 98 * Z)) for key, text in legend]
    band = int((26 + 19 * sum(len(l) for _, l in wrapped) + 4 * len(wrapped)) * Z)
    out = Image.new('RGB', (W, H + band), 'white')
    out.paste(im, (0, 0))
    d = ImageDraw.Draw(out)
    pad, lw = 2.2 * Z, max(3, int(1.6 * Z))
    for key, rects, side in groups:
        col = C[key]
        for (x0, y0, x1, y1) in rects:
            d.rounded_rectangle([x0 * Z - pad, y0 * Z - pad, x1 * Z + pad, y1 * Z + pad], radius=int(3 * Z), outline=col, width=lw)
        if side:  # a tag with the key letter beside the group
            x0 = min(r[0] for r in rects) * Z - pad; y0 = min(r[1] for r in rects) * Z - pad
            x1 = max(r[2] for r in rects) * Z + pad; y1 = max(r[3] for r in rects) * Z + pad
            s = 13 * Z
            rl = min(rects, key=lambda r: r[0]); rr = max(rects, key=lambda r: r[2])
            cx, cy = {'left': (x0 - s * 0.75, (rl[1] + rl[3]) / 2 * Z), 'right': (x1 + s * 0.75, (rr[1] + rr[3]) / 2 * Z),
                      'above': (x0 + s * 0.6, y0 - s * 0.75), 'below': (x0 + s * 0.6, y1 + s * 0.75)}[side]
            d.rounded_rectangle([cx - s / 2, cy - s / 2, cx + s / 2, cy + s / 2], radius=int(3 * Z), fill=col)
            d.text((cx, cy), key, font=f_tag, fill='white', anchor='mm')
    d.line([(30 * Z, H + 5 * Z), (W - 30 * Z, H + 5 * Z)], fill=(200, 200, 200), width=max(1, int(Z)))
    y = H + 12 * Z
    d.text((40 * Z, y), 'Annotations, not ERS:', font=f_legb, fill=(40, 40, 40))
    y += 2 * Z
    y += 19 * Z
    for key, lines in wrapped:
        s = 11 * Z
        d.rounded_rectangle([40 * Z, y, 40 * Z + s, y + s], radius=int(2 * Z), fill=C[key])
        d.text((40 * Z + s / 2, y + s / 2), key, font=FONT('arialbd.ttf', 9 * Z), fill='white', anchor='mm')
        for ln in lines:
            d.text((58 * Z, y - 1.5 * Z), ln, font=f_leg, fill=(30, 30, 30))
            y += 19 * Z
        y += 4 * Z
    return out


ANN = {
    5: annotate(5, [
        ('E', pick(5, r'\d\d,\d{3}', 165, 180, 11, skip={2}), 'right'),
        ('S', pick(5, r'\d{3}', 455, 470, 11, skip={2}), 'right'),
    ], [
        ('E', f'District-managed enrollment (K-12, charters and pre-K excluded). Used for: the Enrollment column; Schools = E / S; Students per L&M FTE; '
              f'Portland 2026\'s {N0:,} is the enrollment slide 6 is scaled to.'),
        ('S', f'Average school size (alternative schools excluded, slide 22). Used for: Schools = E / S; the Average school size '
              f'column; Portland 2026\'s {K} is slide 18\'s multiplier.'),
    ]),
    6: annotate(6, [
        ('T', pick(6, r'\d,\d{3}', 150, 230, 11, skip={2}), 'right'),
        ('X', [phrase(6, 'Total', 'District', 108, 120), phrase(6, '(Adjusted', 'enrollment)', 130, 140)], 'left'),
        ('X', [phrase(6, 'How', 'enrollment', 108, 117), phrase(6, 'as', 'levels,', 124, 132), phrase(6, 'they', 'FTE.', 140, 150)], None),
    ], [
        ('T', f'Total FTE as if each district had Portland 2026\'s enrollment ({N0:,}). Actual total FTE = T x E / {N0:,}. '
              f'Used for: Students per L&M FTE.'),
        ('X', 'The title and the "How to read" box say the bars are scaled to "your district\'s enrollment" '
              f'(Portland 2026: E = {N0:,}).'),
    ]),
    10: annotate(10, [
        ('L', pick(10, r'\d\.\d%', 160, 320, 12, skip={2, 3}), 'right'),
        ('X', [phrase(10, 'from', 'FTE.', 512, 520)], None),
    ], [
        ('L', 'Share of all staff in Leadership & Management. L&M FTE = L x actual total FTE. Used for: Students per L&M FTE. '
              "(Portland 2021 and ERS's weighted Median are not used.)"),
        ('X', f'Check: the note gives Portland 2026 312 L&M FTE; L x T x E / {N0:,} gives '
              f'{V["Portland 2026"]["lm_fte"]:.0f} (7.0% is rounded).'),
    ]),
    18: annotate(18, [
        ('B', pick(18, r'\d\d', 165, 240, 11, skip={2}), 'right'),
        ('X', [phrase(18, 'School-Based', 'Size', 120, 130)], 'left'),
    ], [
        ('B', f'School-based FTE per student x {K} (Portland 2026\'s average school size), not FTE per actual school. '
              f'Used for: Students per school-based FTE = {K} / B.'),
        ('X', 'The chart title reads as FTE per school, but with each district\'s own school size the bars are impossible '
              '(District B would need 116% of its staff in schools).'),
    ]),
}

# ---------- page ----------
e = html.escape


def calc_table(head, rows):
    h = ''.join(f'<th>{e(c)}</th>' for c in head)
    b = ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in rows)
    return f'<div class="tw"><table class="calc"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


def slide_links(*nums):
    return ' '.join(f'<a class="chip" href="#slide-{n}" data-slide="{n}">slide {n}</a>' if n in ANN else
                    f'<a class="chip" href="{e(DECK)}" target="_blank" rel="noopener">slide {n}</a>' for n in nums)


def tag(k):
    return f'<span class="k k{k}">{k}</span>'


rowname = lambda n: f'<b>{e(n)}</b>' if n.startswith('Portland') else f'District {n}'
p26 = V['Portland 2026']
calc27 = ('Portland 2027 proposed (estimate)', slide_links(5, 6, 8, 10, 13, 18, 22), f"""
<p>This row is not from ERS. It takes the Portland 2026 row and applies the top-line 2027-28 staff reductions for a $65M General
Fund reduction: up to {TL['total']} FTE, of which about {SB_CUT} are school-based ({TL['school_core']} in classrooms and about
{SB_CUT - TL['school_core']} more who spend most of their day in schools) and about {CO_CUT} outside schools, described as central office ("management, admin,
specialists"). Sources: the superintendent's report to the board on October 20, 2026 (enrollment, slide 4; {TL['school_core']}
school FTE, slide 10) and PPS's November 2, 2026 press conference (the 450 and its split). The cuts aren't final.</p>
<ul class="plain">
<li><b>Enrollment</b>: Portland 2026's {N0:,} &times; the forecast drop in actual daily membership, {P['enrollment_admr']['2027-28']:,}
&divide; {P['enrollment_admr']['2026-27']:,} = {fmt(N0 * ENR_F, 0)}.</li>
<li><b>Schools</b>: unchanged at Portland 2026's {fmt(p26['schools'], 1)} (no closures). Average size is enrollment &divide; schools.</li>
<li><b>School-based FTE</b>: Portland 2026's {fmt(p26['sb_fte'], 0)} less {SB_CUT} = {fmt(sb27, 0)}.</li>
<li><b>L&amp;M FTE</b>: Portland 2026's {fmt(p26['lm_fte'], 0)} less {LM_CUT:.0f} = {fmt(lm27, 0)}. The {CO_CUT} is central office
and operations together: the October 20 report's targets for them, ${T27['central_office']:,} and ${T27['operations']:,}, come to
${(T27['central_office'] + T27['operations']) / CO_CUT:,.0f} per FTE over {CO_CUT} FTE. ERS leaves operations out (slide 22), so only
the central office target counts. At ${fmt(LM_RATE, 0)} per L&amp;M FTE it is {LM_CUT:.1f} FTE, all taken as L&amp;M; the other
{OPS_FTE:.0f} are operations.</li>
<li>Why all of the central office cut is counted as L&amp;M: in 2026-27, PPS cut 53 central office FTE against its current service
level (21 administrators, 28 non-represented, 3 licensed, 1 classified; 2026-27 proposed budget, slide 41), and slide 10 shows
L&amp;M falling by 56 FTE (368 to 312).</li>
<li>The ${fmt(LM_RATE, 0)} per L&amp;M FTE blends PPS's 2026-27 General Fund salary plus {LOAD:.1%} benefits and payroll costs by
employee type (Adopted Budget, Vol. 1, p. 105) with slide 13's mix of Portland 2026's L&amp;M positions: executive directors and
directors ({M13['exec_director']:.0%}) at the administrator rate (${fmt(RATE['administrator'], 0)}), coordinators and managers
({M13['coordinator_manager']:.0%}) and individual contributors ({M13['individual_contributor']:.0%}) at the non-represented rate
(${fmt(RATE['nonrep'], 0)}), and secretaries and clerks ({M13['sec_clerk_other_admin']:.0%}) at the classified rate
(${fmt(RATE['classified'], 0)}).</li>
</ul>
<p class="small">Range: if the {CO_CUT} were split between central office and operations in proportion to their dollar targets,
central office would be {CO_CUT * T27['central_office'] / (T27['central_office'] + T27['operations']):.0f} FTE. If central office cuts
were spread over L&amp;M and ERS's shared services in proportion to their shares of PPS's staff (7.0% and 6.7%, slide 8), about half
would be L&amp;M. Together these give an L&amp;M cut of about 29-70 FTE, or {enr27 / (p26['lm_fte'] - 29):.0f}-{enr27 / (p26['lm_fte'] - 70):.0f}
students per L&amp;M FTE. Other caveats: the {CO_CUT} was given as "rough math", the comparison districts stay at 2025-26, the
targets are General Fund only while ERS counts all funds, and enrollment is scaled by actual daily membership, which isn't exactly
ERS's district-managed count.</p>"""
    + calc_table(['', 'Enrollment', 'Schools', 'Average size', 'School-based FTE', 'Students per school-based FTE', 'L&M FTE',
                  'Students per L&M FTE', 'Ratio'],
        [[rowname(n), fmt(V[n]['enr'], 0), fmt(V[n]['schools'], 1), fmt(V[n]['size'], 0), fmt(V[n]['sb_fte'], 0), fmt(V[n]['spsb'], 2),
          fmt(V[n]['lm_fte'], 0), fmt(V[n]['splm'], 1), f"<b>{fmt(V[n]['ratio'], 2)}</b>"] for n in ['Portland 2026'] + PROPS]))
calcs = {
    'calc-enr': ('Enrollment (district-managed)', slide_links(5, 6), f"""
<p>Copied from slide 5's first row: <span class="f">{tag('E')} enrollment (district-managed)</span>. These are K-12 students in the
district's own schools. Charters and pre-K are left out (slide 22), and comparison districts are 2025-26. Slide 6's K-12 enrollment row
gives the same figures rounded to thousands. Portland 2026's {N0:,} is also the enrollment slide 6's bars are scaled to.</p>"""
        + calc_table(['', 'E: enrollment', 'Slide 6 (thousands)'], [[rowname(n), f"<b>{V[n]['enr']:,}</b>", f"{round(V[n]['enr'] / 1000)}K"] for n in ROWS])),
    'calc-schools': ('Schools', slide_links(5), f"""
<p>ERS gives no school counts. Each district's count follows from two rows of slide 5:
<span class="f">Schools = {tag('E')} enrollment &divide; {tag('S')} average school size</span></p>
<p>Slide 22 says school-level figures leave out alternative schools. If {tag('E')} includes alternative-school students and {tag('S')}
doesn't, these counts are slightly high.</p>""" + calc_table(['', 'E: enrollment', 'S: average size', 'E / S'],
        [[rowname(n), f"{V[n]['enr']:,}", f"{V[n]['size']}", f"<b>{V[n]['schools']:.1f}</b>"] for n in ROWS])),
    'calc-size': ('Average school size', slide_links(5), f"""
<p>Copied from slide 5's last row: <span class="f">{tag('S')} average school size</span>. Per slide 22, alternative schools are left out.</p>"""
        + calc_table(['', 'S: average school size'], [[rowname(n), f"<b>{V[n]['size']}</b>"] for n in ROWS])),
    'calc-spsb': ('Students per school-based FTE', slide_links(18, 5, 6), f"""
<p><span class="f">Students per school-based FTE = {K} &divide; {tag('B')} slide 18 bar</span></p>
<p>Slide 18's title reads "School-Based Staff FTE / Average School Size", which suggests staff per school. The bars can't be that.
With each district's own school size, the share of each district's staff that would have to be in schools comes out as below.
District B would need more school staff than it has staff, and E and H would have only half their staff in schools.
With every district multiplied by Portland 2026's {K}, the shares are 76-90%. That range is consistent with slide 8, where
Portland's school-reported plus school-on-central staff are 85.1% + 1.2% = 86.3%. So each bar is
<span class="f">{tag('B')} = school-based FTE &divide; students &times; {K}</span>. Its inverse, times {K}, is students per
school-based FTE.</p>
<p class="small">Share if per actual school = B &divide; (T &divide; {N0:,} &times; S). Share if per student &times; {K} = B &divide; (T &divide; {N0:,} &times; {K}).
T is slide 6. Bars are whole numbers, so each result is accurate to about 1%. Portland 2025 also uses {K}. With its own 2025 average size
of {SIZE['Portland 2025']} it would be {SIZE['Portland 2025'] / B18['Portland 2025']:.1f}.</p>"""
        + calc_table(['', 'B: slide 18 bar', f'{K} / B', 'School share if per actual school', f'School share if per student x {K}'],
        [[rowname(n), f"{V[n]['bar']}", f"<b>{V[n]['spsb']:.2f}</b>",
          f"{V[n]['bar'] / (V[n]['tot_adj'] / N0 * V[n]['size']):.0%}", f"{V[n]['bar'] / (V[n]['tot_adj'] / N0 * K):.0%}"] for n in ROWS])),
    'calc-splm': ('Students per L&M FTE', slide_links(5, 6, 10), f"""
<p>Slide 6 gives total FTE as if every district had Portland 2026's enrollment ({N0:,}). Undoing that scaling and taking slide 10's share gives
each district's L&M FTE:</p>
<p><span class="f">Actual total FTE = {tag('T')} &times; {tag('E')} &divide; {N0:,}</span><br>
<span class="f">L&amp;M FTE = {tag('L')} &times; actual total FTE</span><br>
<span class="f">Students per L&amp;M FTE = {tag('E')} &divide; L&amp;M FTE = {N0:,} &divide; ({tag('L')} &times; {tag('T')})</span></p>
<p>Check: this gives Portland 2026 {V['Portland 2026']['lm_fte']:.0f} L&amp;M FTE. Slide 10's note says 312. For Portland 2025 it gives
{V['Portland 2025']['lm_fte']:.0f} against the note's 368, inside the rounding of 7.8%. Slide 10's shares are rounded to 0.1 point, so each
result is accurate to about 1-2% (E's 3.2% to about 1.6%).</p>"""
        + calc_table(['', 'E: enrollment', 'T: slide 6', 'Actual total FTE', 'L: slide 10', 'L&M FTE', 'E / L&M FTE'],
        [[rowname(n), f"{V[n]['enr']:,}", f"{V[n]['tot_adj']:,}", f"{V[n]['total']:,.0f}", f"{V[n]['lm']:.1%}", f"{V[n]['lm_fte']:,.0f}",
          f"<b>{V[n]['splm']:.1f}</b>"] for n in ROWS])),
    'calc-ratio': ('Ratio: school-based FTE per L&M FTE', slide_links(5, 6, 10, 18), f"""
<p><span class="f">Ratio = students per L&amp;M FTE &divide; students per school-based FTE</span><br>
equivalently <span class="f">school-based FTE &divide; L&amp;M FTE</span>, where school-based FTE = {tag('B')} &divide; {K} &times; {tag('E')}.</p>
<p>The number of schools cancels, so this is also L&amp;M FTE per school compared with school-based FTE per school. One caveat:
the school-based figure leaves out alternative schools (slide 22) and the L&amp;M figure doesn't.</p>"""
        + calc_table(['', 'Students per L&M FTE', 'Students per school-based FTE', 'Ratio', 'School-based FTE', 'L&M FTE',
                      'L&M FTE per school', 'School-based FTE per school'],
        [[rowname(n), f"{V[n]['splm']:.1f}", f"{V[n]['spsb']:.2f}", f"<b>{V[n]['ratio']:.2f}</b>", f"{V[n]['sb_fte']:,.0f}", f"{V[n]['lm_fte']:,.0f}",
          f"{V[n]['lm_fte'] / V[n]['schools']:.1f}", f"{V[n]['sb_fte'] / V[n]['schools']:.1f}"] for n in ROWS])),
    **({'calc-2027': calc27} if PROP else {}),
}

# main table
head = '<th scope="col">District</th>' + ''.join(
    f'<th scope="col"><a href="#{cid}" class="colhead" data-calc="{cid}">{e(h)}</a>'
    f'<span class="dir">rank: {"lowest" if k in LOW_FIRST else "highest"} first</span></th>' for k, h, d, cid in COLS)
body = []
for n in ['Portland 2026'] + PROPS + LETTERS + ['Median', 'Portland 2025']:
    if n == 'Median':
        body.append('<tr class="med"><th scope="row">Median of A-H</th>' + ''.join(
            f'<td>{fmt(MED[k], d)}</td>' for k, h, d, cid in COLS) + '</tr>')
        continue
    cells = []
    for k, h, d, cid in COLS:
        c = fmt(V[n][k], d)
        if n == 'Portland 2026' or n in PROP:
            c += f' <span class="rank">({ordinal(rank(k, n))} of {len(RANKED)})</span>'
        go = 'calc-2027' if n in PROP else cid
        cells.append(f'<td><a href="#{go}" class="cell" data-calc="{go}">{c}</a></td>')
    cls = ' class="pps"' if n == 'Portland 2026' else (' class="pps25"' if n == 'Portland 2025' else
                                                       (' class="pps27"' if n in PROP else ''))
    label = (f'<a href="#calc-2027" data-calc="calc-2027">{e(n)}</a> <span class="rank">(estimate)</span>' if n in PROP else
             rowname(n) + (' <span class="rank">(not ranked)</span>' if n == 'Portland 2025' else ''))
    body.append(f'<tr{cls}><th scope="row">{label}</th>' + ''.join(cells) + '</tr>')

calc_html = ''.join(f"""
<section class="calc-sec" id="{cid}" hidden>
  <div class="calc-head"><h3>{e(title)}</h3><div>From {links}</div></div>
  {content}
</section>""" for cid, (title, links, content) in calcs.items())

ann_html = ''.join(f"""
<section id="slide-{i}" class="slide">
  <h3>Slide {i} <a class="chip" href="{e(DECK)}" target="_blank" rel="noopener">open the deck</a></h3>
  <ul class="legend">{''.join(f'<li>{tag(k)} {e(t)}</li>' for k, t in notes)}</ul>
</section>""" for i, notes in ANN.items())
legend = ''.join(f'<li>{tag(k)} {e(t)}</li>' for k, t in KEYS.items())

page = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ERS Staffing Table</title>
<style>
:root {{ --bg:#fff; --text:#1d1d1f; --muted:#5f6368; --line:#dadce0; --soft:#f4f6f8; --hl:#fff6e0; --link:#0b57d0;
  --kE:#e65100; --kS:#ad1457; --kT:#6a1b9a; --kL:#2e7d32; --kB:#0d47a1; --kX:#5a5a5a; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#16181b; --text:#e8eaed; --muted:#a0a4a8; --line:#3a3d41; --soft:#1f2226;
  --hl:#3a3220; --link:#8ab4f8; }} }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--text); font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,Arial,sans-serif; }}
main {{ max-width:1180px; margin:0 auto; padding:24px 16px 64px; }}
h1 {{ font-size:1.6rem; margin:0 0 4px; }} h2 {{ font-size:1.2rem; margin:40px 0 8px; }} h3 {{ margin:0; font-size:1.05rem; }}
p {{ margin:8px 0; }} a {{ color:var(--link); }}
.sub {{ color:var(--muted); margin:0 0 20px; }}
.tw {{ overflow-x:auto; border:1px solid var(--line); border-radius:8px; }}
table {{ border-collapse:collapse; width:100%; font-variant-numeric:tabular-nums; }}
th, td {{ padding:8px 10px; border-bottom:1px solid var(--line); text-align:right; white-space:nowrap; }}
th:first-child, td:first-child {{ text-align:left; }}
thead th {{ background:var(--soft); vertical-align:bottom; white-space:normal; min-width:110px; }}
tbody tr:last-child th, tbody tr:last-child td {{ border-bottom:0; }}
.main a.colhead {{ font-weight:600; text-decoration:underline dotted; }}
.main a.cell {{ color:inherit; text-decoration:none; display:block; }}
.main a.cell:hover {{ text-decoration:underline; }}
.main td.active, .main thead th.active {{ background:var(--hl); }}
tbody th {{ font-weight:400; }}
tr.pps th, tr.pps td {{ font-weight:600; }}
tr.pps25 th, tr.pps25 td {{ color:var(--muted); border-top:2px solid var(--line); }}
tr.pps27 th, tr.pps27 td {{ font-style:italic; background:var(--soft); }}
tr.pps27 th a {{ color:inherit; }}
tr.med th, tr.med td {{ background:var(--soft); font-weight:600; }}
.dir {{ display:block; font-weight:400; font-size:.78rem; color:var(--muted); margin-top:2px; }}
.rank {{ font-weight:400; color:var(--muted); font-size:.9em; }}
.note {{ color:var(--muted); font-size:.9rem; }}
.small {{ font-size:.88rem; color:var(--muted); }}
.calc-sec {{ margin-top:16px; border:1px solid var(--line); border-left:4px solid var(--link); border-radius:8px; padding:14px 16px; }}
.calc-head {{ display:flex; flex-wrap:wrap; gap:8px 16px; align-items:baseline; justify-content:space-between; margin-bottom:6px; }}
.calc {{ font-size:.92rem; }} .calc thead th {{ min-width:0; }}
.f {{ font-family:ui-monospace,Consolas,monospace; font-size:.92em; background:var(--soft); padding:1px 6px; border-radius:4px; }}
.k {{ display:inline-block; min-width:1.4em; text-align:center; color:#fff; border-radius:4px; font:600 .8em/1.5 system-ui,sans-serif; padding:0 3px; }}
.kE {{ background:var(--kE); }} .kS {{ background:var(--kS); }} .kT {{ background:var(--kT); }} .kL {{ background:var(--kL); }} .kB {{ background:var(--kB); }} .kX {{ background:var(--kX); }}
.chip {{ display:inline-block; border:1px solid var(--line); border-radius:999px; padding:0 10px; font-size:.88rem; text-decoration:none; margin-left:4px; }}
.legend {{ list-style:none; padding:0; margin:8px 0; display:grid; grid-template-columns:repeat(auto-fit, minmax(min(320px, 100%), 1fr)); gap:4px 16px; font-size:.92rem; }}
.slide {{ margin:0 0 16px; border:1px solid var(--line); border-radius:8px; padding:12px 16px; }}
.slide .legend {{ grid-template-columns:1fr; }}
.slide.flash {{ outline:3px solid var(--link); outline-offset:2px; }}
ul.plain {{ margin:8px 0; padding-left:20px; }}
</style>
</head>
<body>
<main>
<h1>Where the staffing table's numbers come from</h1>
<p class="sub">Every figure is calculated from ERS's "Budget Benchmarking, Fall 2026" slides for Portland Public Schools (PPS board meeting, Dec 1, 2026).
{"The Portland 2027 proposed row also uses PPS's October 20, 2026 budget report and November 2, 2026 press conference. " if PROP else ""}The calculations and notes are independent, not ERS's or PPS's. ERS's deck is on PPS's BoardBook:
<a href="{e(DECK)}" target="_blank" rel="noopener">deck</a>, <a href="{e(E['memo_url'])}" target="_blank" rel="noopener">memo</a>.</p>

<h2 id="table">Table</h2>
<p class="note">Select a column heading or any value to see its calculation. Portland 2026's rank is among Portland 2026 and Districts A-H:
lowest first for students per school-based FTE, highest first for the others. {"Portland 2027 proposed is ranked the same way, on its own against A-H. It is an estimate, not ERS's: Portland 2026 less PPS's top-line 2027-28 staff reductions (select it to see how). " if PROP else ""}Portland 2025 is shown for reference and isn't ranked. Portland 2026 uses 2026-27 budgets, and Districts A-H and Portland 2025 use 2025-26 (slide 22).</p>
<div class="tw main"><table class="main">
<thead><tr>{head}</tr></thead>
<tbody>{''.join(body)}</tbody>
</table></div>
<p class="note">The median row is the median of Districts A-H for each column, taken separately. ERS's own "Median" columns are its
weighted medians (slide 21), so they aren't used here.</p>

<div id="calcs">{calc_html}</div>

<h2 id="key">Key to the letters</h2>
<ul class="legend">{legend}</ul>
<ul class="plain note">
<li>Slide 6 is scaled to Portland 2026's enrollment of {N0:,}. Multiplying by E / {N0:,} gives each district's actual total FTE.
This reproduces the 312 L&amp;M FTE that slide 10 gives for Portland 2026.</li>
<li>Slide 18's bars are school-based FTE per student &times; {K}, not staff per actual school (see the Students per school-based FTE calculation).</li>
<li>Slide 22 says school-level figures (slides 17-18 and average school size) leave out alternative schools. It also says charters,
pre-K, operations staff, after-school coaches and substitutes are left out everywhere.</li>
</ul>

<h2 id="annotated">Notes on the slides used</h2>
<p class="note">What each lettered figure is on ERS's slides and how the table uses it. The slides themselves are in
<a href="{e(DECK)}" target="_blank" rel="noopener">ERS's deck on PPS's BoardBook</a>.</p>
{ann_html}
</main>
<script>
(function () {{
  var secs = document.querySelectorAll('.calc-sec');
  function show(id, scroll) {{
    secs.forEach(function (s) {{ s.hidden = s.id !== id; }});
    document.querySelectorAll('.main th, .main td').forEach(function (c) {{ c.classList.remove('active'); }});
    var col = -1;
    document.querySelectorAll('.main thead th').forEach(function (th, i) {{
      var a = th.querySelector('a'); if (a && a.dataset.calc === id) {{ col = i; th.classList.add('active'); }}
    }});
    if (col > 0) document.querySelectorAll('.main tbody tr').forEach(function (tr) {{
      var c = tr.children[col]; if (c) c.classList.add('active');
    }});
    var el = document.getElementById(id);
    if (el && scroll) el.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
    if (scroll && history.replaceState) history.replaceState(null, '', '#' + id);
  }}
  document.querySelectorAll('[data-calc]').forEach(function (a) {{
    a.addEventListener('click', function (ev) {{ ev.preventDefault(); show(a.dataset.calc, true); }});
  }});
  document.querySelectorAll('[data-slide]').forEach(function (a) {{
    a.addEventListener('click', function () {{
      var f = document.getElementById('slide-' + a.dataset.slide);
      if (!f) return; f.classList.add('flash'); setTimeout(function () {{ f.classList.remove('flash'); }}, 1600);
    }});
  }});
  var h = location.hash.slice(1);
  show(/^calc-/.test(h) ? h : 'calc-enr', /^calc-/.test(h));
}})();
</script>
</body>
</html>
"""
with open(os.path.join(OUT, 'index.html'), 'w', encoding='utf-8', newline='\n') as f:
    f.write(page)
print('->', os.path.join(OUT, 'index.html'))
for n in ROWS + PROPS:
    print(f"{n:14}", '  '.join(fmt(V[n][k], d) for k, h, d, cid in COLS))
print(f'school-based cut {SB_CUT}, L&M cut {LM_CUT:.1f} at {LM_RATE:,.0f}, operations {OPS_FTE:.0f}, enrollment x {ENR_F:.4f}')
for n in PROPS:
    print(n, {k: f'{ordinal(rank(k, n))} of {len(RANKED)}' for k, *_ in COLS})
print('median        ', '  '.join(fmt(MED[k], d) for k, h, d, cid in COLS))
print('Portland 2026 ranks:', {k: f'{ordinal(rank(k))} of {len(RANKED)}' for k, *_ in COLS})
