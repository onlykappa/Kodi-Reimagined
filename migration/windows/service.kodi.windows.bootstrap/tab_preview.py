"""Windows only: what Home's heroes and rows will show, drawn from the first frame (owner 2026-12-18: "still took about 3 seconds, it needs to be instant just like home").

Every Home list is filled by its own Python plugin call, and Kodi runs them two or three at a time behind a dozen add-on services starting their own Python: on a cold
start the 31 lists took about 9 s, Home's first, so a Movies or TV tab tapped in its first seconds showed an empty hero and empty rows (PC log 2026-12-18 18:44: Movies'
hero asked 4.2 s after Home loaded). The lists read saved copies (addon_data/plugin.video.kodi.ios.watch/listings/<key>.json); this reads the same copies once, as the
service starts, and publishes each list's first items as Home window properties:

    Portrait.Preview.<hero id>.fanart / .label / .sub / .plot        (the hero's first item: picture, title, "genre · year · rating", plot)
    Portrait.Preview.<row id>.<n>.poster / .label                    (a row's first POSTERS items)

The Home page draws these while the list itself has no items (ui/home.py: hero and preview_strip) and drops them the moment it does. The pictures are the same addresses the
lists use, so tab_art.py's cached copies draw at once and the swap shows no change. Pictures only: no focus, no click. Compatible with Kodi's embedded Python 3.8."""
import ast
import json
import os
import re
import time
import xml.etree.ElementTree as ET

LISTINGS = os.path.join('addon_data', 'plugin.video.kodi.ios.watch', 'listings')
HEROES = (4000, 14000, 24000)
POSTERS = 8          # = ui/home.py PREVIEW_POSTERS: 1776 / 256 = 6.9 posters across
PREFIX = 'Portrait.Preview.'


def list_keys(home_xml, includes_xml):
    """{list id: listing key} for every Home list whose source is a saved copy: its content names a skin variable (Portrait_Cache_*) whose value asks
    plugin.video.kodi.ios.watch for `action=cached&key=<key>`. Read from the built files, so it follows whatever ids the page was built with."""
    variables = {}
    for name, body in re.findall(r'<variable name="(Portrait_Cache_\w+)">(.*?)</variable>', includes_xml, re.S):
        keys = re.findall(r'action=cached&(?:amp;)?key=([\w.]+)', body)
        if keys:
            variables[name] = keys[-1]
    out = {}
    for node in ET.fromstring(home_xml).iter('control'):
        ident, content = node.get('id'), node.find('content')
        if not ident or not ident.isdigit() or content is None:
            continue
        match = re.search(r'\$VAR\[(Portrait_Cache_\w+)\]', content.text or '')
        if match and match.group(1) in variables:
            out[int(ident)] = variables[match.group(1)]
    return out


def read_listing(folder, key):
    try:
        with open(os.path.join(folder, key + '.json'), encoding='utf-8') as handle:
            items = json.load(handle).get('items')
        return items if isinstance(items, list) else []
    except (OSError, ValueError, AttributeError):
        return []


def joined(value):
    """A saved genre is a list, or the text of one ("['Action', 'Drama']"): Kodi shows it joined by ' / '."""
    if isinstance(value, str) and value.startswith('['):
        try:
            value = ast.literal_eval(value)
        except (ValueError, SyntaxError):
            return value
    if isinstance(value, (list, tuple)):
        return ' / '.join(str(v) for v in value if v)
    return str(value or '')


def hero_properties(ident, item):
    art, info = item.get('art') or {}, item.get('info') or {}
    sub = '  ·  '.join(v for v in (joined(info.get('genre')), str(info.get('year') or ''), str(info.get('mpaa') or '')) if v)
    return {PREFIX + '%d.fanart' % ident: art.get('fanart') or art.get('landscape') or '',
            PREFIX + '%d.label' % ident: item.get('label') or '',
            PREFIX + '%d.sub' % ident: sub,
            PREFIX + '%d.plot' % ident: str(info.get('plot') or '')}


