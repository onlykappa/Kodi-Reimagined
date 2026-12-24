"""Android rig: official Kodi 21.3 for Android in an emulator, with this project's shared source tried inside it.

Evidence class: **Android emulator rig**. It is not a phone: no real GPU, video decoder, VPN or touch feel.
Needs adb and a running emulator (or a test phone); .github/workflows/android-rig.yml supplies both. Guide: docs/ANDROID-RIG.md.

  android_rig.py fetch ABI                 the pinned official APK, SHA-256 checked -> ANDROID_RIG_HOME
  android_rig.py portrait ABI              a test copy that may turn upright, signed with a throwaway key (needs zipalign, apksigner)
  android_rig.py run ABI [--portrait] --source DIR   install, start, probe, screenshot -> ANDROID_RIG_HOME/evidence
                                           (copying the probe needs adb root: an emulator image without Play Store)

It installs over nothing: run it only on a device without Kodi. DIR is a checkout of the base commit in foundation.json.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import socket
import struct
import subprocess
import sys
import time
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / 'migration/android/foundation.json').read_text())
HOME = Path(os.environ.get('ANDROID_RIG_HOME', Path.home() / '.cache/android-rig')).expanduser()
PACKAGE = SPEC['kodi']['package']
DATA = '/sdcard/Android/data/%s/files/.kodi' % PACKAGE
LOWER = '/data/media/0/Android/data/%s/files/.kodi' % PACKAGE    # the same folder below the storage layer (root only)
SCREEN_ORIENTATION = 0x0101001e        # android:screenOrientation
SENSOR_LANDSCAPE, SENSOR_PORTRAIT = 6, 7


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


def upright(manifest):
    """The compiled manifest with every sensorLandscape activity set to sensorPortrait. Same length; returns (bytes, count)."""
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
        at += size
    return bytes(data), changed


def portrait(abi):
    source, raw, target = fetch(abi), HOME / 'raw.apk', HOME / ('portrait-%s.apk' % abi)
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(raw, 'w') as new:
        for item in old.infolist():
            if item.filename.startswith('META-INF/') and item.filename.endswith(('.SF', '.RSA', '.MF')):
                continue
            data = old.read(item)
            if item.filename == 'AndroidManifest.xml':
                data, changed = upright(data)
                if changed != 2:
                    raise SystemExit('Expected 2 landscape activities, found %d' % changed)
            new.writestr(item, data)
    key = HOME / 'throwaway.jks'
    if not key.exists():
        subprocess.run(['keytool', '-genkeypair', '-keystore', key, '-storepass', 'rigrig', '-alias', 'rig', '-keyalg', 'RSA',
                        '-validity', '30', '-dname', 'CN=rig'], check=True)
    subprocess.run(['zipalign', '-f', '4', raw, target], check=True)
    subprocess.run(['apksigner', 'sign', '--ks', key, '--ks-pass', 'pass:rigrig', target], check=True)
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


def start(result, name):
    attempt, replies = launch()
    if attempt > 1:
        result[name + '_launch_retries'] = replies
    adb('forward', 'tcp:9090', 'tcp:9090')

    def ready():
        if not adb('shell', 'pidof', PACKAGE, check=False).strip():
            raise Died('Kodi started and then died')
        return rpc('Application.GetProperties', {'properties': ['version']})
    return wait(ready, 150, 'Kodi start')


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


def run(abi, upright_copy, source):
    folder = HOME / 'evidence'
    folder.mkdir(parents=True, exist_ok=True)
    result = {'abi': abi, 'portrait_copy': upright_copy, 'passed': False}
    try:
        result['android'] = adb('shell', 'getprop', 'ro.build.version.sdk').decode().strip()
        result['device_abis'] = adb('shell', 'getprop', 'ro.product.cpu.abilist').decode().strip()
        if PACKAGE in adb('shell', 'pm', 'list', 'packages', PACKAGE).decode():
            raise RuntimeError('Kodi is already installed: use a clean emulator')
        adb('install', '-g', portrait(abi) if upright_copy else fetch(abi), timeout=300)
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
    (folder / 'logcat.txt').write_bytes(adb('logcat', '-d', check=False))
    (folder / 'result.json').write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))
    return 0 if result['passed'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=('fetch', 'portrait', 'run'))
    parser.add_argument('abi', choices=sorted(SPEC['kodi']['apks']))
    parser.add_argument('--portrait', action='store_true')
    parser.add_argument('--source')
    args = parser.parse_args()
    if args.command == 'run':
        if not args.source:
            parser.error('run needs --source')
        return run(args.abi, args.portrait, args.source)
    print({'fetch': fetch, 'portrait': portrait}[args.command](args.abi))
    return 0


if __name__ == '__main__':
    sys.exit(main())
