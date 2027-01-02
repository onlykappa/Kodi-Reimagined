"""Runs inside Kodi for Android (rig only, never shipped): what this Kodi's Python offers and which shared modules import."""
import importlib
import json
import os
import shutil
import subprocess
import sys

import xbmc
import xbmcgui
import xbmcvfs

if sys.argv[1:2] == ['builtins']:       # android_rig.builtins: run these Kodi commands and stop
    import base64
    for command in json.loads(base64.urlsafe_b64decode(sys.argv[2] + '=' * (-len(sys.argv[2]) % 4))):
        # Waiting for a plugin's address keeps this script's hold on Python, which that plugin needs: all add-ons stood still (run 51519026460).
        # The same with a page: Action(Info) is over only when the film's page is closed (run 53070043229).
        xbmc.executebuiltin(command, not command.startswith(('PlayMedia(plugin://', 'ActivateWindow(videos,plugin://', 'Action(')))
    raise SystemExit

if sys.argv[1:2] in (['door'], ['notices']):      # both use files of the app that lie beside this one, and those use the app's shared ones
    sys.path[:0] = [os.path.dirname(os.path.abspath(__file__))] + [xbmcvfs.translatePath('special://xbmc/addons/service.kodi.ios.bootstrap/' + folder) for folder in ('resources/lib/', '')]

if sys.argv[1:2] == ['door']:           # android_rig.door: one question to Android's download service
    import base64
    import door
    door.answer(json.loads(base64.urlsafe_b64decode(sys.argv[2] + '=' * (-len(sys.argv[2]) % 4))), xbmcvfs.translatePath('special://temp/android-door.json'))
    raise SystemExit

if sys.argv[1:2] == ['notices']:        # android_rig.notices_trial: the app's own notices (android_notices.watch) with a made-up download, for so many seconds
    import time
    import android_notices
    began, monitor, seen = time.time(), xbmc.Monitor(), {'log': [], 'opened': []}

    def tell(**more):
        seen.update(more)
        path = xbmcvfs.translatePath('special://temp/rig-notices.json')
        with open(path + '.new', 'w', encoding='utf-8') as stream:
            json.dump(seen, stream)
        os.replace(path + '.new', path)

    def going():
        gone = time.time() - began
        done = min(100, int(gone))
        if gone > 20 and 'sent' not in seen:
            tell(sent=android_notices.send("Couldn't download this", 'Rig show: Choose another source.', 0, 'rig'))
        return [{'kind': 'down', 'id': 'pc:rig', 'title': 'Rig film', 'state': 'running', 'pct': done, 'sent': done << 20, 'total': 100 << 20, 'rate': 1 << 20, 'eta_s': 100 - done, 'dest': 'pc'}]

    def opened(page):
        xbmc.executebuiltin(android_notices.page_command(page))
        tell(opened=seen['opened'] + [page])
    try:
        phone = android_notices.Phone()
        tell(front=phone.front(), allowed=phone.allowed())
        android_notices.watch(android_notices.Shade(phone, log=lambda text: tell(log=seen['log'] + [text])),
                              lambda seconds: monitor.waitForAbort(seconds) or time.time() - began > int(sys.argv[2]) or bool(seen['opened']), going, opened)
        tell(ended=True)
    except Exception as error:      # noqa: BLE001 - the rig wants to read it
        tell(error='%s: %s' % (type(error).__name__, str(error)[:300]))
    raise SystemExit

if sys.argv[1:2] in (['beat'], ['stopfilm']):      # android_slow: does our Python go on while a film is closed, and the app's own stop by a script
    import time
    with open(xbmcvfs.translatePath('special://temp/rig-%s.txt' % sys.argv[2]), 'w') as told:
        def say(what):
            told.write('%.2f %s\n' % (time.time(), what))
            told.flush()
        if sys.argv[1] == 'stopfilm':
            say('stop')
            if sys.argv[3] == '1':      # as service.py and stream_recovery.py do it
                sys.path[:0] = [xbmcvfs.translatePath('special://xbmc/addons/service.kodi.ios.bootstrap/' + folder) for folder in ('resources/lib/', '')]
                leave = __import__('p2p_leave')
                try:
                    import p2p_direct  # noqa: F401  first() brings it in; here before it, so that its time is seen apart
                except Exception:      # first() goes on without it too
                    pass
                say('imported')
                handed = leave.first(xbmc)
                say('PlayerControl(Stop)' if handed else 'Player.stop()')      # which way really ran: android_slow's 'ran'
                handed or xbmc.Player().stop()
                say('done')
            raise SystemExit
        monitor, end = xbmc.Monitor(), time.time() + int(sys.argv[3])
        while time.time() < end and not monitor.abortRequested():
            say('beat')
            time.sleep(.5)
    raise SystemExit

