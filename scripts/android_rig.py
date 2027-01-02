"""Android rig: official Kodi 21.3 for Android in an emulator, with this project's shared source tried inside it.

Evidence class: **Android emulator rig**. It is not a phone: no real GPU, video decoder, VPN or touch feel.
Needs adb and a running emulator (or a test phone); .github/workflows/android-rig.yml supplies both. Guide: docs/ANDROID-RIG.md.

  android_rig.py fetch ABI                 the pinned official APK, SHA-256 checked -> ANDROID_RIG_HOME
  android_rig.py portrait ABI              a test copy that may turn upright, signed with a throwaway key (needs zipalign, apksigner)
  android_rig.py run ABI [--portrait] --source DIR   install, start, probe, screenshot -> ANDROID_RIG_HOME/evidence
                                           (copying the probe needs adb root: an emulator image without Play Store)
  android_rig.py pages ABI --assets DIR [--library libkodi.so]   the app (DIR = assets from android_payload.py) in a test APK: first start, then a picture
                                           of every page in PAGES -> ANDROID_RIG_HOME/evidence
  android_rig.py play ABI --assets DIR --clips DIR   the same start, then: do the videos in --clips play and seek, and does a free Live TV
                                           and a free sports channel open from a tap on the app's own pages
  android_rig.py film ABI --assets DIR --clips DIR   the same start, then only: a finger on a film (Skip intro), and the trial of Android's own downloads
  android_rig.py last ABI --assets DIR --clips DIR   the same start, then what was open before the beta: Play on TV, Check for updates, lost app files, a nearly dead server

It installs over nothing: run it only on a device without Kodi. DIR is a checkout with the shared app (this one).
"""
import argparse
import base64
import functools
import hashlib
import http.server
import json
import os
from pathlib import Path
import re
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import zipfile

import android_slow
import android_youtube
import shared_files

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / 'migration/android/foundation.json').read_text())
HOME = Path(os.environ.get('ANDROID_RIG_HOME', Path.home() / '.cache/android-rig')).expanduser()
PACKAGE = SPEC['kodi']['package']
DATA = '/sdcard/Android/data/%s/files/.kodi' % PACKAGE
LOWER = '/data/media/0/Android/data/%s/files/.kodi' % PACKAGE    # the same folder below the storage layer (root only)
PROBE = 'script.kodi.android.probe'
SLOW = 'plugin.video.kodi.android.slow'      # migration/android/probe/slow: a trailer whose look-up takes 25 s
WITHOUT = tuple(os.environ.get('RIG_WITHOUT', '').split())      # add-ons switched off before the press on Download (plugin.googledrive). Not left out of the package: the first set-up rightly stops without one of the app's own (run 53070043229)
MANIFEST = 'assets/system/addon-manifest.xml'
BOOT = 'service.kodi.ios.bootstrap'
SCREEN_ORIENTATION = 0x0101001e        # android:screenOrientation
SENSOR_LANDSCAPE, SENSOR_PORTRAIT = 6, 7
CONFIG_CHANGES = 0x0101001f            # android:configChanges: what an activity handles itself instead of being restarted
EVERY_CHANGE = 0xffffffff


def fetch(abi):
    apk = SPEC['kodi']['apks'][abi]
    target = HOME / Path(apk['path']).name
    HOME.mkdir(parents=True, exist_ok=True)
    good = lambda: target.exists() and hashlib.sha256(target.read_bytes()).hexdigest() == apk['sha256']
    for mirror in SPEC['kodi']['mirrors']:
        if good():
            break
        try:
            with urllib.request.urlopen(mirror + '/' + apk['path'], timeout=60) as source, open(target, 'wb') as out:
                shutil.copyfileobj(source, out)
        except OSError as error:
            print('mirror failed: %s: %s' % (mirror, error), file=sys.stderr)
    if not good():
        target.unlink(missing_ok=True)
        raise SystemExit('No mirror gave the pinned APK for ' + abi)
    return target


def with_probe(manifest):
    """Kodi's add-on list with the rig's probe in it, so Kodi trusts it without a question."""
    end = b'</addons>'
    if manifest.count(end) != 1:
        raise ValueError('Unexpected add-on manifest')
    return manifest.replace(end, b'<addon>%s</addon><addon>%s</addon>%s' % (SLOW.encode(), PROBE.encode(), end))


def upright(manifest):
    """The compiled manifest with every sensorLandscape activity set to sensorPortrait. Same length; returns (bytes, count).
    Activities that list configChanges now handle every change: Android restarted Kodi's unpacking screen half way (run 51470831812),
    and a restarted one opens Kodi at once because the unfinished folder already exists, so Kodi died without its settings files."""
    data, ids, at, changed = bytearray(manifest), [], 8, 0
    while at < len(data):
        kind, head, size = struct.unpack_from('<HHI', data, at)
        if size < 8:
            raise ValueError('Bad manifest chunk')
        if kind == 0x0180:             # resource map: attribute name index -> Android attribute id
            ids = struct.unpack_from('<%dI' % ((size - head) // 4), data, at + head)
        elif kind == 0x0102:           # element start
            start, width, count = struct.unpack_from('<HHH', data, at + head + 8)
            for n in range(count):
                attribute = at + head + start + n * width
                name = struct.unpack_from('<I', data, attribute + 4)[0]
                value = struct.unpack_from('<I', data, attribute + 16)[0]
                if name < len(ids) and ids[name] == SCREEN_ORIENTATION and value == SENSOR_LANDSCAPE:
                    struct.pack_into('<I', data, attribute + 16, SENSOR_PORTRAIT)
                    changed += 1
                elif name < len(ids) and ids[name] == CONFIG_CHANGES:
                    struct.pack_into('<I', data, attribute + 16, EVERY_CHANGE)
        at += size
    return bytes(data), changed


INSTALL_PERMISSION = 'android.permission.REQUEST_INSTALL_PACKAGES'      # the app installs its own update (android_updates.py)
# Android 13 and newer shows our notices about downloads (android_notices.py) only with this one, and only after a yes to its question, which our Kodi library puts (android_ask.py).
NOTICE_PERMISSION = 'android.permission.POST_NOTIFICATIONS'


def allow_installs(manifest):
    return allow(manifest, INSTALL_PERMISSION)


def allow(manifest, permission):
    """The compiled manifest with this permission among its permissions: the name goes to the end of the string list (no other number moves), and a copy of
    the last uses-permission element, naming it, goes after that element. Nothing else changes."""
    data = bytes(manifest)
    chunks, at = [], 8
    while at < len(data):
        kind, head, size = struct.unpack_from('<HHI', data, at)
        if size < 8:
            raise ValueError('Bad manifest chunk')
        chunks.append([kind, head, data[at:at + size]])
        at += size
    pool = chunks[0][2]
    if chunks[0][0] != 0x0001:
        raise ValueError('The manifest does not start with its strings')
    count, styles, flags, strings_at, _ = struct.unpack_from('<IIIII', pool, 8)
    if styles:
        raise ValueError('A manifest with styled strings is not handled')
    head = chunks[0][1]
    offsets = list(struct.unpack_from('<%dI' % count, pool, head))
    strings = pool[strings_at:]

    def read(n):
        at = offsets[n]
        if flags & 0x100:                    # UTF-8: characters, bytes, text, 0
            at += 2 if strings[at] & 0x80 else 1
            size, step = (((strings[at] & 0x7f) << 8 | strings[at + 1], 2) if strings[at] & 0x80 else (strings[at], 1))
            return strings[at + step:at + step + size].decode('utf-8', 'replace')
        size = struct.unpack_from('<H', strings, at)[0]
        return strings[at + 2:at + 2 + size * 2].decode('utf-16-le', 'replace')

    names = [read(n) for n in range(count)]
    if permission in names:
        return data
    element = names.index('uses-permission')
    last = max((i for i, (kind, _, chunk) in enumerate(chunks) if kind == 0x0102 and struct.unpack_from('<I', chunk, 20)[0] == element), default=None)
    if last is None or chunks[last + 1][0] != 0x0103:
        raise ValueError('No permission to copy in the manifest')
    name = permission.encode('utf-8' if flags & 0x100 else 'utf-16-le')
    added = (bytes([len(permission), len(name)]) + name + b'\0' if flags & 0x100 else struct.pack('<H', len(permission)) + name + b'\0\0')
    offsets.append(len(strings))
    strings += added
    strings += b'\0' * (-len(strings) % 4)
    start = head + 4 * len(offsets)
    pool = struct.pack('<HHIIIIII', 0x0001, head, start + len(strings), len(offsets), 0, flags & ~1, start, 0) + pool[28:head] + struct.pack('<%dI' % len(offsets), *offsets) + strings
    copy = bytearray(chunks[last][2])
    first, width, attributes = struct.unpack_from('<HHH', copy, 24)
    if attributes != 1:
        raise ValueError('A permission with more than its name')
    attribute = 16 + first
    struct.pack_into('<I', copy, attribute + 8, count)        # the written value
    struct.pack_into('<I', copy, attribute + 16, count)       # the typed value: the same string
    chunks[last + 2:last + 2] = [[0x0102, 16, bytes(copy)], chunks[last + 1]]
    chunks[0][2] = pool
    body = b''.join(chunk for _, _, chunk in chunks)
    return data[:4] + struct.pack('<I', 8 + len(body)) + body


# The app looks for a film as soon as its page is open. In the rig's own copy it asks nobody: two functions at the end of its files, so it holds from the first start on, after an update
# and when Android unpacks the app again. A step that needs a film adds its own stand-in after these (signed_in, last). The app that goes to people has none of this (own_key).
ASKS_NOBODY = {'independent_sites.py': "\n\ndef search_all(*_, **__):      # the test copy asks no site\n    return 'ok', [], {'fixture': 'ok'}\n",
               'hosted_sources.py': '\n\ndef enabled(*_, **__):      # the test copy asks no site\n    return False\n\n\ndef start(*_, **__):\n    return None\n'}
REAL_SITE = re.compile(rb'own: find site=(?!fixture\b)\S+|hosted: rows |hosted: asked in all: (?!nothing)')


def quiet(files, assets):
    """{name in the APK: a file, or what to write instead}: both doors to real sites shut, and their compiled copies left out, which Python would read in their place."""
    library = 'assets/addons/%s/resources/lib/' % BOOT
    if not (Path(assets) / 'addons' / BOOT).is_dir():
        return files
    files = dict(files)
    for name, text in ASKS_NOBODY.items():
        if library + name not in files:
            raise SystemExit('%s is not in the app any more: look how it asks for a film now' % name)
        files[library + name] = files[library + name].read_bytes() + text.encode()
        for one in [one for one in files if one.startswith(library + '__pycache__/%s.' % name[:-3])]:
            del files[one]
    return files


def real_sites(result):
    """Counts the searches at real sites in Kodi's log as it is now: before each start, which begins a new log, and at the end of the round."""
    found = REAL_SITE.findall(adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False))
    result['searches at real sites'] = result.get('searches at real sites', 0) + len(found)


def portrait(abi, assets=None, library=None, own_key=None):
    """The official APK turned upright. With assets (android_payload.py), its addons, system and media replace the APK's own
    folders, any other file in it replaces that one file, and the rig's probe add-on is added and registered. With library, that file is
    Kodi's core (migration/android/kodi). Throwaway key: a test copy, never a release. own_key: (key store, password), for android_package.py;
    that copy has no probe."""
    source, raw, target = fetch(abi), HOME / 'raw.apk', HOME / ('portrait-%s.apk' % abi)
    files = {'assets/' + p.relative_to(assets).as_posix(): p for p in sorted(Path(assets).rglob('*')) if p.is_file()} if assets else {}
    if assets and not own_key:
        files = quiet(files, assets)
    if library:
        files['lib/%s/libkodi.so' % abi] = Path(library)
    player = android_youtube.library(abi) if assets and (Path(assets) / 'addons' / android_youtube.PLAYER['id']).is_dir() else None
    replaced = tuple('assets/%s/' % name for name in ('addons', 'system', 'media')) if assets else ()
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(raw, 'w', zipfile.ZIP_DEFLATED, compresslevel=1) as new:
        for item in old.infolist():
            if item.filename.startswith('META-INF/') and item.filename.endswith(('.SF', '.RSA', '.MF')):
                continue
            if item.filename in files or replaced and item.filename.startswith(replaced):
                continue
            data = old.read(item)
            if item.filename == 'AndroidManifest.xml':
                data, changed = upright(data)
                if changed != 2:
                    raise SystemExit('Expected 2 landscape activities, found %d' % changed)
                data = allow(allow_installs(data), NOTICE_PERMISSION)
            new.writestr(item, data)
        for name, path in files.items():
            data = path if isinstance(path, bytes) else path.read_bytes()
            new.writestr(name, with_probe(data) if name == MANIFEST and not own_key else data)
        if player:
            new.writestr(*player)
        if assets and not own_key:
            for path in sorted((ROOT / 'migration/android/probe').iterdir()):
                if path.is_file():
                    new.write(path, 'assets/addons/%s/%s' % (PROBE, path.name))
            for path in sorted((ROOT / 'migration/android/probe/slow').glob('*.*')):
                new.write(path, 'assets/addons/%s/%s' % (SLOW, path.name))
    key, password = own_key or (HOME / 'throwaway.jks', 'rigrig')
    if not own_key and not key.exists():
        subprocess.run(['keytool', '-genkeypair', '-keystore', key, '-storepass', 'rigrig', '-alias', 'rig', '-keyalg', 'RSA',
                        '-validity', '30', '-dname', 'CN=rig'], check=True)
    subprocess.run(['zipalign', '-f', '4', raw, target], check=True)
    subprocess.run(['apksigner', 'sign', '--ks', key, '--ks-pass', 'env:RIG_KEY_PASSWORD', target], check=True, env=dict(os.environ, RIG_KEY_PASSWORD=password))
    raw.unlink()
    return target


def adb(*args, check=True, timeout=180):
    done = subprocess.run(['adb', *map(str, args)], capture_output=True, timeout=timeout)
    if check and done.returncode:
        raise RuntimeError('adb %s: %s' % (args[0], (done.stderr or done.stdout).decode(errors='replace')[-400:]))
    return done.stdout


def rpc(method, params=None):
    """Kodi's own JSON-RPC socket. It listens on the device only; adb carries it here."""
    with socket.create_connection(('127.0.0.1', 9090), timeout=5) as link:
        link.sendall(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params or {}}).encode())
        text, decoder = '', json.JSONDecoder()
        while True:
            part = link.recv(65536)
            if not part:
                raise RuntimeError('Kodi closed the connection')
            text += part.decode(errors='replace')
            while text:
                try:
                    value, end = decoder.raw_decode(text)
                except ValueError:
                    break
                text = text[end:].lstrip()
                if value.get('id') == 1:         # anything else is a notification
                    if 'error' in value:
                        raise RuntimeError(str(value['error']))
                    return value['result']


class Died(Exception):
    """Not worth waiting for."""


def wait(action, seconds, what):
    end, last = time.monotonic() + seconds, None
    while time.monotonic() < end:
        try:
            return action()
        except Died:
            raise
        except Exception as error:
            last = error
            time.sleep(2)
    raise RuntimeError('%s: nothing after %d s (%s)' % (what, seconds, last))


def launch(tries=4, seconds=15, page=''):
    """Send the start and see the process appear. Only a launch that produced no process is sent again; a Kodi that dies is a failure."""
    replies = []
    for attempt in range(1, tries + 1):
        replies.append(adb('shell', 'am start -n %s/.Splash%s 2>&1' % (PACKAGE, page and ' --es reimagined.notice ' + page), check=False).decode(errors='replace').strip()[-200:])
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if adb('shell', 'pidof', PACKAGE, check=False).strip():
                return attempt, replies
            time.sleep(0.5)
    raise RuntimeError('Kodi process never appeared: %s' % replies)


def translator_crash(log):
    """Whether the last crash came while Android's own loader ran the library's constructors under ARM translation."""
    return b'call_constructors' in log and b'/linker64' in log and b'libnative_bridge' in log


def start(result, name, seconds=150, page=''):
    """page: as a tapped notice of a download starts Kodi (android_notices.py)."""
    real_sites(result)
    attempt, replies = launch(page=page)
    if attempt > 1:
        result[name + '_launch_retries'] = replies
    adb('forward', 'tcp:9090', 'tcp:9090')

    def ready():
        if not alive():
            raise Died('Kodi started and then died')
        return rpc('Application.GetProperties', {'properties': ['version']})
    for crashes in range(3):
        try:
            return wait(ready, seconds, 'Kodi start')
        except Died:
            # Android 16's ARM translation sometimes gives the program a bad address for its random bytes, and Kodi's library dies as it is loaded,
            # before any code of ours or a log (runs 51493682735 and 51502330512, the same instruction). Only that is started again, and counted.
            if crashes == 2 or not translator_crash(adb('logcat', '-b', 'crash', '-d', check=False)):
                raise
            result['emulator_load_crashes'] = crashes + 1
            adb('logcat', '-b', 'crash', '-c', check=False)
            launch(page=page)


def shot(folder, name):
    data = adb('exec-out', 'screencap', '-p')
    (folder / name).write_bytes(data)
    return list(struct.unpack('>II', data[16:24]))


BOX = b'Application Not Responding'      # the title of Android's own window "... isn't responding"


def wait_button(tree):
    """The middle of that window's "Wait" in what uiautomator read, or None."""
    for node in re.findall(r'<node[^>]*>', tree):
        at = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', node)
        if 'resource-id="android:id/aerr_wait"' in node and at:
            left, top, right, bottom = map(int, at.groups())
            return (left + right) // 2, (top + bottom) // 2


def box_open():
    return BOX in adb('shell', 'dumpsys', 'window', 'windows', check=False)


def no_boxes(result, tries=6):
    """Android's window about one of its own programs, over the app: in run 52616318600 it came before the rig had switched such windows off, stayed for
    44 minutes and took every tap and Back. A window about Kodi itself is the app's fault and is left alone. -> nothing in the way"""
    for _ in range(tries):
        windows = adb('shell', 'dumpsys', 'window', 'windows', check=False)
        if BOX + b': ' + PACKAGE.encode() in windows:
            raise RuntimeError('Android says that Kodi is not responding')
        if BOX not in windows:
            return True
        adb('shell', 'uiautomator', 'dump', '/data/local/tmp/box.xml', check=False)
        spot = wait_button(adb('shell', 'cat', '/data/local/tmp/box.xml', check=False).decode(errors='replace'))
        adb('shell', 'rm', '-f', '/data/local/tmp/box.xml', check=False)
        if spot:
            adb('shell', 'input', 'tap', *spot, check=False)
            result.setdefault('boxes_closed', []).append(re.search(re.escape(BOX) + rb':? ?([\w.:]*)', windows)[1].decode() or 'unnamed')
        time.sleep(3)
    return not box_open()


def not_answering():
    """Every program Android noted as not answering, from its own log. Our app counts too, though its window is switched off like the others."""
    return re.findall(r'ANR in ([\w.:]+)', adb('logcat', '-b', 'all', '-d', check=False).decode(errors='replace'))


def calm(result, quiet=45, most=300):
    """A slow machine's Android goes on starting long after it says it is ready: wait until none of its programs has hung for a while."""
    began = last = time.monotonic()
    count = len(not_answering())
    while time.monotonic() - last < quiet and time.monotonic() - began < most:
        time.sleep(5)
        now = len(not_answering())
        if now != count:
            count, last = now, time.monotonic()
    result['calm_after_seconds'] = round(time.monotonic() - began)
    result['calm'] = time.monotonic() - last >= quiet


def as_root():
    """Android 11+ keeps Android/data/<app> from the adb shell (run 51465350351: push "Permission denied" on API 30 and 34).
    google_apis emulator images let adbd run as root; a phone with a user build does not, and the rig says so."""
    adb('root', check=False)
    adb('wait-for-device', timeout=60)
    def root():
        if adb('shell', 'id', '-u').decode().strip() != '0':
            raise RuntimeError('adbd is not root')
    wait(root, 60, 'adb root (needs an emulator image without Play Store, or a rooted test phone)')


def debug_log(staged):
    """Kodi's debug log without the on-screen overlay: at the normal level Kodi does not log that a script started."""
    target = staged / 'advancedsettings.xml'
    target.write_text('<advancedsettings version="1.0"><loglevel hide="true">1</loglevel></advancedsettings>')
    return target


def install_addons(staged):
    """Copy add-on folders into Kodi's home on the real storage (/data/media), owned like the folder Kodi made itself."""
    as_root()
    lower, temp = LOWER + '/addons', '/data/local/tmp/rig-addons'
    adb('shell', 'rm -rf %s && mkdir -p %s' % (temp, temp))
    for addon in sorted(staged.iterdir()):
        adb('push', addon, temp + '/')
    adb('shell', 'mkdir -p {d} && cp -r {t}/. {d}/ && chown -R $(stat -c %u:%g {d}) {d} && chmod -R u+rwX,g+rwX {d} '
                 '&& (restorecon -R {d} || true) && rm -rf {t}'.format(d=lower, t=temp))
    listed = adb('shell', 'ls', lower).decode().split()
    missing = [a.name for a in staged.iterdir() if a.name not in listed]
    if missing:
        raise RuntimeError('add-ons not in Kodi home after copy: %s' % ', '.join(missing))


def probe(result, quiet=30, limit=240):
    """Run the probe and keep whatever it wrote. If nothing at all appears, ask once more and record that: a request Kodi dropped then
    looks different from a probe that got stuck."""
    path = LOWER + '/temp/android-probe.json'
    adb('shell', 'rm', '-f', path)
    began, asked = time.monotonic(), 1
    rpc('Addons.ExecuteAddon', {'addonid': 'script.kodi.android.probe'})
    while time.monotonic() - began < limit:
        text = adb('shell', 'cat', path, check=False)
        if text.strip():
            result['probe'] = json.loads(text)
            if result['probe']['finished']:
                break
        elif asked == 1 and time.monotonic() - began > quiet:
            asked = 2
            rpc('Addons.ExecuteAddon', {'addonid': 'script.kodi.android.probe'})
        time.sleep(2)
    result['probe_requests'] = asked
    if not result.get('probe', {}).get('finished'):
        raise RuntimeError('probe stopped at: %s' % result.get('probe', {}).get('running', 'never started'))


HELPER = 'plugin://plugin.video.themoviedb.helper/'
# name, what to run, seconds to let the page fill (no real GPU: the emulator is slow)
PAGES = [
    ('home', ['ActivateWindow(home)'], 25),
    ('movies', ['SetProperty(Portrait.Tab,movies,home)'], 15),
    ('tv', ['SetProperty(Portrait.Tab,tv,home)'], 15),
    ('show', ['ActivateWindow(videos,%s?info=seasons&tmdb_type=tv&tmdb_id=1396,return)' % HELPER], 60),
    ('see-all', ['ActivateWindow(videos,%s?info=popular&tmdb_type=movie,return)' % HELPER], 40),
    ('library', ['ClearProperty(Portrait.Tab,home)', 'ActivateWindow(home)', 'ReplaceWindow(1103)'], 12),
    ('search', ['ReplaceWindow(1105)'], 12),
    ('settings', ['ActivateWindow(settings)'], 12),
    ('library-status', ['RunScript(%s,library_status)' % BOOT], 15),
    ('notifications', ['RunScript(%s,notifications)' % BOOT], 15),
    ('accounts', ['RunScript(%s,accounts_page)' % BOOT], 15),
    ('sports', ['RunScript(%s,sports)' % BOOT], 30),
    ('sports-leagues', ['RunScript(%s,sports_leagues)' % BOOT], 20),
    ('live', ['RunScript(%s,live)' % BOOT], 20),
]


# Pages behind those, each opened over Home: Android's Back and the page's own arrow (DEC-AND-010) must each leave it.
# Nothing here signs in, scans, downloads or changes a setting by opening.
BEHIND = ['live_edit', 'live,sports', 'sports_upcoming', 'library_manager', 'library_manager,tv', 'library_manager,freeup', 'favourites_page',
          'favourites_import_page', 'profiles_page', 'skin_settings_page', 'section_page,player', 'section_page,system', 'watch_history_page',
          'download_route_page', 'debrid_choose_page', 'trakt_page', 'simkl_page', 'upscale_settings', 'drive_accounts_page', 'addon_updates',
          'premiumize_cloud_page', 'how_it_works_page', 'providers_page', 'sports_live']
NO_ARROW = ('trakt_page', 'simkl_page')      # sign-in sheets: they have Cancel


# A finger's drag on a page: name, x and y from, x and y to, as parts of the screen. The iPhone's Kodi has its own touch scrolling
# (kodi-21.3-portrait.patch); the official Android Kodi has not, so each drag is photographed.
SWIPES = {
    'home': [('row', .75, .80, .20, .80), ('page', .50, .80, .50, .35)],       # both start on a poster
    'show': [('down', .50, .40, .50, .80), ('up', .50, .80, .50, .35)],
    'settings': [('page', .50, .80, .50, .35)],
    'sports': [('page', .50, .80, .50, .35)],
    'live': [('row', .75, .60, .20, .60), ('page', .50, .60, .50, .25)],
}


def swipe(folder, page, size):
    for name, x1, y1, x2, y2 in SWIPES.get(page, []):
        points = [str(round(part * side)) for part, side in zip((x1, y1, x2, y2), size * 2)]
        adb('shell', 'input', 'swipe', *points, '500')
        time.sleep(4)
        shot(folder, 'swipe-%s-%s.png' % (page, name))


def builtins(*commands):
    """Run Kodi builtins inside Kodi (JSON-RPC has no general one). Encoded, because Kodi splits arguments at commas."""
    text = base64.urlsafe_b64encode(json.dumps(commands).encode()).decode().rstrip('=')
    rpc('Addons.ExecuteAddon', {'addonid': PROBE, 'params': ['builtins', text]})


def on_home():
    """Home with nothing on top. Window.IsActive(home) stays true under the pages that are dialogs, so run 51472991379 never tried Back on them."""
    return rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow']['id'] == 10000


def home_within(seconds, want=True):
    """Wait until Home is (or, want=False, is no longer) what one sees. A private repository's two-core machine needed more than the fixed waits (run 52436008984). -> as wanted"""
    end = time.monotonic() + seconds
    while on_home() is not want:
        if time.monotonic() > end:
            return False
        time.sleep(1)
    return True


def alive(tries=3):
    """One empty answer is no death: in run 51550913190 Android 16 gave one while Kodi's start screen stood there and its log went on."""
    for left in reversed(range(tries)):
        if adb('shell', 'pidof', PACKAGE, check=False).strip():
            return True
        if left:
            time.sleep(1)
    return False


def front(dump):
    """The app on screen, from Android's activity list."""
    found = re.search(r'(?:topResumedActivity|mResumedActivity|ResumedActivity)[=:].*? ([\w.]+)/', dump)
    return found[1] if found else ''


