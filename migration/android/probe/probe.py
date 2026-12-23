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

out = {'finished': False}


def check(name, action):
    try:
        out[name] = action()
    except BaseException as error:
        out[name] = 'FAILED %s: %s' % (type(error).__name__, str(error)[:300])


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
    libs = xbmcvfs.translatePath('special://xbmcbin/')
    source = os.path.join(libs, 'libc++_shared.so')
    if not os.path.exists(source):
        source = next(os.path.join(r, 'libc++_shared.so') for r, _, f in os.walk('/data/app') if 'libc++_shared.so' in f)
    target = os.path.join(folder, 'libprobe.so')
    shutil.copyfile(source, target)
    ctypes.CDLL(target)
    return 'loaded'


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
check('https', lambda: __import__('urllib.request').request.urlopen('https://api.github.com/zen', timeout=15).status)
check('exec_own_file', lambda: native('exec'))
check('load_own_library', lambda: native('load'))
check('shared_modules', modules)
out['finished'] = True
with open(xbmcvfs.translatePath('special://temp/android-probe.json'), 'w', encoding='utf-8') as stream:
    json.dump(out, stream, indent=1)
