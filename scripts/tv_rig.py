"""The TV version in an Android TV emulator, driven by a remote's keys only. Evidence, never a release: an emulator is not a TV.

  tv_rig.py apk  ABI --app APP                 the official Kodi 21.3 APK with the TV version in it, signed with a throwaway key
  tv_rig.py walk ABI --app APP [page ...]      install it on the one connected emulator, start it, walk the pages (tv_walk.py)

APP is NEW_DIR/app of tv_payload.py. Kodi's own library is used unchanged: the phone's (touch scrolling, turning the screen for a video) is not for a TV.
Pictures, logs and walk.json go to ANDROID_RIG_HOME/evidence; they never go into Git.
"""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import android_payload
import android_rig as rig
import tv_ads
import tv_walk

SHARED = '/sdcard/Download/tvrig'
# Android 14's TV image has no root (run 51506245976), and Android keeps an app's folder from adb: Kodi copies its own log where adb can read it.
COPY = "import xbmcvfs\nfor name in ('kodi.log', 'kodi.old.log'):\n    xbmcvfs.copy('special://logpath/' + name, '%s/' + name)\n" % SHARED
# The pages the emulator walks unless others are named: the main ones, and one of each kind of page behind them.
DEFAULT = ['home', 'movies', 'tv', 'library', 'search', 'settings', 'notifications', 'accounts_page', 'live', 'sports', 'library_status', 'exit-menu']


def steady(manifest):
    """The compiled manifest, still landscape, with both activities handling every screen change themselves: Android restarting Kodi's unpacking screen
    half way is what crashed it on phones (docs/ISSUES.md). android_rig.upright does that, and turns the app upright too unless told otherwise."""
    kept, rig.SENSOR_PORTRAIT = rig.SENSOR_PORTRAIT, rig.SENSOR_LANDSCAPE
    try:
        changed, count = rig.upright(manifest)
    finally:
        rig.SENSOR_PORTRAIT = kept
    if count != 2:
        raise ValueError('Expected 2 landscape activities, found %d' % count)
    return changed


def apk(abi, app, signing=None):
    """Official Kodi with the TV version's files. For the emulator it carries the rig's probe and a throwaway key; with `signing` (key store, password) it is the
    app for a real TV: the owner's test key and no probe (tv_package.py)."""
    app, source = Path(app), rig.fetch(abi)
    raw, target = rig.HOME / 'tv-raw.apk', rig.HOME / ('tv-%s.apk' % abi)
    files = {'assets/' + p.relative_to(app).as_posix(): p for p in sorted(app.rglob('*')) if p.is_file()}
    ours = tuple('assets/%s/' % name for name in ('addons', 'system', 'media'))
    with zipfile.ZipFile(source) as old, zipfile.ZipFile(raw, 'w', zipfile.ZIP_DEFLATED, compresslevel=1) as new:
        for item in old.infolist():
            if item.filename.startswith('META-INF/') and item.filename.endswith(('.SF', '.RSA', '.MF')):
                continue
            if item.filename in files or item.filename.startswith(ours):
                continue
            data = old.read(item)
            if item.filename == 'AndroidManifest.xml':
                data = steady(data)
            elif item.filename == 'assets/' + android_payload.SHUTIL:
                data = android_payload.forgiving_copies(data)
            new.writestr(item, data)
        for name, path in files.items():
            new.writestr(name, rig.with_probe(path.read_bytes()) if name == rig.MANIFEST and not signing else path.read_bytes())
        for path in sorted((ROOT / 'migration/android/probe').iterdir()):
            if path.is_file() and not signing:
                new.write(path, 'assets/addons/%s/%s' % (rig.PROBE, path.name))
    key, password = signing or (rig.HOME / 'throwaway.jks', 'rigrig')
    if not signing and not key.exists():
        subprocess.run(['keytool', '-genkeypair', '-keystore', key, '-storepass', 'rigrig', '-alias', 'rig', '-keyalg', 'RSA', '-validity', '30', '-dname', 'CN=rig'], check=True)
    subprocess.run(['zipalign', '-f', '4', raw, target], check=True)
    subprocess.run(['apksigner', 'sign', '--ks', key, '--ks-pass', 'env:TV_KEY_PASSWORD', target], check=True, env=dict(os.environ, TV_KEY_PASSWORD=password))
    raw.unlink()
    return target


