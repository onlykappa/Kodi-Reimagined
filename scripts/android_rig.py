"""Android rig: official Kodi 21.3 for Android in an emulator, with this project's shared source tried inside it.

Evidence class: **Android emulator rig**. It is not a phone: no real GPU, video decoder, VPN or touch feel.
Needs adb and a running emulator (or a test phone); .github/workflows/android-rig.yml supplies both. Guide: docs/ANDROID-RIG.md.

  android_rig.py fetch ABI                 the pinned official APK, SHA-256 checked -> ANDROID_RIG_HOME
  android_rig.py portrait ABI              a test copy that may turn upright, signed with a throwaway key (needs zipalign, apksigner)
  android_rig.py run ABI [--portrait] --source DIR   install, start, probe, screenshot -> ANDROID_RIG_HOME/evidence
                                           (copying the probe needs adb root: an emulator image without Play Store)
  android_rig.py pages ABI --assets DIR [--library libkodi.so]   the 1.1 app (DIR = assets from android_payload.py) in a test APK: first start, then a picture
                                           of every page in PAGES -> ANDROID_RIG_HOME/evidence
  android_rig.py play ABI --assets DIR --clips DIR   the same start, then: do the videos in --clips play and seek, and does a free Live TV
                                           and a free sports channel open from a tap on the app's own pages

It installs over nothing: run it only on a device without Kodi. DIR is a checkout of the base commit in foundation.json.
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

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / 'migration/android/foundation.json').read_text())
HOME = Path(os.environ.get('ANDROID_RIG_HOME', Path.home() / '.cache/android-rig')).expanduser()
PACKAGE = SPEC['kodi']['package']
DATA = '/sdcard/Android/data/%s/files/.kodi' % PACKAGE
LOWER = '/data/media/0/Android/data/%s/files/.kodi' % PACKAGE    # the same folder below the storage layer (root only)
PROBE = 'script.kodi.android.probe'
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
    return manifest.replace(end, b'<addon>%s</addon>%s' % (PROBE.encode(), end))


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


def portrait(abi, assets=None, library=None, own_key=None):
    """The official APK turned upright. With assets (android_payload.py), its addons, system and media replace the APK's own
    folders, any other file in it replaces that one file, and the rig's probe add-on is added and registered. With library, that file is
    Kodi's core (migration/android/kodi). Throwaway key: a test copy, never a release. own_key: (key store, password), for android_package.py;
    that copy has no probe."""
    source, raw, target = fetch(abi), HOME / 'raw.apk', HOME / ('portrait-%s.apk' % abi)
    files = {'assets/' + p.relative_to(assets).as_posix(): p for p in sorted(Path(assets).rglob('*')) if p.is_file()} if assets else {}
    if library:
        files['lib/%s/libkodi.so' % abi] = Path(library)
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
            new.writestr(item, data)
        for name, path in files.items():
            new.writestr(name, with_probe(path.read_bytes()) if name == MANIFEST and not own_key else path.read_bytes())
        if assets and not own_key:
            for path in sorted((ROOT / 'migration/android/probe').iterdir()):
                if path.is_file():
                    new.write(path, 'assets/addons/%s/%s' % (PROBE, path.name))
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


def launch(tries=4, seconds=15):
    """Send the start and see the process appear. Only a launch that produced no process is sent again; a Kodi that dies is a failure."""
    replies = []
    for attempt in range(1, tries + 1):
        replies.append(adb('shell', 'am start -n %s/.Splash 2>&1' % PACKAGE, check=False).decode(errors='replace').strip()[-200:])
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if adb('shell', 'pidof', PACKAGE, check=False).strip():
                return attempt, replies
            time.sleep(0.5)
    raise RuntimeError('Kodi process never appeared: %s' % replies)


def translator_crash(log):
    """Whether the last crash came while Android's own loader ran the library's constructors under ARM translation."""
    return b'call_constructors' in log and b'/linker64' in log and b'libnative_bridge' in log


def start(result, name, seconds=150):
    attempt, replies = launch()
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
            launch()


def shot(folder, name):
    data = adb('exec-out', 'screencap', '-p')
    (folder / name).write_bytes(data)
    return list(struct.unpack('>II', data[16:24]))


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


def arrow(folder, page, size):
    """The page once more, left with a tap on its own back arrow. The arrow's middle is 108 across and 90 down on pages 1080 wide, below the black strip."""
    builtins('RunScript(%s,%s)' % (BOOT, page))
    time.sleep(12)
    if on_home():
        return 'did not open again'
    drawn = int(rpc('XBMC.GetInfoLabels', {'labels': ['System.ScreenHeight']})['System.ScreenHeight'])
    tap(size, 108 / 1080, (size[1] - drawn + 90 * size[0] / 1080) / size[1])
    time.sleep(4)
    if page == 'live_edit' and not on_home():
        adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')
        time.sleep(4)
    if on_home():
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
    adb('shell', 'input', 'text', 'cache')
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