def row_properties(ident, items, posters=POSTERS):
    out = {}
    shown = [i for i in items if isinstance(i, dict) and (i.get('art') or {}).get('poster')][:posters]
    for n in range(posters):
        item = shown[n] if n < len(shown) else {}
        out[PREFIX + '%d.%d.poster' % (ident, n)] = (item.get('art') or {}).get('poster', '')
        out[PREFIX + '%d.%d.label' % (ident, n)] = item.get('label', '')
    return out


def properties(keys, read, heroes=HEROES, posters=POSTERS):
    out = {}
    for ident, key in sorted(keys.items()):
        items = read(key)
        if not items:
            continue
        if ident in heroes:
            out.update(hero_properties(ident, items[0] if isinstance(items[0], dict) else {}))
        else:
            out.update(row_properties(ident, items, posters))
    return out


def publish(window, skin_folder, profile, log, clock=time.monotonic):
    """Set the properties on Home (window 10000). Never raises; one log line."""
    began = clock()
    try:
        with open(os.path.join(skin_folder, 'Home.xml'), encoding='utf-8') as handle:
            home = handle.read()
        with open(os.path.join(skin_folder, 'Includes_Portrait.xml'), encoding='utf-8') as handle:
            includes = handle.read()
        keys = list_keys(home, includes)
        folder = os.path.join(profile, LISTINGS)
        values = properties(keys, lambda key: read_listing(folder, key))
        for name, value in values.items():
            window.setProperty(name, value)
        log('Kodi Windows tab previews: %d lists, %d heroes, %d values in %.0f ms' % (
            len(keys), len([i for i in keys if i in HEROES]), len(values), (clock() - began) * 1000))
        return values
    except Exception as error:
        log('Kodi Windows tab previews: not set (%s)' % type(error).__name__)
        return {}


WORKERS = 4         # pictures fetched at once in the first-screen pass (each a single download)


def first_pictures(values):
    """The picture addresses among the published values, heroes first (the biggest thing on each tab), then the rows' posters in page order. Web pictures only."""
    heroes = [v for k, v in values.items() if k.endswith('.fanart')]
    posters = [v for k, v in sorted(values.items(), key=lambda kv: _order(kv[0])) if k.endswith('.poster')]
    seen, out = set(), []
    for url in heroes + posters:
        if url and url not in seen and url.startswith(('image://http', 'http://', 'https://')):
            seen.add(url)
            out.append(url)
    return out


def _order(name):
    """Portrait.Preview.<row>.<n>.poster: by row id's place in its tab (5004 next to 15003 and 25003), then the poster's place."""
    parts = name[len(PREFIX):].split('.')
    try:
        row, n = int(parts[0]), int(parts[1])
    except (ValueError, IndexError):
        return (99, 0, 0)
    return (row % 1000, n, row)


def warm(values, open_file, busy, log, clock=time.monotonic, workers=WORKERS):
    """Owner 2026-12-18, fresh profile: 'still slow to open upon first open'. The previews were set before Home, but on a new profile none of their pictures had been
    downloaded and tab_art waits for a quiet Home: the first tab tap waited on full-size TMDb pictures. This fetches what the first screen of each tab shows right away,
    while the start-up cover and the first-run checklist are still up, `workers` at a time. It stops when a video plays (`busy()`). Never raises; one log line."""
    import threading
    from concurrent.futures import ThreadPoolExecutor
    began = clock()
    urls = first_pictures(values)
    done, lock = [0, 0], threading.Lock()

    def one(url):
        if busy():
            return
        try:
            handle = open_file(url if url.startswith('image://') else 'image://%s/' % __import__('urllib.parse').parse.quote(url, safe=''))
            handle.close()
            ok = 1
        except Exception:
            ok = 0
        with lock:
            done[0] += ok
            done[1] += 1 - ok
    try:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            list(pool.map(one, urls))
        log('Kodi Windows tab previews: %d first-screen pictures in the picture cache in %.1f s%s' % (done[0], clock() - began, ', %d failed' % done[1] if done[1] else ''))
    except Exception as error:
        log('Kodi Windows tab previews: pictures not fetched (%s)' % type(error).__name__)
    return done[0]