def verdict(pages):
    """What fails the check: a page that did not open or could not be walked, focus nowhere, a control no key reaches, or Back that does not get home."""
    wrong = []
    for name, page in pages.items():
        if page.get('did_not_open') or page.get('failed'):
            wrong.append('%s: %s' % (name, page.get('failed', 'did not open')))
            continue
        wrong += ['%s: %s' % (name, text) for text in
                  (['nothing selected: ' + x for x in page['lost']] + ['nobody could see it: ' + x for x in page['unseen']] + ['cannot be reached: ' + x for x in page['unreached']] +
                   (['Back does not lead home'] if page['back'] and page['back'][-1] != 'Home.xml' else []))]
    return wrong


def on_screen():
    """Is Kodi the app on the screen? None when Android does not say."""
    lines = [l for l in rig.adb('shell', 'dumpsys', 'activity', 'activities', check=False).splitlines() if b'ResumedActivity' in l]
    return any(rig.PACKAGE.encode() in l for l in lines) if lines else None


def leave(result, seconds=20):
    """Quit, as on the exit page, then open Kodi again. The program itself has to end, not only its window: run 51650235027 looked only at the window. Returns what is wrong."""
    if not on_screen():
        return ['Quit: Kodi was not on the screen before it']
    began = time.monotonic()
    try:
        tv_walk.builtins('Quit')
    except Exception:           # it may be gone before it answers
        pass
    gone = None
    while time.monotonic() - began < seconds and gone is None:
        if 'quit_seconds' not in result and on_screen() is False:
            result['quit_seconds'] = round(time.monotonic() - began, 1)
        if not rig.alive():
            gone = result['ended_seconds'] = round(time.monotonic() - began, 1)
        time.sleep(1)
    wrong = [] if gone is not None else ['Quit: Kodi was still running after %d seconds' % seconds]
    began = time.monotonic()
    rig.start(result, 'again', 120)
    while time.monotonic() - began < 120:
        here = tv_walk.place()
        if here.window == 'Home.xml' and here.control not in ('', '0', '9097'):
            result['again_seconds'] = round(time.monotonic() - began, 1)
            return wrong
        time.sleep(1)
    return wrong + ['Opened again after Quit: no Home, at %s' % (here,)]


