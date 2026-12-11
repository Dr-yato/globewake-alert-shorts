#!/usr/bin/env python3
"""Fallback globe texture when the NASA Blue Marble rasters are not available (offline box, blocked host, quick draft).
Draws Natural Earth land from assets/geo/<geo>.js into an equirectangular greyscale image in the same 'intel' tone
as bake_bluemarble.py (water near black, land mid grey, soft coast), with a faint noise grain so it does not look flat.
It has no relief, so use bake_bluemarble.py for a finished Short when you can.
usage: bake_vector_base.py <project> [world-10m.js] [width=8192]   -> <project>/assets/globe/base.jpg"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

proj = sys.argv[1]
geo = sys.argv[2] if len(sys.argv) > 2 else "world-10m.js"
W = int(sys.argv[3]) if len(sys.argv) > 3 else 8192
H = W // 2
txt = open(os.path.join(proj, "assets/geo", geo), encoding="utf-8").read()
topo = json.loads(txt[txt.index("{"):txt.rindex("}") + 1])
sx, sy = topo["transform"]["scale"]; tx, ty = topo["transform"]["translate"]
arcs = []
for a in topo["arcs"]:   # quantized, delta-encoded
    x = y = 0; pts = []
    for dx, dy in a:
        x += dx; y += dy; pts.append((x * sx + tx, y * sy + ty))
    arcs.append(pts)

def ring(ix):
    out = []
    for i in ix:
        p = arcs[i] if i >= 0 else arcs[~i][::-1]
        out.extend(p if not out else p[1:])
    return out

def polys(g):
    if g["type"] == "Polygon": return [g["arcs"]]
    if g["type"] == "MultiPolygon": return g["arcs"]
    return []

img = Image.new("L", (W, H), 0); d = ImageDraw.Draw(img)
px = lambda lon, lat: ((lon + 180) / 360 * W, (90 - lat) / 180 * H)
for g in topo["objects"]["countries"]["geometries"]:
    for poly in polys(g):
        for k, r in enumerate(poly):
            pts = ring(r)
            if len(pts) < 3: continue
            un = [pts[0]]   # unwrap across the antimeridian, then draw at -360/0/+360
            for lon, lat in pts[1:]:
                p = un[-1][0]
                while lon - p > 180: lon -= 360
                while lon - p < -180: lon += 360
                un.append((lon, lat))
            for off in (-360, 0, 360):
                d.polygon([px(lon + off, lat) for lon, lat in un], fill=0 if k else 255)
land = np.asarray(img.filter(ImageFilter.GaussianBlur(W / 8192 * 1.6)), dtype=np.float32) / 255
rng = np.random.default_rng(7)
def octave(div):   # smooth value noise, 0..1
    n = (rng.random((max(H // div, 2), max(W // div, 2))) * 255).astype(np.uint8)
    return np.asarray(Image.fromarray(n).resize((W, H), Image.BICUBIC), dtype=np.float32) / 255
grain = .55 * octave(256) + .3 * octave(64) + .15 * octave(16)
tone = land * (88 + 52 * grain) + (1 - land) * (9 + 3 * grain)
out = os.path.join(proj, "assets/globe"); os.makedirs(out, exist_ok=True)
Image.fromarray(np.clip(tone, 0, 255).astype(np.uint8)).convert("RGB").save(os.path.join(out, "base.jpg"), quality=90)
print(f"wrote {out}/base.jpg ({W}x{H}) from {geo}")
