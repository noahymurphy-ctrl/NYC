#!/usr/bin/env python3
"""Makes HDR gain maps for photos whose iPhone originals carry HDR.

Two kinds of original:
  * HDR HEICs from the third-party camera app (PQ, BT.2020): the gain map is the exact
    ratio between the HDR pixels and the tone-mapped SDR version already on the site.
  * Regular iPhone HEICs: Apple stores its own HDR gain map plus a headroom value in the
    maker notes; converted to the same form using Apple's published formula.

Writes data/hdr/<id>.png (8-bit gain map, half the size of the site photo) and
data/hdr/hdr.json ({id: headroom in stops}). scripts/build.py turns these into Ultra HDR JPEGs.
The originals are not in the repo; pass a TSV of "<id>\t<path to original>" lines:
    python3 scripts/make-hdr.py originals.tsv
"""
import json
import os
import struct
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pillow_heif
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'data', 'hdr')
PQ_WHITE, PQ_PEAK = 280.0, 4.0     # must match the tone mapping used for the SDR photos
PQ_CAP = 2.5                       # most HDR boost allowed for the camera-app photos, in stops
M2020 = np.array([[1.6605, -0.5876, -0.0728], [-0.1246, 1.1329, -0.0083], [-0.0182, -0.1006, 1.1187]])
TRANSFORMS = [None, Image.Transpose.ROTATE_90, Image.Transpose.ROTATE_180, Image.Transpose.ROTATE_270,
              Image.Transpose.FLIP_LEFT_RIGHT, Image.Transpose.TRANSPOSE, Image.Transpose.TRANSVERSE]


def pq_eotf(e):
    m1, m2, c1, c2, c3 = 0.1593017578125, 78.84375, 0.8359375, 18.8515625, 18.6875
    p = np.power(np.clip(e, 0, 1), 1 / m2)
    return 10000 * np.power(np.maximum(p - c1, 0) / (c2 - c3 * p), 1 / m1)


def srgb_eotf(v):
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def apple_headroom(exif):
    """Headroom from Apple maker note tags 33 and 48 (Apple's documented formula)."""
    i = exif.find(b'Apple iOS\x00')
    mn = exif[i:]
    vals = {}
    for k in range(struct.unpack('>H', mn[14:16])[0]):
        tag, typ, _ = struct.unpack('>HHI', mn[16 + 12 * k:24 + 12 * k])
        if tag in (33, 48) and typ in (5, 10):
            o = struct.unpack('>I', mn[24 + 12 * k:28 + 12 * k])[0]
            n, d = struct.unpack('>ii' if typ == 10 else '>II', mn[o:o + 8])
            vals[tag] = n / d
    m33, m48 = vals[33], vals[48]
    if m33 < 1:
        stops = -20 * m48 + 1.8 if m48 <= 0.01 else -0.101 * m48 + 1.601
    else:
        stops = -70 * m48 + 3 if m48 <= 0.01 else -0.303 * m48 + 2.303
    return max(stops, 0.0)


def orient(grid, target):
    """Find the rotation/flip that lines the original's pixel grid up with the site photo."""
    t = np.asarray(target.convert('L').resize((96, 128) if target.height > target.width else (128, 96)), float)
    best = None
    for tr in TRANSFORMS:
        g = grid if tr is None else grid.transpose(tr)
        if (g.width > g.height) != (target.width > target.height):
            continue
        err = np.abs(np.asarray(g.convert('L').resize((t.shape[1], t.shape[0])), float) - t).mean()
        if best is None or err < best[1]:
            best = (tr, err)
    return best


def make(job):
    pid, path = job
    site = Image.open(os.path.join(ROOT, 'data', 'photos', f'{pid}.jpg'))
    h = pillow_heif.open_heif(path, convert_hdr_to_8bit=False)
    nclx = h.info.get('nclx_profile') or {}
    if nclx.get('transfer_characteristics') == 16:
        a = np.asarray(h).astype(np.float32) / 65535.0
        lin = np.maximum((pq_eotf(a) / PQ_WHITE) @ M2020.T, 0)
        mx = lin.max(axis=2) + 1e-6
        sdr = np.minimum(mx * (1 + mx / PQ_PEAK ** 2) / (1 + mx), 1.0)
        stops = np.clip(np.log2(mx / sdr), 0, PQ_CAP)
        cap = float(min(PQ_CAP, np.percentile(stops, 99.95)))
        grid = Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))
        kind = 'camera app (PQ)'
    else:
        aux = h.info.get('aux', {}).get('urn:com:apple:photo:2020:aux:hdrgainmap')
        if not aux:
            return pid, None, 'no HDR data'
        cap = apple_headroom(h.info['exif'])
        if cap < 0.1:
            return pid, None, 'no HDR headroom'
        g = srgb_eotf(np.asarray(h.get_aux_image(aux[0])).astype(np.float32) / 255.0)
        stops = np.log2(1 + (2 ** cap - 1) * g)
        grid = Image.fromarray(np.asarray(h)[..., :3]) if h.mode.startswith('RGB') else h.to_pillow().convert('RGB')
        kind = 'iPhone gain map'
    tr, err = orient(grid, site)
    gm = Image.fromarray(stops.astype(np.float32), 'F')
    if tr is not None:
        gm = gm.transpose(tr)
    gm = gm.resize((site.width // 2, site.height // 2), Image.BOX)
    q = np.clip(np.asarray(gm) / cap, 0, 1)
    Image.fromarray((q * 255 + 0.5).astype(np.uint8), 'L').save(os.path.join(OUT, f'{pid}.png'), optimize=True)
    return pid, round(cap, 4), f'{kind}, {cap:.2f} stops, alignment error {err:.1f}'


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    jobs = [l.split('\t') for l in open(sys.argv[1]).read().splitlines() if l.strip()]
    meta_path = os.path.join(OUT, 'hdr.json')
    meta = json.load(open(meta_path)) if os.path.exists(meta_path) else {}
    with ProcessPoolExecutor(2) as ex:
        for pid, cap, note in ex.map(make, jobs):
            print(pid, note)
            if cap:
                meta[pid] = cap
            else:
                meta.pop(pid, None)
    json.dump(dict(sorted(meta.items())), open(meta_path, 'w'), indent=0)
