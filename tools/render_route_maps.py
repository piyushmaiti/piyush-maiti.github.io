#!/usr/bin/env python3
"""Render the static route maps used on athletics.html.

For each route in tools/routes.json this writes two 800x600 JPEGs:
    images/athletics/maps/<slug>-night.jpg   (dark map, matches the night theme)
    images/athletics/maps/<slug>-day.jpg     (light map, matches the day theme)

The base map is OpenStreetMap tiles, greyscaled (and inverted for night), with the
route drawn on top: blue line, gold dot at the start, ring at the finish.

Usage:
    pip install Pillow
    python tools/render_route_maps.py                   # all routes
    python tools/render_route_maps.py mini-ninja-2026   # only these slugs

Adding a run: add an entry to tools/routes.json with a "slug" and either
"points" ([[lat, lng], ...], e.g. from Strava's location stream) or "polyline"
(a Strava/Google encoded polyline). Set "privacy_zone_m" (e.g. 1000) for runs that
start or end at home: everything within that distance of the start or finish is cut.
Then run this script and add a card to athletics.html that uses the two images.

Tiles are cached in ~/.cache/route-map-tiles so re-renders don't refetch them.
Please keep usage light (OSM tile policy): this fetches a few dozen tiles per route.
Maps must carry the credit "Maps (c) OpenStreetMap contributors" (it's in the page note).
"""
import json
import math
import os
import sys
import time
import urllib.request

from PIL import Image, ImageDraw, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROUTES = os.path.join(ROOT, "tools", "routes.json")
OUT_DIR = os.path.join(ROOT, "images", "athletics", "maps")
CACHE = os.path.join(os.path.expanduser("~"), ".cache", "route-map-tiles")
USER_AGENT = "static-site-map-render/1.0 (one-off render of route maps)"

W, H, PAD, SS = 800, 600, 60, 3  # output size (2x the 400x300 card), padding, supersampling
# theme: (invert tiles, darkest colour, lightest colour), route, start dot, finish ring
THEMES = {
    "night": ((True, "#0e0e12", "#5a5a66"), (111, 163, 216), (212, 168, 83), (232, 230, 225)),
    "day": ((False, "#b4b8c2", "#f5f6f8"), (44, 101, 159), (138, 95, 18), (23, 24, 29)),
}


def decode_polyline(s):
    pts, i, lat, lng = [], 0, 0, 0
    while i < len(s):
        for k in (0, 1):
            r = sh = 0
            while True:
                b = ord(s[i]) - 63
                i += 1
                r |= (b & 31) << sh
                sh += 5
                if b < 32:
                    break
            d = ~(r >> 1) if r & 1 else r >> 1
            if k == 0:
                lat += d
            else:
                lng += d
        pts.append((lat / 1e5, lng / 1e5))
    return pts


def haversine(a, b):
    R = 6371000
    p1, p2 = math.radians(a[0]), math.radians(b[0])
    dp, dl = p2 - p1, math.radians(b[1] - a[1])
    return 2 * R * math.asin(math.sqrt(math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2))


def privacy_trim(pts, r):
    """Cut the route where it is within r metres of its start or finish.

    Keeps the stretch from where the ride last leaves the zone on the way out to where
    it first re-enters on the way back, so wiggles near home at either end are dropped.
    """
    centres = [pts[0], pts[-1]]
    dist = lambda p: min(haversine(p, c) for c in centres)
    far = lambda p: dist(p) >= r
    lerp = lambda a, b, t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)

    def edge(inside, outside):  # point on the segment where it crosses the zone boundary
        lo, hi = 0.0, 1.0
        for _ in range(50):
            m = (lo + hi) / 2
            if far(lerp(inside, outside, m)):
                hi = m
            else:
                lo = m
        return lerp(inside, outside, hi)

    top = max(range(len(pts)), key=lambda k: dist(pts[k]))
    i = max(k for k in range(top + 1) if not far(pts[k])) + 1
    j = min((k for k in range(top, len(pts)) if not far(pts[k])), default=len(pts)) - 1
    return [edge(pts[i - 1], pts[i])] + pts[i:j + 1] + [edge(pts[j + 1], pts[j])]