def walk(abi, app, names, clips=None):
    folder = rig.HOME / 'evidence'
    folder.mkdir(parents=True, exist_ok=True)
    result = {'abi': abi, 'passed': False, 'device': 'Android TV emulator'}

    def log():
        try:
            tv_walk.builtins('RunScript(%s/copy.py)' % SHARED)
            time.sleep(3)
        except Exception:
            pass
        return rig.adb('shell', 'cat', SHARED + '/kodi.log', check=False)
    try:
        result['android'] = rig.adb('shell', 'getprop', 'ro.build.version.sdk').decode().strip()
        result['television'] = b'android.software.leanback' in rig.adb('shell', 'pm', 'list', 'features')
        (rig.HOME / 'copy.py').write_text(COPY)
        for number in range(24):        # shared storage can come a while after the emulator says that it has started (Android 14, run 51519116208)
            rig.adb('shell', 'mkdir', '-p', SHARED, check=False)
            rig.adb('push', rig.HOME / 'copy.py', SHARED + '/copy.py', check=False)
            if rig.adb('shell', 'cat', SHARED + '/copy.py', check=False).strip() == COPY.strip().encode():
                break
            time.sleep(5)
        else:
            raise RuntimeError('the shared storage did not come')
        if rig.PACKAGE in rig.adb('shell', 'pm', 'list', 'packages', rig.PACKAGE).decode():
            raise RuntimeError('Kodi is already installed: use a clean emulator')
        package = apk(abi, app)
        result['apk_mb'] = round(package.stat().st_size / 1e6)
        rig.adb('install', '--no-incremental', '-g', package, timeout=600)
        rig.adb('shell', 'settings', 'put', 'secure', 'immersive_mode_confirmations', 'confirmed', check=False)
        rig.adb('shell', 'appops', 'set', rig.PACKAGE, 'MANAGE_EXTERNAL_STORAGE', 'allow', check=False)
        result['in_tv_launcher'] = rig.PACKAGE.encode() in rig.adb('shell', 'cmd', 'package', 'query-activities', '--brief', '-a', 'android.intent.action.MAIN',
                                                                   '-c', 'android.intent.category.LEANBACK_LAUNCHER', check=False)
        began = time.monotonic()
        rig.start(result, 'first', 420)
        result['first_start_seconds'] = round(time.monotonic() - began, 1)
        for number in range(40):
            if not rig.alive():
                raise rig.Died('Kodi died during first-run set-up')
            rig.shot(folder, 'setup-%02d.png' % number)
            if tv_walk.labels('Window(home).Property(KodiWindows.Initialized)').popitem()[1] == 'true':
                break
            time.sleep(10)
        else:
            raise RuntimeError('first-run set-up did not finish')
        result['setup_seconds'] = round(time.monotonic() - began, 1)
        result['first_run'] = tv_walk.first_run(tv_walk.Device())
        time.sleep(30)          # the first rows and the one skin reload
        result['screenshot_size'] = rig.shot(folder, 'after-setup.png')
        result['first_screen'] = tv_walk.place()._asdict()
        if result['first_screen']['window'] != 'Home.xml':
            raise RuntimeError('Home did not stay after the first start: %s' % result['first_screen'])
        result['quit_early'] = early = {}
        early['wrong'] = leave(early)           # soon after the first start, while much still loads; again at the end
        print('quit', json.dumps(early), flush=True)
        walker = tv_walk.Walk(tv_walk.Device(), Path(app) / 'addons/skin.arctic.fuse.3', folder, presses=60, seconds=150)
        pages = result['pages'] = {}
        for name in names or DEFAULT:
            pages[name] = tv_walk.visit(walker, name)
            print(name, json.dumps(pages[name]), flush=True)
            if not rig.alive():
                raise rig.Died('Kodi died on ' + name)
        result['wrong'] = early['wrong'] + verdict(pages)
        result['sign_in'] = tv_walk.sign_in(tv_walk.Device(), folder)
        print('sign in', json.dumps(result['sign_in']), flush=True)
        result['wrong'] += ['signing in: %s %s' % pair for pair in result['sign_in'].items() if 'no picture' in pair[1] or 'Back' in pair[1]]       # a service that does not answer is written down only
        if clips:
            tv_ads.serve(clips)
            rig.adb('reverse', 'tcp:%d' % tv_ads.PORT, 'tcp:%d' % tv_ads.PORT)
            result['adverts'] = {}
            for name, relay in [(name, True) for name in tv_ads.CHANNELS] + [('channel', False)]:       # the last: Kodi by itself, to show that the test sees the freeze
                key = name if relay else name + ' without the relay'
                result['adverts'][key] = said = tv_ads.watch(tv_walk.Device(), name, relay, folder / ('advert-%s.png' % key.replace(' ', '-')))
                print(key, json.dumps(said), flush=True)
                if relay and not said['passed']:
                    result['wrong'].append('an advert stops the channel: ' + name)
            result['channel'] = tv_ads.channel(tv_walk.Device(), str(folder / 'channel-%s.png'))      # someone else's server: written down, never a failure by itself
            print('channel', json.dumps(result['channel']), flush=True)
        result['passed'] = not result['wrong']
    except Exception as error:
        result['error'] = '%s: %s' % (type(error).__name__, error)
        try:
            rig.shot(folder, 'failure.png')
        except Exception:
            pass
    if 'error' in result:          # frozen or gone: what every thread was doing, before anything else is asked
        try:
            rig.as_root()
            pid = rig.adb('shell', 'pidof', rig.PACKAGE, check=False).decode().split()
            if pid:
                (folder / 'threads.txt').write_bytes(rig.adb('shell', 'debuggerd', '-b', pid[0], check=False, timeout=90))
        except Exception:
            pass
    text = log()
    if result.get('pages'):
        try:
            result['wrong'] = result.get('wrong', []) + leave(result)
        except Exception as error:
            result['wrong'] = result.get('wrong', []) + ['Quit: %s: %s' % (type(error).__name__, error)]
        result['passed'] = not result['wrong'] and 'error' not in result
        try:
            rig.shot(folder, 'after-quit.png')
        except Exception:
            pass
    (folder / 'kodi.log').write_bytes(text)
    (folder / 'logcat.txt').write_bytes(rig.adb('logcat', '-b', 'all', '-d', check=False))
    result['problems'] = rig.problems(text)
    result['python_errors'] = len(re.findall(rb'EXCEPTION Thrown|Traceback', text))
    (folder / 'result.json').write_text(json.dumps(result, indent=1))
    print(json.dumps(result, indent=1))
    return 0 if result['passed'] else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=('apk', 'walk'))
    parser.add_argument('abi', choices=sorted(rig.SPEC['kodi']['apks']))
    parser.add_argument('--app', type=Path, required=True)
    parser.add_argument('--clips', type=Path, help='the test channels of tv_ads.py clips: also play them')
    parser.add_argument('pages', nargs='*')
    args = parser.parse_args()
    if args.command == 'walk':
        return walk(args.abi, args.app, args.pages, args.clips)
    print(apk(args.abi, args.app))
    return 0


if __name__ == '__main__':
    sys.exit(main())
