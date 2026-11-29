#!/usr/bin/env python3
"""Builds the NYC trip site's data and images.

Reads  data/trip.json, data/nyc-map.json and data/photos/
Writes site/data.js, site/img/<id>.jpg (1600px, for the photo viewer),
       site/img/{xs,s,m}/<id>.{avif,jpg} (360/720/1100px thumbnails, AVIF with a JPEG fallback)
       and site/sw.js (offline cache, versioned by content hash).
       Photos listed in data/hdr/hdr.json get an HDR gain map (Ultra HDR JPEG), see scripts/make-hdr.py.

AVIF quality is picked per photo: the lowest setting whose SSIMULACRA2 score (against the
resized original) beats the JPEG it replaces by 2 points, so the AVIF always looks at least
as good. Choices are cached in data/avif-quality.json; only new or changed photos are re-tuned
(needs `pip install ssimulacra2`).

Only photos marked "featured" in trip.json are published.
Run: python3 scripts/build.py
"""
import hashlib
import io
import json
import os
import tempfile
from concurrent.futures import ProcessPoolExecutor

from PIL import Image

import ultrahdr  # noqa: E402  (scripts/ultrahdr.py)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'data')
OUT = os.path.join(ROOT, 'site')

trip = json.load(open(os.path.join(SRC, 'trip.json')))
geo = json.load(open(os.path.join(SRC, 'nyc-map.json')))
lon0, lat0, lon1, lat1 = geo['bbox']


def project(lon, lat):
    return round((lon - lon0) * geo['cos'] * geo['k'], 1), round((lat1 - lat) * geo['k'], 1)


# (folder, longest side, JPEG fallback quality); m is only made for the opening photo strip
SIZES = [('xs', 360, 72), ('s', 720, 74), ('m', 1100, 80)]
DECK = ['0927', '0814', '0937', '0748', '0773', '0932', '0868', '5764', '0821', '0750']
QFILE = os.path.join(SRC, 'avif-quality.json')
# photos with an HDR gain map (made by scripts/make-hdr.py) are published as Ultra HDR JPEGs:
# the same SDR picture everywhere, brighter highlights on HDR screens
HDR = json.load(open(os.path.join(SRC, 'hdr', 'hdr.json')))


def tones(path):
    """Two colours per photo (top and bottom half) for the 'trip in colour' strip: the biggest
    colour cluster in each half, nudged towards more saturated clusters so it isn't just grey."""
    im = Image.open(path).convert('RGB').resize((48, 64))
    out = []
    for half in (im.crop((0, 0, 48, 32)), im.crop((0, 32, 48, 64))):
        q = half.quantize(5, method=Image.Quantize.MEDIANCUT)
        pal = q.getpalette()
        best = max(q.getcolors(), key=lambda c: c[0] * (0.35 + (max(pal[c[1] * 3:c[1] * 3 + 3]) - min(pal[c[1] * 3:c[1] * 3 + 3])) / 255))
        out.append('%02x%02x%02x' % tuple(pal[best[1] * 3:best[1] * 3 + 3]))
    return out