def mercator(lat, lng, z):
    """World pixel coords at zoom z for 512 px tiles (== 256 px OSM tiles at z + 1)."""
    n = 512 * 2 ** z
    x = (lng + 180) / 360 * n
    y = (1 - math.log(math.tan(math.radians(lat)) + 1 / math.cos(math.radians(lat))) / math.pi) / 2 * n
    return x, y


def tile(z, x, y):
    os.makedirs(CACHE, exist_ok=True)
    path = os.path.join(CACHE, f"osm_{z}_{x}_{y}.png")
    if not os.path.exists(path):
        url = f"https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=30) as r:
            data = r.read()
        with open(path, "wb") as f:
            f.write(data)
        time.sleep(0.2)
    return Image.open(path).convert("RGB")


def render(route):
    if "points" in route:
        pts = [tuple(p) for p in route["points"]]
    else:
        pts = decode_polyline(route["polyline"])
    if route.get("privacy_zone_m"):
        pts = privacy_trim(pts, route["privacy_zone_m"])

    # largest zoom at which the whole route fits inside the padded frame
    for z in range(16, 7, -1):
        xy = [mercator(a, b, z) for a, b in pts]
        xs, ys = [p[0] for p in xy], [p[1] for p in xy]
        if max(xs) - min(xs) <= W - 2 * PAD and max(ys) - min(ys) <= H - 2 * PAD:
            break
    x0 = (max(xs) + min(xs)) / 2 - W / 2
    y0 = (max(ys) + min(ys)) / 2 - H / 2

    os.makedirs(OUT_DIR, exist_ok=True)
    for theme, ((invert, lo, hi), route_c, start_c, end_c) in THEMES.items():
        base = Image.new("RGB", (W, H))
        for tx in range(int(x0 // 256), int((x0 + W) // 256) + 1):
            for ty in range(int(y0 // 256), int((y0 + H) // 256) + 1):
                base.paste(tile(z + 1, tx, ty), (int(tx * 256 - x0), int(ty * 256 - y0)))
        g = ImageOps.grayscale(base)
        if invert:
            g = ImageOps.invert(g)
        g = ImageOps.autocontrast(g, cutoff=1)
        base = ImageOps.colorize(g, black=lo, white=hi)

        overlay = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(overlay)
        q = [((x - x0) * SS, (y - y0) * SS) for x, y in xy]
        d.line(q, fill=route_c + (255,), width=5 * SS, joint="curve")
        for p in q:
            d.ellipse([p[0] - 2.5 * SS, p[1] - 2.5 * SS, p[0] + 2.5 * SS, p[1] + 2.5 * SS], fill=route_c + (255,))
        r = 8 * SS
        (sx, sy), (ex, ey) = q[0], q[-1]
        d.ellipse([ex - r, ey - r, ex + r, ey + r], outline=end_c + (255,), width=4 * SS)
        d.ellipse([sx - r, sy - r, sx + r, sy + r], fill=start_c + (255,))
        overlay = overlay.resize((W, H), Image.LANCZOS)
        base.paste(overlay, (0, 0), overlay)

        out = os.path.join(OUT_DIR, f"{route['slug']}-{theme}.jpg")
        base.save(out, "JPEG", quality=82, optimize=True, progressive=True)
        print(f"{os.path.relpath(out, ROOT)}  (zoom {z}, {os.path.getsize(out) // 1024} KB)")


def main():
    with open(ROUTES) as f:
        routes = json.load(f)["routes"]
    wanted = set(sys.argv[1:])
    unknown = wanted - {r["slug"] for r in routes}
    if unknown:
        sys.exit(f"unknown slug(s): {', '.join(sorted(unknown))}")
    for route in routes:
        if not wanted or route["slug"] in wanted:
            render(route)


if __name__ == "__main__":
    main()
