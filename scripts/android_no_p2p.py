"""The build stop for P2P: the finished Android app holds no torrent engine and sends nothing to a tracker, the DHT or a peer (Android has no P2P).

  android_no_p2p.py FINISHED.apk        (or the assets folder of android_payload.py)

Three looks, each on the finished files and not on the checkout:
1. files: no engine add-on, no engine file, no program outside the APK's own lib folder, no torrent words inside a native file;
2. addresses: trackers and DHT routers are written in swarm_scan.py and dht_peers.py only (shared code Windows uses; a phone never runs it);
3. the app's own code, run as a phone with every way to the network trapped: signed in or not, nothing is sent.
android_payload.py runs all three on the assembled files, android_package.py on the signed app. Raises P2PFound. No network, no accounts."""
import concurrent.futures
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import zipfile

BOOTSTRAP = 'addons/service.kodi.ios.bootstrap/'
ALLOWED = tuple(BOOTSTRAP + 'resources/lib/' + name for name in ('swarm_scan.py', 'dht_peers.py'))
# The engines' own add-ons, wherever they lie, and their program files. The app's own elementum_*.py pages are plain text and stay (shared code).
ADDONS = re.compile(r'(?:^|/)(?:plugin\.video\.(?:elementum|torrest|quasar|torrenter|stremio)|script\.(?:elementum|quasar|torrest)[\w.]*|(?:service|script\.module)\.(?:torrest|libtorrent|python\.libtorrent)[\w.]*)/', re.I)
ENGINE = re.compile(r'(?:^|/)(?:lib)?(?:elementumd?|torrest|quasar|libtorrent|torrent-rasterbar|webtorrent|transmission|aria2c?)[\w.-]*?(?:\.(?:so[\d.]*|dll|dylib|exe|bin|aar|jar|dex)|\.framework/.*)$'
                    r'|(?:^|/)(?:elementumd?|torrest|aria2c)$', re.I)
PROGRAMS = (b'\x7fELF', b'\xcf\xfa\xed\xfe', b'\xce\xfa\xed\xfe', b'\xca\xfe\xba\xbe')
# Words an engine cannot do without; none is in Kodi's own 46 native files (Test build 5, read 2026-12-28). Not ut_metadata or get_peers: libkodi.so has both by chance.
MARKERS = (b'libtorrent', b'bittorrent', b'anacrolix', b'elementum', b'torrest', b'webtorrent', b'udp://tracker', b'router.utorrent.com', b'dht.transmissionbt.com', b'd1:ad2:id20:')
HINTS = (b'udp://', b'router.', b'dht.', b'announce', b'tracker.')        # a quick no for most files
ADDRESS = re.compile(rb"""udp://[a-z0-9\[][^\s'"<>]*|(?:https?|wss?)://[^\s'"<>]*?(?:/announce\b|tracker\.[^\s'"<>]*:\d+)[^\s'"<>]*|"""
                     rb"""\b(?:router\.(?:bittorrent|utorrent|silotis)\.\w+|dht\.(?:transmissionbt|libtorrent|aelitis|anacrolix)\.\w+)""", re.I)
WORKERS = 4


class P2PFound(ValueError):
    """The finished app holds something of a torrent engine, or sends to one."""


def _look(name, data, depth=0):
    """What is wrong with one file. name: its place in the app, below assets/ for the app's own files."""
    found = []
    if ADDONS.search(name):
        found.append('%s: part of a torrent add-on' % name)
    if ENGINE.search(name):
        found.append('%s: an engine file' % name)
    low = data.lower()
    windows = data.startswith(b'MZ') and b'PE\0\0' in data[:4096]       # Kodi's own Python brings Windows starters (pip, setuptools): they cannot run here
    if data.startswith(PROGRAMS) or windows:
        if not windows and not name.startswith('lib/'):
            found.append('%s: a program outside the app\'s lib folder' % name)
        found += ['%s: a native file that says %r' % (name, word.decode()) for word in MARKERS if word in low]
    elif name not in ALLOWED and any(hint in low for hint in HINTS):
        found += ['%s: a tracker or DHT address (%s)' % (name, hit.decode('utf-8', 'replace')[:60]) for hit in sorted(set(ADDRESS.findall(data)))[:3]]
    if data.startswith(b'PK\x03\x04'):         # a zip inside the app
        if depth >= 3:
            found.append('%s: zips inside zips, not read' % name)
        else:
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as inner:
                    for item in inner.infolist():
                        if not item.is_dir():
                            found += _look(name + '!/' + item.filename, inner.read(item), depth + 1)
            except (zipfile.BadZipFile, RuntimeError, NotImplementedError) as error:
                found.append('%s: a zip that cannot be read (%s)' % (name, error))
    return found