if sys.argv[1:2] == ['trailer']:        # android_rig.trailer_back: the app's own trailer page for the first row of the open list, as the title page's row opens it
    row = next((number for number in range(50, 600) if xbmc.getInfoLabel('Container(%d).ListItemAbsolute(0).FileNameAndPath' % number).endswith('?slow')), 0)
    home = xbmcgui.Window(10000)
    home.setProperty('KodiIOS.Trailer.Row', str(row))
    home.setProperty('KodiIOS.Trailer.At', '1')
    xbmc.log('TRAILER row %d' % row, xbmc.LOGINFO)
    xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,trailer)')
    raise SystemExit

if sys.argv[1:2] == ['google']:         # android_rig.google_answers: a made-up Google sign-in waits for its answer
    import urllib.parse
    sys.path.insert(0, xbmcvfs.translatePath('special://xbmc/addons/script.module.clouddrive.common/clouddrive/common/remote/'))
    import google_direct
    pin = google_direct.create_pin(cfg=('rig', 'rig'))
    asked = urllib.parse.parse_qs(urllib.parse.urlsplit(pin['url']).query)
    xbmc.log('GOOGLE port %s state %s' % (asked['redirect_uri'][0].rsplit(':', 1)[1], asked['state'][0]), xbmc.LOGINFO)
    xbmc.Monitor().waitForAbort(150)
    raise SystemExit

if sys.argv[1:2] == ['field']:          # android_rig.keyboard: the words in a text field of the open page
    page = xbmcgui.Window(xbmcgui.getCurrentWindowDialogId())
    field = page.getControl(int(sys.argv[2]))
    xbmc.log('FIELD %s says %r' % (sys.argv[3], field.getText()), xbmc.LOGINFO)
    raise SystemExit

if sys.argv[1:2] == ['labels']:         # android_rig.labels_during_reload: AND-10, the app's own look at Kodi's hidden box, as often as it can
    import threading
    import time
    done, seen = threading.Event(), {'read': 0, 'not there': 0}

    def look():
        while not done.is_set():
            if xbmc.getCondVisibility('Window.IsVisible(10151)'):
                try:
                    page = xbmcgui.Window(10151)
                    page.getControl(30).getLabel(), page.getControl(31).getLabel(), page.getControl(32).getPercent()
                    seen['read'] += 1
                except Exception:
                    seen['not there'] += 1
            xbmc.sleep(1)
    lookers = [threading.Thread(target=look, daemon=True) for _ in range(3)]
    [looker.start() for looker in lookers]
    for number in range(12):
        box = xbmcgui.DialogProgressBG()
        box.create('Box %d' % number, 'Text')
        xbmc.sleep(400)
        xbmc.executebuiltin('ReloadSkin()')
        xbmc.sleep(2600)
        box.close()
    done.set()
    [looker.join(20) for looker in lookers]
    # The sure way: that race needs the freed memory to be used again at once (Android 11 and 12 lived through it, run 51641375779). A label and a bar
    # held from before a reload are always gone after it, and closed desktop Kodi 20.5 three times out of three.
    box = xbmcgui.DialogProgressBG()
    held = []
    for number in range(4):
        box.create('Held %d' % number, 'Text')
        xbmc.sleep(1000)
        page = xbmcgui.Window(10151)
        label, bar = page.getControl(30), page.getControl(32)
        xbmc.executebuiltin('ReloadSkin()')
        xbmc.sleep(5000)
        box.close()        # a reload leaves the box closed and its labels empty (run 51643837443): open it again with other words
        box.create('Anew %d' % number, 'Text')
        xbmc.sleep(1500)
        xbmc.log('LABELS reading one from before a reload', xbmc.LOGINFO)
        label.setVisible(True)
        bar.getPercent(), label.isVisible()
        words = [label.getLabel()]
        xbmc.log('LABELS held %r' % words[0], xbmc.LOGINFO)
        anew = xbmcgui.Window(10151)        # kept on purpose: Kodi frees a control with its window object, so Window(..).getControl(..).getLabel()
        words.append(anew.getControl(30).getLabel())        # in one go closes any Kodi, reload or not (AND-11)
        xbmc.log('LABELS looked up now %r' % words[1], xbmc.LOGINFO)
        held.append(bool(words[0]) and words[0] == words[1])      # not our own words: the skin's setup may show its box too (run 51650166279, Android 16)
        box.close()
        xbmc.sleep(500)
    seen['held'] = sum(held)
    xbmc.log('LABELS done: read %(read)d, not there %(not there)d, right after a reload %(held)d' % seen, xbmc.LOGINFO)
    raise SystemExit

