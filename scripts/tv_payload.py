"""The Version 1.1 app for a TV: its wide-screen pages (the ones the Windows edition uses) on any Kodi 21.3, driven by a remote.

  tv_payload.py --source BASE --core DIR|OFFICIAL.apk --output NEW_DIR

BASE is a checkout of the base commit in migration/android/foundation.json. It is copied and only the copy is changed, so the phone and
Windows sources stay as they are. --core is Kodi's own `addons`, `system` and `media` (a folder, or the official Android APK).
NEW_DIR/app then holds the complete app: Kodi's folders with ours in them, and portable_data (the settings of a new profile).

Not included: accounts, AirPlay, Elementum and the P2P search add-ons (P2P is "in development" outside Windows, DEC-AND-002), and the
fallback providers. Guide: docs/TV-ROADMAP.md.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SPEC = json.loads((ROOT / 'migration/android/foundation.json').read_text())
FOLDERS = ('addons', 'system', 'media')
# The shared code asks "is this Windows?" for two different things: "is this the wide page?" (yes on a TV) and "is this the Windows system?" (no).
# These files, and only these, mean the system: file locks, Windows notices, colour tables, download folders on a PC, P2P and its VPN check.
SYSTEM_FILES = {
    'file_lock.py', 'private_file.py', 'own_tls.py', 'windows_toast.py', 'native_notify.py', 'picture.py', 'export_logs.py', 'download_route.py', 'debrid_drive.py',
    'pc_downloads.py', 'ios_downloaded.py', 'peer_download.py', 'peer_window.py', 'peer_view.py', 'peer_card.py', 'p2p_rules.py', 'torrent_prompt.py', 'engine_progress.py',
    'provider_fallback_hooks.py', 'drive_cache.py', 'drive_proxy.py', 'scan_calm.py', 'device_words.py', 'addon_zip.py', 'own_sources.py', 'notices.py', 'backup_playback.py',
}
YES = re.compile(r"\b(?:os|_os_name)\.name\s*==\s*'nt'")
NO = re.compile(r"\b(?:os|_os_name)\.name\s*!=\s*'nt'")
from android_payload import CHECK      # the phone track's: the shared updater's start-up check
SHARED = ('migration/bundled-bootstrap', 'migration/import-overlays')
WORDS = (("'this PC'", "'this TV'"), ('this PC', 'this TV'), ('This PC', 'This TV'), ('this iPhone', 'this TV'), ('This iPhone', 'This TV'))
GATE = "    if not xbmc.getCondVisibility('System.Platform.Windows'):return\n"
STARTS = "    monitor = xbmc.Monitor()\n"
PROFILE = """    try:
        import threading
        import tv_room
        threading.Thread(target=tv_room.make, args=(xbmc, lambda text: xbmc.log(text, xbmc.LOGINFO)), name='kodi-tv-room', daemon=True).start()
    except Exception as error:
        xbmc.log('Kodi TV: no room made for labels: ' + type(error).__name__ + where(error), xbmc.LOGWARNING)
    try:
        import tv_quit
        quitting = tv_quit.watch(xbmc, lambda text: xbmc.log(text, xbmc.LOGINFO))     # kept: Kodi calls it as long as it lives
    except Exception as error:
        xbmc.log('Kodi TV: Quit is left to Kodi: ' + type(error).__name__ + where(error), xbmc.LOGWARNING)
    try:
        import tv_profile
        tv_profile.seed(root, profile, lambda command: xbmc.executebuiltin(command), lambda text: xbmc.log(text, xbmc.LOGINFO))
    except Exception as error:
        xbmc.log('Kodi TV: new profile not filled: ' + type(error).__name__ + where(error), xbmc.LOGWARNING)
    try:
        import threading
        import tv_more
        threading.Thread(target=tv_more.run, args=(xbmc, xbmcgui, monitor, lambda text: xbmc.log(text, xbmc.LOGINFO)), name='kodi-tv-more', daemon=True).start()
    except Exception as error:
        xbmc.log('Kodi TV: long lists will not grow: ' + type(error).__name__ + where(error), xbmc.LOGWARNING)
    try:
        import live_steady
        relay = live_steady.run(xbmcgui, lambda text: xbmc.log(text, xbmc.LOGINFO), xbmcvfs.translatePath('special://temp/'))
        threading.Thread(target=lambda: monitor.waitForAbort() and relay.close(), name='kodi-tv-live-end', daemon=True).start()
    except Exception as error:
        xbmc.log('Kodi TV: live channels play without the ad relay: ' + type(error).__name__ + where(error), xbmc.LOGWARNING)
    try:
        import tv_focus
        threading.Thread(target=tv_focus.run, args=(xbmc, monitor, lambda text: xbmc.log(text, xbmc.LOGINFO)), name='kodi-tv-focus', daemon=True).start()
    except Exception as error:
        xbmc.log('Kodi TV: a lost selection will not be repaired: ' + type(error).__name__ + where(error), xbmc.LOGWARNING)