def problems(log):
    """The distinct errors in Kodi's log, with how often each came."""
    found = {}
    for line in log.decode(errors='replace').splitlines():
        match = re.search(r' (error|fatal) <[^>]*>: (.*)', line)
        if match:
            text = re.sub(r'0x[0-9a-f]+|\d{3,}', 'N', match[2])[:220]
            found[text] = found.get(text, 0) + 1
    return sorted(found.items(), key=lambda item: -item[1])[:80]


def premiumize(signed):
    """A made-up Premiumize sign-in, only to see its page: the account line is kept text, and with the Library switch off nothing asks for its files."""
    place = '%s/userdata/addon_data/%s' % (LOWER, BOOT)
    made = {'premiumize.token': {'access': 'rig'}, 'premiumize-options.json': {'library': False},
            'premiumize-account.json': {'account': '482112345', 'used': 124e8, 'limit': .12, 'until': time.time() + 9e6, 'at': time.time() + 7200}}
    for name, record in made.items():
        if not signed:
            adb('shell', 'rm -f %s/%s' % (place, name), check=False)
            continue
        (HOME / name).write_text(json.dumps(record))
        adb('push', HOME / name, '%s/%s' % (place, name))
        adb('shell', 'chown $(stat -c %u:%g {0}) {0}/{1}'.format(place, name))


NAMES = {'a show': 54 + 200, 'a film': 54 + 640 + 26 + 150}       # across a page 1080 wide: portrait.py's SIDE, CARD and GAP


def names(folder, size):
    """A tap on the name under a Continue Watching picture opens the show's or the film's page and never plays (on Sir's iPhone it went to the row
    instead, 2026-12-29). Two made-up entries fill the row. Noted only, never a reason for a red round: the fault is known and shared with the iPhone."""
    place, now = LOWER + '/userdata/addon_data/plugin.video.kodi.ios.watch', time.time()
    made = {'episode:1396:1:2': {'kind': 'episode', 'tmdb_id': '1396', 'season': '1', 'episode': '2', 'title': 'Two', 'tvshowtitle': 'Rig Show', 'played': now},
            'movie:10378::': {'kind': 'movie', 'tmdb_id': '10378', 'title': 'Rig Film', 'year': '2008', 'played': now - 60}}
    record = json.dumps({'items': {key: dict(entry, art={}, position=300, total=2400) for key, entry in made.items()}})
    (HOME / 'continue.json').write_text(record)
    adb('shell', 'mkdir -p ' + place)
    adb('push', HOME / 'continue.json', place + '/continue.json')
    adb('shell', 'chown -R $(stat -c %u:%g {0}/..) {0}'.format(place))
    out = {}
    for name, across in NAMES.items():
        builtins('Dialog.Close(all,true)', 'ActivateWindow(home)', 'ClearProperty(Portrait.Tab,home)', 'SetProperty(KodiIOS.ContinueStamp,rig%d,home)' % now, 'SetFocus(4001)')
        time.sleep(12)
        asked = {'labels': ['Container(5001).NumItems', 'System.CurrentControlID', 'System.CurrentWindow', 'Container.FolderPath', 'System.ScreenHeight']}
        before = rpc('XBMC.GetInfoLabels', asked)
        shot(folder, 'names-%s-before.png' % name[2:])
        if not on_home() or (before['Container(5001).NumItems'] or '0') == '0':
            out[name] = 'not tried: the row is empty or Home is not on top'
            continue
        # the row's title ends 1548 down the page, its pictures 374 below that; the name follows, above the tab bar
        tap(size, across / 1080, (size[1] - int(before['System.ScreenHeight']) + 1954 * size[0] / 1080) / size[1])
        left = home_within(20, False)
        time.sleep(6)
        after = rpc('XBMC.GetInfoLabels', asked)
        shot(folder, 'names-%s.png' % name[2:])
        where = 'window %s, control %s, %s' % tuple(after[key] for key in asked['labels'][2:0:-1] + asked['labels'][3:4])
        out[name] = ('PLAYS instead' if video() is not None else 'opened its page' if left else 'stayed on Home') + ': ' + where
        rpc('Player.Stop', {'playerid': video()}) if video() is not None else None
    return out


TAP_IGNORED = b'not opened again (already opening) or locked'      # default.py's own words; test_android_rig.py compares them


def home_stays(seconds):
    """Home, and still there 4 s later: between Edit closing and the Live page opening, Home shows for a moment (run 52594877960: 0.9 s), and that is not Home yet."""
    if not home_within(seconds):
        return False
    time.sleep(4)
    return on_home()


def arrow(folder, page, size):
    """The page once more, left with a tap on its own back arrow. The arrow's middle is 108 across and 90 down on pages 1080 wide, below the black strip."""
    builtins('RunScript(%s,%s)' % (BOOT, page))
    if not home_within(40, False):
        return 'did not open again'
    time.sleep(8)      # drawn as well
    drawn = int(rpc('XBMC.GetInfoLabels', {'labels': ['System.ScreenHeight']})['System.ScreenHeight'])
    tap(size, 108 / 1080, (size[1] - drawn + 90 * size[0] / 1080) / size[1])
    left = home_stays(8) if page == 'live_edit' else home_within(20)
    if page == 'live_edit' and not left:
        adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')
        left = home_within(20)
    if left:
        return 'left with its arrow'
    shot(folder, 'arrow-%s.png' % page.replace(',', '-'))
    return 'STILL OPEN after its arrow'


def google_answers():
    """Google sends the browser back to a one-time page inside the app (google_direct.py). The app stands behind the browser then, and Android may have put it
    to sleep. A made-up sign-in: nothing goes to Google."""
    found = re.findall(rb'GOOGLE port (\d+) state (\S+)', adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False))
    if not found:
        return 'STILL no one-time page'
    port, state = (part.decode() for part in found[-1])
    local, page = int(adb('forward', 'tcp:0', 'tcp:' + port)), []

    def browser():
        try:
            with urllib.request.urlopen('http://127.0.0.1:%d/?%s' % (local, urllib.parse.urlencode({'state': state, 'code': 'rig'})), timeout=60) as answer:
                page.append(answer.read())
        except OSError as error:
            page.append(str(error).encode())
    waiting = threading.Thread(target=browser, daemon=True)
    waiting.start()
    waiting.join(15)
    how = 'answered behind the browser'
    if not page:        # Android 16 paused the app after 72 s behind the browser (run 51671567508): a person goes back to it, and then the answer must come
        how = 'answered after going back to the app'
        adb('shell', 'am', 'start', '-n', PACKAGE + '/.Splash', check=False)
        waiting.join(40)
    adb('forward', '--remove', 'tcp:%d' % local, check=False)
    return how if page and b'You are signed in' in page[0] else 'STILL no right answer: %r' % (page[0][-200:] if page else 'timed out')


def keyboard(folder, size):
    """Search Settings is open: tap its field, type on the phone's own keyboard and confirm with Enter; then once more, left with Back (AND-16)."""
    adb('shell', 'settings', 'put', 'secure', 'show_ime_with_hard_keyboard', '1')
    drawn = int(rpc('XBMC.GetInfoLabels', {'labels': ['System.ScreenHeight']})['System.ScreenHeight'])
    field = lambda: tap(size, .5, (size[1] - drawn + 402 * size[0] / 1080) / size[1])               # its middle, below the black strip

    def text(mark):
        """Read inside Kodi: Control.GetLabel looks at the window under a dialog (run 51667015467)."""
        builtins('RunScript(%s,field,9161,%s)' % (PROBE, mark))
        time.sleep(4)
        found = re.findall(rb"FIELD %s says '(.*?)'" % mark.encode(), adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False))
        return found[-1].decode() if found else None
    confirmed, cancelled = said(b'Phone keyboard: confirmed'), said(b'Phone keyboard: cancelled')
    field()
    time.sleep(8)
    shown = b'mInputShown=true' in adb('shell', 'dumpsys', 'input_method')
    for letter in 'cache':      # one at a time: a slow machine lost letters of the whole word (run 52436008984: "ccaa")
        adb('shell', 'input', 'text', letter)
        time.sleep(1)
    time.sleep(3)
    shot(folder, 'keyboard.png')
    adb('shell', 'input', 'keyevent', 'KEYCODE_ENTER')
    time.sleep(5)
    shot(folder, 'keyboard-after.png')
    if said(b'Phone keyboard: confirmed') == confirmed:
        return 'STILL not confirmed'
    words = text('typed')
    if words != 'cache':
        return 'STILL another text in the field: %r' % words
    field()
    time.sleep(6)
    adb('shell', 'input', 'text', 'x')
    for _ in range(2):                                                              # Back puts the keyboard away first, then the question
        if said(b'Phone keyboard: cancelled') == cancelled:
            adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')
            time.sleep(4)
    words = text('left')
    if said(b'Phone keyboard: cancelled') == cancelled or words != 'cache':
        shot(folder, 'keyboard-back.png')
        return 'STILL not left with Back, the field says %r' % words
    return 'typed, and left with Back' + ('' if shown else ', but Android says that no keyboard was up')


def leave(result, page, press, seconds=4):
    """Back, and does the screen show it? Kodi's own answer is not enough: it was on Home, and the closed page stood on the screen for 29 s (run 53116204465)."""
    before = adb('exec-out', 'screencap')
    press()
    time.sleep(seconds)
    if on_home() and adb('exec-out', 'screencap') == before:
        result.setdefault('old_pictures', []).append(page)
        shot(HOME / 'evidence', 'old-picture-%s.png' % page)


def tour(folder, result, size):
    """Every page in PAGES: a picture, its drags, Android's Back; then a sign-in link."""
    for name, commands, seconds in PAGES:
        try:
            no_boxes(result)
            builtins('Dialog.Close(all,true)', *commands)
            if name == 'show':
                result['show_draws'] = watch(folder, 'show', seconds)
            else:
                time.sleep(seconds)
            shot(folder, 'page-%s.png' % name)
            labels = rpc('XBMC.GetInfoLabels', {'labels': ['System.CurrentWindow', 'Window.Property(xmlfile)']})
            result['pages'][name] = labels
            swipe(folder, name, size)
            if not on_home():          # leave with Android's own Back key; never from Home, which leaves the app
                leave(result, name, lambda: adb('shell', 'input', 'keyevent', 'KEYCODE_BACK'))
                labels['home after Back'] = on_home()
                if not labels['home after Back']:
                    shot(folder, 'back-%s.png' % name)
        except Exception as error:
            result['pages'][name] = 'failed: %s' % error
            if not alive():
                raise Died('Kodi died on page %s' % name)
    result['rows_built'] = said(b'script.skinvariables - update_xml')       # once, in the first start (AND-13)
    behind = result['behind'] = {}
    premiumize(True)
    for page in BEHIND:
        no_boxes(result)
        builtins('Dialog.Close(all,true)', 'ActivateWindow(home)', 'RunScript(%s,%s)' % (BOOT, page))
        opened = home_within(40, False)
        time.sleep(8)      # drawn as well
        shot(folder, 'behind-%s.png' % page.replace(',', '-'))
        if not opened:
            behind[page] = 'did not open'
            continue
        adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')
        left = home_stays(8) if page == 'live_edit' else home_within(20)
        behind[page] = 'left with Back' if left else 'STILL OPEN after Back'
        if page == 'live_edit' and not left:       # its arrow goes to the Live page, and so does Back
            adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')
            behind[page] = 'left with Back, by way of Live' if home_within(20) else 'STILL OPEN after two Backs'
        if on_home() and page not in NO_ARROW:
            behind[page] += ', ' + arrow(folder, page, size)
        if not alive():
            raise Died('Kodi died on ' + page)
    premiumize(False)
    ignored = said(TAP_IGNORED)       # three quick taps open one page, and Back leaves it (AND-17)
    builtins('Dialog.Close(all,true)', 'ActivateWindow(home)', *['RunScript(%s,settings_search)' % BOOT] * 3)
    time.sleep(15)
    shot(folder, 'three-taps.png')
    if result['kodi_library'] != 'official':
        behind['keyboard'] = keyboard(folder, size)
    adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')
    time.sleep(4)
    ignored = said(TAP_IGNORED) - ignored
    behind['three taps'] = 'one page' if ignored and on_home() else 'STILL more than one: %d ignored, Home %s' % (ignored, on_home())       # Kodi's log joins equal lines
    builtins('Dialog.Close(all,true)', 'RunScript(%s,export_logs)' % BOOT)      # the log a tester sends must lie where a person can find it
    time.sleep(12)
    shot(folder, 'log-saved.png')
    behind['export_logs'] = 'saved in Download' if b'.log' in adb('shell', "ls '/sdcard/Download/Kodi Logs'", check=False) else 'STILL no log in Download'
    for page in ('check_updates', 'premiumize_cloud_page'):       # says where new versions come from; signed out, the cloud page is the sign-in
        builtins('Dialog.Close(all,true)', 'ActivateWindow(home)', 'RunScript(%s,%s)' % (BOOT, page))
        time.sleep(12)
        shot(folder, 'also-%s.png' % page)
    builtins('RunScript(%s,google)' % PROBE)
    time.sleep(4)
    builtins('Dialog.Close(all,true)', 'RunScript(%s,open_url,url=https://example.com/)' % BOOT)     # a sign-in link opens the browser
    time.sleep(12)
    shot(folder, 'link.png')
    result['link_opened_in'] = front(adb('shell', 'dumpsys', 'activity', 'activities', check=False).decode(errors='replace'))
    time.sleep(60)          # as long as a person needs to sign in
    behind['google sign-in'] = google_answers()
    adb('shell', 'am', 'start', '-n', PACKAGE + '/.Splash', check=False)      # back to the app, as a person returns to it
    time.sleep(10)
    shot(folder, 'returned.png')
    result['failed'] = [n for n, value in result['pages'].items() if isinstance(value, str)] + [n for n, value in behind.items() if 'STILL' in value] + \
        (['rows built %d times' % result['rows_built']] if result['rows_built'] != 1 else [])
    try:
        no_boxes(result)
        result['names'] = names(folder, size)
    except Exception as error:
        result['names'] = 'not tried: %s' % error


class Clips(http.server.SimpleHTTPRequestHandler):
    """The test videos, with the byte ranges a player seeks by (Python's own handler has none)."""
    protocol_version = 'HTTP/1.1'
    asked = []

    def do_GET(self):
        live = re.fullmatch(r'/live/(\w+)-(\d+)-(\d+)(?:\.m3u8|/(\d+)\.ts)', self.path)
        if live:
            return self.live(live[1], int(live[2]), int(live[3]), live[4])
        path = Path(self.translate_path(self.path))
        if self.path.startswith('/ad/'):                    # which pieces of a channel were asked for, and when: an ad ended 50 s early once (run 51667015467)
            self.asked.append((time.strftime('%H:%M:%S', time.gmtime()), self.path[4:], self.headers.get('Range', '')))
        if not path.is_file():
            return self.send_error(404)
        size, wanted = path.stat().st_size, re.fullmatch(r'bytes=(\d+)-(\d*)', self.headers.get('Range', ''))
        first, last = (int(wanted[1]), min(int(wanted[2] or size - 1), size - 1)) if wanted else (0, size - 1)
        if first > last:
            return self.send_error(416)
        self.send_response(206 if wanted else 200)
        for name, value in (('Content-Type', self.guess_type(str(path))), ('Content-Length', last - first + 1), ('Accept-Ranges', 'bytes'),
                            *([('Content-Range', 'bytes %d-%d/%d' % (first, last, size))] if wanted else [])):
            self.send_header(name, str(value))
        self.end_headers()
        with open(path, 'rb') as stream:
            stream.seek(first)
            left = last - first + 1
            while left > 0 and (part := stream.read(min(left, 1 << 18))):
                try:
                    self.wfile.write(part)
                except OSError:                # the player went elsewhere in the file
                    self.close_connection = True
                    return
                left -= len(part)

    def live(self, name, after, hold, number):
        """A live channel of two-second pieces whose data stands still once: from the piece `after` on, for `hold` seconds. Its list goes on meanwhile."""
        state = LIVE.setdefault(name, {'began': time.monotonic(), 'first': None, 'until': None})
        if number is None:
            newest = 6 + int((time.monotonic() - state['began']) / 2)
            text = '#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:2\n#EXT-X-MEDIA-SEQUENCE:%d\n' % (newest - 5)
            data = (text + ''.join('#EXTINF:2.0,\n%s-%d-%d/%d.ts\n' % (name, after, hold, n) for n in range(newest - 5, newest + 1))).encode()
        else:
            number = int(number)
            if state['first'] is None:
                state['first'] = number
            if number >= state['first'] + after:
                state['until'] = state['until'] or time.monotonic() + hold
                time.sleep(max(0, state['until'] - time.monotonic()))
            path = Path(self.directory) / 'ad' / ('feed%03d.ts' % number)
            if not path.is_file():
                return self.send_error(404)
            data = path.read_bytes()
        self.send_response(200)
        self.send_header('Content-Type', 'application/vnd.apple.mpegurl' if number is None else 'video/mp2t')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        try:
            self.wfile.write(data)
        except OSError:
            self.close_connection = True

    def log_message(self, *_):
        pass


LIVE = {}
FILM = {'action': 'own_play', 'type': 'movie', 'title': 'Big Buck Bunny', 'year': '2008', 'tmdb': '10378', 'imdb': 'tt1254207'}      # a free, open film
FOUND = {'provider': 'local', 'site': 'fixture', 'torrent_hash': 'b' * 40, 'magnet': 'magnet:?xt=urn:btih:' + 'b' * 40, 'quality': '1080p', 'size': 1 << 30,
         'seeders': 30, 'name': 'Big.Buck.Bunny.2008.1080p.WEB-DL.mkv', '_id': 'rig'}


EPISODE = {'action': 'own_play', 'type': 'episode', 'title': 'Breaking Bad', 'year': '2008', 'tmdb': '1396', 'imdb': 'tt0903747', 'season': '1', 'episode': '1'}      # only its name: what plays is the rig's own test video
EPISODES = 6      # of its first season: the first is tapped on the card, the others take the quality that was kept
# The rig's one source, for the film and for each episode (hash: the episode's number forty times). Written into the app, so it stands alone.
SEARCH_ALL = """
def search_all(request, *_, **__):      # the rig's one source
    row, number = dict(%r), str(request.get('episode') or '')
    if number:
        row.update(torrent_hash=number * 40, magnet='magnet:?xt=urn:btih:' + number * 40, name='Breaking.Bad.S01E%%02d.1080p.WEB-DL.mkv' %% int(number), _id='rig-' + number)
    return 'ok', [row], {'fixture': 'ok'}
""" % FOUND


def episode_name(number):
    return 'episode %d, %s' % (number, 'tapped' if number == 1 else 'its quality kept')


class AllDebrid(http.server.BaseHTTPRequestHandler):
    """A pretend AllDebrid: it holds one film, and that film is the rig's own test video. No account, no real service, no torrent."""
    asked, video, entered = [], '', False      # entered: the person typed the code on the service's page

    def answer(self):
        path = urllib.parse.urlsplit(self.path).path
        sent = self.rfile.read(int(self.headers.get('Content-Length') or 0)).decode()
        self.asked.append(path)
        number = lambda info_hash: int(info_hash[0]) if info_hash[:1].isdigit() else 9      # the episode, or 9 for the film
        given = urllib.parse.parse_qs(sent + '&' + urllib.parse.urlsplit(self.path).query)
        about = re.search(r'\d$', (given.get('id') or given.get('id[]') or given.get('link') or ['9'])[0])
        about = int(about[0]) if about else 9
        name = FOUND['name'] if about == 9 else 'Breaking.Bad.S01E%02d.1080p.WEB-DL.mkv' % about
        data = {
            '/v4/magnet/upload': {'magnets': [{'id': number(h), 'hash': h, 'ready': True} for h in given.get('magnets[]', [])]},
            '/v4.1/magnet/status': {'magnets': {'id': about, 'statusCode': 4, 'status': 'Ready', 'size': 1 << 30, 'downloaded': 1 << 30}},
            '/v4/magnet/files': {'magnets': [{'id': about, 'files': [{'n': name, 's': 1 << 30, 'l': 'https://alldebrid.invalid/f/rig%d' % about}]}]},
            '/v4/link/unlock': {'link': self.video, 'filename': name, 'filesize': 1 << 30},
            '/v4.1/pin/get': {'pin': 'RIG1', 'check': 'rig', 'user_url': 'https://alldebrid.com/pin/?pin=RIG1', 'expires_in': 600},
            '/v4/pin/check': {'activated': self.entered, **({'apikey': 'rig'} if self.entered else {})},
            '/v4/user': {'user': {'username': 'rig', 'isPremium': True, 'premiumUntil': int(time.time()) + 30 * 86400}},
        }.get(path)
        body = json.dumps({'status': 'success', 'data': data} if data else {'status': 'error', 'error': {'code': 'RIG', 'message': 'not in the rig'}}).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = answer

    def log_message(self, *_):
        pass


def add_text(path, text):
    """Add text to a file of the app on the emulator (made if missing), with the owner of its folder."""
    note = HOME / 'add.txt'
    note.write_text(text)
    adb('push', note, '/data/local/tmp/add.txt')
    adb('shell', 'cat /data/local/tmp/add.txt >> {0} && chown $(stat -c %u:%g $(dirname {0})) {0} && chmod 660 {0}'.format(path))


CARD_LINE = re.compile(rb'^\S+ (\d\d):(\d\d):(\d\d\.\d+) .*?(?:Window (Init|Deinit) \([^)]*(IOSStreamQuality|VideoFullScreen)\.xml\)|(quality sheet answer=)|(its window went away by itself)|'
                       rb'Kodi iOS own: (rank fit)|(open summary: ))', re.M)
BARE = .1      # s without the card that count: one pass of a slow screen is no gap


def card_moments(log, kept=False):
    """Kodi's detailed log of one film opened from the quality card -> when, in seconds after the tap, the card was not there although the film was not either.
    The card is meant to stay until the picture (busy_hold.sheet_holds). `bare`: [from, how long]. None when the log has no tap, no card or no film.
    kept: nobody taps, the quality was kept: counted from the card's first look."""
    tap = film = first = None
    since, bare, itself, seen = None, [], 0, False
    for found in CARD_LINE.finditer(log):
        at = int(found[1]) * 3600 + int(found[2]) * 60 + float(found[3])
        if tap is not None and at < tap:
            at += 86400
        if found[6]:
            tap = at if tap is None else tap
        elif found[7]:
            itself += 1
        elif found[9]:
            first = at if first is None else first
        elif found[5] == b'IOSStreamQuality':
            seen = True
            tap = at if kept and tap is None else tap
            if found[4] == b'Init' and since is not None and tap is not None and film is None:
                bare.append((max(since, tap), at))
            since = None if found[4] == b'Init' else at
        elif found[5] and found[4] == b'Init' and tap is not None and film is None:
            film = at
            if since is not None:
                bare.append((max(since, tap), at))
    if None in (tap, film) or not seen:
        return None
    return {'film': round(film - tap, 2), 'first picture said': None if first is None else round(first - tap, 2), 'went away by itself': itself,
            'bare': [[round(one - tap, 2), round(two - one, 2)] for one, two in bare if two - one >= BARE]}


def green_box(raw):
    """The middle of the card's best box, in pixels of the screen: its frame is the only green thing in the lower half. None without one."""
    width, height = struct.unpack('<II', raw[:8])
    pixels = raw[len(raw) - width * height * 4:]
    found = [(x, y) for y in range(height // 2, height, 4) for x in range(0, width, 2)
             for red, green, blue in (pixels[(y * width + x) * 4:(y * width + x) * 4 + 3],) if green > 150 and red < 90 and blue < 130]
    if len(found) < 50:
        return None
    return [round((min(one[at] for one in found) + max(one[at] for one in found)) / 2) for at in (0, 1)]


def card_films(folder, result, ask, times, episode=None):
    """The same film opened from the card again and again, with a finger on the box; the last time from a saved place. Nothing looks at the phone while it opens: a picture
    takes the slow machine too long, and the log has it all. Then episodes one after the other (episode: how one is asked for): the first tapped, the others with the quality
    kept for the season and the search the app itself made while the one before played, so that all is found at once and nobody taps."""
    out, say = {}, result.setdefault('card_say', [])
    runs = [('film %d' % number, ask) for number in range(1, times + 1)] + [(episode_name(number), episode(number)) for number in range(1, EPISODES + 1) if episode]
    whole = lambda: adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False)
    detailed(True)
    try:
        for number, (name, asked) in enumerate(runs, 1):
            before, kept = len(whole()), name.endswith('kept')
            builtins(asked)
            resumed = number == times > 1

            def card_is_there():
                if resumed and true_in_kodi('Window.IsVisible(contextmenu)'):       # Kodi's own question: Resume from ..., its first row
                    rpc('Input.Select')
                return b'IOSStreamQuality.xml)' in whole()[before:] and b'Kodi iOS own: rank fit' in whole()[before:]
            if not within(90, card_is_there, 2):
                out[name] = 'the test: no card came'
                shot(folder, 'card-%d-none.png' % number)
            else:
                time.sleep(20 if kept else 4)      # the next one is made ready meanwhile
                if number == 1:
                    shot(folder, 'card-1.png')
                box = None if kept else green_box(adb('exec-out', 'screencap'))
                if box:
                    time.sleep(1)
                    adb('shell', 'input', 'tap', *box)
                    time.sleep(20)
                touched = kept or b'quality sheet answer=' in whole()[before:]
                plays = within(60, lambda: video() is not None and seconds_in(video()) > 1, 2)
                moments = card_moments(whole()[before:], kept) if plays else None
                places = [int(one) for one in re.findall(rb'continue: recorded resume=(\d+)s', whole()[before:])]
                say.append({**(moments or {}), 'touched at': box, 'from': places[-1:], 'then at': seconds_in(video()) if plays else None})
                if not touched:
                    out[name] = 'the test: the finger did not reach the box'
                elif kept and not all(words in whole()[before:] for words in (b'quality kept for the season', b'find: used the saved search')):
                    out[name] = 'the test: no kept quality or no saved search'
                elif not plays:
                    out[name] = 'STILL no film'
                elif not moments:
                    out[name] = 'the test: the log has no tap, no card or no film'
                else:
                    gaps = ', '.join('%.2f s from %.2f s on' % (long, start) for start, long in moments['bare'])
                    out[name] = not moments['bare'] and not moments['went away by itself'] or 'STILL no card for %s; it went away by itself %d times' % (gaps or '0 s', moments['went away by itself'])
                if resumed:
                    out['the last one begins at its saved place'] = bool(plays and places and places[-1] >= 60 and say[-1]['then at'] >= places[-1]) or 'STILL not: %s' % say[-1]
            if video() is not None:
                if number == times - 1:         # a saved place counts from a minute on (own_pipeline.resume_offset)
                    rpc('Player.Seek', {'playerid': video(), 'value': {'time': {'hours': 0, 'minutes': 1, 'seconds': 20, 'milliseconds': 0}}})
                    time.sleep(20)
                rpc('Player.Stop', {'playerid': video()})
            time.sleep(6)
            builtins('Dialog.Close(all,true)', 'ActivateWindow(home)')
            time.sleep(6)
        real = sorted({site.decode() for site in re.findall(rb'own: find site=(\S+)', whole())} - {'fixture'})
        out['no real site is asked'] = not real or 'the test: %d were asked' % len(real)
    finally:
        detailed(False)
    return out