def tour(folder, result, size):
    """Every page in PAGES: a picture, its drags, Android's Back; then a sign-in link."""
    for name, commands, seconds in PAGES:
        try:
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
                adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')
                time.sleep(4)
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
        builtins('Dialog.Close(all,true)', 'ActivateWindow(home)', 'RunScript(%s,%s)' % (BOOT, page))
        time.sleep(12)
        shot(folder, 'behind-%s.png' % page.replace(',', '-'))
        if on_home():
            behind[page] = 'did not open'
            continue
        adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')
        time.sleep(4)
        behind[page] = 'left with Back' if on_home() else 'STILL OPEN after Back'
        if page == 'live_edit' and not on_home():       # its arrow goes to the Live page, and so does Back
            adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')
            time.sleep(4)
            behind[page] = 'left with Back, by way of Live' if on_home() else 'STILL OPEN after two Backs'
        if on_home() and page not in NO_ARROW:
            behind[page] += ', ' + arrow(folder, page, size)
        if not alive():
            raise Died('Kodi died on ' + page)
    premiumize(False)
    ignored = said(b'is already opening, extra tap ignored')       # three quick taps open one page, and Back leaves it (AND-17)
    builtins('Dialog.Close(all,true)', 'ActivateWindow(home)', *['RunScript(%s,settings_search)' % BOOT] * 3)
    time.sleep(15)
    shot(folder, 'three-taps.png')
    if result['kodi_library'] != 'official':
        behind['keyboard'] = keyboard(folder, size)
    adb('shell', 'input', 'keyevent', 'KEYCODE_BACK')
    time.sleep(4)
    ignored = said(b'is already opening, extra tap ignored') - ignored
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


class AllDebrid(http.server.BaseHTTPRequestHandler):
    """A pretend AllDebrid: it holds one film, and that film is the rig's own test video. No account, no real service, no torrent."""
    asked, video, entered = [], '', False      # entered: the person typed the code on the service's page

    def answer(self):
        path = urllib.parse.urlsplit(self.path).path
        sent = self.rfile.read(int(self.headers.get('Content-Length') or 0)).decode()
        self.asked.append(path)
        data = {
            '/v4/magnet/upload': {'magnets': [{'id': 1, 'hash': h, 'ready': True} for h in urllib.parse.parse_qs(sent).get('magnets[]', [])]},
            '/v4.1/magnet/status': {'magnets': {'id': 1, 'statusCode': 4, 'status': 'Ready', 'size': 1 << 30, 'downloaded': 1 << 30}},
            '/v4/magnet/files': {'magnets': [{'id': 1, 'files': [{'n': FOUND['name'], 's': 1 << 30, 'l': 'https://alldebrid.invalid/f/rig'}]}]},
            '/v4/link/unlock': {'link': self.video, 'filename': FOUND['name'], 'filesize': 1 << 30},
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


def debrid(folder, result, port):
    """Stream on a film, as its page asks for it. First without any service: the app must ask for a sign-in and start nothing. Then with the pretend
    AllDebrid, signed in with a code as a person does: the app's own quality card, unlock and player. Only the list of sources and the service's address are the rig's."""
    ask = 'PlayMedia(plugin://plugin.video.kodi.ios.watch/?%s)' % urllib.parse.urlencode(FILM, quote_via=urllib.parse.quote)
    out = result['debrid'] = {}
    refused = said(b'no P2P on Android')
    builtins(ask)
    time.sleep(12)
    shot(folder, 'debrid-signed-out.png')
    out['asks_for_sign_in'] = said(b'no P2P on Android') > refused and video() is None
    builtins('Dialog.Close(all,true)')
    time.sleep(3)
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), AllDebrid)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    AllDebrid.video = 'http://10.0.2.2:%d/h264.mp4' % port
    library = '/data/data/%s/cache/apk/assets/addons/%s/resources/lib/' % (PACKAGE, BOOT)      # the bundled add-ons run from Kodi's unpacked APK
    add_text(library + 'alldebrid.py', "\nAPI = 'http://10.0.2.2:%d'       # the rig's pretend service\n" % server.server_port)
    add_text(library + 'independent_sites.py', "\ndef search_all(*_, **__):      # the rig's one source\n    return 'ok', [%r], {'fixture': 'ok'}\n" % FOUND)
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
        body = b'<device-info><user-device-name>Rig TV</user-device-name></device-info>' if self.path == '/query/device-info' else b''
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
        ended = time.monotonic() + 20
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
    """How often Kodi's log has these words by now."""
    return adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False).count(words)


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


DECODER = b'AndroidMediaCodec::GetPicture dequeue'       # its lines when the decoder does not answer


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


def decoder_dies(open_it, stop):
    """Android's own video decoder is a program beside Kodi, and it crashed in run 51620462900. Kodi closed with it (AND-8): it must stay, and play again."""
    decoders = lambda: adb('shell', "pgrep -f 'media[.]c2'; pgrep -f 'media[.]omx'", check=False).split()      # [.] so that it does not find itself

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