def _place(name):
    return name[len('assets/'):] if name.startswith('assets/') else name


def _files(app):
    """[(name, size)] of the finished app: an APK or an assets folder."""
    app = Path(app)
    if app.is_dir():
        return [(p.relative_to(app).as_posix(), p.stat().st_size) for p in app.rglob('*') if p.is_file()]
    with zipfile.ZipFile(app) as archive:
        return [(item.filename, item.file_size) for item in archive.infolist() if not item.is_dir()]


def _part(app, names):
    found = []
    if Path(app).is_dir():
        for name in names:
            found += _look(name, (Path(app) / name).read_bytes())
    else:
        with zipfile.ZipFile(app) as archive:
            for name in names:
                found += _look(_place(name), archive.read(name))
    return found


def files(app):
    """Looks 1 and 2. [what is wrong], every file read; shared out over a few workers when the app is large (650 MB: 100 s in one, about 20 s in four)."""
    listed = sorted(_files(app), key=lambda one: -one[1])
    names = {_place(name) for name, _ in listed}
    found = ['%s is not in the app: this is not the finished app' % name for name in ALLOWED if name not in names]
    if sum(size for _, size in listed) < 50e6:
        return sorted(found + _part(app, [name for name, _ in listed]))
    parts, sizes = [[] for _ in range(WORKERS)], [0] * WORKERS
    for name, size in listed:
        least = sizes.index(min(sizes))
        parts[least].append(name)
        sizes[least] += size + 20000
    with concurrent.futures.ProcessPoolExecutor(WORKERS) as pool:
        for some in pool.map(_part, [str(app)] * WORKERS, parts):
            found += some
    return sorted(found)


# Runs in a Python of its own, as a phone would (os.name says 'posix'). argv: the app's bootstrap add-on folder, a profile folder.
PHONE = r'''
import json, os, socket, sys, types, urllib.request
boot, profile = sys.argv[1:3]
sys.path[:0] = [boot + '/resources/lib', boot]
sys.modules['xbmcvfs'] = types.SimpleNamespace(translatePath=lambda path: profile + '/', exists=lambda path: False)
sys.modules['xbmc'] = types.SimpleNamespace(log=lambda *a: None, LOGINFO=1, getCondVisibility=lambda text: text in ('System.Platform.Android', 'System.Platform.Linux'), getInfoLabel=lambda text: '',
                                            Monitor=lambda: types.SimpleNamespace(abortRequested=lambda: False, waitForAbort=lambda s=0: False))
import concurrent.futures, http.client, ssl, subprocess, tempfile, threading, xml.etree.ElementTree     # Python's own first: on a PC they need its real name
os.name = 'posix'                                       # before the app's modules: some decide while they load
import dht_peers, engine_want, independent_sites, own_pipeline, own_prefetch, p2p_switch, peer_download, peer_permit, provider_fallback_hooks, swarm_scan, torrent_gate
tried = []
def trap(name):
    def refuse(*args, **kwargs):
        tried.append(name)
        raise OSError('no network in this test')
    return refuse
for name in ('socket', 'create_connection', 'gethostbyname', 'getaddrinfo'):
    setattr(socket, name, trap(name))
urllib.request.urlopen = trap('urlopen')
urllib.request.OpenerDirector.open = trap('opener')
with open(os.path.join(profile, 'p2p_use.json'), 'w') as handle:
    json.dump({'on': True}, handle)                       # a phone that had P2P on in an older build

ROW = {'provider': 'local', 'site': 'fixture', 'torrent_hash': 'b' * 40, 'magnet': 'magnet:?xt=urn:btih:' + 'b' * 40, 'quality': '1080p', 'size': 1 << 30,
       'seeders': 30, 'name': 'Big.Buck.Bunny.2008.1080p.WEB-DL.mkv', '_id': 'x'}
FILM = {'type': 'movie', 'title': 'Big Buck Bunny', 'year': '2008', 'tmdb': '10378', 'imdb': 'tt1254207'}
out = {}
for signed in ('', 'AllDebrid'):
    p2p_switch.debrid_name = lambda folder=None, signed=signed: signed
    peer_permit.forget()
    swarm_scan._REMEMBERED.clear()
    seen = out[signed or 'signed out'] = {
        'switch': [p2p_switch.windows(), p2p_switch.on(profile), p2p_switch.allowed(profile), p2p_switch.write(True, profile)],
        'permit': list(peer_permit.permit()),
        'engine': engine_want.ask(profile),
        'peers': [provider_fallback_hooks.direct_wanted(), peer_download.wanted()],
        'torrent_search': torrent_gate.may_search(profile),
        'card': torrent_gate.ask(profile=profile) if not signed else None,
        'trackers': len(swarm_scan.scan([ROW])),
        'dht': len(dht_peers.lookup(ROW['torrent_hash'], timeout=1)),
    }
    # what opening a film's page starts: the search ahead, then the seeder look for sources no debrid service has stored
    lines = []
    store = own_prefetch.Store(os.path.join(profile, signed or 'none'))
    def search(request, cancel=None, timeout=None, **more):
        return 'ok', [dict(ROW)], {'fixture': 'ok'}
    request = own_pipeline.request_from_params(dict(FILM))
    seen['film_page'] = own_prefetch.prefetch(dict(FILM), store, lambda values: request, search, [], lambda: False, log=lines.append)
    seen['lines'] = [line for line in lines if 'peer' in line or 'prefetch' in line]
    if not signed:
        seen['site_search'] = independent_sites.search_all(request)[0]
out['tried'] = list(tried)
out['cards'] = 'p2p_cards' in sys.modules
# the control: with the two locks on the tracker look taken away, the same look must run into the trap, or the empty list above proves nothing
peer_permit.permit = lambda: (True, '')
swarm_scan._REMEMBERED.clear()
swarm_scan.scan([ROW])
out['control'] = len(tried) - len(out['tried'])
print(json.dumps(out))
'''