def with_hdr(pid, jpg, size):
    if pid not in HDR:
        return jpg
    gm = Image.open(os.path.join(SRC, 'hdr', f'{pid}.png')).resize((size[0] // 2, size[1] // 2), Image.BOX)
    return ultrahdr.attach(jpg, gm, HDR[pid])


def s2(ref_png, data):
    from ssimulacra2 import compute_ssimulacra2
    with tempfile.NamedTemporaryFile(suffix='.png') as t:
        Image.open(io.BytesIO(data)).convert('RGB').save(t.name)
        return compute_ssimulacra2(ref_png, t.name)


def avif(im, q):
    b = io.BytesIO(); im.save(b, 'AVIF', quality=q, speed=4); return b.getvalue()


def tune(im, jpg):
    """Lowest AVIF quality that scores 2+ points above the JPEG fallback."""
    with tempfile.NamedTemporaryFile(suffix='.png') as ref:
        im.save(ref.name)
        goal = s2(ref.name, jpg) + 2
        lo, hi = 30, 92
        while lo < hi:
            mid = (lo + hi) // 2
            if s2(ref.name, avif(im, mid)) >= goal: hi = mid
            else: lo = mid + 1
        return lo


def make(job):
    pid, src, digest, known = job
    out = {}
    base = Image.open(src).convert('RGB')
    for d, w, jq in SIZES:
        if d == 'm' and pid not in DECK:
            continue
        im = base.copy(); im.thumbnail((w, w), Image.LANCZOS)
        b = io.BytesIO(); im.save(b, 'JPEG', quality=jq, optimize=True, progressive=True); jpg = b.getvalue()
        key = f'{pid}/{d}/{digest}'
        q = known.get(key) or tune(im, jpg)
        out[key] = q
        open(os.path.join(OUT, 'img', d, f'{pid}.jpg'), 'wb').write(with_hdr(pid, jpg, im.size) if d == 'm' else jpg)
        open(os.path.join(OUT, 'img', d, f'{pid}.avif'), 'wb').write(avif(im, q))
    return out


for d, _, _ in SIZES:
    os.makedirs(os.path.join(OUT, 'img', d), exist_ok=True)
known = json.load(open(QFILE)) if os.path.exists(QFILE) else {}
keep = set()
photos, jobs = [], []
for p in trip['photos']:
    if not p.get('featured'):
        continue
    src = os.path.join(SRC, p['file'])
    full = open(src, 'rb').read()
    open(os.path.join(OUT, 'img', f"{p['id']}.jpg"), 'wb').write(with_hdr(p['id'], full, Image.open(src).size))
    jobs.append((p['id'], src, hashlib.sha256(open(src, 'rb').read()).hexdigest()[:12], known))
    keep.add(p['id'])
    photos.append({k: p[k] for k in ('id', 'date', 'time', 'place', 'caption', 'w', 'h', 'placeId')
                   if k in p} | ({'exif': p['exif']} if p.get('exif') else {}) | ({'hdr': 1} if p['id'] in HDR else {}) | {'c': tones(src)})
quality = {}
with ProcessPoolExecutor() as ex:
    for r in ex.map(make, jobs):
        quality |= r
json.dump(dict(sorted(quality.items())), open(QFILE, 'w'), indent=0)

# drop images that are no longer featured
for d in ['.'] + [s[0] for s in SIZES]:
    folder = os.path.join(OUT, 'img', d)
    for f in os.listdir(folder):
        if f.endswith(('.jpg', '.avif')) and f.split('.')[0] not in keep or (d == 'm' and f.split('.')[0] not in DECK):
            os.remove(os.path.join(folder, f))

# rough time of day each place was visited, in minutes after midnight: photo times where we
# have them, otherwise spread evenly along that day's route between the known times
visits = {}
for day, route in trip['routes'].items():
    shots = sorted((int(ph['time'][:2]) * 60 + int(ph['time'][3:5]), ph['placeId']) for ph in trip['photos']
                   if ph['date'] == day and ph.get('placeId') and ph.get('time'))
    stops = [x for k, x in enumerate(route) if k == 0 or x != route[k - 1]]
    # match photos to stops keeping both in order, as many as possible (photos at a place that
    # doesn't fit the route order are skipped); a stop can take several photos
    P, N = len(shots), len(stops)
    dp = [[0] * (N + 1) for _ in range(P + 1)]
    for i in range(1, P + 1):
        for j in range(1, N + 1):
            dp[i][j] = max(dp[i - 1][j], dp[i][j - 1], dp[i - 1][j] + 1 if shots[i - 1][1] == stops[j - 1] else 0)
    times, i, j = [None] * N, P, N
    while i and j:
        if shots[i - 1][1] == stops[j - 1] and dp[i][j] == dp[i - 1][j] + 1:
            times[j - 1] = shots[i - 1][0]; i -= 1   # keeps the earliest photo at that stop
        elif dp[i][j] == dp[i - 1][j]:
            i -= 1
        else:
            j -= 1
    known = [k for k, t in enumerate(times) if t is not None]
    for k in range(len(times)):
        if times[k] is not None:
            continue
        a = max((j for j in known if j < k), default=None)
        b = min((j for j in known if j > k), default=None)
        if a is not None and b is not None:
            times[k] = round(times[a] + (times[b] - times[a]) * (k - a) / (b - a))
        elif b is not None:
            times[k] = max(360, times[b] - 45 * (b - k))
        elif a is not None:
            times[k] = min(1439, times[a] + 45 * (k - a))
    for x, t in zip(stops, times):
        if t is not None:
            visits.setdefault(x, set()).add(t)

places = []
for pl in trip['places']:
    x, y = project(pl['lon'], pl['lat'])
    days = [d for d, r in trip['routes'].items() if pl['id'] in r]
    places.append({k: pl[k] for k in ('id', 'name', 'sub', 'borough')} | {'x': x, 'y': y, 'days': days,
                                                                     't': sorted(visits.get(pl['id'], []))})

data = {
    'title': 'New York',
    'dates': trip['dates'],
    'totals': trip['totals'],
    'days': [{k: d[k] for k in ('date', 'label', 'title', 'steps', 'entries') if k in d}
             | ({'stepsNote': d['steps_note']} if d.get('steps_note') else {}) for d in trip['days']],
    'places': places,
    'routes': trip['routes'],
    'photos': photos,
    'map': {'w': geo['w'], 'h': geo['h'], 'boroughs': geo['boroughs'],
            'labels': [
                {'t': 'Manhattan', 'x': project(-73.9712, 40.7831)},
                {'t': 'Queens', 'x': project(-73.8270, 40.7180)},
                {'t': 'Brooklyn', 'x': project(-73.9442, 40.6650)},
                {'t': 'The Bronx', 'x': project(-73.8648, 40.8448)},
                {'t': 'Hudson River', 'x': project(-74.0300, 40.7850), 'water': True, 'rot': -72},
                {'t': 'East River', 'x': project(-73.9620, 40.7300), 'water': True, 'rot': -62},
            ]},
}
with open(os.path.join(OUT, 'data.js'), 'w') as f:
    f.write('window.TRIP=' + json.dumps(data, ensure_ascii=False, separators=(',', ':')) + ';\n')
print(f'{len(photos)} photos, {len(places)} places -> site/')

# service worker: precache the app shell + small images, cache big ones as they're viewed
shell = ['./', 'index.html', 'data.js', 'manifest.webmanifest', 'icons/icon-192.png', 'icons/apple-touch-icon.png']
small = [f'img/s/{p["id"]}.avif' for p in photos] + [f'img/xs/{p["id"]}.avif' for p in photos]
h = hashlib.sha256()
for f in shell[1:] + small + [f'img/{p["id"]}.jpg' for p in photos]:
    h.update(open(os.path.join(OUT, f), 'rb').read())
sw = open(os.path.join(ROOT, 'scripts', 'sw-template.js')).read()
sw = sw.replace('__VERSION__', h.hexdigest()[:10]).replace('__PRECACHE__', json.dumps(shell + small))
open(os.path.join(OUT, 'sw.js'), 'w').write(sw)
print('sw.js version', h.hexdigest()[:10])
