"""ERS's partner map (deck slide 2) as latitude/longitude, and the school districts nearest each dot.

The slide's map is vector art: each state is a filled path and each partner a 6.7-point circle (dark blue: current
district partner, Jan 2025-Jun 2026; grey: past district partner; light blue state: current state partner; grey
state: past state partner). This fits the slide's lower-48 state shapes to the Census Bureau's state boundaries
(cartographic boundary file, 1:20m) drawn in an Albers equal-area conic projection, with a least-squares affine map
from projected coordinates to the slide, then inverts it at each dot. States are matched to the slide's shapes by
centroid, iteratively; the fit's residual is printed. Each dot then gets the districts (CCD 2024-25 directory, the
district office's location) within --radius km, largest first.

    python tools/extract_partner_map.py [--radius 25] [--min-enroll 5000]
writes data/derived/ers_partner_map.json
"""
import argparse, io, json, math, os, struct, sys, zipfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from shapely.geometry import Polygon, MultiPolygon
from common import RAW, get, wjson

ap = argparse.ArgumentParser()
ap.add_argument('--radius', type=float, default=25)
ap.add_argument('--min-enroll', type=int, default=5000)
ap.add_argument('--year', type=int, default=2024)
a = ap.parse_args()

# ---------- Census state boundaries (shapefile read by hand: polygons and the DBF's names) ----------
ZURL = 'https://www2.census.gov/geo/tiger/GENZ2023/shp/cb_2023_us_state_20m.zip'
z = zipfile.ZipFile(io.BytesIO(get(ZURL, os.path.join(RAW, 'cb_2023_us_state_20m.zip'))))
shp = z.read('cb_2023_us_state_20m.shp'); dbf = z.read('cb_2023_us_state_20m.dbf')

def dbf_rows(b):
    n, hl, rl = struct.unpack('<IHH', b[4:12]); fields = []; o = 32
    while b[o] != 0x0D:
        fields.append((b[o:o + 11].split(b'\0')[0].decode(), b[o + 16])); o += 32
    rows = []
    for i in range(n):
        r = b[hl + i * rl + 1: hl + (i + 1) * rl]; d = {}; p = 0
        for name, ln in fields:
            d[name] = r[p:p + ln].decode('latin-1').strip(); p += ln
        rows.append(d)
    return rows

def shp_polys(b):
    o = 100; out = []
    while o < len(b):
        _, clen = struct.unpack('>ii', b[o:o + 8]); c = b[o + 8:o + 8 + clen * 2]; o += 8 + clen * 2
        st = struct.unpack('<i', c[:4])[0]
        if st != 5: out.append([]); continue
        np_, npt = struct.unpack('<ii', c[36:44])
        parts = list(struct.unpack(f'<{np_}i', c[44:44 + 4 * np_])) + [npt]
        pts = np.frombuffer(c[44 + 4 * np_:44 + 4 * np_ + 16 * npt], dtype='<f8').reshape(-1, 2)
        out.append([pts[parts[i]:parts[i + 1]] for i in range(np_)])
    return out

rows, polys = dbf_rows(dbf), shp_polys(shp)
LOWER48 = {r['STUSPS']: p for r, p in zip(rows, polys) if r['STUSPS'] not in ('AK', 'HI', 'PR')}

# Albers equal-area conic (USGS lower-48 parameters, spherical)
P1, P2, L0, F0 = map(math.radians, (29.5, 45.5, -96.0, 23.0))
N = (math.sin(P1) + math.sin(P2)) / 2; C = math.cos(P1) ** 2 + 2 * N * math.sin(P1); R0 = math.sqrt(C - 2 * N * math.sin(F0)) / N
def albers(lon, lat):
    lon, lat = np.radians(lon), np.radians(lat); r = np.sqrt(C - 2 * N * np.sin(lat)) / N; t = N * (lon - L0)
    return np.c_[r * np.sin(t), R0 - r * np.cos(t)]
def albers_inv(x, y):
    r = np.hypot(x, R0 - y); t = np.arctan2(x, R0 - y)
    return np.degrees(L0 + t / N), np.degrees(np.arcsin((C - (r * N) ** 2) / (2 * N)))

