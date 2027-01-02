"""The live map of the cars for the F1 page (owner mockup docs/design/f1-live-map-mockup.html, approved 2026-11-28: a card above the tabs while a session is on).

OpenF1 (api.openf1.org) gives each car's x and y on the track several times a second. The phone draws the track outline once as a picture (pure Python, zlib for the
PNG); the cars are real skin controls (a dot and its three letters in the skin's own font) that the page's script moves with setPosition every few seconds, so
the letters are sharp and nothing is redrawn but a position. `fit()` scales to the card's picture, `track()` draws the outline, `png()` encodes, `outline()` and
`cars()` read OpenF1 through a `get` function the caller supplies (tests replace it); nothing here raises into the page."""
import json
import math
import os
import re
import struct
import zlib

SHOW_W, SHOW_H = 880, 660   # the card's picture in skin units
SCALE = 1.5                  # the picture is drawn at 1.5 times that, so it is sharp on the phone
W, H = int(SHOW_W * SCALE), int(SHOW_H * SCALE)
PAD = 70
OPENF1 = 'https://api.openf1.org/v1/'
TRACK_EDGE, TRACK_CORE = (58, 58, 62, 255), (106, 106, 112, 255)
EDGE_R, CORE_R = 17.0, 3.2
MAX_POINTS = 260
def fit(points, w=W, h=H, pad=PAD):
    """(scale, ox, oy) turning OpenF1's x, y into pixels: the track fills the picture, north up (y is flipped)."""
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    s = min((w - 2 * pad) / max(1, x1 - x0), (h - 2 * pad) / max(1, y1 - y0))
    return s, (w - (x1 - x0) * s) / 2 - x0 * s, (h - (y1 - y0) * s) / 2 + y1 * s


def to_px(xy, fitting):
    s, ox, oy = fitting
    return ox + xy[0] * s, oy - xy[1] * s


def _over(buf, w, h, x, y, color, cover):
    if 0 <= x < w and 0 <= y < h and cover > 0:
        i = (y * w + x) * 4
        sa = color[3] / 255 * min(1.0, cover)
        da = buf[i + 3] / 255
        oa = sa + da * (1 - sa)
        if oa > 0:
            for k in range(3):
                buf[i + k] = int((color[k] * sa + buf[i + k] * da * (1 - sa)) / oa)
            buf[i + 3] = int(oa * 255)


def disk(buf, w, h, cx, cy, r, color):
    for y in range(int(cy - r - 1), int(cy + r + 2)):
        for x in range(int(cx - r - 1), int(cx + r + 2)):
            _over(buf, w, h, x, y, color, r - math.hypot(x + .5 - cx, y + .5 - cy) + .5)


def track(points, fitting, w=W, h=H):
    """A transparent picture with the track drawn on it: a wide dark edge and a thin lighter line (the mockup)."""
    buf = bytearray(w * h * 4)
    px = [to_px(p, fitting) for p in points]
    path = []
    for a, b in zip(px, px[1:] + px[:1]):
        n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1])))
        path += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n)]
    for radius, color in ((EDGE_R, TRACK_EDGE), (CORE_R, TRACK_CORE)):
        for x, y in path:
            disk(buf, w, h, x, y, radius, color)
    return buf


def spot(xy, fitting):
    """A car's place on the card's picture in skin units (the picture is drawn SCALE times larger)."""
    x, y = to_px(xy, fitting)
    return x / SCALE, y / SCALE


def png(buf, w=W, h=H):
    raw = b''.join(b'\x00' + bytes(buf[y * w * 4:(y + 1) * w * 4]) for y in range(h))
    chunk = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 1)) + chunk(b'IEND', b'')


# ---------------------------------------------------------------- OpenF1
def thin(points, limit=MAX_POINTS):
    step = max(1, len(points) // limit)
    return points[::step]


def outline_file(profile, circuit):
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap', 'sports-map', 'outline-%s.json' % re.sub(r'\W', '_', str(circuit)))


def outline(get, keys, circuit, profile=None):
    """The track as [(x, y)] from the fastest clean lap of a session of this weekend (`keys`, newest first), kept on the phone per circuit; None when OpenF1
    has no lap yet."""
    path = outline_file(profile, circuit) if profile else None
    try:
        if path and os.path.exists(path):
            with open(path, encoding='utf-8') as handle:
                return [tuple(p) for p in json.load(handle)]
    except Exception:
        pass
    for key in keys:
        try:
            drivers = get('%sdrivers?session_key=%s' % (OPENF1, key)) or []
            for d in drivers[:6]:
                laps = [l for l in get('%slaps?session_key=%s&driver_number=%s' % (OPENF1, key, d['driver_number'])) or []
                        if l.get('lap_duration') and l.get('date_start') and not l.get('is_pit_out_lap')]
                if not laps:
                    continue
                lap = min(laps, key=lambda l: l['lap_duration'])
                start = lap['date_start'][:19]
                from datetime import datetime, timedelta
                end = (datetime.strptime(start, '%Y-%m-%dT%H:%M:%S') + timedelta(seconds=lap['lap_duration'] + 1)).strftime('%Y-%m-%dT%H:%M:%S')
                rows = get('%slocation?session_key=%s&driver_number=%s&date%%3E%s&date%%3C%s' % (OPENF1, key, d['driver_number'], start, end)) or []
                pts = thin([(r['x'], r['y']) for r in rows if 'x' in r and 'y' in r])
                if len(pts) > 40:
                    if path:
                        os.makedirs(os.path.dirname(path), exist_ok=True)
                        with open(path, 'w', encoding='utf-8') as handle:
                            json.dump(pts, handle)
                    return pts
        except Exception:
            continue
    return None


def cars(get, key, since):
    """[(code, colour, (x, y))] for every car, from the newest location of each since `since` ('2026-11-28T18:09:00'); [] when OpenF1 has none."""
    try:
        drivers = {d['driver_number']: d for d in get('%sdrivers?session_key=%s' % (OPENF1, key)) or []}
        last = {}
        for r in get('%slocation?session_key=%s&date%%3E%s' % (OPENF1, key, since)) or []:
            if 'x' in r and 'y' in r and r.get('driver_number') in drivers:
                if r['driver_number'] not in last or r['date'] > last[r['driver_number']]['date']:
                    last[r['driver_number']] = r
        return [(drivers[n].get('name_acronym') or str(n), drivers[n].get('team_colour') or '8e8e93', (r['x'], r['y'])) for n, r in sorted(last.items())]
    except Exception:
        return []
