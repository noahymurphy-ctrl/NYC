#!/usr/bin/env python3
"""Builds the NYC trip site's data and images.

Reads  data/trip.json, data/nyc-map.json and data/photos/
Writes site/data.js, site/img/<id>.jpg (1600px), site/img/s/<id>.jpg (720px)
       and site/sw.js (offline cache, versioned by content hash)

Only photos marked "featured" in trip.json are published.
Run: python3 scripts/build.py
"""
import hashlib
import json
import os
import shutil

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'data')
OUT = os.path.join(ROOT, 'site')

trip = json.load(open(os.path.join(SRC, 'trip.json')))
geo = json.load(open(os.path.join(SRC, 'nyc-map.json')))
lon0, lat0, lon1, lat1 = geo['bbox']


def project(lon, lat):
    return round((lon - lon0) * geo['cos'] * geo['k'], 1), round((lat1 - lat) * geo['k'], 1)


os.makedirs(os.path.join(OUT, 'img', 's'), exist_ok=True)
# photos in the hero stack get a lighter 1100px copy so the first screen decodes fast
DECK = ['0927', '0814', '0937', '0748', '0773', '0932', '0868', '5764', '0821', '0750']
keep = set()
photos = []
for p in trip['photos']:
    if not p.get('featured'):
        continue
    src = os.path.join(SRC, p['file'])
    big = os.path.join(OUT, 'img', f"{p['id']}.jpg")
    small = os.path.join(OUT, 'img', 's', f"{p['id']}.jpg")
    shutil.copyfile(src, big)
    im = Image.open(src)
    im.thumbnail((720, 720), Image.LANCZOS)
    im.save(small, quality=74, optimize=True, progressive=True)
    if p['id'] in DECK:
        mid = Image.open(src); mid.thumbnail((1100, 1100), Image.LANCZOS)
        os.makedirs(os.path.join(OUT, 'img', 'm'), exist_ok=True)
        mid.save(os.path.join(OUT, 'img', 'm', f"{p['id']}.jpg"), quality=80, optimize=True, progressive=True)
    keep.add(f"{p['id']}.jpg")
    photos.append({k: p[k] for k in ('id', 'date', 'time', 'place', 'caption', 'w', 'h', 'placeId')
                   if k in p} | ({'exif': p['exif']} if p.get('exif') else {}))

# drop images that are no longer featured
for d in (os.path.join(OUT, 'img'), os.path.join(OUT, 'img', 's')):
    for f in os.listdir(d):
        if f.endswith('.jpg') and f not in keep:
            os.remove(os.path.join(d, f))

places = []
for pl in trip['places']:
    x, y = project(pl['lon'], pl['lat'])
    days = [d for d, r in trip['routes'].items() if pl['id'] in r]
    places.append({k: pl[k] for k in ('id', 'name', 'sub', 'borough')} | {'x': x, 'y': y, 'days': days})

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
small = [f'img/s/{p["id"]}.jpg' for p in photos]
h = hashlib.sha256()
for f in shell[1:] + small + [f'img/{p["id"]}.jpg' for p in photos]:
    h.update(open(os.path.join(OUT, f), 'rb').read())
sw = open(os.path.join(ROOT, 'scripts', 'sw-template.js')).read()
sw = sw.replace('__VERSION__', h.hexdigest()[:10]).replace('__PRECACHE__', json.dumps(shell + small))
open(os.path.join(OUT, 'sw.js'), 'w').write(sw)
print('sw.js version', h.hexdigest()[:10])