def debrid(folder, result, port, films=0):
    """Stream on a film, as its page asks for it. First without any service: no P2P, and with the hosted sites switched off nothing may start. Then with the pretend
    AllDebrid, signed in with a code as a person does: the app's own quality card, unlock and player. Only the list of sources and the service's address are the rig's."""
    ask = 'PlayMedia(plugin://plugin.video.kodi.ios.watch/?%s)' % urllib.parse.urlencode(FILM, quote_via=urllib.parse.quote)
    out = result['debrid'] = {}
    add_text(LOWER + '/userdata/hosted_sources.off', 'rig\n')      # the rig asks no hosted site
    ended = said(b'play result=')
    builtins(ask)
    time.sleep(12)
    shot(folder, 'debrid-signed-out.png')
    out['nothing_plays_signed_out'] = said(b'play result=') > ended and video() is None
    builtins('Dialog.Close(all,true)')
    time.sleep(3)
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), AllDebrid)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    AllDebrid.video = 'http://10.0.2.2:%d/%s' % (port, 'more/bars.mp4' if films else 'h264.mp4')      # a saved place needs the longer one (180 s)
    library = '/data/data/%s/cache/apk/assets/addons/%s/resources/lib/' % (PACKAGE, BOOT)      # the bundled add-ons run from Kodi's unpacked APK
    add_text(library + 'alldebrid.py', "\nAPI = 'http://10.0.2.2:%d'       # the rig's pretend service\n" % server.server_port)
    add_text(library + 'independent_sites.py', SEARCH_ALL)
    # While an episode plays, the app's service makes the next one ready. It loaded the real search and the real service's address before these lines: without this it asked every real site (run 53134794359).
    add_text(library + 'next_ahead.py', SEARCH_ALL + "import alldebrid\nimport independent_sites\nalldebrid.API = 'http://10.0.2.2:%d'\nindependent_sites.search_all = search_all\n" % server.server_port)
    builtins('RunScript(%s,debrid_signin_page)' % BOOT)
    time.sleep(12)
    shot(folder, 'debrid-code.png')
    AllDebrid.entered = True
    time.sleep(12)
    shot(folder, 'debrid-signed-in.png')
    saved = adb('shell', 'cat %s/userdata/addon_data/%s/alldebrid.token' % (LOWER, BOOT), check=False)
    out['sign_in_saved'] = saved.strip() == b'rig'
    if not out['sign_in_saved']:
        raise RuntimeError('the sign-in was not saved: asked %s' % sorted(set(AllDebrid.asked)))
    if films:
        try:
            episode = lambda number: 'PlayMedia(plugin://plugin.video.kodi.ios.watch/?%s)' % urllib.parse.urlencode({**EPISODE, 'episode': str(number)}, quote_via=urllib.parse.quote)
            return card_films(folder, result, ask[:-1] + '&choose=1)', films, episode)      # choose: the card comes although a quality was chosen before
        finally:
            server.shutdown()
            server.server_close()
    builtins(ask)
    out['card_draws'] = watch(folder, 'debrid-ask', 15)
    shot(folder, 'debrid-card.png')
    if video() is None:
        builtins('SetFocus(9802)')          # the 1080p box of the quality card (stream_quality.py)
        time.sleep(1)
        rpc('Input.Select')
        out['open_draws'] = watch(folder, 'debrid-open', 12)
    try:
        out['play'] = played(folder, 'debrid', 60)
    finally:
        out['service_was_asked'] = sorted(set(AllDebrid.asked))
        server.shutdown()
        server.server_close()


class Roku(http.server.BaseHTTPRequestHandler):
    """A pretend Roku with the free Media Assistant channel: says its name, and keeps what it is asked to play. The emulator sees this computer
    as 10.0.2.2, an address on its own Wi-Fi, so Play on TV's search finds it. It shows that Kodi finds and asks a TV, not that a real one plays."""
    asked = []

    def do_GET(self):
        body = {'/query/device-info': b'<device-info><user-device-name>Rig TV</user-device-name></device-info>',
                '/query/media-player': b'<player error="false" state="%s"><plugin id="782875"/></player>' % (b'play' if self.asked else b'close')}.get(self.path, b'')
        self.send_response(200 if body else 404)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        self.asked.append(self.path)
        self.send_response(200)
        self.send_header('Content-Length', '0')
        self.end_headers()

    def log_message(self, *_):
        pass


def play_on_tv(folder, size, port):
    """Play on TV with a finger: the sheet lists the pretend Roku, a tap on it hands over the video's address, and the phone stops playing."""
    tv = http.server.ThreadingHTTPServer(('127.0.0.1', 8060), Roku)
    threading.Thread(target=tv.serve_forever, daemon=True).start()
    link = 'http://10.0.2.2:%d/h264.mp4' % port
    try:
        builtins('PlayMedia(%s)' % link)

        def running():
            if seconds_in(video()) < 3:
                raise RuntimeError('not yet')
        wait(running, 60, 'the video for the TV')
        time.sleep(8)                      # the turn
        shot(folder, 'tv-controls-before.png')
        opened = said(b'Kodi iOS Play on TV: opened')
        builtins('RunScript(%s,cast)' % BOOT)
        ended = time.monotonic() + 40
        while said(b'Kodi iOS Play on TV: opened') == opened and time.monotonic() < ended:     # 7 s on Android 12, run 51519026460
            time.sleep(1)
        time.sleep(1)
        shot(folder, 'tv-searching.png')
        ended = time.monotonic() + 45
        while not said(b'Kodi iOS Play on TV: search 2') and time.monotonic() < ended:       # it looks twice, and stops as soon as it has found one
            if said(b'Kodi iOS Play on TV: search 1') > said(b'Kodi iOS Play on TV: search 1 found 0'):
                break
            time.sleep(1)
        time.sleep(2)
        shot(folder, 'tv-sheet.png')
        tap(size[::-1], .5, .582)          # the second row, below This phone
        ended = time.monotonic() + 30      # the phone stops only after the TV said twice that it plays
        while time.monotonic() < ended and not (Roku.asked and video() is None):
            time.sleep(1)
        shot(folder, 'tv-sent.png')
        out = {'asked': list(Roku.asked), 'phone_stopped': video() is None}
        if not any(urllib.parse.parse_qs(urllib.parse.urlsplit(path).query).get('u') == [link] for path in Roku.asked):
            raise RuntimeError('the TV was not given the video: %s' % out)
        if not out['phone_stopped']:
            raise RuntimeError('the phone plays on beside the TV: %s' % out)
        return out
    finally:
        tv.shutdown()
        tv.server_close()