out = {'finished': False}


def save():
    """After every check: run 51468162770 (Android 14) ended with no file at all, so nobody could tell where it stopped."""
    path = xbmcvfs.translatePath('special://temp/android-probe.json')
    with open(path + '.new', 'w', encoding='utf-8') as stream:
        json.dump(out, stream, indent=1)
    os.replace(path + '.new', path)


def check(name, action):
    out['running'] = name
    save()
    try:
        out[name] = action()
    except BaseException as error:
        out[name] = 'FAILED %s: %s' % (type(error).__name__, str(error)[:300])


def limited(action, seconds=20):
    """Starting a program can hang under the emulator's ARM translation (run 51472991379): say so instead of hanging with it."""
    import threading
    answer = []

    def work():
        try:
            answer.append(action())
        except BaseException as error:
            answer.append('FAILED %s: %s' % (type(error).__name__, str(error)[:300]))
    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    thread.join(seconds)
    return answer[0] if answer else 'STUCK after %d s' % seconds


def native(kind):
    """Android refuses to execute files an app wrote itself (target SDK 29+). Loading them as a library is a separate rule: test both."""
    import ctypes
    folder = '/data/data/org.xbmc.kodi/files/probe'
    os.makedirs(folder, exist_ok=True)
    if kind == 'exec':
        target = os.path.join(folder, 'toybox')
        shutil.copyfile('/system/bin/toybox', target)
        os.chmod(target, 0o700)
        return subprocess.run([target, 'true'], timeout=10).returncode
    # Run 51466376635: there was no libc++_shared.so to copy, so the load was never tried. Copy a library this Kodi already loaded
    # from disk instead: a Python extension module, else any .so in /proc/self/maps below /data.
    maps = [line.split()[-1] for line in open('/proc/self/maps').read().splitlines() if line.strip().endswith('.so')]
    on_disk = sorted({path for path in maps if path.startswith('/data/')})
    extensions = []
    for name in ('_sqlite3', '_ssl', '_json', '_ctypes', '_decimal'):
        try:
            extensions.append(importlib.import_module(name).__file__)
        except Exception:
            pass
    source = next(path for path in extensions + on_disk if path and os.path.isfile(path))
    target = os.path.join(folder, 'libprobe.so')
    shutil.copyfile(source, target)
    ctypes.CDLL(target)
    # dlopen could have answered with the copy already in memory: only our own path in the process map counts
    mapped = target in open('/proc/self/maps').read() or os.path.realpath(target) in open('/proc/self/maps').read()
    return {'loaded': mapped, 'copied_from': source, 'loaded_libraries_below_data': on_disk[:12]}


def modules():
    lib = xbmcvfs.translatePath('special://home/addons/service.kodi.ios.bootstrap/resources/lib')
    sys.path.insert(0, lib)
    names = sorted(n[:-3] for n in os.listdir(lib) if n.endswith('.py') and n != '__init__.py')
    failed = {}
    for name in names:
        try:
            importlib.import_module(name)
        except BaseException as error:
            failed[name] = '%s: %s' % (type(error).__name__, str(error)[:200])
    return {'total': len(names), 'imported': len(names) - len(failed), 'failed': failed}


check('python', lambda: sys.version)
check('os_name', lambda: [os.name, sys.platform, os.uname().machine])
check('conditions', lambda: {n: bool(xbmc.getCondVisibility('System.Platform.' + n)) for n in ('Android', 'Linux', 'IOS', 'Windows')})
check('screen', lambda: [xbmcgui.getScreenWidth(), xbmcgui.getScreenHeight(), xbmc.getInfoLabel('System.ScreenResolution')])
check('ssl', lambda: __import__('ssl').OPENSSL_VERSION)
check('sqlite', lambda: __import__('sqlite3').sqlite_version)
check('fcntl', lambda: bool(__import__('fcntl').flock))
check('home', lambda: xbmcvfs.translatePath('special://home/'))
check('https', lambda: __import__('urllib.request').request.urlopen('https://github.com/robots.txt', timeout=15).status)
check('load_own_library', lambda: native('load'))
check('shared_modules', modules)
check('exec_system_file', lambda: limited(lambda: subprocess.run(['/system/bin/toybox', 'true'], timeout=10).returncode))
check('exec_own_file', lambda: limited(lambda: native('exec')))
out['finished'] = True
out.pop('running', None)
save()