def geom(rings):
    ps = [Polygon(r) for r in rings if len(r) >= 4]
    ps = [p if p.is_valid else p.buffer(0) for p in ps]
    return max(ps, key=lambda p: p.area) if ps else None  # the mainland part
proj = {k: geom([albers(r[:, 0], r[:, 1]) for r in v]) for k, v in LOWER48.items()}

# ---------- the slide's shapes ----------
DECK = os.path.join(RAW, 'ers_deck', 'ers_budget_benchmarking_fall_2026.pdf')
import pymupdf
page = pymupdf.open(DECK)[1]
dots, shapes = [], []
for d in page.get_drawings():
    r, f = d['rect'], d.get('fill')
    if f and abs(r.width - 6.7) < 0.3 and abs(r.height - 6.7) < 0.3:
        kind = 'current' if f[2] > 0.6 and f[0] < 0.3 else 'past'
        dots.append(dict(kind=kind, x=(r.x0 + r.x1) / 2, y=(r.y0 + r.y1) / 2)); continue
    if not f or r.width < 3: continue
    pts = []
    for it in d['items']:
        if it[0] == 'l': pts += [it[1], it[2]]
        elif it[0] == 'c': pts += [it[1], it[4]]
        elif it[0] == 're': q = it[1]; pts += [q.tl, q.tr, q.br, q.bl]
    if len(pts) < 4: continue
    g = Polygon([(p.x, -p.y) for p in pts])  # y up, like the projection
    g = g if g.is_valid else g.buffer(0)
    if g.is_empty: continue
    status = 'current' if f[2] > 0.95 and f[0] < 0.8 else 'past' if f[0] < 0.8 else 'none'
    shapes.append(dict(g=g, fill=f, status=status, rect=r))
# the lower-48 map: shapes left of the legend and above the Alaska/Hawaii inset box
# (not the legend's swatches, the white box behind a state, or the Alaska/Hawaii inset)
map_shapes = [s for s in shapes if s['rect'].x1 < 715 and s['rect'].width > 9 and min(s['fill']) < 0.99
              and not (s['rect'].x1 < 220 and s['rect'].y0 > 420)]

# ---------- fit: affine from projected to slide, matching states by centroid ----------
pc = {k: np.array(g.centroid.coords[0]) for k, g in proj.items()}
sc = np.array([s['g'].centroid.coords[0] for s in map_shapes])
PA = np.array(list(pc.values())); keys = list(pc)
ax = lambda A: (A - A.mean(0)) / A.std(0)
def fit(src, dst):
    X = np.c_[src, np.ones(len(src))]; M, *_ = np.linalg.lstsq(X, dst, rcond=None); return M
M = fit(np.array([PA.min(0), PA.max(0)]), np.array([sc.min(0), sc.max(0)]))  # start: bounding boxes
# Control states, identified by hand on slide 2 by their shading and shape (slide bounding box x0, y0, x1, y1).
# Their projected bounding-box corners fix the affine map; every other state then checks it.
CONTROL = {'WA': (134, 126, 216, 184), 'CA': (106, 231, 213, 399), 'AZ': (200, 333, 284, 430), 'TX': (312, 354, 489, 520),
           'NE': (352, 249, 456, 296), 'LA': (481, 404, 553, 463), 'IN': (549, 253, 587, 322), 'MI': (508, 170, 604, 255),
           'TN': (529, 329, 632, 369), 'GA': (589, 358, 656, 427), 'NC': (605, 313, 711, 362), 'NY': (639, 175, 713, 238)}
src, dst = [], []
for k, (x0, y0, x1, y1) in CONTROL.items():
    b = proj[k].bounds  # minx, miny, maxx, maxy (y up)
    src += [(b[0], b[1]), (b[2], b[3]), (b[0], b[3]), (b[2], b[1])]
    dst += [(x0, -y1), (x1, -y0), (x0, -y0), (x1, -y1)]