def look():
    """The middle of the screen's lower half, as it is: (its bytes, whether it is black). The clock ran on while ABC News Live was black (AND-9)."""
    raw = adb('exec-out', 'screencap')
    width, height = struct.unpack('<II', raw[:8])
    pixels = raw[len(raw) - width * height * 4:]
    part = b''.join(pixels[(y * width + width // 4) * 4:(y * width + width * 3 // 4) * 4] for y in range(height // 2, height * 3 // 4, 8))
    return part, max(max(part[colour::4]) for colour in (0, 1, 2)) < 24


def lit(raw, floor=24):
    """The part of the screen that is not black: left, top, right, bottom as parts of it, or None. A line counts when a tenth of it is lit, so
    a page's arrow or a few letters are not a picture."""
    width, height = struct.unpack('<II', raw[:8])
    pixels = raw[len(raw) - width * height * 4:]

    def on(line):
        bright = [max(line[at:at + 3]) >= floor for at in range(0, len(line), 4)]
        return sum(bright) * 10 >= len(bright)
    rows = [y for y in range(0, height, 4) if on(pixels[y * width * 4:(y + 1) * width * 4][:width * 4 // 16 * 16])]
    if not rows:
        return None
    columns = [x for x in range(0, width, 4) if on(b''.join(pixels[(y * width + x) * 4:(y * width + x) * 4 + 4] for y in range(rows[0], rows[-1] + 1, 8)))]
    return [round(v, 3) for v in (columns[0] / width, rows[0] / height, (columns[-1] + 4) / width, (rows[-1] + 4) / height)] if columns else None


def watch(folder, name, seconds):
    """What a person sees after a tap: the screen again and again. Seconds until something is drawn, and a picture of each change (AND-13)."""
    began, seen, last = time.monotonic(), [], None
    while time.monotonic() - began < seconds:
        at, box = round(time.monotonic() - began, 1), lit(adb('exec-out', 'screencap'))
        if box != last and len(seen) < 12:
            shot(folder, '%s-%04.1f.png' % (name, at))
            seen.append([at, box])
        last = box
        time.sleep(.5)
    return seen


def filling(folder, stop):
    """A 16:9 file with black bars inside it, as many films come (AND-14): how much of the screen the picture takes, as it is and with Kodi's own zoom."""
    out = {}
    builtins('PlayMedia(http://127.0.0.1:8099/more/bars.mp4)')
    try:
        played(folder, 'bars', 60)
        for mode in ('normal', 'zoom', 'normal'):
            rpc('Player.SetViewMode', {'viewmode': mode})
            time.sleep(5)
            shot(folder, 'fill-%s.png' % mode)
            left, top, right, bottom = lit(adb('exec-out', 'screencap'))
            out.setdefault(mode, []).append({'width': round(right - left, 2), 'height': round(bottom - top, 2)})
    finally:
        stop()
    return out


def detailed(on):
    """Kodi's detailed log."""
    rpc('Settings.SetSettingValue', {'setting': 'debug.showloginfo', 'value': on})


def skip_in_ad(folder, stop):
    """A skip after an ad that brought its own clock. Kodi does the same by itself when the sound runs dry (AND-19): the channel must play on, not
    race to its end."""
    builtins('PlayMedia(http://127.0.0.1:8099/ad/channel.m3u8)')
    try:
        played(folder, 'ad-skip', 60)       # sixteen seconds or more: the ad began after ten
        rpc('Player.Seek', {'playerid': video(), 'value': {'seconds': -5}})
        time.sleep(10)
        if video() is None:
            return 'STILL ends the channel'
        first = seconds_in(video())
        time.sleep(6)
        shot(folder, 'ad-skip.png')
        if video() is None:
            return 'STILL ends the channel'
        return True if seconds_in(video()) - first > 2 else 'STILL stands still'
    finally:
        stop()


def touch_screen(listing):
    """The first display's touch screen in what `getevent -pl` says: its file, and the largest X and Y."""
    for part in listing.split('add device')[1:]:
        file, name = re.search(r'/dev/input/event\d+', part), re.search(r'name:\s+"([^"]*)"', part)
        sides = [re.search(r'%s\s.*?max (\d+)' % side, part) for side in ('ABS_MT_POSITION_X', 'ABS_MT_POSITION_Y')]
        if file and all(sides) and (not name or not re.search(r'multi_touch_([2-9]|1\d)$', name[1])):
            return file[0], int(sides[0][1]), int(sides[1][1])
    raise RuntimeError('no touch screen found')


def pinch_script(screen, first, second, steps=6):
    """Two fingers as Android's kernel reports them. first and second: where each starts and ends on the phone's long side, 0 to 1."""
    file, width, height = screen
    lines, send = [], lambda *event: lines.append('sendevent %s %d %d %d' % (file, *event))
    for step in range(steps + 1):
        for slot, (start, end) in enumerate((first, second)):
            if step and start == end:
                continue
            send(3, 47, slot)
            if not step:
                send(3, 57, 700 + slot)
                send(3, 53, width // 2)
                send(3, 58, 80)
            send(3, 54, round(height * (start + (end - start) * step / steps)))
        if not step:
            send(1, 330, 1)
        send(0, 0, 0)
    for slot in (1, 0):
        send(3, 47, slot)
        send(3, 57, -1)
        if not slot:
            send(1, 330, 0)
        send(0, 0, 0)
    return '; '.join(lines)


def pinching(folder, stop):
    """Two fingers apart fill the screen, together show the whole video again; the choice stays for the next video (DEC-AND-011). Returns {what: True or what went wrong}."""
    out, screen = {}, touch_screen(adb('shell', 'getevent', '-pl').decode(errors='replace'))
    apart, together = ((.44, .22), (.56, .78)), ((.22, .44), (.78, .56))
    mode = lambda: rpc('Player.GetViewMode')['viewmode'] if video() is not None else 'the video is closed'

    in_front = lambda: rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow']

    def pinch(what, fingers, wanted):
        adb('shell', pinch_script(screen, *fingers))
        time.sleep(4)
        found, window = mode(), in_front()
        out[what] = found == wanted or 'STILL ' + found
        if window['id'] not in (12005, 12901):      # the video, or its controls on top: a touch taken for something else opens another page
            out[what] = 'STILL not the video in front: %(label)s %(id)s' % window
    try:
        builtins('PlayMedia(http://127.0.0.1:8099/more/bars.mp4)')
        played(folder, 'pinch', 60)
        pinch('apart fills', apart, 'zoom')
        shot(folder, 'pinch-apart.png')
        left, top, right, bottom = lit(adb('exec-out', 'screencap'))
        out['picture'] = right - left > .9 and bottom - top > .9 or 'STILL small: %.2f x %.2f' % (right - left, bottom - top)
        saved = adb('shell', 'cat', LOWER + '/userdata/guisettings.xml', check=False)
        out['on disk'] = b'<viewmode>1</viewmode>' in saved or 'STILL not saved'
        stop()
        builtins('PlayMedia(http://127.0.0.1:8099/h264.mp4)')
        played(folder, 'pinch-next', 60)
        out['next video'] = mode() == 'zoom' or 'STILL ' + mode()
        pinch('together shows all', together, 'normal')
        rpc('Player.Seek', {'playerid': video(), 'value': {'percentage': 0}})      # a slow emulator needs most of the clip's 90 s for what follows
        builtins('ActivateWindow(videoosd)')
        time.sleep(1.5)         # they hide by themselves after some seconds: a picture of them first, and they must still be there as the fingers land
        shot(folder, 'pinch-controls.png')
        for _ in range(4):      # opening them again while they are up, or just hiding, does not start their time anew (run 51689092343, Android 12)
            builtins('Dialog.Close(videoosd,true)')
            time.sleep(1)
            builtins('ActivateWindow(videoosd)')
            time.sleep(.7)
            before = in_front()
            if before['id'] == 12901:
                break
        pinch('with the controls', apart, 'zoom')
        if before['id'] != 12901:
            out['with the controls'] = 'STILL not tested: %(label)s %(id)s was in front' % before
        shot(folder, 'pinch-controls-after.png')
        builtins('Dialog.Close(videoosd,true)')
        time.sleep(1)
        pinch('one finger still, together', ((.3, .3), (.8, .45)), 'normal')      # a quick one looks like a two-finger swipe, which means Back
        pinch('one finger still, apart', ((.3, .3), (.45, .8)), 'zoom')
        pinch('at the end', together, 'normal')
    finally:
        stop()
    return out


def seconds_in(player):
    at = rpc('Player.GetProperties', {'playerid': player, 'properties': ['time']})['time']
    return at['hours'] * 3600 + at['minutes'] * 60 + at['seconds'] + at['milliseconds'] / 1000


def video():
    return next((p['playerid'] for p in rpc('Player.GetActivePlayers') if p['type'] == 'video'), None)


ABOUT = ['VideoPlayer.Title', 'VideoPlayer.VideoCodec', 'VideoPlayer.AudioCodec', 'Player.Process(videodecoder)', 'Player.Process(videohwdecoder)',
         'Player.Process(videowidth)', 'Player.Process(videoheight)', 'Player.Process(videofps)', 'System.CurrentWindow']


def played(folder, name, seconds, seek=None, began=None):
    """Wait for a video, then ask twice where it is: a picture alone could be a frozen first frame. Raises when it does not start or does not move.
    began: when it was asked for, if that was earlier."""
    began = began or time.monotonic()

    def moving():
        if not alive():
            raise Died('Kodi died opening ' + name)
        player = video()
        if player is None or seconds_in(player) <= 0:
            raise RuntimeError('no picture yet')
        return player
    player = wait(moving, seconds, name)
    out = {'opened_seconds': round(time.monotonic() - began, 1)}
    time.sleep(4)
    width, height = shot(folder, 'play-%s-1.png' % name)
    while width < height and time.monotonic() - began < 30:       # the turn follows the first picture; an emulator can take ten seconds
        time.sleep(2)
        width, height = shot(folder, 'play-%s-1.png' % name)
    out['sideways'] = width > height
    if out['sideways']:
        out['sideways_seconds'] = round(time.monotonic() - began, 1)
    before = look()
    first, asked = seconds_in(player), time.monotonic()
    time.sleep(10)
    out['speed'] = round((seconds_in(player) - first) / (time.monotonic() - asked), 2)      # 1 = plays in real time
    shot(folder, 'play-%s-2.png' % name)
    out.update((k, v) for k, v in rpc('XBMC.GetInfoLabels', {'labels': ABOUT}).items() if v)
    if out['speed'] < .5:
        raise RuntimeError('opened, but does not play on: %s' % out)
    if out.get('Player.Process(videowidth)', '0') == '0':       # sound alone moves the clock: ABC News Live passed with a black screen (run 51502330512)
        raise RuntimeError('plays sound without a picture: %s' % out)
    after = look()
    if before[1] and after[1]:
        raise RuntimeError('the clock runs, the screen is black: %s' % out)
    out['picture_moves'] = before[0] != after[0]
    if seek:
        rpc('Player.Seek', {'playerid': player, 'value': {'time': {'hours': 0, 'minutes': seek // 60, 'seconds': seek % 60, 'milliseconds': 0}}})
        time.sleep(8)
        out['seek'] = {'to': seek, 'then_at': round(seconds_in(player), 1)}
        shot(folder, 'play-%s-seek.png' % name)
        if not seek - 3 <= out['seek']['then_at'] <= seek + 15:
            raise RuntimeError('the seek did not land: %s' % out)
    return out


def tap(size, x, y):
    adb('shell', 'input', 'tap', *(str(round(part * side)) for part, side in zip((x, y), size)))


def said(words):
    """How often Kodi's log has these words (or this pattern) by now."""
    text = adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False)
    return text.count(words) if isinstance(words, bytes) else len(words.findall(text))


LOGVIDEO, LOGAVTIMING, TURNS_MINUTES = 1 << 15, 1 << 18, int(os.environ.get('TURNS_MINUTES') or 14)      # the first two: Kodi's xbmc/commons/ilog.h
BUILT, HEARD = b'Kodi iOS live: page built', b': playlist read in'
APART = b'large audio sync error'


def tap_channel(size, card, taps):
    """The app writes a line about a second after a tap that reached it (HEARD); only without one is the channel tapped again. The first touch after a
    video can go to Android's buttons instead (Android 11, runs 51481708471 and 51486743403). Whether the list was still on screen, asked before, was no
    sign: it stays until the channel opens, and taps that had worked were counted as lost. Returns when the tap that worked was made."""
    before = said(HEARD)
    for number in (1, 2, 3):
        taps.append(number)
        asked = time.monotonic()
        tap(size, *card)
        while time.monotonic() < asked + 8:
            time.sleep(.5)
            if said(HEARD) > before:
                return asked
    raise RuntimeError('three taps did not open the channel')


# Free channels the app offers without any account, opened by a finger's tap: how to reach the list, seconds for its logos once it is built, where its
# first two channels are.
CHANNELS = {
    'live': (lambda size: builtins('RunScript(%s,live)' % BOOT), 12, [(.25, .61), (.70, .90)]),      # once a channel was watched, Continue watching stands above the list
    'sports': (lambda size: tap(size, .30, .459), 12, [(.26, .33), (.71, .33)]),        # from the Sports page: its Live channels row
}


def heard(words, seconds=10):
    """Does an announcement still reach a client that listens? Kodi has one thread for them, and a video's turn hangs on it too."""
    with socket.create_connection(('127.0.0.1', 9090), timeout=5) as link:
        link.settimeout(1)
        time.sleep(.5)
        rpc('JSONRPC.NotifyAll', {'sender': 'rig', 'message': words})
        text, end = b'', time.monotonic() + seconds
        while time.monotonic() < end:
            try:
                part = link.recv(65536)
            except TimeoutError:
                continue
            if not part:
                break
            text += part
            if ('Other.' + words).encode() in text:
                return True
    return False


def knocks(seconds=10):
    """Connections that open and close at once, while announcements go out: the rig's own quick questions did this and stopped Kodi's announcement
    thread (run 51542281064, AND-6). A desktop Kodi 20.5 crashed within 35 of them. Not faster than this: at 500 a second they pile up in the emulator,
    and Kodi dies of having more than 1024 open, which is not what this looks for (run 51547072118)."""
    end, made = time.monotonic() + seconds, []

    def knock():
        while time.monotonic() < end:
            try:
                socket.create_connection(('127.0.0.1', 9090), timeout=5).close()
                made.append(1)
            except OSError:
                pass
            time.sleep(.05)

    def shout():
        while time.monotonic() < end:
            try:
                rpc('JSONRPC.NotifyAll', {'sender': 'rig', 'message': 'knock'})
            except (OSError, RuntimeError):
                pass
            time.sleep(.05)
    threads = [threading.Thread(target=work) for work in (knock, knock, shout, shout)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    time.sleep(2)
    if not alive():
        raise Died('Kodi died under %d quick connections' % len(made))
    return {'connections': len(made), 'still_announces': heard('knocked')}


KEPT, LOADED, SIDEWAYS_FONTS = b"The skin's reload waits", b'load skin from', b"1080i/Font.xml'"


# Kodi's lines when the decoder does not answer. Which one comes depends on what Kodi was asking at that moment: run 52616318600 had 2,000 of the other two and none of the first.
DECODER = re.compile(rb'AndroidMediaCodec:+(?:GetPicture dequeue|GetOutputPicture dequeueOutputBuffer failed|AddData: getInputBuffer failed)')


def reload_in_video(stop):
    """The app builds its menus and then reloads the skin. During a video that took the sideways fonts and top menu for good (AND-5)."""
    kept, loaded = said(KEPT), said(LOADED)
    builtins('ReloadSkin()')
    time.sleep(6)
    out = {'kept': said(KEPT) > kept, 'video_left_alone': said(LOADED) == loaded and video() is not None}
    stop()
    end = time.monotonic() + 20
    while said(LOADED) == loaded and time.monotonic() < end:
        time.sleep(2)
    out['reloaded_after'] = said(LOADED) > loaded
    return out


def live_hiccup(folder, stop):
    """A live channel whose data stands still for some seconds, as over a weak connection: the picture must come back (AND-9). Early, while the screen
    turns, and later. The answer is the seconds from the data's return to a moving picture."""
    out = {}
    rpc('Settings.SetSettingValue', {'setting': 'debug.showloginfo', 'value': True})      # its writing is at the top; look() reads the lower half
    try:
        for name, after, hold in (('early', 3, 8), ('early2', 2, 6), ('later', 6, 10), ('long', 5, 16)):
            LIVE.pop(name, None)
            builtins('PlayMedia(http://127.0.0.1:8099/live/%s-%d-%d.m3u8)' % (name, after, hold))
            end = time.monotonic() + 60
            while time.monotonic() < end and not LIVE.get(name, {}).get('until'):
                time.sleep(.5)
            until = LIVE.get(name, {}).get('until')
            if not until:
                out[name] = 'the data never stood still: nothing tested'
                stop()
                continue
            time.sleep(max(0, until - time.monotonic()))
            last, out[name] = look(), 'no picture'
            while time.monotonic() < until + 40:
                time.sleep(1.5)
                now = look()
                if not now[1] and now[0] != last[0] and video() is not None:
                    out[name] = round(time.monotonic() - until, 1)
                    break
                last = now
            shot(folder, 'hiccup-%s.png' % name)
            time.sleep(3)
            stop()
            if not alive():
                raise Died('Kodi died after a live channel stood still')
    finally:
        rpc('Settings.SetSettingValue', {'setting': 'debug.showloginfo', 'value': False})
    return out


def window_put_right():
    """A paused video brings no new picture, like a decoder that is stuck. The screen's size is changed under it: Android gives the video's window a wrong
    size, and Kodi has to notice by itself (AND-9). The answer: the window's sizes before, after the change, and whether it is right again."""
    window = lambda: tuple(int(n) for n in re.findall(rb'XBMCVideoView: Changed, format:-?\d+, width:(\d+), height:(\d+)', adb('logcat', '-d', check=False))[-1])
    adb('logcat', '-G', '16M', check=False)     # Android 11 keeps a few seconds only, and the window's lines were gone (run 51638858814)
    builtins('PlayMedia(http://127.0.0.1:8099/h264.mp4)')

    def running():
        if video() is None or seconds_in(video()) < 1:
            raise RuntimeError('not yet')
    wait(running, 60, 'the video whose window is looked at')
    time.sleep(6)
    rpc('Player.PlayPause', {'playerid': video(), 'play': False})
    time.sleep(2)
    noted, out = said(b'Video window put right'), {'before': window()}
    width, height = (int(n) for n in re.findall(rb'(\d+)x(\d+)', adb('shell', 'wm', 'size'))[-1])
    try:
        adb('shell', 'wm', 'size', '%dx%d' % (width, height - 300))
        time.sleep(6)
        out['after'], out['kodi_put_it_right'] = window(), said(b'Video window put right') > noted
        # the phone lies on its side: the picture keeps its height and its shape, on a shorter screen as well
        out['right'] = abs(out['after'][0] / out['after'][1] - 16 / 9) < .02 if out['after'][1] else False
    finally:
        adb('shell', 'wm', 'size', 'reset')
        time.sleep(4)
        rpc('Player.Stop', {'playerid': video()}) if video() is not None else None
        time.sleep(4)
    return out


def labels_during_reload():
    """Pages are loaded again while a script reads a label from one of them (AND-10): Kodi must live on. Answers what the script saw."""
    builtins('RunScript(%s,labels)' % PROBE)

    def finished():
        if not alive():
            raise Died('Kodi died while a label was read')
        found = re.findall(rb'LABELS done: read (\d+), not there (\d+), right after a reload (\d+)', adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False))
        if not found:
            raise RuntimeError('not yet')
        return {'read': int(found[-1][0]), 'not_there': int(found[-1][1]), 'right_after_reload': int(found[-1][2])}
    return wait(finished, 150, 'the script that reads labels')


def many_turns(folder, result, size, clips):
    """One video after the other, each of which turns the screen: does the picture always come? (AND-9: it did not once in some sixty channels.) With
    Kodi's detailed video log. It ends early after three black ones: their logs are what it is for."""
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Clips, directory=str(clips)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    adb('reverse', 'tcp:8099', 'tcp:%d' % server.server_port)
    for name, value in (('debug.showloginfo', True), ('debug.extralogging', True), ('debug.setextraloglevel', [LOGVIDEO, LOGAVTIMING])):
        rpc('Settings.SetSettingValue', {'setting': name, 'value': value})
    out, began = result.setdefault('turns', {'shown': 0, 'black': [], 'still': []}), time.monotonic()
    result['failed'] = []
    while time.monotonic() - began < TURNS_MINUTES * 60 and len(out['black']) < 3:
        number = out['shown'] + len(out['black']) + len(out['still'])
        source, noted = ('live/t%d-99-0.m3u8' % number, 'ad/channel.m3u8', 'h264.mp4')[number % 3], said(DECODER)
        builtins('PlayMedia(http://127.0.0.1:8099/%s)' % source)

        def running():
            if video() is None or seconds_in(video()) < 1:
                raise RuntimeError('not yet')
        wait(running, 60, 'video %d' % number)
        time.sleep(4)
        first = look()
        time.sleep(1.5)
        second = look()
        if first[1] and second[1]:
            time.sleep(8)               # it may only be late
            second = look()
            name = '%d %s%s' % (number, source, ' (came late)' if not second[1] else '')
            out['black'].append(name)
            shot(folder, 'black-%d.png' % number)
            print('black:', name, flush=True)
        elif first[0] == second[0]:
            out['still'].append('%d %s%s' % (number, source, ' (its decoder crashed)' if said(DECODER) > noted else ''))
        else:
            out['shown'] += 1
        rpc('Player.Stop', {'playerid': video()}) if video() is not None else None
        time.sleep(3)
        if not alive():
            raise Died('Kodi died in turn %d' % number)
    out['put_right'] = said(b'Video window put right')
    try:
        result['window'] = window_put_right()
    except Exception as error:
        result['window'] = {'right': False, 'error': str(error)}
    result['labels'] = labels_during_reload()
    result['failed'] = ([] if result['window']['right'] else ['a wrong video window stayed: %s' % result['window']]) + \
        ([] if result['labels']['right_after_reload'] == 4 else ['a label from before a reload was wrong: %s' % result['labels']]) + ['black: ' + name for name in out['black']] + \
        ['still: ' + name for name in out['still'] if 'crashed' not in name]        # the emulator's own decoder crashes now and then (AND-8)


def decoders():
    """Android's own video decoder is a program beside Kodi. [.] so that pgrep does not find itself."""
    return adb('shell', "pgrep -f 'media[.]c2'; pgrep -f 'media[.]omx'", check=False).split()


READS_ON, DRY = b'Live: the sound ran dry, reading on without a seek', b'CVideoPlayerAudio::Process - stream stalled'


def late_picture(folder, stop):
    """AND-19 as a slow phone has it (run 52616318600), on any emulator: the picture's decoder stands still before the ad has been read, so the sound
    runs dry. The channel must play on. Passed only if Kodi really came to that point."""
    noted, dry = said(READS_ON), said(DRY)
    builtins('PlayMedia(http://127.0.0.1:8099/ad/channel.m3u8)')
    signal = lambda name, programs: adb('shell', 'kill -%s %s' % (name, ' '.join(n.decode() for n in programs)), check=False)
    try:
        def running():
            if seconds_in(video()) < .5:
                raise RuntimeError('not yet')
        wait(running, 60, 'the channel before its picture stands still')
        found = decoders()
        if not found:
            return 'STILL not tried: no decoder found'
        signal('STOP', found)
        try:
            end = time.monotonic() + 30
            while said(DRY) == dry and time.monotonic() < end:
                time.sleep(1)
        finally:
            signal('CONT', found)
        time.sleep(12)          # filling up again takes about 6 s
        shot(folder, 'late-picture.png')
        if video() is None:
            return 'STILL ends the channel'
        first = seconds_in(video())
        time.sleep(6)
        if video() is None:
            return 'STILL ends the channel'
        if seconds_in(video()) - first <= 2:
            return 'STILL stands still'
        return True if said(READS_ON) > noted else 'STILL not tried: Kodi did not come to that point'
    finally:
        stop()


def decoder_dies(open_it, stop):
    """Android's own video decoder is a program beside Kodi, and it crashed in run 51620462900. Kodi closed with it (AND-8): it must stay, and play again."""
    def running():
        if seconds_in(video()) < 3:
            raise RuntimeError('not yet')
    open_it()
    wait(running, 60, 'the video before the decoder dies')
    time.sleep(8)
    found, noted = decoders(), said(DECODER)
    adb('shell', 'kill -9 ' + ' '.join(n.decode() for n in found), check=False)
    time.sleep(4)
    out = {'decoder_was_killed': bool(found) and not set(found) & set(decoders()), 'kodi_noticed': said(DECODER) > noted}
    stop()
    out['kodi_lives'] = alive()
    if out['kodi_lives']:
        open_it()
        wait(running, 60, 'a video after the decoder died')
        first = seconds_in(video())
        time.sleep(4)
        out['plays_again'] = seconds_in(video()) > first
        stop()
    return out


FILM_URL, FILM_SECONDS = 'http://127.0.0.1:8099/more/bars.mp4', 180
TOUCH_MAP = LOWER + '/userdata/keymaps/zz-kodi-ios-navigation.xml'
FILM_PAGE = LOWER + '/addons/skin.arctic.fuse.3/1080i/VideoFullScreen.xml'
PAGES_MADE = LOWER + '/userdata/addon_data/%s/portrait-inputs.json' % BOOT      # portrait.INPUTS: from what the pages were made
TAP_LINE = re.compile(rb'<fullscreenvideo>.*?</fullscreenvideo>', re.S | re.I)      # navigation.touch: over a video a tap is a Select
CLEAR_BUTTON = re.compile(rb'<control type="group" id="71660">.*?</control></control>', re.S)      # skip_intro_phone.BEHIND: hands every other tap on to Kodi
FILM_ALONE, CONTROLS = 12005, 12901
BESIDE = (.12, .5)      # nothing of the controls is there, whichever way round the phone lies


def button_at(width, height):
    """The middle of the end of Skip intro (skip_intro_phone.py): 688 from the top, 112 high, 150 from the right, on a page 1080 high. Its width follows its words."""
    scale = height / 1080
    return (width - (150 + 100) * scale) / width, (688 + 112 / 2) / 1080


def quick_taps(screen, along, times=2):
    """One finger, as Android's kernel reports it: `input tap` starts a program for each tap, which is too slow for two quick ones. along: on the long side, 0 to 1."""
    file, width, height = screen
    lines, send = [], lambda *event: lines.append('sendevent %s %d %d %d' % (file, *event))
    for number in range(times):
        for event in ((3, 47, 0), (3, 57, 720 + number), (3, 53, width // 2), (3, 54, round(height * along)), (3, 58, 80), (1, 330, 1), (0, 0, 0),
                      (3, 57, -1), (1, 330, 0), (0, 0, 0)):
            send(*event)
    return '; '.join(lines)


def put_file(path, data):
    """Other contents for a file of the app; its owner and rights stay."""
    note = HOME / 'put.txt'
    note.write_bytes(data)
    adb('push', note, '/data/local/tmp/put.txt')
    adb('shell', 'cat /data/local/tmp/put.txt > ' + path)


def reacts(gesture, seconds=4):
    """What a gesture over the video does: {'end': the window at the end, 'seen': all windows in between, 'jump': seconds the video jumped, 'at': where it is at the end}."""
    front_id = lambda: rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow']
    player = video()
    before, asked = seconds_in(player), time.monotonic()
    gesture()
    seen, end = [], time.monotonic() + seconds
    while time.monotonic() < end:
        window = front_id()
        name = {FILM_ALONE: 'film', CONTROLS: 'controls'}.get(window['id']) or '%(label)s %(id)s' % window
        if not seen or seen[-1] != name:
            seen.append(name)
        time.sleep(.2)
    if video() is None:
        return {'end': 'the video is closed', 'seen': seen, 'jump': 0}
    at = seconds_in(player)
    return {'end': seen[-1], 'seen': seen, 'jump': round(at - before - (time.monotonic() - asked), 1), 'at': round(at, 1)}


def says(state):
    """Seconds as a direction: a slow emulator loses some by itself, a step of Kodi's is ten."""
    return state['end'] + (', forward' if state['jump'] > 5 else ', back' if state['jump'] < -5 else '')


def film_taps(folder, stop, seen, compare=True):
    """A finger on a video, with Android's real touches (Kodi on Windows never comes this way). In the app a tap over a video is a Select, so that Skip intro gets it; every
    other tap must do what it did. The same gestures are made again with that line taken out of the touch map. Returns {what: True or 'STILL ...'}; seen gets the details."""
    out, pictures = {}, 'taps' if compare else 'taps-updated'
    touches = adb('shell', 'cat', TOUCH_MAP, check=False)
    line = TAP_LINE.search(touches)
    out['the line is in the app'] = bool(line) or 'STILL not there'
    screen = touch_screen(adb('shell', 'getevent', '-pl').decode(errors='replace'))

    def ready():
        """The video alone in front, playing, at 30 seconds."""
        builtins('Dialog.Close(all,true)', 'ClearProperty(KodiIOS.SkipIntro,home)')
        time.sleep(1)
        if video() is None:
            builtins('PlayMedia(%s)' % FILM_URL)
        wait(lambda: seconds_in(video()), 60, 'the video')
        if not rpc('Player.GetProperties', {'playerid': video(), 'properties': ['speed']})['speed']:
            rpc('Player.PlayPause', {'playerid': video()})
        rpc('Player.Seek', {'playerid': video(), 'value': {'time': {'hours': 0, 'minutes': 0, 'seconds': 30, 'milliseconds': 0}}})
        if rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow']['id'] != FILM_ALONE:
            builtins('ActivateWindow(fullscreenvideo)')
        # A long press leads to Home; before the film was back, the next touch met a card there and opened that film's menu 20 s later (run 53091883560).
        within(30, lambda: rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow']['id'] == FILM_ALONE)
        time.sleep(3)

    def intro():
        ready()
        builtins('SetProperty(KodiIOS.SkipIntro,50.0000,home)')
        within(10, lambda: true_in_kodi('Control.IsVisible(71620)'))      # skip_intro_phone.ALONE: a slow emulator drew it after the tap (run 53070043229)
        time.sleep(1.5)

    def second_tap():
        tap(size, *BESIDE)
        end = time.monotonic() + 5
        while rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow']['id'] != CONTROLS:
            if time.monotonic() > end:
                raise RuntimeError('the first tap opened no controls')
            time.sleep(.2)
        time.sleep(.6)
        tap(size, *BESIDE)

    def slide(start, end, milliseconds):
        adb('shell', 'input', 'swipe', *(str(round(n)) for n in (width * start, height * .5, width * end, height * .5, milliseconds)))
    gestures = [('a tap', lambda: tap(size, *BESIDE)), ('a second tap', second_tap), ('two quick taps', lambda: adb('shell', quick_taps(screen, BESIDE[0]))),
                ('a long press', lambda: slide(BESIDE[0], BESIDE[0], 1500)), ('a swipe to the left', lambda: slide(.65, .35, 200)),
                ('a swipe to the right', lambda: slide(.35, .65, 200))]

    def each(chosen):
        found = {}
        for name, gesture in chosen:
            ready()
            try:
                found[name] = reacts(gesture)
            except RuntimeError as error:
                found[name] = {'end': str(error), 'seen': [], 'jump': 0}
            if not alive():
                raise Died('Kodi died at %s on a film' % name)
        return found
    try:
        builtins('PlayMedia(%s)' % FILM_URL, 'Skin.SetString(OSD_Timeout,15)')      # the controls hide after 3 seconds by themselves: too soon to see who closed them
        played(folder, pictures, 60)
        width, height = size = shot(folder, pictures + '-film.png')
        if width < height:
            raise RuntimeError('the video stands upright')
        now = seen['with'] = each(gestures if compare else gestures[:2])
        for name, wanted in (('a tap', 'controls'), ('a second tap', 'film')):
            out[name] = says(now[name]) == wanted or 'STILL ' + says(now[name])
        intro()
        shot(folder, pictures + '-button.png')
        state = seen['the button'] = reacts(lambda: tap(size, *button_at(width, height)))
        shot(folder, pictures + '-button-after.png')
        # It jumps to the middle of the film. Where the film is then, not how far it jumped: a slow emulator had played on to 36 s before the tap, and stood still for 3 s
        # after it (run 53103923744: "48.4 s", with the picture at 1:30).
        middle, at = FILM_SECONDS / 2, state.get('at', 0)
        out['the button jumps'] = state['jump'] > 20 and middle - 2 < at < middle + 12 or 'STILL at %s s, a jump of %s s' % (at, state['jump'])
        out['the controls stay closed'] = set(state['seen']) == {'film'} or 'STILL ' + ', '.join(state['seen'])
        intro()
        state = seen['beside the button'] = reacts(lambda: tap(size, *BESIDE))
        shot(folder, pictures + '-beside.png')
        out['beside the button'] = says(state) == 'controls' or 'STILL ' + says(state)
        if compare and line:
            def without_it(chosen):
                put_file(TOUCH_MAP, TAP_LINE.sub(b'', touches))
                try:
                    builtins('Action(reloadkeymaps)')
                    time.sleep(2)
                    return each(chosen)
                finally:
                    put_file(TOUCH_MAP, touches)
                    builtins('Action(reloadkeymaps)')
            before = seen['without'] = without_it(gestures)
            differ = [gesture for gesture in gestures if says(now[gesture[0]]) != says(before[gesture[0]])]
            if differ:      # a slow emulator loses a quick swipe now and then (run 53086982317, without the line): both sides once more; a real difference stays
                seen['at first'] = {name: [now[name], before[name]] for name, _ in differ}
                time.sleep(2)
                now.update(each(differ))
                before.update(without_it(differ))
            for name, _ in gestures:
                if says(now[name]) != says(before[name]):
                    out[name + ', as before'] = 'STILL %s; without the line: %s' % (says(now[name]), says(before[name]))
                else:
                    out[name + ', as before'] = True
    finally:
        if alive():
            builtins('ClearProperty(KodiIOS.SkipIntro,home)', 'Skin.SetString(OSD_Timeout,3)')
            stop()
    return out


def close_kodi(folder, name):
    """As Android does it when it needs the room. Its log is kept first: the next start begins a new one."""
    (folder / ('kodi-%s.log' % name)).write_bytes(adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False))
    adb('shell', 'kill -9 $(pidof %s)' % PACKAGE, check=False)
    time.sleep(2)


def older_app():
    """While Kodi is closed: the film's page and the touch map as an app without the line left them, so that the next start is the first one after an update. False: they were not there."""
    page, touches = (adb('shell', 'cat', path, check=False) for path in (FILM_PAGE, TOUCH_MAP))
    if not CLEAR_BUTTON.search(page) or not TAP_LINE.search(touches):
        return False
    put_file(FILM_PAGE, CLEAR_BUTTON.sub(b'', page))
    put_file(TOUCH_MAP, TAP_LINE.sub(b'', touches))
    put_file(PAGES_MADE, b'{"inputs": "an older app"}\n')
    return True


def updated(seconds=300):
    """Whether the app has put both back after its start."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if CLEAR_BUTTON.search(adb('shell', 'cat', FILM_PAGE, check=False)) and TAP_LINE.search(adb('shell', 'cat', TOUCH_MAP, check=False)):
            return True
        time.sleep(5)
    return False


def after_an_update(folder, result, stop, seen):
    """Kodi is closed, made older, and started: does its first start bring the line back, and does a finger on a film then do what it should?"""
    close_kodi(folder, 'film')
    if adb('shell', 'pidof', PACKAGE, check=False).strip():
        return {'the test: Kodi was not closed': False}
    older = older_app()
    start(result, 'updated')      # in every case: the next step needs Kodi
    if not older:
        return {'the test: the app was not made older': False}
    if not updated():
        return {'the line comes back': 'STILL not'}
    time.sleep(20)      # the skin is loaded anew
    return dict(film_taps(folder, stop, seen, compare=False), **{'the line comes back': True})


# A steady public file; only its size matters. Not from the rig's own server: Android's service takes no http links for an app that does not ask for them.
BIG, BIG_SIZE = 'https://dl.google.com/android/repository/commandlinetools-linux-11076708_latest.zip', 153607504
GONE = 'https://dl.google.com/android/repository/kodi-rig-no-such-file.zip'
SAVED = '/storage/emulated/0/Download/Kodi Downloads/'
LATE = 30 * 60      # so long after the film round began the notices are left out: the whole round is to stay within 65 minutes
NO_ROOM = 1006      # DownloadManager.ERROR_INSUFFICIENT_SPACE


def door(*asked, seconds=40):
    """One question to Android's download service, asked by Kodi's own Python (migration/android/probe/door.py)."""
    path = LOWER + '/temp/android-door.json'
    adb('shell', 'rm', '-f', path)
    text = base64.urlsafe_b64encode(json.dumps(asked).encode()).decode().rstrip('=')
    rpc('Addons.ExecuteAddon', {'addonid': PROBE, 'params': ['door', text]})

    def read():
        if not alive():
            raise Died('Kodi died asking Android to %s' % asked[0])
        return json.loads(adb('shell', 'cat', path))
    found = wait(read, seconds, 'the answer to ' + asked[0])
    if 'error' in found:
        raise RuntimeError('%s: %s' % (asked[0], found['error']))
    return found['answer']


def android_says(number):
    """The same download as Android's own list has it, without Kodi: (status, bytes). 192 runs, 200 is done, 4xx and 5xx failed."""
    text = adb('shell', 'content query --uri content://downloads/all_downloads --projection _id:status:current_bytes --where _id=%d' % number, check=False).decode(errors='replace')
    found = re.search(r'status=(\d+), current_bytes=(\d+)', text)
    return (int(found[1]), int(found[2])) if found else (0, 0)


def file_size(path):
    """-1: no such file."""
    text = adb('shell', "stat -c %%s '%s' 2>/dev/null" % path, check=False).strip()
    return int(text) if text else -1


def downloads_trial(folder, result):
    """The open questions of "Android background downloads - plan": does a download of Android's own service go on without Kodi, and what may Kodi do with the file?
    Returns {what: True or 'STILL ...'}. The reasons Android gives for a failure are in result['downloads_say']."""
    out, say = {}, result.setdefault('downloads_say', {})
    part, film = SAVED + 'Rig film (2026).mp4.part', SAVED + 'Rig film (2026).mp4'
    adb('shell', "mkdir -p '%s'" % SAVED)
    say['network'] = adb('emu', 'network', 'speed', '16000:16000', check=False).decode(errors='replace').strip()      # about 80 s for the file: time to close Kodi

    def until(number, states, seconds):
        end, now = time.monotonic() + seconds, None
        while time.monotonic() < end:
            now = door('ask', number)
            if now is None or now['state'] in states:
                break
            time.sleep(1)
        return now or {'state': 'unknown', 'sent': 0, 'size': 0, 'reason': 0}

    def begin(url=BIG, to=part):
        return door('start', url, {'User-Agent': 'Kodi'}, to, 'Rig film', False)
    try:
        number = begin()
        out['found by its file'] = door('find', part) == [number] or 'STILL not'
        first = until(number, ('running', 'done', 'failed'), 60)
        say['first'] = first
        close_kodi(folder, 'after-the-update')
        before = android_says(number)
        adb('shell', 'cmd', 'statusbar', 'expand-notifications', check=False)
        time.sleep(8)
        shot(folder, 'downloads-notice.png')
        adb('shell', 'cmd', 'statusbar', 'collapse', check=False)
        after = android_says(number)
        closed = not adb('shell', 'pidof', PACKAGE, check=False).strip()
        say['without Kodi'] = [before, after]
        out['goes on without Kodi'] = 'STILL not tested: Kodi was not closed' if not closed else 'not tested: it was done too soon' if before[0] == 200 else \
            after[1] > before[1] or 'STILL not: %s, then %s' % (before, after)
        end = time.monotonic() + 240
        while android_says(number)[0] in (190, 192, 193, 194, 195, 196) and time.monotonic() < end:
            time.sleep(4)
        found = android_says(number)
        still_closed = not adb('shell', 'pidof', PACKAGE, check=False).strip()
        out['is finished without Kodi'] = found == (200, BIG_SIZE) and still_closed or 'STILL %s, Kodi closed: %s' % (found, still_closed)
        start(result, 'again', page='history')
        time.sleep(20)
        now = until(number, ('done', 'failed'), 60)
        out['Kodi hears of it after its start'] = (now['state'], now['sent']) == ('done', BIG_SIZE) or 'STILL %s' % now
        try:
            out['Kodi may rename it'] = door('rename', part, film) == BIG_SIZE and file_size(part) < 0 or 'STILL not the whole file'
        except RuntimeError as error:
            out['Kodi may rename it'] = 'STILL %s' % error
        door('remove', number)
        time.sleep(3)
        out['the film stays when its entry goes'] = file_size(film) == BIG_SIZE or 'STILL gone'

        number = begin(GONE, SAVED + 'Rig gone.mp4.part')
        say['the link ran out'] = now = until(number, ('failed',), 60)
        out['a link that ran out'] = (now['state'], now['reason']) == ('failed', 404) or 'STILL %(state)s %(reason)s' % now
        door('remove', number)

        number = begin()
        until(number, ('running', 'done', 'failed'), 60)
        time.sleep(3)
        door('remove', number)
        time.sleep(3)
        out['stopping deletes the part'] = (door('ask', number) is None and file_size(part) < 0) or 'STILL there'

    finally:
        adb('emu', 'network', 'speed', 'full', check=False)
    return out


def full_phone(result):
    """What Android's service says when there is no room. By name only (RIG_FULL_PHONE) and last of all: Android 14 then throws away what Kodi has unpacked (run 53045720290)."""
    out, say, filler = {}, result.setdefault('downloads_say', {}), '/data/local/tmp/rig-full'
    free = int(adb('shell', 'df -k /data').decode().split('\n')[1].split()[3]) * 1024 - BIG_SIZE // 2
    try:
        # Android 11's emulator refuses fallocate
        adb('shell', 'fallocate -l {0} {1} 2>/dev/null || dd if=/dev/zero of={1} bs=1048576 count={2} 2>/dev/null'.format(free, filler, free >> 20), timeout=600)
        number = door('start', BIG, {'User-Agent': 'Kodi'}, SAVED + 'Rig full.mp4.part', 'Rig film', False)
        end, now = time.monotonic() + 60, None
        while time.monotonic() < end:
            now = door('ask', number)
            if now is None or now['state'] in ('failed', 'done'):
                break
            time.sleep(1)
        say['the phone is full'] = now = now or {'state': 'unknown', 'reason': 0}
        out['a full phone'] = (now['state'], now['reason']) == ('failed', NO_ROOM) or 'STILL %(state)s %(reason)s' % now
        door('remove', number)
    finally:
        adb('shell', 'rm', '-f', filler, check=False)
    return out


def on_screen():
    """The app in front, as Android has it."""
    return front(adb('shell', 'dumpsys', 'activity', 'activities', check=False).decode(errors='replace'))


def to_front(seconds=30):
    """Kodi before everything else, as its icon does it. What a step left open (Android's start screen) would take the next step's Back key (run 53051569739)."""
    adb('shell', 'cmd', 'statusbar', 'collapse', check=False)
    end = time.monotonic() + seconds
    while on_screen() != PACKAGE:
        if time.monotonic() > end:
            return 'STILL behind %s' % (on_screen() or 'something')
        adb('shell', 'am start -n %s/.Splash' % PACKAGE, check=False)
        time.sleep(4)
    return True


def our_notices():
    """{tag: text} of the notices about downloads that stand in Android's notification area, from Android's own list."""
    text = adb('shell', 'dumpsys', 'notification', '--noredact', check=False).decode(errors='replace')
    found = {}
    for row in re.split(r'(?=NotificationRecord\()', text):
        tag = re.search(r'pkg=%s .*?tag=((?:job|end):\S+)' % re.escape(PACKAGE), row.split('\n')[0])
        if tag:
            said = re.search(r'android\.text=\w+ ?\((.*)\)', row)
            found.setdefault(tag[1], said[1] if said else '')
    return found


def node_with(tree, words):
    """The middle of the first thing on the screen that says these words, or None."""
    for node in re.findall(r'<node[^>]*>', tree):
        at = re.search(r'bounds="\[(\d+),(\d+)\]\[(\d+),(\d+)\]"', node)
        if words in node and at:
            left, top, right, bottom = map(int, at.groups())
            return (left + right) // 2, (top + bottom) // 2


def notices_trial(folder, result, seconds=100):
    """Do our own notices about downloads (android_notices.py) work on a real Android: the bar, one for each, a tap, none in front? Ends by itself after `seconds`."""
    out, say = {}, result.setdefault('notices_say', {})
    path = LOWER + '/temp/rig-notices.json'
    end = time.monotonic() + 60      # the start before this step was made as by a tapped notice: the app itself opens the page
    while not said(b'Android notices: a tap opens history') and time.monotonic() < end:
        time.sleep(3)
    out['the notice that started Kodi opens Transfers'] = said(b'Android notices: a tap opens history') > 0 or 'STILL not'
    time.sleep(4)
    shot(folder, 'notices-opened.png')
    builtins('Dialog.Close(all,true)', 'ActivateWindow(home)')
    time.sleep(3)
    adb('shell', 'rm', '-f', path)
    rpc('Addons.ExecuteAddon', {'addonid': PROBE, 'params': ['notices', str(seconds)]})
    end = time.monotonic() + seconds

    def told():
        if not alive():
            raise Died('Kodi died with the notices')
        text = adb('shell', 'cat', path, check=False)
        return json.loads(text) if text else {}

    def until(good, look, most):
        last = min(end, time.monotonic() + most)
        while True:
            now = look()
            if good(now) or time.monotonic() > last:
                return now
            time.sleep(1)
    try:
        first = say['first'] = until(lambda now: 'allowed' in now or 'error' in now, told, 30)
        out['Kodi knows that it is in front'] = first.get('front') is True or 'STILL %s' % first
        out['Android allows notices'] = first.get('allowed') is True or 'STILL %s' % first
        time.sleep(4)
        out['none while Kodi is in front'] = not our_notices() or 'STILL there'
        adb('shell', 'input', 'keyevent', 'KEYCODE_HOME')
        one = until(bool, our_notices, 15)
        out['a notice with progress'] = (len(one) == 1 and '%' in ''.join(one.values())) or 'STILL %s' % one
        two = until(lambda now: now != one, our_notices, 12)
        out['it changes in place'] = (set(two) == set(one) and two != one) or 'STILL %s, then %s' % (one, two)
        both = until(lambda now: 'end:rig' in now, our_notices, 40)
        out['one that ended'] = 'end:rig' in both or 'STILL %s' % told()
        adb('shell', 'cmd', 'statusbar', 'expand-notifications', check=False)
        time.sleep(2)
        shot(folder, 'notices.png')
        adb('shell', 'uiautomator', 'dump', '/data/local/tmp/notices.xml', check=False)
        spot = node_with(adb('shell', 'cat', '/data/local/tmp/notices.xml', check=False).decode(errors='replace'), 'Rig show')
        if spot:
            adb('shell', 'input', 'tap', *spot)
            now = say['after the tap'] = until(lambda now: now.get('opened'), told, 15)
            out['a tap opens Transfers'] = now.get('opened') == ['history'] or 'STILL %s' % now
            time.sleep(3)
            shot(folder, 'notices-tapped.png')
            out['all gone once Kodi is in front'] = not until(lambda now: not now, our_notices, 5) or 'STILL there'
        else:
            out['a tap opens Transfers'] = 'STILL not tested: the notice was not found on the screen'
    finally:
        adb('shell', 'cmd', 'statusbar', 'collapse', check=False)
        adb('shell', 'rm', '-f', '/data/local/tmp/notices.xml', check=False)
        say['log'] = told().get('log') if alive() else 'Kodi is gone'
    return out


class SlowFile(http.server.BaseHTTPRequestHandler):
    """One film at a speed that takes about a minute, so that there is something to see while it comes."""
    path_on_disk, seconds, began = None, 60, 0

    def do_GET(self):
        data = Path(self.path_on_disk).read_bytes()
        wanted = re.match(r'bytes=(\d+)-(\d*)$', self.headers.get('Range') or '')
        first = int(wanted[1]) if wanted else 0
        last = min(int(wanted[2]), len(data) - 1) if wanted and wanted[2] else len(data) - 1
        type(self).began += 1
        self.send_response(206 if wanted else 200)
        if wanted:
            self.send_header('Content-Range', 'bytes %d-%d/%d' % (first, last, len(data)))
        self.send_header('Content-Type', 'video/mp4')
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(last - first + 1))
        self.end_headers()
        piece = max(1, len(data) // (self.seconds * 4))
        try:
            for at in range(first, last + 1, piece):
                self.wfile.write(data[at:min(at + piece, last + 1)])
                time.sleep(.25)
        except OSError:      # Kodi was closed
            pass

    def log_message(self, *_):
        pass


QUESTION = re.compile(r'permissioncontroller|packageinstaller')      # the app of Android's own that asks for permissions
ASKS_SINCE = 33      # Android 13


def app_downloads():
    text = adb('shell', 'cat %s/userdata/addon_data/%s/pc-downloads.json' % (LOWER, BOOT), check=False)
    try:
        return json.loads(text)['jobs']
    except (ValueError, KeyError, TypeError):
        return []


def true_in_kodi(condition):
    return rpc('XBMC.GetInfoBooleans', {'booleans': [condition]})[condition]


def within(seconds, look, step=1):
    """What look() says as soon as it is something, or the last answer after so many seconds."""
    end = time.monotonic() + seconds
    while True:
        found = look()
        if found or time.monotonic() > end:
            return found
        time.sleep(step)


def press_download(folder, say):
    """The button Download on the film's own page, then the best box of the quality card. True when the page's own button was pressed."""
    builtins('ActivateWindow(videos,%s?info=search&tmdb_type=movie&query=%s,return)' % (HELPER, urllib.parse.quote(FILM['title'])))
    within(60, lambda: true_in_kodi('Integer.IsGreater(Container.NumItems,0)'), 2)
    time.sleep(3)
    rpc('Input.Info')      # not by a script: one that waits for this page keeps every other script standing until it is closed (run 53070043229)
    there = within(20, lambda: true_in_kodi('Window.IsActive(movieinformation)'))
    time.sleep(4)
    say['the film on the page'] = rpc('XBMC.GetInfoLabels', {'labels': ['ListItem.Title', 'ListItem.Year']})
    shot(folder, 'download-page.png')
    if there:
        def focused():
            builtins('SetFocus(9011)')
            time.sleep(1)
            return true_in_kodi('Control.HasFocus(9011)')
        there = within(15, focused)      # a slow emulator still fills the page
    if not there:      # never the button's command instead: that one worked while the button itself lost the film's title (run 53081690741)
        return False
    rpc('Input.Select')

    def queued():
        if app_downloads():
            return True
        builtins('SetFocus(9802)')          # the 1080p box of the quality card (stream_quality.py)
        time.sleep(1)
        if true_in_kodi('Control.HasFocus(9802)'):
            shot(folder, 'download-card.png')
            rpc('Input.Select')
        return bool(app_downloads())
    within(90, queued, 3)
    return True


def trailer_back(folder):
    """Android's Back while a trailer is being looked up: the trailer page closes, and the look-up's script is not stopped by force (pages.trailer_back)."""
    out, told = {'Kodi is in front': to_front()}, LOWER + '/temp/rig-trailer.txt'
    text = lambda: adb('shell', 'cat', told, check=False).decode(errors='replace')
    adb('shell', 'rm', '-f', told)
    builtins('Dialog.Close(all,true)', 'ActivateWindow(home)')      # Kodi opens no window under the film's page of the step before
    within(20, on_home)
    builtins('ActivateWindow(videos,plugin://%s/?list,return)' % SLOW)
    within(40, lambda: true_in_kodi('String.StartsWith(Container.FolderPath,plugin://%s) + Integer.IsGreater(Container.NumItems,0)' % SLOW), 2)
    time.sleep(3)
    rpc('Addons.ExecuteAddon', {'addonid': PROBE, 'params': ['trailer']})
    circle = lambda: true_in_kodi('Window.IsActive(busydialog)')
    page = lambda: true_in_kodi('Window.IsVisible(IOSTrailer.xml)')
    out['the trailer is being looked up'] = bool(within(20, lambda: page() and circle() and 'began' in text())) or 'STILL not'
    if out['the trailer is being looked up'] is True:
        adb('shell', 'input', 'tap', '200', '1800')      # a touch takes the keys from every button: Back must work after it too
        time.sleep(2)
        shot(folder, 'trailer-loading.png')
        out['the touch changed nothing'] = bool(page() and circle()) or 'STILL closed by it'
        adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')
        out['Back closes the trailer page'] = bool(within(6, lambda: not page())) or 'STILL open'
        out['the look-up is not cancelled'] = bool('ended' in text() or circle()) or 'STILL cancelled'
        out['the look-up ends by itself'] = bool(within(40, lambda: 'ended' in text(), 2)) or 'STILL not'
        out['no film after it, and Kodi answers'] = bool(within(20, lambda: not circle() and not true_in_kodi('Player.HasMedia'), 2)) or 'STILL busy'
    builtins('Dialog.Close(all,true)', 'ActivateWindow(home)')
    return out


def download_press(folder, result, clips):
    """Download on a film's page, to this phone, to the end: the app's own search, card, list and worker. Only the source, the debrid service and its file are the rig's (no account, no real
    service). On Android 13 and newer the first one brings Android's question, once. With RIG_WITHOUT=plugin.googledrive on a phone where the Drive add-on is switched off."""
    out, say, asks = {}, result.setdefault('download_press_say', {}), int(result.get('android') or 0) >= ASKS_SINCE
    film, permission = Path(clips) / 'h264.mp4', (PACKAGE, NOTICE_PERMISSION)
    SlowFile.path_on_disk, SlowFile.began, AllDebrid.asked = film, 0, []
    servers = [http.server.ThreadingHTTPServer(('127.0.0.1', 0), kind) for kind in (AllDebrid, SlowFile)]
    for server in servers:
        threading.Thread(target=server.serve_forever, daemon=True).start()
    AllDebrid.video = 'http://10.0.2.2:%d/film.mp4' % servers[1].server_port
    library = '/data/data/%s/cache/apk/assets/addons/%s/resources/lib/' % (PACKAGE, BOOT)
    granted = lambda: re.search(re.escape(NOTICE_PERMISSION) + r': granted=true', adb('shell', 'dumpsys', 'package', PACKAGE, check=False).decode(errors='replace')) is not None
    asked = lambda: bool(QUESTION.search(on_screen()))

    def as_new():
        """The rig installs Kodi with every permission given; a person's phone has not been asked."""
        adb('shell', 'pm', 'revoke', *permission)
        adb('shell', 'pm', 'clear-permission-flags', *permission, 'user-set', 'user-fixed', check=False)
    try:
        close_kodi(folder, 'notices')
        add_text(LOWER + '/userdata/hosted_sources.off', 'rig\n')      # the rig asks no hosted site
        add_text(LOWER + '/userdata/addon_data/%s/alldebrid.token' % BOOT, 'rig')
        add_text(library + 'alldebrid.py', "\nAPI = 'http://10.0.2.2:%d'       # the rig's pretend service\n" % servers[0].server_port)
        add_text(library + 'independent_sites.py', "\ndef search_all(*_, **__):      # the rig's one source\n    return 'ok', [%r], {'fixture': 'ok'}\n" % FOUND)
        if asks:
            as_new()
        start(result, 'download')
        if b"the rig's pretend" not in adb('shell', 'cat', library + 'alldebrid.py', check=False):
            raise RuntimeError('Kodi unpacked its files anew: the pretend service is gone')
        out['Kodi is in front'] = to_front()
        # The app's list, its worker and Android's question begin when the start is over. It waits for that while a page is open, so none may be (run 53081690741: 186 s).
        out['the start is over'] = bool(within(240, lambda: said(b'Kodi iOS startup: complete'), 3)) or 'STILL not'
        for addon in WITHOUT:      # only now: each start of the app switches its own add-ons on again
            rpc('Addons.SetAddonEnabled', {'addonid': addon, 'enabled': False})
        time.sleep(45)      # the worker begins 40 quiet seconds after the start
        say['the Drive add-on is there'] = there = true_in_kodi('System.AddonIsEnabled(plugin.googledrive)')      # HasAddon only says that it is installed (run 53086982317)
        if 'plugin.googledrive' in WITHOUT:
            out['the Drive add-on is off'] = not there or 'STILL on'
        out["Download on the film's page is pressed"] = press_download(folder, say) or 'STILL not: it never got the focus'
        jobs = app_downloads()
        out['the film is in the list'] = bool(jobs) or 'STILL not'
        seen = within(30 if asks else 12, asked)
        if asks:
            shot(folder, 'question.png')
            out['Android asks "Allow notifications?"'] = bool(seen) or 'STILL not'
            if seen:
                adb('shell', 'uiautomator', 'dump', '/data/local/tmp/question.xml', check=False)
                spot = node_with(adb('shell', 'cat', '/data/local/tmp/question.xml', check=False).decode(errors='replace'), 'permission_allow_button')
                if spot:
                    adb('shell', 'input', 'tap', *spot)
                time.sleep(3)
                out['a yes is taken'] = granted() or 'STILL not'
                out['Kodi is there again after it'] = on_screen() == PACKAGE or 'STILL behind %s' % on_screen()
        else:
            out['older Androids ask nothing'] = not seen or 'STILL asked'
        if not jobs:
            return out
        status = lambda: (app_downloads() or [{}])[-1].get('status')
        adb('shell', 'input', 'keyevent', 'KEYCODE_HOME')
        say['its notices'] = found = within(25, our_notices) if status() != 'done' else {}
        out['its notice while Kodi is not in front'] = bool(found) or ('STILL not' if status() != 'done' else 'STILL not tested: the film was there too soon')
        shot(folder, 'download-away.png')
        out['Kodi comes back'] = to_front()
        end = within(240, lambda: status() in ('done', 'failed') and status(), 3) or status()
        last = (app_downloads() or [{}])[-1]
        say['the download'] = {name: last.get(name) for name in ('status', 'percent', 'sent', 'total', 'error', 'path')}
        out['the film is there, whole'] = (end == 'done' and file_size(last.get('path') or '') == film.stat().st_size) or 'STILL %s' % say['the download']
        shot(folder, 'download-done.png')
        if asks and seen:      # a second time: the app has asked, whatever was said
            close_kodi(folder, 'download')
            as_new()
            start(result, 'asked-before')
            to_front()
            within(120, on_home, 3)
            within(240, lambda: said(b'Kodi iOS startup: complete'), 3)      # before that nothing would be asked anyway
            time.sleep(15)
            builtins('SetProperty(Reimagined.NoticesWanted,1,home)')      # what the next download says
            out['it asks only once'] = not within(20, asked) or 'STILL asked again'
    finally:
        say['the service was asked'], say['the file was asked for'] = sorted(set(AllDebrid.asked)), SlowFile.began
        for server in servers:
            server.shutdown()
            server.server_close()
        adb('shell', 'rm', '-f', '/data/local/tmp/question.xml', check=False)
    return out


def serve(clips):
    """The test videos at the emulator's 127.0.0.1:8099."""
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Clips, directory=str(clips)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    adb('reverse', 'tcp:8099', 'tcp:%d' % server.server_port)
    return server


def tried(result, name, action):
    """One step whose answer is {what: True or what went wrong}. What it finds counts as failed; only a dead Kodi ends the round."""
    try:
        result[name] = action()
    except Exception as error:
        result[name] = {'the test: %s' % error: False}
        if not alive():
            raise Died('Kodi died: %s (%s)' % (name, error))


def wrong(result, *names):
    return ['%s, %s: %s' % (name, what, went) for name in names for what, went in result.get(name, {}).items()
            if went is not True and not str(went).startswith('not tested')]      # a network that was too fast is no fault of the app


class SlowKodi:
    """The emulator's Kodi for android_slow.Tries."""
    def __init__(self, folder, result):
        self.folder, self.result, self.count = folder, result, 0
        self.rpc, self.builtins, self.seconds_in, self.video, self.alive = rpc, builtins, seconds_in, video, alive

    def fresh(self):
        self.count += 1
        close_kodi(self.folder, 'slow-%d' % self.count)
        start(self.result, 'slow-%d' % self.count)
        time.sleep(15)

    def ask(self, *what):
        rpc('Addons.ExecuteAddon', {'addonid': PROBE, 'params': [str(word) for word in what]})

    def beat(self, name):
        self.ask('beat', name, android_slow.LIMIT + 90)

    def press(self, way):
        """Android's own Back button ends a film (android_payload.BACK), or the app's script does it by itself."""
        if 'script' not in way and on_screen() != PACKAGE:
            raise RuntimeError('Kodi is not in front: Back would go to %s' % on_screen())
        self.ask('stopfilm', self.name(way), int('script' in way))
        if 'script' not in way:
            try:
                adb('shell', 'input', 'keyevent', 'BACK', timeout=20)      # it may wait for a program that stands still
            except subprocess.TimeoutExpired:
                pass

    def name(self, way):
        return 'stop'

    def python(self, name):
        said_ = b''.join(adb('shell', 'cat', '%s/temp/rig-%s.txt' % (LOWER, part), check=False) for part in (name, 'stop'))
        return android_slow.longest_silence(said_.decode(errors='replace'), self.now())

    def now(self):
        return float(adb('shell', 'date', '+%s.%N').decode())

    def stop_said(self):
        return adb('shell', 'cat', LOWER + '/temp/rig-stop.txt', check=False).decode(errors='replace')

    def ran(self, way):
        if 'script' not in way:
            return 'PlayerControl(Stop), by Back'
        words = self.stop_said().split()
        return next((word for word in words if '(' in word or '.stop' in word), 'the script did not get so far')

    def keep(self, name):
        (self.folder / ('kodi-%s.log' % name)).write_bytes(adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False))


def slow_stop(folder, result, clips, kinds=('fast', 'drips', 'silent')):
    """Last of all: does Stop freeze Kodi while the film's server is slow? A result, never a fault of the round; Kodi may be gone afterwards."""
    told = result['slow_stop'] = {}
    try:
        server, second = android_slow.server(Path(clips) / 'h264.mp4')
        try:
            android_slow.Tries(SlowKodi(folder, result), 'http://%s:%d' % (android_slow.HOST, server.server_port), second).all(told, kinds)
        finally:
            android_slow.Film.over = True
            server.shutdown()
    except Exception as error:
        told['says'] = 'not shown: %s: %s' % (type(error).__name__, error)


def film(folder, result, size, clips):
    """The short round: a finger on a film, the same after an update, then Android's own downloads, which may end Kodi, and last Stop with a slow server, which may freeze it."""
    serve(clips)

    def stop():
        if video() is not None:
            rpc('Player.Stop', {'playerid': video()})
        time.sleep(3)
        builtins('Dialog.Close(all,true)', 'ActivateWindow(home)')
        time.sleep(3)
    seen, began = result.setdefault('film_seen', {}), time.monotonic()
    result['failed'] = ['the round did not come to its end']
    tried(result, 'film_taps', lambda: film_taps(folder, stop, seen))
    tried(result, 'after_an_update', lambda: after_an_update(folder, result, stop, seen.setdefault('after the update', {})))
    died = None
    try:
        tried(result, 'downloads', lambda: downloads_trial(folder, result))
        rpc('JSONRPC.Ping')
        if time.monotonic() - began < LATE:
            tried(result, 'notices', lambda: notices_trial(folder, result))
            rpc('JSONRPC.Ping')
        else:
            result['notices_say'] = 'not tested: the round was late'
        to_front()      # the notices leave Android's start screen open when none came
        tried(result, 'download_press', lambda: download_press(folder, result, clips))
        rpc('JSONRPC.Ping')
        tried(result, 'trailer_back', lambda: trailer_back(folder))
        rpc('JSONRPC.Ping')
    except Exception as error:
        died = error
    result['not_answering'] = not_answering()      # before the last step: a freeze there is what it looks for
    if not died:
        result['before_the_last_step'] = {'Kodi is in front': to_front()}
    slow_stop(folder, result, clips)
    if died:
        raise died
    back = result.get('slow_stop', {}).get('the Back button', {}).get('fast', {})
    result['back'] = {'Back ends a film': back.get('back_after') is not None or 'STILL %s' % back.get('says', 'not tested')}
    if os.environ.get('RIG_FULL_PHONE'):
        if not alive():
            start(result, 'full-phone')
        tried(result, 'full_phone', lambda: full_phone(result))
    result['failed'] = wrong(result, 'film_taps', 'after_an_update', 'downloads', 'notices', 'download_press', 'trailer_back', 'before_the_last_step', 'back')


# ---- The round `last`: what was still open before the beta (Phone checks before the beta.md, B1 and B3 to B6) ----
UNPACKED = '/data/data/%s/cache/apk' % PACKAGE      # Kodi's own files as Android has unpacked them
APPLE = re.compile(r'AirPlay|iPhone|iPad|Apple TV(?!\+)')      # Apple TV+ is a service whose films the app shows
NOT_OPENED = ('/IOSAirPlayCheck.xml', '/IOSUpscale.xml')      # written, but without a way to them on Android (android_payload.AIRPLAY_ONLY; AI Upscale says Coming soon)
NEWER = 'Kodi Reimagined: Version 9.9'


def tv_without_the_subtitle(folder, result, port):
    """Play on TV with a subtitle that cannot go along (it lies inside the film): the film goes to the pretend Roku all the same, and the person is told."""
    out, say = {}, result.setdefault('tv_say', {})
    tv = http.server.ThreadingHTTPServer(('127.0.0.1', 8060), Roku)
    threading.Thread(target=tv.serve_forever, daemon=True).start()
    link, Roku.asked = 'http://10.0.2.2:%d/subtitle.mp4' % port, []
    given = lambda: any(urllib.parse.parse_qs(urllib.parse.urlsplit(path).query).get('u') == [link] for path in Roku.asked)
    try:
        builtins('PlayMedia(%s)' % link)
        out['the film plays'] = bool(within(60, lambda: video() is not None and seconds_in(video()) > 3)) or 'STILL not'
        rpc('Player.SetSubtitle', {'playerid': video(), 'subtitle': 0, 'enable': True})
        time.sleep(3)
        say['the subtitle'] = props = rpc('Player.GetProperties', {'playerid': video(), 'properties': ['subtitleenabled', 'currentsubtitle']})
        out['a subtitle is chosen'] = bool(props.get('subtitleenabled') and props.get('currentsubtitle')) or 'STILL not'
        builtins('RunScript(%s,cast)' % BOOT)
        named = lambda: rpc('XBMC.GetInfoLabels', {'labels': ['Window.Property(tv.2.name)']})['Window.Property(tv.2.name)']
        out['the TV is in the list'] = bool(within(90, lambda: named() == 'Rig TV')) or 'STILL not'
        shot(folder, 'tv-sheet.png')
        builtins('SetFocus(9602)')      # row 1 is the phone itself (cast.ROW_BASE), and a press there only closes the page (run 53091883560)
        out['the TV has the focus'] = bool(within(20, lambda: true_in_kodi('Control.HasFocus(9602)'))) or 'STILL not'
        time.sleep(1)
        rpc('Input.Select')
        told = within(30, lambda: said(b'subtitle for roku: stays here'), .5)
        shot(folder, 'tv-left-here.png')
        out['the subtitle stays behind, and that is said'] = bool(told) or 'STILL not'
        out['the film goes to the TV all the same'] = bool(within(30, given)) or 'STILL not'
        out['the phone stops'] = bool(within(60, lambda: video() is None)) or 'STILL plays'
        say['the TV was asked'] = list(Roku.asked)
        shot(folder, 'tv-sent.png')
    finally:
        tv.shutdown()
        tv.server_close()
        if video() is not None:
            rpc('Player.Stop', {'playerid': video()})
        builtins('Dialog.Close(all,true)', 'ActivateWindow(home)')
    return out


class Releases(http.server.BaseHTTPRequestHandler):
    """A made-up list of releases with a newer version, and its file: the app's own manifest alone in a package, unsigned. Android has to refuse it."""
    package, listed = b'', b'[]'

    def do_GET(self):
        body = self.package if self.path.endswith('.apk') else self.listed
        self.send_response(200)
        self.send_header('Content-Type', 'application/octet-stream' if self.path.endswith('.apk') else 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        if self.command == 'GET':
            self.wfile.write(body)

    do_HEAD = do_GET

    def log_message(self, *_):
        pass


def made_up_release(apk, port):
    """Fills Releases from the rig's own package."""
    import io
    made = io.BytesIO()
    with zipfile.ZipFile(apk) as app, zipfile.ZipFile(made, 'w', zipfile.ZIP_DEFLATED) as small:
        small.writestr('AndroidManifest.xml', app.read('AndroidManifest.xml'))
        small.writestr('assets/filling.bin', bytes(4 << 20), zipfile.ZIP_STORED)
    Releases.package = made.getvalue()
    Releases.listed = json.dumps([{'tag_name': 'build-9999', 'name': NEWER, 'body': '## New\n- A made-up point\n- Another one', 'draft': False, 'assets': [
        {'name': 'Kodi-Reimagined-9.9.apk', 'size': len(Releases.package), 'digest': 'sha256:' + hashlib.sha256(Releases.package).hexdigest(),
         'browser_download_url': 'http://10.0.2.2:%d/Kodi-Reimagined-9.9.apk' % port}]}]).encode()


def update_page(folder, result, apk=None):
    """Check for updates with a newer version: its card, the download, and a file Android must not install. Nothing is installed."""
    out, say = {}, result.setdefault('update_say', {})
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Releases)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    add_text(UNPACKED + '/assets/addons/%s/resources/lib/updates.py' % BOOT, "\nAPI = 'http://10.0.2.2:%d/releases'      # the rig's made-up list\n" % server.server_port)
    shown = lambda: rpc('XBMC.GetInfoLabels', {'labels': ['Window.Property(up.%s)' % name for name in ('state', 'title', 'sub', 'notes')]})
    state = lambda: shown()['Window.Property(up.state)']
    version = lambda: re.findall(rb'(?:versionCode|lastUpdateTime)=\S+', adb('shell', 'dumpsys', 'package', PACKAGE, check=False))
    before = version()
    try:
        made_up_release(apk or HOME / ('portrait-%s.apk' % result['abi']), server.server_port)
        builtins('RunScript(%s,check_updates)' % BOOT)
        ready = within(60, lambda: state() in ('ready', 'current', 'nocheck') and state())
        time.sleep(2)
        say['the card'] = card = shown()
        shot(folder, 'update-ready.png')
        out['the newer version is shown'] = (ready == 'ready' and 'Version 9.9' in card['Window.Property(up.title)']) or 'STILL %s' % card
        out['with what is new'] = 'A made-up point' in card['Window.Property(up.notes)'] or 'STILL not'
        if ready != 'ready':
            return out
        out['Update now has the focus'] = true_in_kodi('Control.HasFocus(9613)') or 'STILL not'
        rpc('Input.Select')
        ended = within(90, lambda: state() in ('permission', 'failed', 'done', 'updating') and state(), .5)
        out['the file is downloaded and looked at'] = bool(ended) or 'STILL %s' % state()
        say['after the download'] = shown()
        shot(folder, 'update-%s.png' % ended)
        if ended == 'permission':      # screen B; the switch is set as a person would
            builtins('SetFocus(9618)')
            time.sleep(1)
            rpc('Input.Select')
            time.sleep(4)
            say['Android shows'] = on_screen()
            shot(folder, 'update-android-switch.png')
            adb('shell', 'appops', 'set', PACKAGE, 'REQUEST_INSTALL_PACKAGES', 'allow', check=False)
            time.sleep(6)
            say['Android closed Kodi'] = not alive()
            if say['Android closed Kodi']:      # Android 11 does, for this switch (run 53091883560); the page then opens again by itself
                start(result, 'after-the-switch')
                to_front()
                out['Android closed Kodi, and the page opens again by itself'] = bool(within(120, lambda: state() == 'ready')) or 'STILL not'
                rpc('Input.Select')
            else:
                to_front()
            ended = within(60, lambda: state() in ('failed', 'done') and state())
            say['after the switch'] = shown()
            shot(folder, 'update-after-switch.png')
        out['a file that is not ours is refused'] = ended == 'failed' or 'STILL %s' % ended
        adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')
        out['Back leaves the page'] = bool(home_within(20)) or 'STILL not'
        out['the app is the one it was'] = version() == before or 'STILL another: %s' % version()
    finally:
        server.shutdown()
        server.server_close()
    return out


def no_apple_words(folder, result):
    """The pages Kodi draws from, as they lie on the phone, and pictures of those a person most likely meets such a word on."""
    out, left = {}, set()
    lines = adb('shell', "grep -roE '<label2?[^>]*>[^<]*(AirPlay|iPhone|iPad|Apple TV)[^<]*' %s/addons/skin.arctic.fuse.3 --include=*.xml" % LOWER, check=False, timeout=180).decode(errors='replace')
    for line in lines.splitlines():
        if any(page in line.partition(':')[0] for page in NOT_OPENED):
            continue
        text = re.sub(r'\$\w+\[[^\]]*\]', '', line.partition('>')[2]).strip()      # the names of Kodi's own properties are not read by anybody
        if APPLE.search(text):
            left.add(text[:160])
    result['apple_words'] = sorted(left)
    for name in ('section_page,player', 'section_page,system', 'how_it_works_page', 'download_route_page', 'notifications', 'skin_settings_page'):
        builtins('Dialog.Close(all,true)', 'ActivateWindow(home)', 'RunScript(%s,%s)' % (BOOT, name))
        opened = home_within(40, False)
        time.sleep(6)
        shot(folder, 'words-%s.png' % name.replace(',', '-'))
        out['the page %s opens' % name] = bool(opened) or 'STILL not'
    builtins('Dialog.Close(all,true)', 'ActivateWindow(home)')
    return out


def thrown_away(folder, result):
    """What a full phone did to Kodi's unpacked files (run 53045720290): some are gone while Kodi is closed. The app has to see it (android_whole.py, 3 minutes after its start), and the start after that brings them back."""
    say = result.setdefault('thrown_away_say', {})
    places = [UNPACKED + '/assets/' + name for name in ('media/icon256x256.png', 'addons/%s/resources/lib/android_tv.py' % BOOT)]
    there = lambda: [adb('shell', 'ls %s 2>/dev/null' % place, check=False).strip() != b'' for place in places]
    say['free'] = adb('shell', 'df -k /data', check=False).decode(errors='replace').split('\n')[1:2]
    if there() != [True, True]:
        return {'the test: a file to take away is not there': False}
    close_kodi(folder, 'before-throwing')
    for place in places:
        adb('shell', 'rm', '-f', place)
    start(result, 'thrown-away')
    to_front()
    out = {'Kodi starts without them': True}
    out['the app sees it'] = bool(within(420, lambda: said(b'files of the app are missing in its cache folder'), 5)) or 'STILL not'
    close_kodi(folder, 'thrown-away')
    start(result, 'unpacked-again', 300)
    to_front()
    out['the files are back'] = there() == [True, True] or 'STILL gone'
    out['Home comes'] = bool(within(240, on_home, 3)) or 'STILL not'
    shot(folder, 'unpacked-again.png')
    return out


COLLECTION = 5104      # portrait.INFO_ID and the row's place in INFO_ROWS; test_android_rig.py compares them


def found_films(title):
    """A list with this film first, as the command that opens it."""
    return 'ActivateWindow(videos,%s?info=search&tmdb_type=movie&query=%s,return)' % (HELPER, urllib.parse.quote(title))


def film_opens(title, seconds=60):
    """The film's page as a tap on its poster opens it. Not by TMDb Helper's own page 1190 (call_auto): that one sends a Back when the film's page closes (run 53139742847)."""
    label = lambda name: rpc('XBMC.GetInfoLabels', {'labels': [name]})[name]
    builtins('Dialog.Close(all,true)', found_films(title))
    if within(seconds, lambda: 'info=search' in label('Container.FolderPath') and label('Container.NumItems') not in ('', '0'), 2):
        time.sleep(4)
        builtins('Action(Info)')


def series(folder, result):
    """The page of a film that belongs to a series (The Matrix): its Collection row has the other films."""
    film_opens('The Matrix')
    label = 'Container(%d).NumItems' % COLLECTION
    count = lambda: int(rpc('XBMC.GetInfoLabels', {'labels': [label]})[label] or 0)
    out = {'the Collection row has films': bool(within(120, lambda: count() > 1)) or 'STILL %d' % count()}
    result['series_say'] = {'films in the row': count()}
    shot(folder, 'series-top.png')
    builtins('SetFocus(%d)' % COLLECTION)
    time.sleep(8)
    shot(folder, 'series-row.png')
    builtins('Dialog.Close(all,true)', 'ActivateWindow(home)')
    return out


OFFERED = b"Kodi iOS watch: offered ['Download', 'Stream']; picked"


LIBS = UNPACKED + '/assets/addons/%s/resources/lib/' % BOOT
# A page is let go right after it closed: file, that line, the same with a moment before it. The moment is the rig's alone; the repair is in Kodi (the shared patch: a dialog that left is drawn away).
LET_GO = ((LIBS + 'tool_windows.py', b'    del window\n', b'    import xbmc; xbmc.sleep(300)\n    del window\n'),
          (LIBS + 'choice_sheet.py', b'        del sheet\n', b'        xbmc.sleep(300); del sheet\n'))
WELCOME = LOWER + '/userdata/addon_data/%s/welcome.json' % BOOT
SHEET = ('IOSChoiceSheet.xml', 'RunScript(%s,watch_history_page)' % BOOT)
OVER = (('the welcome page over Home', None, ('IOSWelcome.xml', 'RunScript(%s,onboarding)' % BOOT)), ('a sheet over Home', None, SHEET),
        ('a sheet over Report a problem', ('IOSPhoneReport.xml', 'RunScript(%s,report_page)' % BOOT), SHEET))


def alike(one, other):
    """Which part of two pictures of the screen is the same, 0 to 1."""
    if len(one) != len(other) or len(one) < 16:
        return 0.0
    wide, high = struct.unpack('<II', one[:8])
    head, same, count = len(one) - wide * high * 4, 0, 0
    for y in range(0, high, 12):
        for at in range(head + y * wide * 4, head + (y + 1) * wide * 4, 48):
            same += one[at:at + 4] == other[at:at + 4]
            count += 1
    return same / count


def still_there(page, before, now):
    """Is the closed page still on the screen, whole or for the most part? On an iPad Home's bar was drawn over it, so the same to the last dot is too strict.
    before: what belongs there; the two are partly alike by themselves, both are dark."""
    own = alike(page, before)
    return alike(page, now) > ((1 + own) / 2 if own < .95 else .95)      # .95: the old page was still there from the try before, so `before` says nothing


def old_pictures(folder, name, under, top, times):
    """One page opened over another and left with Back, again and again -> [how often the screen still showed it four seconds later, how often it was tried]."""
    there = lambda page: lambda: rpc('XBMC.GetInfoLabels', {'labels': ['Window.Property(xmlfile)']})['Window.Property(xmlfile)'].endswith(page)
    old = tried_times = 0
    for _ in range(times):
        if under:
            builtins(under[1])
            if not within(20, there(under[0])):
                continue
            time.sleep(2)
        put_file(WELCOME, b'{"version": 1, "state": "pending"}\n')
        before = adb('exec-out', 'screencap')
        builtins(top[1])
        if within(20, there(top[0])):
            time.sleep(3)
            page = adb('exec-out', 'screencap')
            rpc('Input.Back')
            if not within(10, there(under[0]) if under else on_home):
                raise RuntimeError('Back does not leave ' + top[0])
            time.sleep(4)
            tried_times += 1
            if still_there(page, before, adb('exec-out', 'screencap')):
                old += 1
                if old == 1:
                    shot(folder, 'back-%s.png' % name)
        builtins('Dialog.Close(all,true)', 'ActivateWindow(settings)')        # the next one begins with a fresh picture of Home
        time.sleep(2)
        builtins('ActivateWindow(home)')
        time.sleep(3)
    return [old, tried_times]


def backs(folder, result, times=20):
    """Back closed the welcome page and the screen kept its picture (run 53116204465, 29 s). As the app is, and with a moment before the page is thrown
    away. A script's page is no CGUIDialog (WindowXML.cpp), so the moment may change nothing: then it is not the throwing away. With the repaired library it must not fail at all."""
    codes = [adb('shell', 'cat', path, check=False) for path, _, _ in LET_GO]
    if any(code.count(line) != 1 for code, (_, line, _) in zip(codes, LET_GO)):
        raise RuntimeError('the rig: the place where a page is let go has changed')
    say, out = result.setdefault('backs_say', {}), {}
    try:
        for way in ('as it is', 'with a moment'):
            for number, (what, under, top) in enumerate(OVER):
                say['%s, %s' % (what, way)] = old, seen = old_pictures(folder, '%d-%s' % (number, way.replace(' ', '-')), under, top, times)
                out['%s, %s' % (what, way)] = ('STILL the old picture, %d of %d' % (old, seen) if old else
                                              True if seen >= times * 3 // 4 else 'the test: opened %d of %d times' % (seen, times))
            for code, (path, line, moment) in zip(codes, LET_GO):
                put_file(path, code.replace(line, moment))
    finally:
        for code, (path, _, _) in zip(codes, LET_GO):
            put_file(path, code)
    return out


def backs_welcome(folder, result, times=80, starts=15):
    """Only the welcome page, as the app is. r43 showed it once in 20 (run 53119714976), so 20 clean tries prove little and 80 do. Then as a person meets it: the app's own start opens it."""
    say = result['backs_say'] = {}
    say['opened by hand'] = old, seen = old_pictures(folder, 'by-hand', None, OVER[0][2], times)
    home = adb('exec-out', 'screencap')
    there = lambda: rpc('XBMC.GetInfoLabels', {'labels': ['Window.Property(xmlfile)']})['Window.Property(xmlfile)'].endswith('IOSWelcome.xml')
    late = say['opened by the start'] = []      # for each start the seconds the page stayed; 0: Home was there at once
    for number in range(starts):
        close_kodi(folder, 'backs')
        put_file(WELCOME, b'{"version": 1, "state": "pending"}\n')
        start(result, 'backs', 300)
        if not within(240, there):
            continue
        time.sleep(20)
        page = adb('exec-out', 'screencap')
        rpc('Input.Back')
        if not within(10, on_home):
            raise RuntimeError('Back does not leave the welcome page')
        time.sleep(4)
        began, stays = time.monotonic(), still_there(page, home, adb('exec-out', 'screencap'))
        if stays:
            shot(folder, 'back-start-%d.png' % number)
            while time.monotonic() - began < 30 and still_there(page, home, adb('exec-out', 'screencap')):
                time.sleep(2)
        late.append(round(4 + time.monotonic() - began) if stays else 0)
    bad = sum(1 for seconds in late if seconds)
    told = lambda bad, seen, wanted: ('STILL the old picture, %d of %d' % (bad, seen) if bad else True if seen >= wanted * 3 // 4 else 'the test: opened %d of %d times' % (seen, wanted))
    return {'opened by hand': told(old, seen, times), 'opened by the start': told(bad, len(late), starts)}


def watch_calm(folder, result):
    """The same card on a quiet Home, before any film has played: what watch_menu's first ask, right after a film, is compared with (run 53109780309)."""
    builtins('PlayMedia(%s?info=play&tmdb_type=movie&tmdb_id=%s&ios_choose=1)' % (HELPER, FILM['tmdb']))
    out = {'it opens on a quiet Home': bool(within(120, lambda: true_in_kodi('Window.IsActive(IOSWatchGet.xml)'))) or 'STILL not'}
    time.sleep(3)
    shot(folder, 'watch-menu-calm.png')
    if out['it opens on a quiet Home'] is not True:
        (folder / 'kodi-watch-menu-calm.log').write_bytes(adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False))
    rpc('Input.Back')
    return out


def watch_menu(folder, result):
    """The question Download or Stream: as the card on Home, and as Kodi's own list over a film, where the card has no page (run 53091883560: "not available on Android yet",
    though Download works). Nothing is picked."""
    out, ask = {}, 'PlayMedia(%s?info=play&tmdb_type=movie&tmdb_id=%s&ios_choose=1)' % (HELPER, FILM['tmdb'])
    nothing = rpc('XBMC.GetInfoLabels', {'labels': ['Window(home).Property(KodiIOS.NoDownloadOne)']})['Window(home).Property(KodiIOS.NoDownloadOne)']
    result['watch_menu_say'] = {'nothing can carry a download': nothing}
    for where, page in (('on Home', 'IOSWatchGet.xml'), ('over a film', 'selectdialog')):
        if where == 'over a film':
            builtins('PlayMedia(%s)' % FILM_URL)
            out['the film plays'] = bool(within(60, lambda: video() is not None and seconds_in(video()) > 3)) or 'STILL not'
        before = said(OFFERED)
        builtins(ask)
        opens = lambda: bool(within(120, lambda: true_in_kodi('Window.IsActive(%s)' % page))) or 'STILL not'
        out['it opens ' + where] = opens()
        if out['it opens ' + where] is not True:        # later steps start Kodi again, and its log anew (run 53109780309)
            (folder / ('kodi-watch-menu-%s.log' % where.split()[-1])).write_bytes(adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False))
            shot(folder, 'watch-menu-%s-first.png' % where.split()[-1].lower())
        if where == 'on Home':          # asked again in any case: lost because a film had only just ended, or does it never come? The first answer stays as it was
            rpc('Input.Back')
            time.sleep(5)
            builtins(ask)
            out['it opens on Home, asked again'] = opens()
        time.sleep(3)
        shot(folder, 'watch-menu-%s.png' % where.split()[-1].lower())
        rpc('Input.Back')
        told = within(30, lambda: said(OFFERED) > before)
        out['Download is offered ' + where] = bool(told) or ('not tested: no account and no free site here' if nothing else 'STILL not')
    return out


STEPS = tuple(os.environ.get('RIG_STEPS', '').split())      # only these steps of `last`; empty: all of them


def last(folder, result, size, clips):
    """What was open before the beta, and the touches on a film once more. Stop with a server that is nearly dead comes last: it may freeze Kodi."""
    port = serve(clips).server_port

    def stop():
        if video() is not None:
            rpc('Player.Stop', {'playerid': video()})
        time.sleep(3)
        builtins('Dialog.Close(all,true)', 'ActivateWindow(home)')
        time.sleep(3)
    result['failed'] = ['the round did not come to its end']
    steps = (('start_over', lambda: {'the start is over': bool(within(300, lambda: said(b'Kodi iOS startup: complete'), 3)) or 'STILL not'}),
             ('backs', lambda: backs(folder, result)), ('backs_welcome', lambda: backs_welcome(folder, result)), ('home_by_bar', lambda: home_by_bar(folder)), ('list_turned', lambda: turned_on_a_list(folder, result.setdefault('list_say', {}))),
             ('typed_search', lambda: typed_search(folder)), ('held_sideways', lambda: sideways(folder)), ('page_back', lambda: page_back(folder, result, port)), ('watch_calm', lambda: watch_calm(folder, result)),
             ('card', lambda: debrid(folder, result, port, 2)),      # the standard round for the quality card (green in run 53137830247 as card_kept)
             ('film_taps', lambda: film_taps(folder, stop, result.setdefault('film_seen', {}))), ('tv', lambda: tv_without_the_subtitle(folder, result, port)),
             ('watch_menu', lambda: watch_menu(folder, result)), ('series', lambda: series(folder, result)),
             ('update', lambda: update_page(folder, result)), ('words', lambda: no_apple_words(folder, result)), ('thrown_away', lambda: thrown_away(folder, result)))
    known = [name for name, _ in steps] + ['stop']
    if set(STEPS) - set(known):
        raise RuntimeError('the rig: no such step: %s' % ' '.join(set(STEPS) - set(known)))
    for name, step in steps:
        if STEPS and name not in STEPS and name != 'start_over' or (name.startswith(('backs', 'card')) or name in ('home_by_bar', 'list_turned', 'typed_search', 'held_sideways', 'page_back')) and name not in STEPS:       # only when asked for
            continue
        tried(result, name, step)
        if name in ('watch_calm', 'film_taps', 'watch_menu'):
            stop()
    result['not_answering'] = not_answering()      # before the last step: a freeze there is what it looks for
    result['before_the_last_step'] = {'Kodi is in front': to_front()}
    result['stop'] = {}
    if not STEPS or 'stop' in STEPS:
        slow_stop(folder, result, clips, ('fast', 'dying'))
    for way, _ in android_slow.WAYS if 'slow_stop' in result else ():
        told = result['slow_stop'].get(way, {}).get('dying', {})
        quick = told.get('back_after') is not None and told['back_after'] <= 10
        result['stop'][way] = quick or 'STILL ' + told.get('says', 'not tested')
    if result.get('apple_words'):
        result['words']['no page names an Apple thing'] = 'STILL %d' % len(result['apple_words'])
    result['failed'] = wrong(result, *(name for name, _ in steps), 'before_the_last_step', 'stop')


TABLET_PAGES = ('home', 'movies', 'tv', 'show', 'see-all', 'library', 'search', 'settings', 'accounts')      # of PAGES


SIDE_PAGES = [page for page in PAGES if page[0] in TABLET_PAGES + ('sports', 'sports-leagues')] + [      # the last two are the small add-on's (tablet_addon.py)
    ('settings-player', ['RunScript(service.kodi.windows.bootstrap,setpage,player)'], 15), ('add-ons', ['RunScript(service.kodi.windows.bootstrap,addons)'], 15)]
SECOND_SEASON = (250 / 1200, 790 / 1920)      # its chip on this tablet's show page (picture of run 53096034892)
TOP_PICTURES = {'movies': 14000, 'tv': 24000}      # windows/ui/home.py, HEROES: the list behind the big picture
SIDE_TABS = {'movies': (.379, .05), 'tv': (.54, .05)}      # on the sideways top bar. A tap also loads the page's rows; the property alone does not (run 53110472856: both empty)
REFUSED = b'refused because there are active modal dialogs'        # an info line of Kodi's: no check of errors sees it
TURNED, SCRIPT_FAULT = b'Android tablet: turned, the pages are loaded ', b'Error Type: '


SIDE_FILES = {'home': 'Home.xml', 'movies': 'Home.xml', 'tv': 'Home.xml', 'show': 'MyVideoNav.xml', 'see-all': 'MyVideoNav.xml', 'library': 'Custom_1103_Hub.xml', 'search': 'Custom_1105_Search.xml',
              'settings': 'Settings.xml', 'accounts': 'IOSAccounts', 'sports': 'IOSSports', 'sports-leagues': 'IOSSportsL', 'film': ('DialogVideoInfo.xml', 'Custom_1190_TMDbHelper.xml')}
POSTERS = ('home', 'movies', 'tv', 'show', 'see-all', 'search', 'film')


def part_lit(raw, top):
    """Per cent of the screen below this height that is lit. On the show page sideways the episodes lie there; without them it is black."""
    wide, high = struct.unpack('<II', raw[:8])
    dots = raw[len(raw) - wide * high * 4:]
    found = [max(dots[i:i + 3]) > 60 for y in range(round(top * high), high - 8, 8) for i in range(y * wide * 4, (y + 1) * wide * 4, 32)]
    return 100 * sum(found) / len(found)


def episodes_there():
    """The open show has episodes in its list, and the screen shows them: with them 17 % of its lower part is lit, without 0.3 % (run 53135621529)."""
    count = 'Container(60).NumItems'
    return rpc('XBMC.GetInfoLabels', {'labels': [count]})[count] not in ('', '0') and part_lit(adb('exec-out', 'screencap'), .6) > 3


def below_the_bar():
    """What the screen shows below the top bar: (per cent of it that is lit, per cent that has colour, its checksum). On round 53110472856 a page of posters had 22 to 37 % colour,
    the barest page of text 1.3 % light, and the two empty ones 0.0."""
    data = adb('exec-out', 'screencap')
    wide, high = struct.unpack('<II', data[:8])
    dots = data[len(data) - wide * high * 4:]
    lit = colour = count = 0
    for y in range(high * 15 // 100, high - 8, 8):
        line = dots[y * wide * 4:(y + 1) * wide * 4]
        for x in range(4, wide, 8):
            dot = line[x * 4:x * 4 + 3]
            count += 1
            if max(dot) > 60:
                lit += 1
                colour += max(dot) - min(dot) > 24
    return 100 * lit / count, 100 * colour / count, hashlib.sha256(dots[wide * 4 * (high * 15 // 100):]).hexdigest()


BAR = {'sideways': (.05, {'home': .299, 'movies': .379, 'sports': .459, 'tv': .54, 'library': .62, 'search': .7}),        # the middle of each tab on this tablet (run 53125993406)
       'upright': (.972, {'home': .281, 'movies': .368, 'sports': .456, 'tv': .543, 'library': .631, 'search': .718})}


def blue_tab(raw):
    """Which tab of the bar is blue in this picture of the screen, or None: what a person sees, not what Kodi says. Only the app's own blue counts (portrait.ACCENT, 4FA8FF)."""
    wide, high = struct.unpack('<II', raw[:8])
    dots = raw[len(raw) - wide * high * 4:]
    middle, tabs = BAR['sideways' if wide > high else 'upright']
    found = {}
    for name, at in tabs.items():
        found[name] = sum(abs(dots[i] - 79) < 9 and abs(dots[i + 1] - 168) < 9 and abs(dots[i + 2] - 255) < 9
                          for y in range(round((middle - .018) * high), round((middle + .018) * high), 2)
                          for i in range((y * wide + round((at - .035) * wide)) * 4, (y * wide + round((at + .035) * wide)) * 4, 8))
    best, second = sorted(found.values())[:-3:-1]
    return max(found, key=found.get) if best >= 15 and best > 3 * second else None


def home_by_bar(folder, times=20):
    """From TV to Home with a finger on the bar, again and again, upright and sideways: which tab is blue on the screen one second later, and three?"""
    out, say = {}, {}
    builtins('Dialog.Close(all,true)', 'ClearProperty(Portrait.Tab,home)', 'ActivateWindow(home)')
    time.sleep(8)
    look = lambda: blue_tab(adb('exec-out', 'screencap'))
    for way in ('upright', 'sideways'):
        if way == 'sideways':
            turned = turn_tablet(1)
            if turned is not True:
                out['the pages follow the turn'] = turned
                break
            time.sleep(10)
        size = shot(folder, 'bar-%s-before.png' % way)
        middle, tabs = BAR[way]
        seen = []
        for number in range(times):
            tap(size, tabs['tv'], middle)
            if not within(40, lambda: look() == 'tv', 1):
                seen.append(['no TV', 'no TV'])
                shot(folder, 'bar-%s-no-tv-%d.png' % (way, number))
                builtins('ClearProperty(Portrait.Tab,home)')
                time.sleep(3)
                continue
            time.sleep(1)
            tap(size, tabs['home'], middle)
            began, pair = time.monotonic(), []
            for wait in (1, 3):
                time.sleep(max(0, began + wait - time.monotonic()))
                pair.append(look() or 'no tab')
            seen.append(pair)
            if pair[1] != 'home':
                shot(folder, 'bar-%s-wrong-%d.png' % (way, number))
                out.setdefault('later', {})['%s %d' % (way, number)] = bool(within(20, lambda: look() == 'home', 1)) or 'for good'
        shot(folder, 'bar-%s-after.png' % way)
        say[way] = seen
        for at, when in enumerate(('1 s', '3 s')):
            wrong_ones = [pair[at] for pair in seen if pair[at] != 'home']
            say['%s, not Home after %s' % (way, when)] = len(wrong_ones)
        out[way + ': Home is on the screen 3 s after the press'] = not wrong_ones or 'STILL not, %d of %d: %s' % (len(wrong_ones), times, ', '.join(sorted(set(wrong_ones))))
    say['wrong ones came later'] = out.pop('later', {})
    back = turn_tablet(0)
    if back is not True:
        out['the pages follow it back'] = back
    (folder / 'bar.json').write_text(json.dumps(say, indent=1))
    return out


SEARCHED, SHOW_ID = 'breaking bad', 'tmdb_id=1396'
SEARCH_BOX, FIRST_SHOW = (.3, .152), (.09, .71)       # on the sideways Search page: the box, and the first poster of TV Shows (windows/ui/hubs.py, _results)
MOVIES_FOUND, SHOWS_FOUND = 5200, 5202      # the same file, MOVIES_ROW and SHOWS_ROW


def typed_search(folder):
    """The sideways Search as a person uses it, with fingers only: the box, Android's own keyboard, what is found, one of them opened, and Back to what was found."""
    out = {}
    label = lambda name: rpc('XBMC.GetInfoLabels', {'labels': [name]})[name]
    tab = lambda: blue_tab(adb('exec-out', 'screencap'))
    count = lambda ident: int(label('Container(%d).NumItems' % ident) or 0)
    adb('shell', 'settings', 'put', 'secure', 'show_ime_with_hard_keyboard', '1')
    builtins('Dialog.Close(all,true)', 'ClearProperty(Portrait.Tab,home)', 'ActivateWindow(home)')
    time.sleep(5)
    turned = turn_tablet(1)
    if turned is not True:
        return {'the pages follow the turn': turned}
    try:
        size = shot(folder, 'search-before.png')
        middle, tabs = BAR['sideways']
        tap(size, tabs['search'], middle)
        out['a tap opens Search'] = bool(within(40, lambda: tab() == 'search', 1)) or 'STILL %s' % tab()
        time.sleep(5)
        opened, confirmed = said(b'Phone keyboard: open'), said(b'Phone keyboard: confirmed')
        tap(size, *SEARCH_BOX)
        out['a tap on the box opens the keyboard'] = bool(within(20, lambda: said(b'Phone keyboard: open') > opened, 1)) or 'STILL not'
        time.sleep(4)
        out['Android shows its keyboard'] = b'mInputShown=true' in adb('shell', 'dumpsys', 'input_method') or 'STILL not'
        shot(folder, 'search-keyboard.png')
        if out['a tap on the box opens the keyboard'] is not True:
            return out
        for letter in SEARCHED:      # one at a time: a slow machine lost letters of a whole word (run 52436008984)
            adb('shell', 'input', 'text', letter.replace(' ', '%s'))
            time.sleep(1)
        shot(folder, 'search-typed.png')
        adb('shell', 'input', 'keyevent', 'KEYCODE_ENTER')
        out['Enter confirms'] = bool(within(20, lambda: said(b'Phone keyboard: confirmed') > confirmed, 1)) or 'STILL not'
        words = label('Window(home).Property(Portrait.Search.Query)')
        out['the page has the words'] = words.lower() == SEARCHED or 'STILL %r' % words
        out['shows are found'] = bool(within(60, lambda: count(SHOWS_FOUND) > 0, 2)) or 'STILL none (%d films)' % count(MOVIES_FOUND)
        time.sleep(10)
        shot(folder, 'search-found.png')
        first = label('Container(%d).ListItemAbsolute(0).Label' % SHOWS_FOUND)
        out['the first one is the show'] = first.lower() == SEARCHED or 'STILL %r' % first
        out['they are on the screen'] = below_the_bar()[1] >= 5 and tab() == 'search' or 'STILL not'
        tap(size, *FIRST_SHOW)
        out['a tap opens the show'] = bool(within(60, lambda: SHOW_ID in label('Container.FolderPath'), 2)) or 'STILL %r' % label('Container.FolderPath')
        began = time.monotonic()
        there = within(40, episodes_there, 1)
        took = time.monotonic() - began
        shot(folder, 'search-show.png')
        out['its episodes are there within 10 s'] = bool(there and took <= 10) or 'STILL not: %s' % ('%.0f s' % took if there else 'none after 40 s')
        adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')
        out['Back leads to Search'] = bool(within(20, lambda: tab() == 'search', 1)) or 'STILL %s' % tab()
        time.sleep(5)
        shot(folder, 'search-again.png')
        out['what was found is still there'] = count(SHOWS_FOUND) > 0 and below_the_bar()[1] >= 5 or 'STILL not'
    finally:
        builtins('Dialog.Close(all,true)', 'ClearProperty(Portrait.Tab,home)', 'ActivateWindow(home)')
        time.sleep(4)
        back = turn_tablet(0)
        if back is not True:
            out['the pages follow it back'] = back
    return out


# On this tablet's side, from the pictures of run 53135621529: Play on a film's page, the first episode's picture, the second season, and the arrow among the controls of a film.
FIRST_EPISODE, SEASON_TWO, FILM_BACK = (.16, .73), (.19, .59), (.115, .1)
CARDS = (('IOSWatchGet.xml', 9821), ('IOSStreamQuality.xml', 9802), ('IOSChoiceSheet.xml', 9811))      # Stream or Download: Stream (watch_get.py); the quality: 1080p (stream_quality.py); stopped part-way: Continue Watching


def signed_in(folder, result, port):
    """The pretend AllDebrid and the rig's one source, for the whole app -> the server. The app's service looks for sources as soon as a film's or a show's page is open, and for the
    next episode while one plays, so the stand-ins are there before it starts: Kodi is closed, they are written, and it starts again. Then signed in with a code, as a person does."""
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), AllDebrid)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    AllDebrid.video, AllDebrid.entered = 'http://10.0.2.2:%d/more/bars.mp4' % port, True
    library = '/data/data/%s/cache/apk/assets/addons/%s/resources/lib/' % (PACKAGE, BOOT)      # the bundled add-ons run from Kodi's unpacked APK
    adb('shell', 'am', 'force-stop', PACKAGE)
    add_text(LOWER + '/userdata/hosted_sources.off', 'rig\n')      # the rig asks no hosted site
    add_text(library + 'alldebrid.py', "\nAPI = 'http://10.0.2.2:%d'       # the rig's pretend service\n" % server.server_port)
    add_text(library + 'independent_sites.py', SEARCH_ALL)
    start(result, 'signed-in', 300)
    for file in ('alldebrid.py', 'independent_sites.py'):
        if b"the rig's" not in adb('shell', 'cat', library + file):
            raise RuntimeError('the rig: Kodi unpacked its files again, the stand-ins are gone')
    if not within(300, lambda: said(b'Kodi iOS startup: complete'), 3):
        raise RuntimeError('the app did not finish its start')
    builtins('RunScript(%s,debrid_signin_page)' % BOOT)
    if not within(60, lambda: adb('shell', 'cat %s/userdata/addon_data/%s/alldebrid.token' % (LOWER, BOOT), check=False).strip() == b'rig', 2):
        shot(folder, 'stop-not-signed-in.png')
        raise RuntimeError('the sign-in was not saved: asked %s' % sorted(set(AllDebrid.asked)))
    time.sleep(8)
    return server


def until_it_plays(folder, name, seconds=150):
    """A finger has pressed Play: answers the app's own cards until a film runs -> (it runs, the cards that came)."""
    came, end = [], time.monotonic() + seconds
    while time.monotonic() < end:
        if video() is not None and seconds_in(video()) > 1:
            return True, came
        if true_in_kodi('Window.IsActive(contextmenu)'):       # Kodi's own question: Resume from ..., its first row
            rpc('Input.Select')
            time.sleep(5)
        for window, button in CARDS:
            if true_in_kodi('Window.IsActive(%s)' % window):
                time.sleep(3)
                if window not in came:
                    came.append(window)
                    shot(folder, 'stop-%s-card-%d.png' % (name, len(came)))
                builtins('SetFocus(%d)' % button)
                time.sleep(1)
                rpc('Input.Select')
                time.sleep(5)
                break
        time.sleep(1)
    return False, came


FILM_LIST = found_films(FILM['title'])
def play_at():
    """The middle of Play on the film's page, found in the picture: the white button at the left. -> (across, down) as parts of the screen, or None. Not by a fixed place: a film that was
    played has one line more ("1080p"), and the finger went into the gap above Play (runs 53142550096, 53142906589)."""
    data = adb('exec-out', 'screencap')
    wide, high = struct.unpack('<II', data[:8])
    dots = data[len(data) - wide * high * 4:]
    column = int(wide * (.144 if wide > high else .11))      # inside the button, beside its word: sideways right of it, upright left of it (a phone's button is the narrower one)
    best = run = 0
    middle = None
    for y in range(int(high * .2), int(high * .8)):
        at = (y * wide + column) * 4
        run = run + 1 if min(dots[at:at + 3]) > 235 else 0
        if run > best:
            best, middle = run, (y - run / 2) / high
    return (.1 if wide > high else .2, middle) if best > high * .02 else None


def press_play(folder, name):
    """Takes the page's picture and presses its Play -> was there one?"""
    size, place = shot(folder, name), play_at()
    if place:
        tap(size, *place)
    return bool(place)


# A film in the list a person imported into Favourites. Its poster is a white picture of the skin, so its place is read from the screen.
FAVOURITES_FILE = LOWER + '/userdata/addon_data/%s/imported-favourites.json' % BOOT
FAVOURITES = {'items': [{'kind': 'movie', 'tmdb': FILM['tmdb'], 'title': FILM['title'], 'year': FILM['year'], 'poster': 'special://skin/extras/portrait/white.png', 'rank': 1}], 'sort': 'list'}
FAVOURITES_PAGE, MENU, VIEW_DETAILS, MENU_CANCEL = 'IOSFavourites.xml', 'IOSChoiceSheet.xml', 9812, 9840      # a held film's menu: Download, View Details, Remove from Favourites


def white_poster():
    """The middle of the white poster, found in the picture -> (across, down) as parts of the screen, or None."""
    data = adb('exec-out', 'screencap')
    wide, high = struct.unpack('<II', data[:8])
    dots = data[len(data) - wide * high * 4:]
    found = []
    for part in range(1, 50):
        x, run, best, middle = part * wide // 50, 0, 0, 0
        for y in range(0, high, 4):
            at = (y * wide + x) * 4
            run = run + 4 if min(dots[at:at + 3]) > 235 else 0
            if run > best:
                best, middle = run, y - run / 2
        if best > high * .1:
            found.append((x / wide, middle / high))
    return found[len(found) // 2] if found else None


def favourites(folder, out, held, film_there):
    """A film in Favourites by finger (086b26eb): a tap plays it, in front of the page and not behind it, and after Stop Favourites is there again. Then held: View Details, Play, the same."""
    active = lambda window: true_in_kodi('Window.IsActive(%s)' % window)
    builtins('Dialog.Close(all,true)', 'ActivateWindow(home)')
    time.sleep(5)
    builtins('RunScript(%s,favourites_page)' % BOOT)
    for way in ('tap', 'View Details'):
        name, file = 'Favourites %s, %s' % (held, way), 'favourites-%s-%s' % (held, way.split()[0].lower())
        place = None
        if within(60, lambda: active(FAVOURITES_PAGE), 1):
            time.sleep(3)
            place = white_poster()
        size = shot(folder, file + '-1-page.png')
        if not place:
            out[name + ': the film is on the page'] = 'STILL not'
            return
        if way == 'tap':
            tap(size, *place)
        else:
            at = [str(round(part * side)) for part, side in zip(place, size)]
            hold = lambda: adb('shell', 'input', 'swipe', *at, *at, '1200')      # held for 1.2 s
            hold()
            if within(20, lambda: active(MENU), 1):      # one hold opened two of them (run 53151650399): the second stood there after Cancel, and over the film
                def cancel():
                    time.sleep(2)
                    builtins('SetFocus(%d)' % MENU_CANCEL)
                    time.sleep(1)
                    rpc('Input.Select')
                    time.sleep(3)
                cancel()
                once = out[name + ': one Cancel closes the menu'] = not active(MENU) or 'STILL there'
                if once is not True:
                    shot(folder, file + '-2-after-cancel.png')
                    cancel()
                hold()
            menu = out[name + ': holding it opens the menu'] = bool(within(20, lambda: active(MENU), 1)) or 'STILL not'
            shot(folder, file + '-2-menu.png')
            if menu is not True:
                return
            time.sleep(1)
            builtins('SetFocus(%d)' % VIEW_DETAILS)
            time.sleep(1)
            rpc('Input.Select')
            if not within(90, film_there, 2):
                shot(folder, file + '-3-no-page.png')
                out[name + ': the film opens'] = 'STILL not'
                return
            time.sleep(6)
            press_play(folder, file + '-3-film.png')
        plays = until_it_plays(folder, file)[0]
        out[name + ': the film plays'] = plays or 'STILL not'
        time.sleep(6 if plays else 0)
        out[name + ': it is in front'] = true_in_kodi('Window.IsVisible(fullscreenvideo)') and not true_in_kodi('Window.IsVisible(%s)' % FAVOURITES_PAGE) or 'STILL behind'
        shot(folder, file + '-4-plays.png')
        if not plays:
            return
        rpc('Player.Stop', {'playerid': video()})
        back = within(30, lambda: active(FAVOURITES_PAGE), 1)
        time.sleep(2)
        out[name + ': Favourites is back after Stop'] = bool(back and white_poster()) or 'STILL not'
        shot(folder, file + '-5-after.png')
        if not back:
            return


def page_back(folder, result, port):
    """What every person does, on the tablet's side and with a finger: the film's page, Play, the film, its arrow, and the same page is there again and answers. Then an episode
    from the show's page. Run 53135621529 ended a film over an empty ground, but there the rig itself had closed the page before the film.
    The film is opened as a poster opens it (Action(Info) on a list). Run 53139742847 came by way of TMDb Helper's base page 1190, as View Details in Favourites does: when the film's page
    closes, TMDb Helper sends a Back for its base page, and that Back ended the film's start. c5d50629 opens it with Kodi's own window: see favourites().
    A package without sideways pages is only held upright."""
    out, say = {}, result.setdefault('page_back_say', {})
    label = lambda name: rpc('XBMC.GetInfoLabels', {'labels': [name]})[name]
    server = signed_in(folder, result, port)
    try:
        builtins('Dialog.Close(all,true)', 'ClearProperty(Portrait.Tab,home)', 'ActivateWindow(home)')
        time.sleep(5)
        film_there = lambda: true_in_kodi('Window.IsActive(movieinformation)') and below_the_bar()[0] > .5
        list_there = lambda: 'info=search' in label('Container.FolderPath') and label('Container.NumItems') not in ('', '0') and not true_in_kodi('Window.IsActive(movieinformation)')
        def film_opens():      # as a tap on a poster does it
            if within(60, list_there, 2):
                time.sleep(4)
                builtins('Action(Info)')
            return within(90, film_there, 2)
        builtins(FILM_LIST)      # upright first: the phone's own page, whose Play no round had pressed with a finger
        if film_opens():
            time.sleep(6)
            press_play(folder, 'upright-film-1-page.png')
            plays, say['upright, the cards'] = until_it_plays(folder, 'upright')
            out['Play plays, film upright'] = plays or 'STILL not'
            time.sleep(8 if plays else 0)
            shot(folder, 'upright-film-2-plays.png')
            if video() is not None:
                rpc('Player.Stop', {'playerid': video()})
                time.sleep(6)
            shot(folder, 'upright-film-3-after.png')
        else:
            shot(folder, 'upright-film-no-page.png')
            out['Play plays, film upright'] = 'STILL no page'
        builtins('Dialog.Close(all,true)', 'ActivateWindow(home)')
        time.sleep(5)
        adb('shell', 'rm -f ' + FAVOURITES_FILE, check=False)
        add_text(FAVOURITES_FILE, json.dumps(FAVOURITES))
        favourites(folder, out, 'upright', film_there)
        say['has sideways pages'] = bool(adb('shell', 'ls %s/addons/skin.arctic.fuse.3/tablet/Home.xml 2>/dev/null' % LOWER, check=False).strip())
        if not say['has sideways pages']:
            return out      # the lines under `finally` still fill it
        turned = turn_tablet(1)
        if turned is not True:
            out['the pages follow the turn'] = turned
            return out
        show_there = lambda: SHOW_ID in label('Container.FolderPath') and episodes_there()
        show = next(page for page in SIDE_PAGES if page[0] == 'show')[1]
        for name, opens, there, play in (('film', [FILM_LIST], film_there, None), ('episode', show, show_there, FIRST_EPISODE)):
            told = say[name] = {}
            where = lambda: {one: label(one) for one in ('System.CurrentWindow', 'Window.Property(xmlfile)', 'Container.FolderPath', 'Container(60).NumItems', 'ListItem.Title')}
            builtins('Dialog.Close(all,true)', *opens)
            if not (film_opens() if name == 'film' else within(90, there, 2)):
                shot(folder, 'stop-%s-no-page.png' % name)
                out['the page opens, ' + name] = 'STILL not: %s' % where()
                continue
            time.sleep(6)
            size = shot(folder, 'stop-%s-1-page.png' % name)
            told['before'] = where()
            tap(size, *(play or play_at() or BESIDE))
            plays, told['cards'] = until_it_plays(folder, name)
            out['Play plays, ' + name] = plays or 'STILL not'
            if not plays:
                shot(folder, 'stop-%s-does-not-play.png' % name)
                continue
            time.sleep(12)
            size = shot(folder, 'stop-%s-2-plays.png' % name)
            tap(size, *BESIDE)
            out['the controls come, ' + name] = bool(within(6, lambda: true_in_kodi('Window.IsActive(%d)' % CONTROLS))) or 'STILL not'
            tap(size, *FILM_BACK)
            out['the arrow ends it, ' + name] = bool(within(20, lambda: video() is None, 1)) or 'STILL plays'
            if out['the arrow ends it, ' + name] is not True:
                rpc('Player.Stop', {'playerid': video()})
            began = time.monotonic()
            back = within(30, lambda: there() or name == 'film' and list_there(), 1)      # Kodi's own Play closes the film's page: then the list it was opened from is there
            told['back after'] = round(time.monotonic() - began, 1)
            time.sleep(4)
            size = shot(folder, 'stop-%s-3-after.png' % name)
            told['after'] = where()
            if name == 'film':
                told['on'] = 'the film\'s page' if film_there() else 'the list it was opened from' if list_there() else 'neither'
                same = told['on'] != 'neither' and below_the_bar()[0] > .5 and told['before']['ListItem.Title'] == told['after']['ListItem.Title']
            else:
                same = there() and all(told['before'][one] == told['after'][one] for one in ('Container.FolderPath', 'Window.Property(xmlfile)'))
            out['the same page is back, ' + name] = bool(back and same) or 'STILL %s' % told['after']
            out['it is still sideways, ' + name] = size[0] > size[1] or 'STILL upright'
            if out['the same page is back, ' + name] is not True:
                continue
            if name == 'film':      # the page answers: Play once more
                if not film_there():
                    builtins('Action(Info)')
                    within(60, film_there, 1)
                    time.sleep(4)
                press_play(folder, 'stop-film-4-page.png')
                out['it answers a tap, film'] = until_it_plays(folder, 'film-again')[0] or 'STILL not'
                shot(folder, 'stop-film-5-again.png')
                if video() is not None:
                    rpc('Player.Stop', {'playerid': video()})
                time.sleep(6)
            else:
                tap(size, *SEASON_TWO)
                out['it answers a tap, episode'] = bool(within(30, lambda: label('Container(60).ListItemAbsolute(0).Season') == '2' and episodes_there(), 1)) or 'STILL not'
                shot(folder, 'stop-episode-4-season-2.png')
        favourites(folder, out, 'sideways', film_there)
    finally:
        try:
            if video() is not None:
                rpc('Player.Stop', {'playerid': video()})
            real = sorted({site.decode() for site in re.findall(rb'own: find site=(\S+)', adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False))} - {'fixture'})
            out['no real site is asked'] = not real or 'the test: %d were asked' % len(real)
            builtins('Dialog.Close(all,true)', 'ClearProperty(Portrait.Tab,home)', 'ActivateWindow(home)')
            time.sleep(4)
            turn_tablet(0)
        finally:
            server.shutdown()
            server.server_close()
    return out


def really_open(name, label, seen):
    """True when this page itself is on the screen, with something in it. seen: what the pages before it looked like."""
    file = label('Window.Property(xmlfile)').replace('\\', '/').split('/')[-1]
    lit, colour, looks = below_the_bar()
    tab = blue_tab(adb('exec-out', 'screencap'))        # the picture has the last word: TV stood there under the name of Home (run 53125993406)
    same = next((other for other, one in seen.items() if one == looks), None)
    seen[name] = looks
    if name in SIDE_FILES and not file.startswith(SIDE_FILES[name]) or name not in SIDE_FILES and file == 'Home.xml':
        return 'STILL %s' % (file or 'another window')
    if same:
        return 'STILL the picture of %s' % same
    if name in BAR['upright'][1] and tab != name or name not in BAR['upright'][1] and tab in ('home', 'movies', 'tv'):
        return 'STILL %s on the screen' % (tab or 'no tab')
    if lit < .5 or name in POSTERS and colour < 8:
        return 'STILL empty: %.1f %% lit, %.1f %% coloured' % (lit, colour)
    if name in TOP_PICTURES and label('Container(%d).NumItems' % TOP_PICTURES[name]) in ('', '0'):
        return 'STILL no top picture'
    return True


def turn_tablet(to, seconds=60):
    """Turns it as a hand would (1: on its side, 0: back) -> True when the app has loaded the pages for that direction."""
    words = TURNED + (b'sideways' if to else b'upright')
    before = said(words)
    adb('shell', 'settings', 'put', 'system', 'accelerometer_rotation', '0')
    adb('shell', 'settings', 'put', 'system', 'user_rotation', str(to))
    end = time.monotonic() + seconds
    while said(words) == before:
        if time.monotonic() > end:
            return 'STILL not after %d s' % seconds
        time.sleep(2)
    time.sleep(8)           # the skin is loaded again
    return True


def turned_on_a_list(folder, say):
    """A list of films is open, the tablet is turned, then a show is opened: once when the list is all there, once a second after it was asked for. On the Mobile lead's PC the
    show stayed black with the list's title, once, when the turn came while the list was loading. Starts upright and ends upright."""
    label = lambda name: rpc('XBMC.GetInfoLabels', {'labels': [name]})[name]
    now = lambda: {name: label('Container.' + name) for name in ('FolderPath', 'NumItems', 'Content')}
    is_open = lambda: 'info=seasons' in label('Container.FolderPath') and label('Container.Content') == 'seasons'
    pages, out = {page[0]: page for page in PAGES}, {}
    for way in ('all there', 'still loading'):
        name, told = 'turned with the list ' + way, {}
        say[name] = told
        builtins('Dialog.Close(all,true)', 'ClearProperty(Portrait.Tab,home)', 'ActivateWindow(home)')
        time.sleep(4)
        builtins(*pages['see-all'][1])
        if way == 'still loading':
            time.sleep(1)
        elif not within(60, lambda: label('Container.Content') == 'movies' and label('Container.NumItems') not in ('', '0')):
            out[name] = 'the test: the list did not come'
            continue
        told['before the turn'] = now()
        if way == 'still loading' and told['before the turn']['Content'] == 'movies':
            told['note'] = 'the list was quicker than the turn'
        turned = turn_tablet(1)
        if turned is True:
            time.sleep(10)
            told['after the turn'] = now()
            builtins(*pages['show'][1])
            first = within(60, is_open)
            told['the show'] = now()
            time.sleep(15)          # the episodes come after the seasons
            shot(folder, 'side-show-%s.png' % way.replace(' ', '-'))
            out['a show opens, ' + name] = True if first else 'STILL %s' % told['the show']
            if first:
                out['its episodes are on the screen, ' + name] = part_lit(adb('exec-out', 'screencap'), .67) > 1 or 'STILL none'
            if not first:      # does a person get out of it alone?
                builtins(*pages['show'][1])
                told['opened a second time'] = 'it opens' if within(60, is_open) else 'STILL not: %s' % now()
                shot(folder, 'side-show-%s-again.png' % way.replace(' ', '-'))
        else:
            out[name] = turned
        builtins('Dialog.Close(all,true)', 'ActivateWindow(home)')
        time.sleep(4)
        back = turn_tablet(0) if turned is True else True
        if back is not True:
            out[name + ', and back'] = back
            break
    return out


def sideways(folder):
    """The same tablet held sideways: its pages follow, each kind opens with no fault of a script, and it turns back."""
    builtins('Dialog.Close(all,true)', 'ClearProperty(Portrait.Tab,home)', 'ActivateWindow(home)')
    time.sleep(4)
    builtins('SetProperty(Portrait.Tab,movies,home)')       # upright on Movies, then turned: nothing has marked the tab as opened (the Mobile lead's finding, run 53110472856)
    time.sleep(15)
    out, label = {'the pages follow the turn': turn_tablet(1)}, lambda name: rpc('XBMC.GetInfoLabels', {'labels': [name]})[name]
    seen = {}
    if out['the pages follow the turn'] is True:
        time.sleep(40)
        size = shot(folder, 'side-movies-turned.png')
        out['Movies, turned while it is open'] = really_open('movies', label, {})
        for name in SIDE_TABS:
            builtins('ClearProperty(Portrait.Tab,home)', 'ActivateWindow(home)', 'ClearProperty(Portrait.Seen.%s,home)' % name, 'ReplaceWindow(1103)')      # from Library's bar; no mark left from a way before
            time.sleep(12)
            tap(size, *SIDE_TABS[name])
            time.sleep(40)
            shot(folder, 'side-%s-from-library.png' % name)
            out[name + ', tapped on Library'] = really_open(name, label, {})
        for name, commands, seconds in SIDE_PAGES + [('film', [], 40)]:
            faults = said(SCRIPT_FAULT)
            if name in SIDE_TABS:
                builtins('Dialog.Close(all,true)', 'ClearProperty(Portrait.Tab,home)', 'ActivateWindow(home)', 'ClearProperty(Portrait.Seen.%s,home)' % name)
                time.sleep(4)
                tap(size, *SIDE_TABS[name])
                seconds = 40
            else:
                builtins('Dialog.Close(all,true)', *(['ClearProperty(Portrait.Tab,home)'] if name == 'home' else []), *commands)      # else TV stays open from the step before
            if name == 'film':
                film_opens(FILM['title'])
            time.sleep(seconds)
            picture = size = shot(folder, 'side-%s.png' % name)
            if name in SIDE_TABS:
                tab = label('Window(home).Property(Portrait.Tab)')
                out['a tap opens ' + name] = tab == name or 'STILL %s' % (tab or 'Home')
            if name == 'show':      # run 53110472856: after a minute the picture still was the film list from before
                path = label('Container.FolderPath')
                out['the show is open'] = 'info=seasons' in path or 'STILL %s' % path
                counted = next(n for n in range(30) if label('Container(50).ListItemAbsolute(%d).Season' % n) != str(n + 1))      # as the page counts: 1, 2, 3 ... from the front; the words themselves are in the picture
                out['five seasons are counted'] = counted == 5 or 'STILL %d, of %s in the list' % (counted, label('Container(50).NumItems'))      # Breaking Bad; the page once said 7, with Specials and Groups
                out['the show was not refused'] = not said(REFUSED) or 'STILL: a card was open'
            out[name + ' is really open'] = really_open(name, label, seen)
            out[name + ' is sideways'] = picture[0] > picture[1] or 'STILL upright'
            out[name + ' has no fault'] = said(SCRIPT_FAULT) == faults or 'a script failed: see kodi.log'
        # A film keeps the phone's player, which lies in 1080i and not in the sideways folder: it has to be found there, with its controls.
        builtins('Dialog.Close(all,true)', 'PlayMedia(%s)' % FILM_URL)
        try:
            played(folder, 'side', 60)
            size = shot(folder, 'side-film-plays.png')
            tap(size, *BESIDE)
            out['a tap opens the phone\'s controls'] = bool(within(6, lambda: true_in_kodi('Window.IsActive(%d)' % CONTROLS))) or 'STILL not'
            shot(folder, 'side-film-controls.png')
            out['a film plays'] = True
        except Died:
            raise
        except Exception as error:
            out['a film plays'] = 'STILL not: %s' % error
        builtins('PlayerControl(Stop)')
        gone = within(20, lambda: video() is None and not true_in_kodi('Window.IsActive(%d)' % FILM_ALONE), 1)
        if out['a film plays'] is True:
            out['Stop ends the film'] = bool(gone) or 'STILL there'
        time.sleep(6)
        size = shot(folder, 'side-film-stopped.png')
        out['it is still sideways after Stop'] = size[0] > size[1] or 'STILL upright'
        builtins('Dialog.Close(all,true)', 'ClearProperty(Portrait.Tab,home)', 'ActivateWindow(home)')
        time.sleep(4)
    out['the pages follow it back'] = turn_tablet(0) if out['the pages follow the turn'] is True else 'not tested: they did not turn'
    picture = shot(folder, 'side-back.png')
    out['Home is upright again'] = picture[0] < picture[1] or 'STILL sideways'
    return out


def tablet(folder, result, size, clips):
    """A tablet held upright: are its pages drawn in the tablet's own size, and a picture of each kind. Last a film with its quality card, and the film itself."""
    dense = adb('shell', 'wm', 'density', check=False).decode(errors='replace')
    density = int((re.findall(r'\d+', dense) or ['0'])[-1])
    result['tablet_say'] = {'screen': size, 'density': density, 'dp': round(min(size) * 160 / density) if density else None}
    wide = round(min(size) * 160 / density * 1080 / 402 / 2) * 2 if density else 0      # tablet.size
    drawn = re.findall(rb'pages drawn (\d+) x (\d+)', adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False))
    result['tablet_say']['pages drawn'] = [[int(n) for n in one] for one in drawn]
    out = result['tablet'] = {'the pages are as wide as the tablet': any(int(one[0]) == wide for one in drawn) or 'STILL not %d' % wide}
    film = ('film', [], 40)
    for name, commands, seconds in [page for page in PAGES if page[0] in TABLET_PAGES] + [film]:
        builtins('Dialog.Close(all,true)', *commands)
        if name == 'film':
            film_opens(FILM['title'])
        time.sleep(seconds)
        picture = shot(folder, 'tablet-%s.png' % name)
        out[name + ' is upright'] = picture[0] < picture[1] or 'STILL sideways'
        if name != 'home':
            out[name + ' opens'] = (name in ('movies', 'tv') or not on_home()) or 'STILL Home'
        if name == 'show':      # the Mobile lead's question: does another season open at its first episode or at its last? The picture tells
            tap(size, *SECOND_SEASON)
            time.sleep(25)
            shot(folder, 'tablet-show-season-2.png')
    # Sideways, a show opened after a list of films kept showing that list (run 53110472856). Upright the show had always come first: is it the turn, or the order?
    lists = {page[0]: page for page in PAGES}
    for name in ('see-all', 'show'):
        builtins('Dialog.Close(all,true)', *lists[name][1])
        time.sleep(lists[name][2])
    shot(folder, 'tablet-show-after-a-list.png')
    path = rpc('XBMC.GetInfoLabels', {'labels': ['Container.FolderPath']})['Container.FolderPath']
    out['a show opens after a list of films'] = 'info=seasons' in path or 'STILL %s' % path
    builtins('Dialog.Close(all,true)', 'ClearProperty(Portrait.Tab,home)', 'ActivateWindow(home)')
    time.sleep(4)
    tried(result, 'series', lambda: series(folder, result))
    port = serve(clips).server_port
    # Only a package made with --sideways has these pages.
    there = bool(adb('shell', 'ls %s/addons/skin.arctic.fuse.3/tablet/Home.xml 2>/dev/null' % LOWER, check=False).strip())
    result['tablet_say']['has sideways pages'] = there
    if there:
        tried(result, 'sideways', lambda: sideways(folder))
        tried(result, 'list_turned', lambda: turned_on_a_list(folder, result.setdefault('list_say', {})))
    try:
        debrid(folder, result, port)
        out['the film plays'] = True
    except Exception as error:
        out['the film plays'] = 'STILL not: %s' % error
        if not alive():
            raise Died('Kodi died on the quality card')
    result['failed'] = wrong(result, 'tablet', 'series', 'sideways', 'list_turned')


def playback(folder, result, size, clips):
    """Does video get through? The rig's own test videos over HTTP (as a debrid link comes), then a free Live TV and a free sports channel."""
    server = serve(clips)
    done = result['playback'] = {}

    def attempt(name, open_it, seconds, seek=None):
        try:
            apart = said(APART)
            done[name] = played(folder, name, seconds, seek, open_it())
            done[name]['sound_apart'] = said(APART) - apart
            if done[name]['sound_apart'] > 20:          # a jump at the start gives four lines; AWSN's ads, with their sound twice, gave 234
                raise RuntimeError('sound and picture drift apart: %s' % done[name])
        except Exception as error:
            done[name] = 'failed: %s' % error
            shot(folder, 'play-%s-failed.png' % name)
            if not alive():
                raise Died('Kodi died playing ' + name)
        return isinstance(done[name], dict)

    def stop():
        if video() is not None:
            rpc('Player.Stop', {'playerid': video()})
        time.sleep(5)
        builtins('Dialog.Close(all,true)', 'ActivateWindow(home)')
        time.sleep(5)
        width, height = shot(folder, 'after-video.png')
        if width > height:
            result['stayed_sideways'] = True
    if result['kodi_library'] != 'official' and (Path(clips) / 'more/bars.mp4').is_file():      # first: the round may end early
        tried(result, 'film_taps', lambda: film_taps(folder, stop, result.setdefault('film_seen', {})))
    result['knocks'] = knocks()
    for path in sorted(p for p in Path(clips).iterdir() if p.is_file()):
        plays = attempt(path.stem, lambda: builtins('PlayMedia(http://127.0.0.1:8099/%s)' % path.name), 60, 40)
        if path.stem == 'hevc10' and plays and result['kodi_library'] != 'official':
            result['reload_in_video'] = reload_in_video(stop)
            continue
        if path.stem == 'h264' and video() is not None:        # Back during a video: what a person sees
            adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')
            time.sleep(4)
            shot(folder, 'play-back.png')
            result['back_in_video'] = {'window': rpc('GUI.GetProperties', {'properties': ['currentwindow']})['currentwindow'], 'still_playing': video() is not None}
        stop()
    for name, playlist in (('ad-break', 'channel'), ('ad-two-sounds', 'two'), ('ad-notes', 'notes'), ('ad-low-clock', 'low')):       # ten seconds of show, then an ad as new tracks: it must play on
        if not (Path(clips) / 'ad' / (playlist + '.m3u8')).is_file():
            continue
        expected = b'the clock steps back' if playlist == 'low' else b'Live: new track'
        new, anew = said(expected), said(b'stream change')
        Clips.asked.clear()
        if playlist == 'low':           # Kodi writes FFmpeg's own lines only into its detailed log
            detailed(True)
        attempt(name, lambda: builtins('PlayMedia(http://127.0.0.1:8099/ad/%s.m3u8)' % playlist), 60)
        if playlist == 'low':
            detailed(False)
        result.setdefault('ad_pieces', {})[name] = [' '.join(piece).strip() for piece in Clips.asked]
        if isinstance(done[name], dict) and said(expected) == new:
            done[name] = 'failed: the ad did not come as it should, so nothing was tested'
        elif isinstance(done[name], dict) and said(b'stream change') > anew:
            done[name] = 'failed: Kodi opened the channel anew at the ad: %s' % done[name]
        stop()
    if result['kodi_library'] != 'official' and isinstance(done.get('h264'), dict):
        try:
            result['decoder_dies'] = decoder_dies(lambda: builtins('PlayMedia(http://127.0.0.1:8099/h264.mp4)'), stop)
        except Exception as error:
            result['decoder_dies'] = {'the test: %s' % error: False}
        if not alive():
            raise Died('Kodi died with the video decoder')
    if (Path(clips) / 'more/bars.mp4').is_file():
        try:
            result['filling'] = filling(folder, stop)
        except Exception as error:
            result['filling'] = 'failed: %s' % error
            if not alive():
                raise Died('Kodi died filling the screen')
        if result['kodi_library'] != 'official':
            try:
                result['pinch'] = pinching(folder, stop)
            except Exception as error:
                result['pinch'] = {'the test: %s' % error: False}
                if not alive():
                    raise Died('Kodi died at a pinch')
    try:
        if result['kodi_library'] != 'official' and 'ad-break' in done:
            result['skip_in_ad'] = skip_in_ad(folder, stop)
    except Exception as error:
        result['skip_in_ad'] = 'failed: %s' % error
        if not alive():
            raise Died('Kodi died skipping after an ad')
    try:
        if result['kodi_library'] != 'official' and 'ad-break' in done:
            result['late_picture'] = late_picture(folder, stop)
    except Exception as error:
        result['late_picture'] = 'failed: %s' % error
        if not alive():
            raise Died('Kodi died when the picture came late before an ad')
    try:
        result['live_hiccup'] = live_hiccup(folder, stop)
    except Exception as error:
        result['live_hiccup'] = {'the test': str(error)}
        if not alive():
            raise Died('Kodi died after a live channel stood still')
    try:
        result['tv'] = play_on_tv(folder, size, server.server_port)
    except Exception as error:
        result['tv'] = 'failed: %s' % error
        shot(folder, 'tv-failed.png')
        if not alive():
            raise Died('Kodi died in Play on TV')
    stop()
    for name, (reach, seconds, cards) in CHANNELS.items():
        for number, card in enumerate(cards, 1):
            if name == 'sports':
                builtins('RunScript(%s,sports)' % BOOT)
                time.sleep(30)
            lists = said(BUILT)
            asked = time.monotonic()
            reach(size)
            while said(BUILT) == lists and time.monotonic() < asked + 90:       # the first list fetches the TV guide too: 43 s in run 51486743403
                time.sleep(1)
            result.setdefault('list_seconds', {})['%s-%d' % (name, number)] = round(time.monotonic() - asked, 1)
            time.sleep(seconds)
            shot(folder, 'play-%s-list.png' % name)
            taps, key = [], '%s-%d' % (name, number)
            detailed(True)        # what the player does when the sound falls behind (AND-22)
            try:
                ok = attempt(key, lambda: tap_channel(size, card, taps), 75)
            finally:
                if alive():
                    detailed(False)
            if ok:
                done[key]['taps'] = len(taps)
            stop()
            if ok:              # a free channel can be off the air: the second is tried only then
                break
    try:
        debrid(folder, result, server.server_port)
    except Exception as error:
        result['debrid']['error'] = str(error)
        shot(folder, 'debrid-failed.png')
        if not alive():
            raise Died('Kodi died playing through debrid')
    stop()
    result['failed'] = [n for n, value in done.items() if isinstance(value, str) and not n.startswith(('live', 'sports'))] + \
        [n for n in CHANNELS if not any(isinstance(value, dict) for key, value in done.items() if key.startswith(n))]
    if isinstance(result['tv'], str):
        result['failed'].append('Play on TV')
    if not result['debrid'].get('nothing_plays_signed_out'):
        result['failed'].append('debrid: signed out')
    if 'play' not in result['debrid']:
        result['failed'].append('debrid: play')
    if result.get('back_in_video', {}).get('still_playing'):
        result['failed'].append('Back does not stop the video')
    if result['kodi_library'] != 'official':       # only our own Kodi turns the screen (DEC-AND-005)
        result['failed'] += ['upright: ' + n for n, value in done.items() if isinstance(value, dict) and not value['sideways']]
        if not result['debrid'].get('play', {}).get('sideways', True):
            result['failed'].append('upright: debrid')
        result['failed'] += ['the video decoder dies: not ' + n for n, value in result.get('decoder_dies', {}).items() if not value]
        result['failed'] += ['live hiccup, %s: %s' % (n, value) for n, value in result['live_hiccup'].items() if not isinstance(value, float)]
        result['failed'] += ['skin reload in a video: not ' + n for n, value in result.get('reload_in_video', {}).items() if not value]
        if said(SIDEWAYS_FONTS):
            result['failed'].append('the pages took the sideways fonts')
        if not result['knocks']['still_announces'] or not heard('done'):
            result['failed'].append('Kodi stopped announcing')
        result['failed'] += wrong(result, 'film_taps', 'pinch')
        if result.get('skip_in_ad', True) is not True:
            result['failed'].append('a skip after an ad: ' + result['skip_in_ad'])
        if result.get('late_picture', True) is not True:
            result['failed'].append('a late picture before an ad: ' + result['late_picture'])
        if isinstance(result.get('filling'), str):
            result['failed'].append('filling the screen: ' + result['filling'])
        if result.get('stayed_sideways'):
            result['failed'].append('the pages stayed sideways after a video')


OWN_LIST = LOWER + '/addons/skin.arctic.fuse.3/extras/tablet-files.json'      # skin_extras.LIST: written last, when every page is there
BROUGHT = b'; our own files: '


def turned_at_once(folder, name, say):
    """A turn in a start of its own: the tablet's pages, or upright as before. Kodi reads the line for the folder `tablet` in the skin's addon.xml only when it starts, and the first
    start after an update writes that line: a turn there could show Fuse's own wide page instead (the Mobile lead's question)."""
    turned = turn_tablet(1)
    time.sleep(10)
    picture = shot(folder, 'turned-%s.png' % name)
    ours = true_in_kodi('Control.IsVisible(102)')        # Movies in the top bar (home.py, TAB_IDS): in no other Home. Kodi names the page without its folder (run 53125993406)
    say['turned in the %s start' % name] = {'the app turned its pages': turned, "the tablet's Home": ours, 'screen': picture}
    if turned is not True:
        adb('shell', 'settings', 'put', 'system', 'user_rotation', '0')
        time.sleep(4)
        return picture[0] < picture[1] or 'STILL sideways, and the pages did not follow'
    right = ours or 'STILL not the tablet\'s page'
    back = turn_tablet(0)
    return right if right is not True else back


CHECKED = b'Kodi iOS portrait files checked'      # at every start, when the upright pages are right


def renewed(abi, assets, library):
    """The step `update`: an older package is set up; these assets are installed over it with the same key, as an update is. Are the upright pages drawn anew, once, and is all still there?
    On a tablet also: do the sideways pages come, and do they work?"""
    def step(folder, result, size, clips):
        serve(clips)
        read = lambda path: adb('shell', 'cat', path, check=False).strip()
        number = lambda: int((re.findall(rb'"build": (\d+)', read(UNPACKED + '/assets/addons/%s/build.json' % BOOT)) or [b'0'])[0])
        out, say = result.setdefault('renewed', {}), result.setdefault('renewed_say', {})
        made, say['older app'] = read(PAGES_MADE), number()
        wide = size[0] / size[1] > .6          # a tablet; a phone is at most 9 : 16
        if wide:
            out['the older app has no sideways pages'] = not read(OWN_LIST) or 'the test: they are there already'
        close_kodi(folder, 'older')
        adb('install', '--no-incremental', '-g', '-r', portrait(abi, assets, library), timeout=600)
        began = time.monotonic()
        start(result, 'update', 420)
        out['Home comes'] = bool(within(420, on_home, 3)) or 'STILL not'
        say['seconds to Home'] = round(time.monotonic() - began)
        out['the upright pages are drawn anew'] = bool(made and within(600, lambda: read(PAGES_MADE) not in (b'', made), 5)) or 'STILL not'
        say['seconds to the new pages'] = round(time.monotonic() - began)
        say['new app'] = number()
        out['it is the newer app'] = say['new app'] > say['older app'] > 0 or 'the test: %(older app)s, then %(new app)s' % say
        time.sleep(60)          # the one reload of the skin, on a quiet Home
        log = read(LOWER + '/temp/kodi.log')
        say['first start'] = [line.decode(errors='replace')[-200:] for line in log.splitlines() if CHECKED in line]
        out['the set-up does not stop'] = b'"event":"failure"' not in log or 'STILL: see kodi-update.log'
        out['the welcome page does not come again'] = b'deferred' in read(WELCOME) and on_home() or 'STILL'
        shot(folder, 'update-home.png')
        builtins('SetProperty(Portrait.Tab,movies,home)')
        time.sleep(20)
        shot(folder, 'update-movies.png')
        builtins('ClearProperty(Portrait.Tab,home)')
        if wide:
            out['the sideways pages come with the update'] = bool(within(600, lambda: read(OWN_LIST), 5)) or 'STILL not'
            out['a turn in the first start'] = turned_at_once(folder, 'first', say)
        made = read(PAGES_MADE)
        close_kodi(folder, 'update')
        start(result, 'next', 300)
        out['Home comes again'] = bool(within(240, on_home, 3)) or 'STILL not'
        out['the next start draws nothing'] = bool(within(300, lambda: said(CHECKED), 5)) and read(PAGES_MADE) == made or 'STILL'
        say['next start'] = [line.decode(errors='replace')[-200:] for line in read(LOWER + '/temp/kodi.log').splitlines() if CHECKED in line]
        if wide:
            out['the next start brings no sideways page again'] = not said(BROUGHT) or 'STILL'
            out['the same turn in the second start'] = turned_at_once(folder, 'second', say)
        try:
            builtins('PlayMedia(%s)' % FILM_URL)
            played(folder, 'update', 60)
            shot(folder, 'update-film.png')
            out['a film plays'] = True
        except Died:
            raise
        except Exception as error:
            out['a film plays'] = 'STILL not: %s' % error
        builtins('PlayerControl(Stop)')
        time.sleep(5)
        if wide:
            tried(result, 'sideways', lambda: sideways(folder))
        result['failed'] = wrong(result, 'renewed', *['sideways'] * wide)
    return step


def first_starts(abi, assets, library, times=5):
    """The step `first`: the app is taken off and put on again, started, and watched for 30 s. Does it end by itself? On the iPhone it did in some first starts: two threads restart the
    timer that saves the skin's settings (CSkinSettingUpdateHandler::TriggerSave), and Android has the same C++."""
    def step(folder, result, size, clips):
        out, say, apk = result.setdefault('first_starts', {}), result.setdefault('first_starts_say', []), portrait(abi, assets, library)
        for number in range(1, times + 1):
            adb('uninstall', PACKAGE, timeout=300)
            adb('logcat', '-b', 'crash', '-c', check=False)
            adb('install', '--no-incremental', '-g', apk, timeout=600)
            adb('shell', 'appops', 'set', PACKAGE, 'MANAGE_EXTERNAL_STORAGE', 'allow', check=False)
            began, name = time.monotonic(), 'first start %d' % number
            try:
                start(result, name, 420)
                answers, own = round(time.monotonic() - began, 1), adb('shell', 'pidof', PACKAGE, check=False).strip()
                end = time.monotonic() + 30
                while time.monotonic() < end:
                    if not alive() or adb('shell', 'pidof', PACKAGE, check=False).strip() not in (own, b''):
                        raise Died('ended %.0f s after the start' % (time.monotonic() - began))
                    time.sleep(1)
                out[name] = True
                say.append({'answers after': answers, 'watched': 30})
            except Exception as error:
                out[name] = 'STILL %s' % error
                (folder / ('crash-%d.txt' % number)).write_bytes(adb('logcat', '-b', 'crash', '-d', check=False) + adb('shell', 'cat /data/tombstones/tombstone_* 2>/dev/null | head -c 400000', check=False))
            shot(folder, 'first-%d.png' % number)
            (folder / ('kodi-first-%d.log' % number)).write_bytes(adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False))
        result['failed'] = wrong(result, 'first_starts')
    return step


def pages(abi, assets, library=None, clips=None, then=None):
    """The app's first start, then either its pages (tour) or, with a folder of test videos, playback or another step (then)."""
    folder = HOME / 'evidence'
    folder.mkdir(parents=True, exist_ok=True)
    result = {'abi': abi, 'passed': False, 'stages': [], 'pages': {}}
    log = lambda: adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False)
    try:
        result['android'] = adb('shell', 'getprop', 'ro.build.version.sdk').decode().strip()
        as_root()
        adb('shell', 'settings', 'put', 'global', 'hide_error_dialogs', '1', check=False)      # first of all: "System UI isn't responding" comes while the slow machine still starts
        adb('logcat', '-G', '16M', check=False)      # not_answering() needs the whole round
        if PACKAGE in adb('shell', 'pm', 'list', 'packages', PACKAGE).decode():
            raise RuntimeError('Kodi is already installed: use a clean emulator')
        apk = portrait(abi, assets, library)
        result['kodi_library'] = hashlib.sha256(Path(library).read_bytes()).hexdigest() if library else 'official'
        result['apk_mb'] = round(apk.stat().st_size / 1e6)
        adb('install', '--no-incremental', '-g', apk, timeout=600)       # one thing less to go wrong; it did not cause Android 16's crash at the start (docs/ANDROID-ROADMAP.md A5)
        adb('shell', 'settings', 'put', 'secure', 'immersive_mode_confirmations', 'confirmed', check=False)
        calm(result)
        if not no_boxes(result):
            raise RuntimeError("the rig: Android's own window lies over the app and does not close")
        adb('shell', 'appops', 'set', PACKAGE, 'MANAGE_EXTERNAL_STORAGE', 'allow', check=False)
        began = time.monotonic()
        result['application'] = start(result, 'first', 420)
        result['first_start_seconds'] = round(time.monotonic() - began, 1)
        # First-run set-up copies the skin, writes the pages and loads the first rows. Pictures on the way show where it stops if it does.
        ready, shots = '%s/userdata/addon_data/%s/startup-ready.json' % (LOWER, BOOT), 0
        while time.monotonic() - began < 900:      # Android 14 on two cores was at 82 and 89 % after 540 s (run 52436008984)
            if not alive():
                raise Died('Kodi died during first-run set-up')
            no_boxes(result, 1)
            shot(folder, 'setup-%02d.png' % shots)
            shots += 1
            if adb('shell', 'cat', ready, check=False).strip():
                break
            failed = [line for line in log().splitlines() if b'"component":"startup"' in line and b'"event":"failure"' in line]
            if failed:
                found = re.search(rb'"message":"([^"]*)"', failed[-1])
                raise RuntimeError('first-run set-up failed: %s' % (found[1].decode(errors='replace') if found else 'see kodi.log'))
            time.sleep(15)
        else:
            raise RuntimeError('first-run set-up did not finish')
        result['setup_seconds'] = round(time.monotonic() - began, 1)
        for number in range(4):            # the rows, the one skin reload, then the Welcome page
            time.sleep(15)
            shot(folder, 'welcome-%d.png' % number)
        if not on_home():
            leave(result, 'welcome', lambda: rpc('Input.Back'))
        shot(folder, 'after-back.png')
        began = time.monotonic()           # the first lists take minutes under ARM translation (run 51476101445: Movies and TV photographed half loaded)
        while b'copies made or refreshed' not in log() and time.monotonic() - began < 300:
            time.sleep(10)
        result['first_lists_seconds'] = round(time.monotonic() - began, 1)
        size = tuple(int(n) for n in re.findall(rb'(\d+)x(\d+)', adb('shell', 'wm', 'size'))[-1])
        if not no_boxes(result):
            raise RuntimeError("the rig: Android's own window lies over the app and does not close")
        (then or playback if clips else tour)(folder, result, size, *((clips,) if clips else ()))
        if 'not_answering' not in result:      # the short round has asked before its last step
            rpc('JSONRPC.Ping')
            result['not_answering'] = not_answering()
        if any(name.split(':')[0] == PACKAGE for name in result['not_answering']):
            result['failed'].append('Android says that Kodi was not responding')
        result['failed'] += ['STILL the old picture after Back: ' + page for page in result.get('old_pictures', ())]
        result['passed'] = not result['failed']
    except Exception as error:
        result['error'] = str(error)
        try:
            shot(folder, 'failure.png')
        except Exception:
            pass
    text = log()
    (folder / 'kodi.log').write_bytes(text)
    (folder / 'logcat.txt').write_bytes(adb('logcat', '-b', 'all', '-d', check=False))
    real_sites(result)
    if result['searches at real sites']:
        result.setdefault('failed', []).append('the test: real sites were asked, %d times' % result['searches at real sites'])
        result['passed'] = False
    result['problems'] = problems(text)
    (folder / 'result.json').write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))
    return 0 if result['passed'] else 1


def run(abi, upright_copy, source):
    folder = HOME / 'evidence'
    folder.mkdir(parents=True, exist_ok=True)
    result = {'abi': abi, 'portrait_copy': upright_copy, 'passed': False}
    try:
        result['android'] = adb('shell', 'getprop', 'ro.build.version.sdk').decode().strip()
        result['device_abis'] = adb('shell', 'getprop', 'ro.product.cpu.abilist').decode().strip()
        if PACKAGE in adb('shell', 'pm', 'list', 'packages', PACKAGE).decode():
            raise RuntimeError('Kodi is already installed: use a clean emulator')
        adb('install', '--no-incremental', '-g', portrait(abi) if upright_copy else fetch(abi), timeout=300)
        adb('shell', 'settings', 'put', 'secure', 'immersive_mode_confirmations', 'confirmed', check=False)   # Android 14 covered Kodi with 'Viewing full screen'
        adb('shell', 'appops', 'set', PACKAGE, 'MANAGE_EXTERNAL_STORAGE', 'allow', check=False)
        began = time.monotonic()
        result['application'] = start(result, 'first')
        result['first_start_seconds'] = round(time.monotonic() - began, 1)
        time.sleep(8)
        result['screenshot_size'] = shot(folder, 'first-start.png')
        adb('shell', 'am', 'force-stop', PACKAGE)
        staged = HOME / 'staged'
        shutil.rmtree(staged, ignore_errors=True)
        shutil.copytree(ROOT / 'migration/android/probe', staged / 'script.kodi.android.probe')
        shared_files.lay(source, staged / 'service.kodi.ios.bootstrap')
        install_addons(staged)
        adb('push', debug_log(HOME), LOWER + '/userdata/advancedsettings.xml')
        adb('shell', 'chown $(stat -c %u:%g {0}/userdata) {0}/userdata/advancedsettings.xml'.format(LOWER))
        began = time.monotonic()
        start(result, 'second')
        result['second_start_seconds'] = round(time.monotonic() - began, 1)
        for addon in ('service.kodi.ios.bootstrap', 'script.kodi.android.probe'):
            wait(lambda: rpc('Addons.SetAddonEnabled', {'addonid': addon, 'enabled': True}), 30, 'enable ' + addon)
        probe(result)
        shot(folder, 'after-probe.png')
        rpc('JSONRPC.Ping')                      # Kodi survived importing everything
        result['passed'] = True
    except Exception as error:
        result['error'] = str(error)
        try:
            shot(folder, 'failure.png')
        except Exception:
            pass
    (folder / 'kodi.log').write_bytes(adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False) or adb('shell', 'cat', DATA + '/temp/kodi.log', check=False))
    (folder / 'logcat.txt').write_bytes(adb('logcat', '-b', 'all', '-d', check=False))
    (folder / 'result.json').write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))
    return 0 if result['passed'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=('fetch', 'portrait', 'run', 'pages', 'play', 'turns', 'film', 'last', 'tablet', 'update', 'first'))
    parser.add_argument('abi', choices=sorted(SPEC['kodi']['apks']))
    parser.add_argument('--portrait', action='store_true')
    parser.add_argument('--source')
    parser.add_argument('--assets', type=Path)
    parser.add_argument('--library', type=Path)
    parser.add_argument('--before', type=Path, help='update: the assets of the older package')
    parser.add_argument('--before-library', type=Path, help='update: its own library, when that was another one')
    parser.add_argument('--clips', type=Path)
    args = parser.parse_args()
    if args.command == 'pages':
        if not args.assets:
            parser.error('pages needs --assets')
        return pages(args.abi, args.assets, args.library)
    if args.command in ('play', 'turns', 'film', 'last', 'tablet'):
        if not args.assets or not args.clips:
            parser.error('play, turns, film and last need --assets and --clips')
        return pages(args.abi, args.assets, args.library, args.clips, {'turns': many_turns, 'film': film, 'last': last, 'tablet': tablet}.get(args.command))
    if args.command == 'update':
        if not args.assets or not args.clips or not args.before:
            parser.error('update needs --before, --assets and --clips')
        return pages(args.abi, args.before, args.before_library or args.library, args.clips, renewed(args.abi, args.assets, args.library))
    if args.command == 'first':
        if not args.assets or not args.clips:
            parser.error('first needs --assets and --clips')
        return pages(args.abi, args.assets, args.library, args.clips, first_starts(args.abi, args.assets, args.library))
    if args.command == 'run':
        if not args.source:
            parser.error('run needs --source')
        return run(args.abi, args.portrait, args.source)
    print({'fetch': fetch, 'portrait': portrait}[args.command](args.abi))
    return 0


if __name__ == '__main__':
    sys.exit(main())