def run(bootstrap, timeout=240):
    """Look 3's answers: the app's code run as a phone, see PHONE."""
    with tempfile.TemporaryDirectory() as profile:
        ran = subprocess.run([sys.executable, '-B', '-X', 'utf8', '-c', PHONE, str(bootstrap), profile], capture_output=True, text=True, encoding='utf-8', timeout=timeout)
    if ran.returncode:
        raise P2PFound('The app\'s own code could not be run to see that it sends nothing:\n' + ran.stderr[-3000:])
    return json.loads(ran.stdout.strip().splitlines()[-1])


def sends(out):
    """[what is wrong] in run()'s answers."""
    found = []
    if out['tried']:
        found.append('the app went to the network: %s' % sorted(set(out['tried'])))
    if not out['control']:
        found.append('the control did not reach the network trap, so this test proves nothing')
    if out['cards']:
        found.append('the P2P card was loaded')
    for who in ('signed out', 'AllDebrid'):
        seen = out[who]
        if any(seen['switch']) or seen['permit'] != [False, ''] or seen['engine'] or any(seen['peers']) or seen['trackers'] or seen['dht']:
            found.append('P2P is not shut (%s): %s' % (who, {k: seen[k] for k in ('switch', 'permit', 'engine', 'peers', 'trackers', 'dht')}))
    if out['signed out']['torrent_search'] or out['signed out']['card']:
        found.append('signed out, the app would search torrent sites')
    return found


def check(app):
    """All three looks at the finished app (APK or assets folder); P2PFound names everything that is wrong."""
    found = files(app)
    if found:
        raise P2PFound('Torrent parts in the Android app:\n  ' + '\n  '.join(found[:20]))
    with tempfile.TemporaryDirectory() as temp:
        folder = Path(app)
        if not folder.is_dir():
            with zipfile.ZipFile(app) as archive:
                archive.extractall(temp, [name for name in archive.namelist() if name.startswith('assets/' + BOOTSTRAP)])
            folder = Path(temp) / 'assets'
        found = sends(run(folder / BOOTSTRAP))
    if found:
        raise P2PFound('The Android app is not free of P2P:\n  ' + '\n  '.join(found))
    return len(_files(app))


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print('No P2P in the Android app: %d files read, nothing sent' % check(sys.argv[1]))