"""
# An Apple TV never lets an app write in its own folder. The files the skin makes for itself are ready there (tv_apple.py); waiting for new ones took a minute.
BUILT = "        if done:return False\n        shared = Path(root) / 'addons/service.kodi.ios.bootstrap'\n"
CLOSED = "        if not os.access(str(skin / '1080i'), os.W_OK):\n            log('Kodi TV: the skin is ready-made in this app')\n            return False\n"
# After the first-run page 1.1 opens Home while its own sheet is still on top, and Kodi refuses that. Elsewhere a skin reload brought Home later; on an Apple TV nothing did.
SHOWN = "            startup_loader.finish(screen, log)\n        except Exception:pass\n"
HOME = """            startup_loader.finish(screen, log)
            for _ in range(80):              # Kodi TV: until Home is really there
                if xbmc.getCondVisibility('Window.IsVisible(home)') or monitor.waitForAbort(.25):break
                if not xbmc.getCondVisibility('System.HasActiveModalDialog'):xbmc.executebuiltin('ReplaceWindow(Home)')
        except Exception:pass
"""
# What a new profile starts with. A PC gets these from portable_data; Android gives the app an empty profile, so they are Kodi's own defaults here.
DEFAULTS = {'lookandfeel.skin': ('skin.estuary', 'skin.arctic.fuse.3'), 'general.addonupdates': ('0', '1'),
            'filelists.showparentdiritems': ('true', 'false')}      # Back is on the remote; its hidden ".." left a hole where the first poster belongs
DROPPED = ('plugin.video.elementum', 'script.elementum.burst')
# Kodi's own version check starts an outside program and froze Android 14 while stopping (rig run 51474661336). Kodi lists it as optional.
UNUSED = ('service.xbmc.versioncheck',)


PLACE = '''

def place(path, here=__file__):
    """Where the lock for this file is kept (added by scripts/tv_payload.py): Android's shared storage may refuse locks, the app's own folder does not."""
    own, found, _ = str(here).replace(os.sep, '/').partition('/apk/assets/')
    if not found:
        return path
    import hashlib
    folder = os.path.join(own, 'locks')
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, hashlib.sha256(os.path.abspath(str(path)).encode('utf-8')).hexdigest()[:24] + '.lock')
'''


# 1.1's helper threads wait for their next job for ever, and Kodi does not end before every thread of a script has: Quit left Kodi standing on a black screen.
HELPERS = (('migration/windows/service.kodi.windows.bootstrap/startup_loader.py', 'self.jobs.get()'), ('migration/windows/service.kodi.windows.bootstrap/sports_measure.py', 'self.jobs.get()'),
           ('migration/bundled-bootstrap/resources/lib/drive_cache.py', 'self.queue.get()'))
NEXT = '''

def next_job(jobs, seconds=1):
    """The next job, or the end of this thread once Kodi is closing (added by scripts/tv_payload.py)."""
    import queue
    try:
        import xbmc
        closing = xbmc.Monitor().abortRequested
    except ImportError:
        closing = lambda: False
    while not closing():
        try:
            return jobs.get(timeout=seconds)
        except queue.Empty:
            pass
    raise SystemExit
'''


def helpers(target):
    for name, call in HELPERS:
        path = target / name
        text = once(path.read_text(encoding='utf-8'), call, 'next_job(%s)' % call[:-len('.get()')], path.name)
        path.write_text(text.rstrip('\n') + '\n' + NEXT, encoding='utf-8', newline='')


def once(text, old, new, where):
    if text.count(old) != 1:
        raise ValueError('%s changed: check the TV copy (%s)' % (where, old[:60]))
    return text.replace(old, new)


def locks(library):
    """TV-05: Android 14 refuses file locks in the shared storage where Kodi keeps its profile (rig run 51513093713), so the app's workers never started.
    The lock files, and only they, go to the app's own storage. Sports' scan lock used the Windows call."""
    path = library / 'file_lock.py'
    text = once(path.read_text(encoding='utf-8'), "    with open(path, 'a+b') as guard:\n", "    with open(place(path), 'a+b') as guard:\n", path.name)
    path.write_text(text + PLACE, encoding='utf-8', newline='')
    path = library / 'sports_jet.py'
    text = once(path.read_text(encoding='utf-8'), "    if True:\n        import msvcrt\n", "    if False:\n        import msvcrt\n", path.name)
    text = once(text, "open(os.path.join(folder, 'sports-jet-scan.lock'), 'a')", "open(__import__('file_lock').place(os.path.join(folder, 'sports-jet-scan.lock')), 'a')", path.name)
    path.write_text(text, encoding='utf-8', newline='')


def tv_copy(source, target):
    """The base checkout with its wide pages switched on. Returns {file: how many questions were answered}."""
    shutil.copytree(source, target, ignore=shutil.ignore_patterns('.git', '__pycache__'))
    changed = {}
    for folder in SHARED:
        for path in sorted((target / folder).rglob('*.py')):
            text = path.read_text(encoding='utf-8')
            new = text
            if path.name not in SYSTEM_FILES:
                new, yes = YES.subn('True', new)
                new, no = NO.subn('False', new)
                if yes + no:
                    changed[path.relative_to(target).as_posix()] = yes + no
            for old, word in WORDS:
                new = new.replace(old, word)
            if new != text:
                path.write_text(new, encoding='utf-8', newline='')
    for path in sorted((target / 'migration/windows/ui').glob('*.py')):
        text = path.read_text(encoding='utf-8')
        new = text
        for old, word in WORDS:
            new = new.replace(old, word)
        if new != text:
            path.write_text(new, encoding='utf-8', newline='')
    locks(target / 'migration/bundled-bootstrap/resources/lib')
    helpers(target)
    path = target / 'migration/windows/ui/onboarding.py'
    path.write_text(once(path.read_text(encoding='utf-8'), 'A P2P VPN works too; sources start a little slower. Windows may ask to let Kodi use the network. Choose Allow.',
                         'Live TV and Sports work without one.', path.name), encoding='utf-8', newline='')
    # The wide version's own service: it runs wherever the TV version runs. Its Windows-only parts ask for the system themselves.
    service = target / 'migration/windows/service.kodi.windows.bootstrap/service.py'
    text = once(service.read_text(encoding='utf-8'), GATE, '', 'service.py')
    text = once(text, STARTS, STARTS + PROFILE, 'service.py')
    text = once(text, SHOWN, HOME, 'service.py')
    service.write_text(once(text, BUILT, BUILT + CLOSED, 'service.py'), encoding='utf-8', newline='')
    for path in sorted((ROOT / 'migration/tv/service').glob('*.py')):
        shutil.copy2(path, service.parent)
    sys.path.insert(0, str(ROOT / 'migration/tv/ui'))
    import apply as tv_ui
    tv_ui.service(service.parent)
    # migration/tv/service/updater.py has replaced the PC's updater; the shared one looks for iPhone builds.
    settings = target / 'migration/bundled-bootstrap/resources/settings.xml'
    settings.write_text(once(settings.read_text(encoding='utf-8'), CHECK, CHECK.replace('>true<', '>false<'), 'settings.xml'), encoding='utf-8', newline='')
    # A TV has no keyboard: the page's own text box without letters stays on the PC, and the remote's keys replace the PC's.
    apply = target / 'scripts/windows_apply_ui.py'
    line = next((l for l in apply.read_text(encoding='utf-8').splitlines(True) if l.lstrip().startswith("print('Text entry (typing on the PC keyboard")), None)
    if not line:
        raise ValueError('windows_apply_ui.py changed: check the TV text entry')
    apply.write_text(once(apply.read_text(encoding='utf-8'), line, line[:len(line) - len(line.lstrip())] + 'keyboard.headings(skin)\n', apply.name), encoding='utf-8', newline='')
    keyboard = target / 'migration/windows/ui/keyboard.py'
    with open(keyboard, 'a', encoding='utf-8') as stream:
        stream.write('\n\ndef headings(skin):   # added by scripts/tv_payload.py: the headings, without removing the on-screen keys\n'
                     "    return [name for name, ident, heading in SEARCH_EDITS if _add_heading(Path(skin) / '1080i' / name, ident, heading)]\n")
    shutil.copy2(ROOT / 'migration/tv/keymaps/remote.xml', target / 'migration/windows/keymaps/desktop.xml')
    for part in ('ui', 'signin'):
        shutil.copytree(ROOT / 'migration/tv' / part, target / 'migration/tv' / part, ignore=shutil.ignore_patterns('__pycache__'))
    return changed


def core(origin, app):
    """Kodi's own files: from a folder, or from the official APK's assets."""
    app.mkdir(parents=True)
    origin = Path(origin)
    if origin.is_dir():
        for folder in FOLDERS:
            shutil.copytree(origin / folder, app / folder, symlinks=False)
    else:
        with zipfile.ZipFile(origin) as archive:
            for item in archive.infolist():
                parts = item.filename.split('/')
                if parts[0] == 'assets' and len(parts) > 2 and parts[1] in FOLDERS and '..' not in parts and not item.is_dir():
                    target = app.joinpath(*parts[1:])
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(archive.read(item))
    for name in UNUSED:
        shutil.rmtree(app / 'addons' / name, ignore_errors=True)
    defaults = app / 'system/settings/settings.xml'
    text = defaults.read_text(encoding='utf-8')
    for ident, (old, new) in DEFAULTS.items():
        pattern = re.compile(r'(<setting id="%s"[^>]*>(?:(?!</setting>).)*?<default>)%s(</default>)' % (re.escape(ident), re.escape(old)), re.S)
        text, count = pattern.subn(r'\g<1>%s\g<2>' % new, text)
        if count != 1:
            raise ValueError("Kodi's settings changed: " + ident)
    defaults.write_text(text, encoding='utf-8', newline='')
    manifest = app / 'system/addon-manifest.xml'
    tree = ET.parse(manifest)
    for node in list(tree.getroot()):
        if node.text in UNUSED:
            tree.getroot().remove(node)
    tree.write(manifest, encoding='utf-8', xml_declaration=True)


ASSEMBLE = '''
import json
import os
import sys
from pathlib import Path
source, output = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(source / 'scripts'))
import provider_addons
provider_addons.run = lambda inputs: None                    # the fallback providers come from a private store
provider_addons.install = lambda *a: {'omitted': True}
import windows_payload, windows_initialize, shutil
addons = windows_payload.build(output / 'payload')
for name in %r:
    shutil.rmtree(addons / name, ignore_errors=True)
sys.path.insert(0, str(source / 'migration/tv/ui'))
import apply as tv_ui
tv_ui.apply(addons)
client, secret = (os.environ.get('GOOGLE_TV_CLIENT_' + part, '').strip() for part in ('ID', 'SECRET'))
if client and secret:                                        # Google's sign-in for TVs (migration/tv/signin/google_code.py); only a private build has them, never Git
    for folder in ('service.kodi.ios.bootstrap/resources/lib', 'script.module.clouddrive.common/clouddrive/common/remote'):
        (addons / folder / 'google_direct.json').write_text(json.dumps({'client_id': client, 'client_secret': secret}))
app = output / 'app'
(app / 'kodi.exe').write_bytes(b'')                          # the assembly asks for a Kodi folder; this only marks it as one
windows_initialize._stage(app, addons)
for name in ('kodi.exe', 'Start Reimagined.cmd', 'windows-provenance.json'):
    if (app / name).exists(): (app / name).unlink()
''' % (DROPPED,)


def build(source, origin, output):
    output = Path(output).resolve()
    if output.exists() or ROOT in output.parents:
        raise ValueError('A new folder outside the checkout is required')
    output.mkdir(parents=True)
    changed = tv_copy(Path(source).resolve(), output / 'source')
    core(origin, output / 'app')
    script = output / 'assemble.py'
    script.write_text(ASSEMBLE)
    subprocess.run([sys.executable, '-B', str(script), str(output / 'source'), str(output)], check=True, cwd=output, env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
    app = output / 'app'
    native = [p.relative_to(app).as_posix() for p in (app / 'addons').rglob('*') if p.suffix in ('.dylib', '.dll', '.exe')]
    report = {'base': SPEC['base']['commit'], 'wide_questions': sum(changed.values()), 'files': changed, 'accounts_included': False, 'elementum': False,
              'fallback_providers': False, 'other_systems_files': native[:20], 'megabytes': round(sum(p.stat().st_size for p in app.rglob('*') if p.is_file()) / 1e6)}
    (output / 'tv-payload.json').write_text(json.dumps(report, indent=1))
    for name in ('source', 'payload'):
        shutil.rmtree(output / name, ignore_errors=True)
    script.unlink()
    return app


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('source', 'core', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    print(build(args.source, args.core, args.output))