def playback(folder, result, size, clips):
    """Does video get through? The rig's own test videos over HTTP (as a debrid link comes), then a free Live TV and a free sports channel."""
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Clips, directory=str(clips)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    adb('reverse', 'tcp:8099', 'tcp:%d' % server.server_port)
    done = result['playback'] = {}
    result['knocks'] = knocks()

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
    if not result['debrid'].get('asks_for_sign_in'):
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
        result['failed'] += ['pinch, %s: %s' % (what, went) for what, went in result.get('pinch', {}).items() if went is not True]
        if result.get('skip_in_ad', True) is not True:
            result['failed'].append('a skip after an ad: ' + result['skip_in_ad'])
        if isinstance(result.get('filling'), str):
            result['failed'].append('filling the screen: ' + result['filling'])
        if result.get('stayed_sideways'):
            result['failed'].append('the pages stayed sideways after a video')


def pages(abi, assets, library=None, clips=None, turns=False):
    """The app's first start, then either its pages (tour) or, with a folder of test videos, playback."""
    folder = HOME / 'evidence'
    folder.mkdir(parents=True, exist_ok=True)
    result = {'abi': abi, 'passed': False, 'stages': [], 'pages': {}}
    log = lambda: adb('shell', 'cat', LOWER + '/temp/kodi.log', check=False)
    try:
        result['android'] = adb('shell', 'getprop', 'ro.build.version.sdk').decode().strip()
        as_root()
        if PACKAGE in adb('shell', 'pm', 'list', 'packages', PACKAGE).decode():
            raise RuntimeError('Kodi is already installed: use a clean emulator')
        apk = portrait(abi, assets, library)
        result['kodi_library'] = hashlib.sha256(Path(library).read_bytes()).hexdigest() if library else 'official'
        result['apk_mb'] = round(apk.stat().st_size / 1e6)
        adb('install', '--no-incremental', '-g', apk, timeout=600)       # one thing less to go wrong; it did not cause Android 16's crash at the start (docs/ANDROID-ROADMAP.md A5)
        adb('shell', 'settings', 'put', 'secure', 'immersive_mode_confirmations', 'confirmed', check=False)
        adb('shell', 'appops', 'set', PACKAGE, 'MANAGE_EXTERNAL_STORAGE', 'allow', check=False)
        began = time.monotonic()
        result['application'] = start(result, 'first', 420)
        result['first_start_seconds'] = round(time.monotonic() - began, 1)
        # First-run set-up copies the skin, writes the pages and loads the first rows. Pictures on the way show where it stops if it does.
        ready, shots = '%s/userdata/addon_data/%s/startup-ready.json' % (LOWER, BOOT), 0
        while time.monotonic() - began < 540:
            if not alive():
                raise Died('Kodi died during first-run set-up')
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
            rpc('Input.Back')
            time.sleep(4)
        shot(folder, 'after-back.png')
        began = time.monotonic()           # the first lists take minutes under ARM translation (run 51476101445: Movies and TV photographed half loaded)
        while b'copies made or refreshed' not in log() and time.monotonic() - began < 300:
            time.sleep(10)
        result['first_lists_seconds'] = round(time.monotonic() - began, 1)
        size = tuple(int(n) for n in re.findall(rb'(\d+)x(\d+)', adb('shell', 'wm', 'size'))[-1])
        (many_turns if turns else playback if clips else tour)(folder, result, size, *((clips,) if clips else ()))
        rpc('JSONRPC.Ping')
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
        shutil.copytree(Path(source) / 'migration/bundled-bootstrap', staged / 'service.kodi.ios.bootstrap',
                        ignore=shutil.ignore_patterns('__pycache__'))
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
    parser.add_argument('command', choices=('fetch', 'portrait', 'run', 'pages', 'play', 'turns'))
    parser.add_argument('abi', choices=sorted(SPEC['kodi']['apks']))
    parser.add_argument('--portrait', action='store_true')
    parser.add_argument('--source')
    parser.add_argument('--assets', type=Path)
    parser.add_argument('--library', type=Path)
    parser.add_argument('--clips', type=Path)
    args = parser.parse_args()
    if args.command == 'pages':
        if not args.assets:
            parser.error('pages needs --assets')
        return pages(args.abi, args.assets, args.library)
    if args.command in ('play', 'turns'):
        if not args.assets or not args.clips:
            parser.error('play and turns need --assets and --clips')
        return pages(args.abi, args.assets, args.library, args.clips, args.command == 'turns')
    if args.command == 'run':
        if not args.source:
            parser.error('run needs --source')
        return run(args.abi, args.portrait, args.source)
    print({'fetch': fetch, 'portrait': portrait}[args.command](args.abi))
    return 0


if __name__ == '__main__':
    sys.exit(main())
