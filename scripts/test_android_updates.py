#!/usr/bin/env python3
"""Check for updates on Android (board mobile-09, A to D): only a newer .apk with a checksum is offered, and the page goes through the screens.
The downloads are small made-up files, the installer is pretended and nothing goes to the network. Not a phone test."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import contextlib
import hashlib
import json
import sys
import tempfile
import threading
import time
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(ROOT / 'migration/android/bootstrap'))
import portrait                # noqa: E402
import android_files           # noqa: E402
import android_updates as au   # noqa: E402
import android_update_page     # noqa: E402

DATA = b'a small made-up Android file' * 100
SHA = hashlib.sha256(DATA).hexdigest()


def release(number, name='Kodi.apk', **more):
    return dict({'tag_name': 'build-%d' % number, 'name': 'Kodi Reimagined: Version 1.6', 'assets': [{'name': name, 'size': len(DATA), 'digest': 'sha256:' + SHA,
                                                                                                     'browser_download_url': 'https://example.invalid/' + name}]}, **more)


class Finding(unittest.TestCase):
    def test_only_a_newer_android_file(self):
        found = [release(10), release(12, 'Kodi.ipa'), release(13, 'Setup.exe'), release(9), release(15, draft=True)]
        self.assertEqual(au.newest(found, 8)['number'], 10)
        self.assertIsNone(au.newest(found, 10))
        self.assertIsNone(au.newest(found, ''))
        self.assertIsNone(au.newest([release(12, 'Kodi.ipa')], 8))
        self.assertIsNone(au.target({'asset': {'name': 'Kodi.ipa'}}, 'here'))
        self.assertEqual(au.target({'asset': {'name': '../../evil.apk'}}, 'here'), Path('here') / 'evil.apk')

    def test_a_newer_version_that_cannot_be_checked_is_never_up_to_date(self):
        bare = release(10)
        bare['body'] = ''
        for asset in bare['assets']:
            asset.pop('digest', None)
        self.assertIsNone(au.newest([bare], 8))
        self.assertTrue(au.unsure([bare], 8))
        self.assertTrue(au.unsure([release(10)], ''))
        self.assertFalse(au.unsure([bare], 10))
        self.assertFalse(au.unsure([release(12, 'Kodi.ipa')], 8))          # an iPhone file is no Android version
        self.assertIn('t(updates.UNSURE)', Path(au.__file__).read_text(encoding='utf-8'))

    def test_a_half_or_wrong_file_never_stays(self):
        with tempfile.TemporaryDirectory() as home:
            update = au.newest([release(10)], 8)
            for data in (DATA[:40], bytes(len(DATA))):
                self.assertEqual(au.fetch_checked(lambda p: p.write_bytes(data), update, home), (None, 'failed'))
                self.assertEqual(list(Path(home).iterdir()), [])
            dest, how = au.fetch_checked(lambda p: p.write_bytes(DATA), update, home)
            self.assertEqual((how, dest.read_bytes()), ('done', DATA))
            self.assertEqual(au.fetch_checked(lambda p: self.fail('a whole file is not fetched twice'), update, home), (dest, 'done'))


class Page(unittest.TestCase):
    def test_every_screen_has_its_buttons_and_nothing_leaves_the_screen(self):
        root = ET.fromstring(android_update_page.page(portrait).split('?>', 1)[1])
        buttons = [c for c in root.iter('control') if c.get('type') == 'button' and c.get('id')]
        idents = [int(c.get('id')) for c in buttons]
        self.assertEqual(len(idents), len(set(idents)))
        for ident in (au.CHECK_AGAIN, au.CLOSE, au.UPDATE_NOW, au.LATER, au.CANCEL, au.TRY_AGAIN, au.ALLOW, au.LATER_ALLOW, au.INSTALL, au.LATER_DONE):
            button = buttons[idents.index(ident)]
            self.assertLessEqual(int(button.findtext('top')) + int(button.findtext('height')), portrait.HEIGHT)
            self.assertIsNotNone(button.find('visible'))
        words = ET.tostring(root, encoding='unicode')
        for said in ('Update now', 'Open Android settings', 'Tap Install', 'On Android\u2019s own screen'):
            self.assertIn(said, words)
        self.assertNotIn('iPhone', words)
        self.assertNotIn('SideStore', words)

    def test_each_card_has_one_round_tile(self):
        for page in (android_update_page._permission(portrait), android_update_page._plain(portrait)):
            tiles = [c for c in ET.fromstring('<x>%s</x>' % page).iter('control') if c.findtext('texture', '').endswith('circle72.png')]
            shown = [(c.findtext('visible'), c.findtext('top')) for c in tiles]
            self.assertTrue(shown)
            self.assertEqual(len(shown), len(set(shown)))
            self.assertFalse([see for see, _ in shown if 'permission' in see and 'updating' in see])


class Installer(unittest.TestCase):
    """What can be checked without building the library: the permission in the manifest, and the lines that keep it from being a general installer."""

    def test_the_manifest_gets_one_permission_and_nothing_else(self):
        import struct
        import android_rig as rig
        for flags in (0x100, 0):
            words = ['manifest', 'uses-permission', 'name', 'android.permission.INTERNET']
            encoded = [(bytes([len(w), len(w)]) + w.encode() + b'\0') if flags else struct.pack('<H', len(w)) + w.encode('utf-16-le') + b'\0\0' for w in words]
            offsets, strings = [], b''
            for one in encoded:
                offsets.append(len(strings))
                strings += one
            strings += b'\0' * (-len(strings) % 4)
            start = 28 + 4 * len(words)
            pool = struct.pack('<HHIIIIII', 1, 28, start + len(strings), len(words), 0, flags, start, 0) + struct.pack('<4I', *offsets) + strings

            def element(name, value):
                return struct.pack('<HHIIIIIHHHHHH', 0x0102, 16, 56, 1, 0xffffffff, 0xffffffff, name, 20, 20, 1, 0, 0, 0) + struct.pack('<IIIHBBI', 0, 2, value, 8, 0, 3, value)

            def end(name):
                return struct.pack('<HHIIIII', 0x0103, 16, 24, 1, 0xffffffff, 0xffffffff, name)
            body = pool + element(0, 3) + element(1, 3) + end(1) + end(0)
            manifest = struct.pack('<HHI', 3, 8, 8 + len(body)) + body
            changed = rig.allow_installs(manifest)
            self.assertEqual(struct.unpack_from('<I', changed, 4)[0], len(changed))
            self.assertEqual(rig.allow_installs(changed), changed)       # once
            self.assertEqual(changed.count(rig.INSTALL_PERMISSION.encode('utf-8' if flags else 'utf-16-le')), 1)
            at, found = 8, []
            while at < len(changed):
                kind, _, size = struct.unpack_from('<HHI', changed, at)
                if kind == 1:
                    count = struct.unpack_from('<I', changed, at + 8)[0]
                if kind == 0x0102:
                    found.append((struct.unpack_from('<I', changed, at + 20)[0], struct.unpack_from('<I', changed, at + 52)[0]))
                at += size
            self.assertEqual((count, found), (5, [(0, 3), (1, 3), (1, 4)]))
            self.assertTrue(changed.endswith(end(0)))
            both = rig.allow(changed, rig.NOTICE_PERMISSION)      # the second one, for the notices about downloads
            self.assertEqual(rig.allow(both, rig.NOTICE_PERMISSION), both)
            self.assertEqual(struct.unpack_from('<I', both, 4)[0], len(both))
            self.assertEqual([both.count(name.encode('utf-8' if flags else 'utf-16-le')) for name in (rig.INSTALL_PERMISSION, rig.NOTICE_PERMISSION)], [1, 1])
            self.assertEqual((both.count(struct.pack('<HHI', 0x0102, 16, 56)), both.count(end(1))), (4, 3))

    def test_the_permission_for_notices_goes_with_them(self):
        import android_payload
        import android_rig as rig
        import inspect
        self.assertEqual('android_notices.py' in android_payload.OWN, 'NOTICE_PERMISSION' in inspect.getsource(rig.portrait))      # both or neither

    def test_it_is_not_a_general_installer(self):
        sys.path.insert(0, str(ROOT / 'migration/android/kodi'))
        import android_install
        code = android_install.FILES['AndroidInstall.cpp']
        for guard in ('"/storage/emulated/0/Download/Kodi Updates"', 'getPackageArchiveInfo', 'setAppPackageName', 'canRequestPackageInstalls', 'secret == s_secret'):
            self.assertIn(guard, code)
        self.assertNotIn('org.xbmc', code)      # "our own package" is the running app's, not a written name


class Flow(unittest.TestCase):
    """The page's own code with a pretended Kodi. answers: what the installer says, one per time it is asked ('' is a library without it)."""

    threads = False      # True: real side threads, as in Kodi (else each runs to its end where it is started)

    def open_page(self, answers):
        props, built, pressed, answers = {}, [], [], list(answers)
        self.built = built
        home = types.SimpleNamespace(clearProperty=lambda k: props.pop(k, None), getProperty=lambda k: props.get(k, ''))

        def builtin(text):
            built.append(text)
            if text.startswith(au.BUILTIN) and answers and answers[0]:
                props[au.ANSWER] = answers.pop(0)
        def later(seconds):      # what the installer says after its first answer
            if answers and answers[0]:
                props[au.ANSWER] = answers.pop(0)
            return False
        real = self.threads
        xbmc = types.SimpleNamespace(executebuiltin=builtin, sleep=lambda ms: time.sleep(0.02) if real else None, log=lambda *a: None, LOGWARNING=2,
                                     Monitor=lambda: types.SimpleNamespace(abortRequested=lambda: False, waitForAbort=later))
        test, shown = self, []

        class Dialog:
            def __init__(self, *args):
                self.props, self.focus = {}, 0

            def setProperty(self, key, value):
                self.props[key] = value
                if key == 'up.state':
                    shown.append(value)

            def setFocusId(self, ident):
                self.focus = ident

            def getFocusId(self):
                return self.focus

            def getControl(self, ident):
                return types.SimpleNamespace(setPercent=lambda n: None)

            def close(self):
                pass

            def doModal(self):
                test.steps(self)
        xbmcgui = types.SimpleNamespace(WindowXMLDialog=Dialog, Window=lambda ident: home)

        def fetch(url, binary=False, progress=None, dest=None):
            if dest is None:
                return json.dumps([release(10)]).encode()
            dest.write_bytes(DATA)
            return len(DATA)
        addon = types.SimpleNamespace(getAddonInfo=lambda key: '.')
        notes = tempfile.TemporaryDirectory()
        self.addCleanup(notes.cleanup)
        self.notes = Path(notes.name)
        with tempfile.TemporaryDirectory() as downloads, mock.patch.object(android_files, 'DOWNLOADS', downloads), \
                (contextlib.nullcontext() if real else mock.patch.object(threading.Thread, 'start', lambda thread: thread.run())), \
                mock.patch.dict(sys.modules, {'reimagined_words': types.SimpleNamespace(t=lambda words: words), 'xbmcvfs': types.SimpleNamespace(translatePath=lambda path: notes.name)}):
            au.show_page(xbmc, xbmcgui, addon, '8', fetch, '')
            self.saved = sorted(p.name for p in Path(downloads).glob('Kodi Updates/*'))
        return shown, built

    update_now = True

    def steps(self, page):
        self.said = page.props
        page.onInit()
        if self.update_now:
            page.onClick(au.UPDATE_NOW)
        for ident in self.presses:
            page.onClick(ident)

    def test_without_an_installer_the_file_is_kept_and_install_opens_downloads(self):
        self.presses = [au.INSTALL]
        shown, built = self.open_page([])
        self.assertEqual(shown, ['checking', 'ready', 'downloading', 'done', 'done'])
        self.assertEqual(self.saved, ['Kodi.apk'])
        self.assertEqual([b for b in built if 'VIEW_DOWNLOADS' in b], ['StartAndroidActivity("","android.intent.action.VIEW_DOWNLOADS")'])

    def test_the_first_time_it_asks_for_the_switch_then_updates(self):
        self.presses = [au.ALLOW]
        shown, built = self.open_page(['permission', 'updating', 'updating'])
        self.assertEqual(shown, ['checking', 'ready', 'downloading', 'permission', 'updating'])
        self.assertIn('StartAndroidActivity("","android.settings.MANAGE_UNKNOWN_APP_SOURCES","","package:org.xbmc.kodi")', built)

    def test_android_11_closes_kodi_for_the_switch_and_the_next_start_opens_the_page_again(self):
        def steps(page):
            page.onInit()
            page.onClick(au.UPDATE_NOW)
            self.assertFalse((self.notes / au.ALLOWING).exists())
            with mock.patch.object(threading.Thread, 'start', lambda thread: None):
                page.onClick(au.ALLOW)
            self.assertTrue((self.notes / au.ALLOWING).exists())       # here Android ends Kodi
            self.assertTrue(au.closed_by_android(self.notes))
            self.assertFalse(au.closed_by_android(self.notes))         # once
            page.onClick(au.ALLOW)
            self.assertFalse(au.closed_by_android(self.notes, lambda: time.time() + au.ALLOWING_FOR + 1))      # another day: the person has gone on
            page.onClick(au.ALLOW)
        self.steps = steps
        self.open_page(['permission'] * 900)
        self.assertEqual(list(self.notes.iterdir()), [])               # Kodi stayed open: nothing to come back to

    def test_a_second_press_opens_the_switch_but_waits_only_once(self):
        started, real = [], threading.Thread.start

        def start(thread):
            started.append(thread) if thread._target.__name__ == '_allowed' else thread.run()

        def steps(page):
            page.onInit()
            page.onClick(au.UPDATE_NOW)
            page.onClick(au.ALLOW)
            page.onClick(au.ALLOW)
            self.assertEqual(len(started), 1)
            started.pop().run()                 # still off: it gives up, and the next press waits again
            self.assertFalse(page.allowing)
            page.onClick(au.ALLOW)
            self.assertEqual(len(started), 1)
        self.steps, self.threads = steps, True
        with mock.patch.object(threading.Thread, 'start', start):
            built = self.open_page(['permission'] * 400)[1]
        self.assertEqual(len([b for b in built if 'MANAGE_UNKNOWN' in b]), 3)
        self.assertIs(threading.Thread.start, real)

    def test_when_android_still_asks(self):
        self.presses = []
        self.assertEqual(self.open_page(['updating', 'asked'])[0][-2:], ['updating', 'done'])

    def test_a_failed_install_says_so_and_not_that_the_download_failed(self):
        self.presses = []
        shown, _ = self.open_page(['updating', 'failed'])
        self.assertEqual(shown[-2:], ['updating', 'failed'])
        self.assertEqual(self.said['up.title'], 'Update was not installed')
        self.assertEqual(self.said['up.sub'], 'Nothing was changed.')

    def test_saying_no_on_androids_screen_goes_back_to_install(self):
        self.presses = []
        self.assertEqual(self.open_page(['updating', 'asked', 'cancelled'])[0][-1], 'done')

    def test_install_does_not_hold_the_press_and_later_stops_it(self):
        self.threads = True
        seen = {}

        def until(true):
            for _ in range(500):
                if true():
                    return
                time.sleep(0.01)
            self.fail('did not happen: %s' % self.said)

        def steps(page):
            self.said = page.props
            before = set(threading.enumerate())
            page.onInit()
            until(lambda: page.state == 'ready')
            page.onClick(au.UPDATE_NOW)
            until(lambda: page.state == 'done' and not page.asking)
            seen['asked'] = len([b for b in self.built if b.startswith(au.BUILTIN)])
            start = time.monotonic()
            page.onClick(au.INSTALL)
            page.onClick(au.INSTALL)      # a second press while the first is being answered
            seen['held'] = time.monotonic() - start
            until(lambda: not page.asking)
            page.onClick(au.LATER_DONE)
            until(lambda: not (set(threading.enumerate()) - before))
            seen['again'] = len([b for b in self.built if b.startswith(au.BUILTIN)]) - seen['asked']
        self.steps = steps
        self.open_page([])
        self.assertLess(seen['held'], 0.3)
        self.assertEqual(seen['again'], 1)

    def test_nothing_is_installed_without_a_press(self):
        self.presses, self.update_now = [], False
        shown, built = self.open_page([])
        self.assertEqual(shown, ['checking', 'ready'])
        self.assertFalse([b for b in built if b.startswith(au.BUILTIN)])


if __name__ == '__main__':
    unittest.main()
