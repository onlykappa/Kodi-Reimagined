"""Full-colour tiles for Google Drive and Trakt (owner-approved mockup docs/design/streaming-first-run-open-mockups.html, 2026-12-06): a white rounded square with the logo drawn inside it,
made as PNGs by the same pixel function the other generated textures use (portrait.png). The Drive mark is the six-piece triangle; Trakt is a red disc with a white ring and tick."""
import math
import os

SIZE = 192
SUPER = 3   # samples per side per pixel (soft edges)
# Google Drive mark in its own 87.3 x 78 box: (colour, polygon)
DRIVE = (
    ((0x00, 0xAC, 0x47), ((29.9, 1.2), (43.65, 25), (27.5, 53), (0, 53), (1.2, 48.5))),
    ((0x00, 0x83, 0x2D), ((29.9, 1.2), (43.65, 25), (57.4, 1.2), (52.9, 0), (34.4, 0))),
    ((0xFF, 0xBA, 0x00), ((57.4, 1.2), (43.65, 25), (59.8, 53), (87.3, 53), (86.1, 48.5), (60.7, 4.5))),
    ((0x00, 0x66, 0xDA), ((6.6, 66.85), (10.45, 73.5), (13.75, 76.8), (27.5, 53), (0, 53), (1.2, 57.5))),
    ((0x26, 0x84, 0xFC), ((27.5, 53), (59.8, 53), (73.55, 76.8), (68.3, 78), (18.25, 78), (13.75, 76.8))),
    ((0xEA, 0x43, 0x35), ((59.8, 53), (87.3, 53), (86.1, 57.5), (78.45, 70.75), (76.85, 73.5), (73.55, 76.8))),
)


def inside(x, y, polygon):
    """Even-odd test: is (x, y) inside the polygon?"""
    hit, j = False, len(polygon) - 1
    for i, (xi, yi) in enumerate(polygon):
        xj, yj = polygon[j]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            hit = not hit
        j = i
    return hit


def tile_alpha(x, y, size, radius):
    """1.0 inside the rounded square, 0.0 outside (hard test, the caller supersamples)."""
    dx = max(abs(x - size / 2) - (size / 2 - radius), 0)
    dy = max(abs(y - size / 2) - (size / 2 - radius), 0)
    return 1.0 if dx * dx + dy * dy <= radius * radius else 0.0


def sample_drive(u, v):
    """Colour of the Drive mark at (u, v) in 0..1 of the tile, or None for the white tile."""
    margin, side = 0.2, 0.6
    x, y = (u - margin) / side * 87.3, (v - margin - 0.02) / side * 78 * 1.0
    if not (0 <= x <= 87.3 and 0 <= y <= 78):
        return None
    for colour, polygon in DRIVE:
        if inside(x, y, polygon):
            return colour
    return None


def sample_trakt(u, v):
    """Red disc, white ring and tick; None outside the disc."""
    x, y = u - 0.5, v - 0.5
    r = math.hypot(x, y)
    if r > 0.36:
        return None
    if abs(r - 0.21) < 0.034:
        return (255, 255, 255)
    # the tick: two thick strokes (centre of the disc, slightly left of it)
    def near(a, b, px, py, width):
        ax, ay = a
        bx, by = b
        t = max(0.0, min(1.0, ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)))
        return math.hypot(px - (ax + t * (bx - ax)), py - (ay + t * (by - ay))) < width
    if near((-0.12, 0.0), (-0.03, 0.09), x, y, 0.035) or near((-0.03, 0.09), (0.15, -0.1), x, y, 0.035):
        return (255, 255, 255)
    return (0xED, 0x1C, 0x24)


def tile_png(png, sample, size=SIZE):
    radius = size * 0.22

    def pixel(px, py):
        total, r, g, b = 0.0, 0.0, 0.0, 0.0
        for i in range(SUPER):
            for j in range(SUPER):
                x, y = px + (i + .5) / SUPER, py + (j + .5) / SUPER
                if not tile_alpha(x, y, size, radius):
                    continue
                total += 1
                colour = sample(x / size, y / size) or (255, 255, 255)
                r += colour[0]
                g += colour[1]
                b += colour[2]
        if not total:
            return (0, 0, 0, 0)
        return (int(r / total), int(g / total), int(b / total), int(255 * total / (SUPER * SUPER)))
    return png(size, size, pixel)


LOGO_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'logos')
SERVICES = ('alldebrid', 'torbox', 'realdebrid', 'premiumize', 'simkl', 'tmdb')      # the services' own logos (resources/logos/brand_<key>.png, rounded 256 px tiles, TMDB's wordmark 440 x 188; SOURCES.txt says where each came from)


def service_logos():
    out = {}
    for key in SERVICES:
        path = os.path.join(LOGO_DIR, 'brand_%s.png' % key)
        if os.path.exists(path):
            with open(path, 'rb') as handle:
                out['extras/portrait/brand_%s.png' % key] = handle.read()
    return out


def files(png):
    out = {'extras/portrait/brand_drive.png': tile_png(png, sample_drive), 'extras/portrait/brand_trakt.png': tile_png(png, sample_trakt)}
    out.update(service_logos())
    return out
