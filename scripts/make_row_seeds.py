#!/usr/bin/env python3
"""Make the lists shipped inside the app so TV, Movies and Home open at once on a fresh install (owner, 2026-12-07; ISSUE-705).

Run with the desktop Kodi rig started (`python3 -B scripts/kodi_rig.py start`): it reads the default rows of Home, TV and Movies and the three hero lists from the rig's
profile, asks Kodi for each TMDb Helper list (Files.GetDirectory, exactly what the phone's service asks), turns the answer into copies (ios_cache.from_rpc) and writes
migration/import-overlays/plugin.video.kodi.ios.watch/resources/seeds/listings.json. Public TMDb lists only: nothing that needs a Trakt sign-in, nothing personal.
The phone uses a shipped list only for a row that has no copy yet (ios_cache.seed) and replaces it with the live list 15 minutes later. Run again before a build to refresh it."""
import glob
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'))
import ios_cache  # noqa: E402
sys.path.insert(0, str(ROOT / 'scripts'))
import kodi_rig  # noqa: E402

NODES = Path.home() / '.cache/kodi-rig/home/.kodi/userdata/addon_data/script.skinvariables/nodes/skin.arctic.fuse.3'
HUB_FILES = ('skinvariables-shortcut-homewidgets.json', 'skinvariables-shortcut-1101widgets.json', 'skinvariables-shortcut-1102widgets.json')
HEROES = ('plugin://plugin.video.themoviedb.helper/?info=trending_week&tmdb_type=movie',
          'plugin://plugin.video.themoviedb.helper/?info=discover&tmdb_type=tv&sort_by=popularity.desc',
          'plugin://plugin.video.themoviedb.helper/?info=discover&tmdb_type=movie&sort_by=popularity.desc')
OUT = ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/seeds/listings.json'
ITEMS = 30
# A first launch shows these lists before TMDb Helper has read set-up's choices, so they must carry neither the menu rows set-up switches off (Browse lists, Trakt and TMDb
# options, Sync options, Refresh details, Modify artwork, Add node) nor the rig's red italics on films not yet out. With those rows the menu did not fit its card
# (Sir's friend, 1.3, first install, 2026-12-28: bare text off the bottom of the screen).
DROPPED = ('32235', '32295', '32522', '32549', '32233', '32118')
TAGS = re.compile(r'\[/?(?:COLOR[^\]]*|I|B)\]')


def dropped(label):
    return label == 'Add node' or any(label.endswith(' %s]' % number) for number in DROPPED)


def clean(items):
    for item in items:
        item['label'] = TAGS.sub('', item['label'])
        if 'menu' in item:
            item['menu'] = [row for row in item['menu'] if not dropped(row[0])]
    return items


def urls():
    found = list(HEROES)
    for name in HUB_FILES:
        for widget in json.loads((NODES / name).read_text(encoding='utf-8')):
            path = str(widget.get('path') or '') if isinstance(widget, dict) else ''
            if ios_cache.cacheable(path) and 'trakt' not in path and path not in found:
                found.append(path)
    return found


def fetch(url):
    import urllib.request
    params = {'directory': url, 'media': 'video', 'properties': ios_cache.PROPERTIES}
    body = json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory', 'params': params}).encode()
    request = urllib.request.Request(kodi_rig.RPC, body, {'Content-Type': 'application/json'})
    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(request, timeout=120) as response:
        answer = json.loads(response.read())
    if 'error' in answer:
        raise RuntimeError(str(answer['error'])[:120])
    return answer.get('result')


def main():
    lists = {}
    for url in urls():
        try:
            items = clean(ios_cache.from_rpc(fetch(url))[:ITEMS])
        except Exception as error:
            print('skipped %s: %s' % (url[:90], error))
            continue
        if items:
            lists[url] = items
            print('%2d items  %s' % (len(items), url[:100]))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({'format': ios_cache.FORMAT, 'made': time.strftime('%Y-%m-%d'), 'lists': lists}, separators=(',', ':')), encoding='utf-8')
    print('wrote %d lists, %d KB' % (len(lists), OUT.stat().st_size // 1024))


if __name__ == '__main__':
    main()