M = fit(np.array(src), np.array(dst))
from scipy.optimize import linear_sum_assignment
pp = np.c_[PA, np.ones(len(PA))] @ M
cost = ((pp[:, None, :] - sc[None, :, :]) ** 2).sum(2)
J, I = linear_sum_assignment(cost)
pairs = [(j, i) for j, i in zip(J, I)]
# Refine: every matched state's bounding-box corners, fitted with a second-order polynomial (absorbs the slide map's
# own projection, which is close to but not exactly this Albers), keeping matches the control fit placed well.
good = [(j, i) for j, i in pairs if cost[j, i] ** 0.5 < 12]
def corners(b): return [(b[0], b[1]), (b[2], b[3]), (b[0], b[3]), (b[2], b[1])]
src = np.array(sum((corners(proj[keys[j]].bounds) for j, _ in good), []))
dst = np.array(sum((corners(map_shapes[i]['g'].bounds) for _, i in good), []))
mu, sd = src.mean(0), src.std(0)
def feats(P):
    u = (np.asarray(P) - mu) / sd
    return np.c_[np.ones(len(u)), u, u ** 2, u[:, :1] * u[:, 1:]]
Q, *_ = np.linalg.lstsq(feats(src), dst, rcond=None)
fwd = lambda P: feats(P) @ Q
cres = fwd(src) - dst
print(f'polynomial fit on {len(good)} states: bounding-box corner residual {np.sqrt((cres ** 2).sum(1).mean()):.2f} slide points')
res = fwd(PA[[j for j, _ in pairs]]) - sc[[i for _, i in pairs]]
rms = float(np.sqrt((res ** 2).sum(1).mean()))
print(f'fit: {len(pairs)} states matched, centroid residual {rms:.2f} slide points (a dot is 6.7)')
state_of = {keys[j]: map_shapes[i] for j, i in pairs}

A2, t = M[:2], M[2]
from scipy.optimize import least_squares
def to_lonlat(x, y):
    q0 = np.linalg.solve(A2.T, np.array([x, -y]) - t)  # affine guess, then invert the polynomial
    q = least_squares(lambda q: fwd(q[None, :])[0] - np.array([x, -y]), q0).x
    return albers_inv(q[0], q[1])

# ---------- districts near each dot ----------
D = json.load(open(os.path.join(RAW, f'ccd_districts_{a.year}.json'), encoding='utf-8'))
D = [d for d in D if (d.get('enrollment') or 0) >= a.min_enroll and d.get('latitude') and d.get('agency_type') in (1, 2, 7)]
def km(lat1, lon1, lat2, lon2):
    p = math.pi / 180; h = math.sin((lat2 - lat1) * p / 2) ** 2 + math.cos(lat1 * p) * math.cos(lat2 * p) * math.sin((lon2 - lon1) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))
out = []
for k, dt in enumerate(sorted(dots, key=lambda d: (d['kind'], d['x']))):
    lon, lat = to_lonlat(dt['x'], dt['y'])
    near = sorted(((km(lat, lon, d['latitude'], d['longitude']), d) for d in D), key=lambda t: t[0])
    cands = [dict(leaid=d['leaid'], name=d['lea_name'], state=d['state_location'], enrollment=d['enrollment'], km=round(k_, 1))
             for k_, d in near if k_ <= a.radius]
    cands.sort(key=lambda c: -c['enrollment'])
    out.append(dict(kind=dt['kind'], lat=round(float(lat), 3), lon=round(float(lon), 3), slide_x=round(dt['x'], 1), slide_y=round(dt['y'], 1),
                    nearest=dict(name=near[0][1]['lea_name'], state=near[0][1]['state_location'], km=round(near[0][0], 1)), candidates=cands[:8]))
states = {k: s['status'] for k, s in state_of.items() if s['status'] != 'none'}
p = wjson(dict(source='ERS deck slide 2 (Fall 2026), vector dots georeferenced to Census 2023 state boundaries', fit_rms_points=round(rms, 2),
               state_partners=states, dots=out), 'data', 'derived', 'ers_partner_map.json')
print(len(out), 'dots:', sum(d['kind'] == 'current' for d in out), 'current,', sum(d['kind'] == 'past' for d in out), 'past ->', p)
print('state partners:', states)
for d in out:
    if d['kind'] == 'current':
        print(f"{d['lat']:7.2f} {d['lon']:8.2f}  nearest {d['nearest']['name']}, {d['nearest']['state']} ({d['nearest']['km']} km);  ",
              '; '.join(f"{c['name']} {c['enrollment']:,}" for c in d['candidates'][:4]))
