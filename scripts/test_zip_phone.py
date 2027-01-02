"""Install from zip file on a phone (zip_phone.py; board v1.5/mobile-22 screens 4 to 8), driven with stand-ins for Kodi. Not proof on a phone."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import shutil
import sys
import tempfile
import time
import types
import unittest
import zipfile
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.LIB), str(shared_files.BOOT)]
import addon_zip  # noqa: E402
import addons_phone_page as look  # noqa: E402
import net_wait  # noqa: E402
import zip_phone  # noqa: E402

# '1' in the Android copy, where Other folder always shows; '' on an iPhone whose app has no file window.
ANDROID = '' if 'lib = addon_zip.picker()' in Path(zip_phone.__file__).read_text(encoding='utf-8') else '1'


class Item:
    def __init__(self, label='', label2=''):
        self.label, self.label2, self.props, self.said = label, label2, {}, []

    def setProperty(self, key, value):
        self.props[key] = value

    def setLabel2(self, text):
        self.label2 = text
        self.said.append(text)


class Rows(list):
    picked = 0

    def reset(self):
        self.clear()

    def addItems(self, items):
        self.extend(items)

    def getSelectedPosition(self):
        return self.picked

    def getListItem(self, n):
        return self[n]


class Window:
    """xbmcgui.WindowXMLDialog: doModal runs the test's own steps."""
    steps = None
    last = None

    def __init__(self, *_):
        self.props, self.rows, self.at, self.up = {}, Rows(), None, True
        Window.last = self

    def setProperty(self, key, value):
        self.props[key] = value

    def getProperty(self, key):
        return self.props.get(key, '')

    def setFocusId(self, ident):
        self.at = ident

    def getFocusId(self):
        return self.at

    def getControl(self, _):
        return self.rows

    def close(self):
        self.up = False

    def doModal(self):
        self.onInit()
        Window.steps(self)


def until(what):
    for _ in range(200):
        if what():
            return True
        time.sleep(0.01)
    return False


class Page(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        with zipfile.ZipFile(Path(self.folder.name) / 'plugin.video.one-1.0.zip', 'w') as z:
            z.writestr('plugin.video.one/addon.xml', '<addon id="plugin.video.one" name="One" version="1.0"/>')
        (Path(self.folder.name) / 'notes.txt').write_text('x')
        self.did, self.settings, self.online = [], {'value': True}, True

    def run_page(self, steps, install, picker=None):
        kodi = types.SimpleNamespace(executebuiltin=self.did.append, getCondVisibility=lambda _: False, LOGWARNING=2, log=lambda *_: None,
                                     Monitor=lambda: types.SimpleNamespace(waitForAbort=lambda _: False))

        def rpc(_, method, params):
            if method == 'Settings.SetSettingValue':
                self.settings['value'] = params['value']
            return dict(self.settings)
        gui = types.SimpleNamespace(WindowXMLDialog=Window, ListItem=Item)
        addon = types.SimpleNamespace(Addon=lambda _: types.SimpleNamespace(getAddonInfo=lambda _: 'here'))
        Window.steps = staticmethod(steps)
        with mock.patch.dict(sys.modules, xbmc=kodi, xbmcgui=gui, xbmcvfs=types.SimpleNamespace(), xbmcaddon=addon), mock.patch.object(addon_zip, 'rpc', rpc), \
                mock.patch.object(addon_zip, 'picker', lambda: picker), mock.patch.object(addon_zip, 'roots', lambda _: [(self.folder.name, 'x')]), \
                mock.patch.object(addon_zip, 'install', install), mock.patch.object(net_wait, 'reachable', lambda: self.online):
            zip_phone.show()

    def test_a_tap_installs_and_the_row_says_so(self):
        def install(*_, progress):
            progress.create()
            progress.update(60)
            return True, ''

        def steps(page):
            self.assertEqual((page.getProperty('zp.page'), page.getProperty('zp.sheet'), page.getProperty('zp.other')), ('places', '', ANDROID))
            page.onClick(look.DOWNLOADS + 2)
            self.assertEqual([r.label for r in page.rows], ['plugin.video.one-1.0.zip'])       # only zip files
            self.assertEqual(page.getProperty('zp.crumb'), 'This iPhone › Downloads')
            page.onClick(look.ZIPS)
            self.assertTrue(until(lambda: page.getProperty('zp.sheet') and not page.busy))
            self.assertIn('installing', page.rows[0].said[0])
            self.assertNotIn('installing', page.rows[0].label2)
            self.assertEqual((page.getProperty('zp.sheet.title'), page.getProperty('zp.sheet.white')), ('One is ready', 'Open'))
            page.onClick(look.SHEET_WHITE)
        self.run_page(steps, install)
        self.assertEqual(self.did, ['RunAddon(plugin.video.one)'])

    def test_no_internet_is_tried_twice_and_can_be_tried_again(self):
        tries = []

        def install(*_, progress):
            tries.append(1)
            return (False, 'part') if len(tries) < 4 else (True, '')

        def steps(page):
            self.online = False
            page.onClick(look.DOWNLOADS + 2)
            page.onClick(look.ZIPS)
            self.assertTrue(until(lambda: page.getProperty('zp.sheet') and not page.busy))
            self.assertEqual((len(tries), page.getProperty('zp.sheet.title')), (2, 'No internet connection'))
            self.assertEqual(page.getProperty('zp.sheet.text'), 'One was not installed. We tried twice. Check the connection, then try again. Nothing was changed.')
            page.onClick(look.SHEET_WHITE)
            self.assertTrue(until(lambda: page.getProperty('zp.sheet') and not page.busy))
            self.assertEqual((len(tries), page.getProperty('zp.sheet.title')), (4, 'One is ready'))
        self.run_page(steps, install)

    def test_off_asks_once_and_cancel_leaves(self):
        self.settings['value'] = False

        def steps(page):
            self.assertEqual((page.getProperty('zp.sheet.title'), page.getProperty('zp.sheet.white'), page.getProperty('zp.sheet.grey')),
                             ('Installing from a file is off', 'Cancel', 'Turn on'))
            page.onClick(look.DOWNLOADS + 2)
            self.assertEqual(page.getProperty('zp.page'), 'places')        # nothing under the card can be chosen
            page.onClick(look.SHEET_WHITE)
            self.assertFalse(page.up)
        self.run_page(steps, None)
        self.assertFalse(self.settings['value'])

        def turn(page):
            page.onClick(look.SHEET_GREY)
            self.assertTrue(until(lambda: self.settings['value']))
        self.run_page(turn, None)
        self.run_page(lambda page: self.assertEqual(page.getProperty('zp.sheet'), ''), None)

    def test_a_file_that_is_no_add_on(self):
        (Path(self.folder.name) / 'broken.zip').write_text('no')

        def steps(page):
            page.onClick(look.DOWNLOADS + 2)
            page.rows.picked = [r.label for r in page.rows].index('broken.zip')
            page.onClick(look.ZIPS)
            self.assertTrue(until(lambda: page.getProperty('zp.sheet')))
            self.assertEqual((page.getProperty('zp.sheet.title'), page.getProperty('zp.sheet.grey')), ('This file cannot be used', ''))
        self.run_page(steps, None)

    def test_back_goes_from_the_files_to_the_places_and_then_out(self):
        def steps(page):
            page.onClick(look.DOWNLOADS + 2)
            page.onClick(look.BACK)
            self.assertEqual((page.getProperty('zp.page'), page.up), ('places', True))
            page.onClick(look.BACK)
            self.assertFalse(page.up)
        self.run_page(steps, None)

    def test_other_folder_shows_only_when_the_app_has_the_phones_window(self):
        """Apple's window where the app has it. The Android copy always has one (scripts/android_payload.py puts 'android' in the picker's place)."""
        self.run_page(lambda page: self.assertEqual(page.getProperty('zp.other'), '1'), None, picker=object())


class Install(unittest.TestCase):
    """addon_zip.install with a real zip and real folders; Kodi is a stand-in."""
    ID = 'plugin.video.one'

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.addons, self.temp = self.root / 'addons', self.root / 'temp'
        self.addons.mkdir()
        self.zip = self.root / 'one.zip'
        with zipfile.ZipFile(self.zip, 'w') as z:
            z.writestr(self.ID + '/addon.xml', '<addon id="plugin.video.one" name="One" version="2.0"/>')
            z.writestr(self.ID + '/lib/new.py', 'new')
        self.did, self.on, self.answers = [], False, True

    def install(self, unpack=None, info=None):
        def rpc(_, method, params):
            if method == 'Addons.GetAddons':
                return {'addons': [{'addonid': p.name} for p in self.addons.iterdir()]}
            if method == 'Addons.SetAddonEnabled':
                self.on = self.answers
                return 'OK' if self.answers else None
            return {'addon': {'addonid': params['addonid'], 'enabled': self.on}}
        kodi = types.SimpleNamespace(executebuiltin=self.did.append, log=lambda *_: None, LOGWARNING=2, LOGERROR=3,
                                     Monitor=lambda: types.SimpleNamespace(waitForAbort=lambda _: False))
        vfs = types.SimpleNamespace(translatePath=lambda p: str(self.temp if 'temp' in p else self.addons))
        bar = types.SimpleNamespace(create=lambda *_: None, update=lambda *_: None, close=lambda: None, iscanceled=lambda: False)
        with mock.patch.object(addon_zip, 'rpc', rpc), mock.patch.object(addon_zip, 'ON_WAIT', 0.05), mock.patch.object(addon_zip, 'DEP_WAIT', 0.05), \
                mock.patch.object(addon_zip.zip_install, 'unpack', unpack or addon_zip.zip_install.unpack):
            return addon_zip.install(kodi, None, vfs, str(self.zip), info or addon_zip.zip_install.inspect(str(self.zip)), progress=bar)

    def breaks_halfway(self, _path, folder, dest):
        (Path(dest) / folder / 'lib').mkdir(parents=True, exist_ok=True)
        (Path(dest) / folder / 'addon.xml').write_text('half')
        (Path(dest) / folder / 'lib/new.py').write_text('half')
        raise OSError('disk full')

    def earlier(self):
        (self.addons / self.ID).mkdir()
        (self.addons / self.ID / 'addon.xml').write_text('earlier')

    def files(self):
        return {p.relative_to(self.addons).as_posix(): p.read_text() for p in self.addons.rglob('*') if p.is_file()}

    def test_an_unpack_that_breaks_halfway_leaves_nothing(self):
        self.assertFalse(self.install(self.breaks_halfway)[0])
        self.assertEqual(list(self.addons.iterdir()), [])

    def test_an_add_on_that_was_there_before_stays_as_it_was(self):
        self.earlier()
        gone = []
        real = shutil.rmtree
        with mock.patch('shutil.rmtree', lambda path, **k: (gone.append(str(path)), real(path, **k))):
            self.assertFalse(self.install(self.breaks_halfway)[0])
        self.assertNotIn(str(self.addons / self.ID), gone)
        self.assertEqual(self.files(), {self.ID + '/addon.xml': 'earlier'})
        self.assertFalse((self.addons / self.ID / 'lib').exists())
        self.assertEqual(list(self.temp.iterdir()), [])        # the copy made for this is gone too
        self.answers = False
        self.assertFalse(self.install()[0])
        self.assertEqual(self.files(), {self.ID + '/addon.xml': 'earlier'})

    def test_installed_only_when_kodi_really_has_it_on(self):
        self.answers = False
        self.assertEqual(self.install(), (False, 'The add-on could not be installed from this file.'))
        self.assertEqual(self.files(), {})
        self.answers = True
        self.assertEqual(self.install(), (True, ''))
        self.assertIn(self.ID + '/lib/new.py', self.files())
        self.assertEqual(self.install(), (True, ''))           # over itself: an update
        self.assertEqual(list(self.temp.iterdir()), [])

    def test_a_file_with_a_password_is_said_to_be_unreadable(self):
        with mock.patch.object(zipfile.ZipFile, 'read', side_effect=RuntimeError('password required')):
            self.assertFalse(addon_zip.zip_install.inspect(str(self.zip))['ok'])


class AnAddonsOwnInstall(unittest.TestCase):
    def follow(self, runs, comes_at=None):
        clock = {'now': 0}

        def wait(_):
            clock['now'] += 1
            return False
        return zip_phone.outcome(lambda: comes_at is not None and clock['now'] >= comes_at, lambda: clock['now'] in runs, wait)

    def test_it_came_it_failed_or_it_never_began(self):
        self.assertIs(self.follow(range(3, 9), comes_at=9), True)
        self.assertIs(self.follow(range(3, 9)), False)
        self.assertIs(self.follow(()), None)

    def test_a_missing_part_is_not_waited_for_without_internet(self):
        clock = {'now': 0}
        bar = zip_phone.Bar(lambda _: None, online=lambda: False, clock=lambda: clock['now'])
        bar.create()
        self.assertFalse(bar.iscanceled())
        clock['now'] = 11
        self.assertTrue(bar.iscanceled() and bar.iscanceled())
        self.assertEqual(zip_phone.attempt(lambda: (None, ''), lambda: False)[0], 'offline')
        self.assertEqual(zip_phone.attempt(lambda: (None, ''), lambda: True)[0], 'stopped')


if __name__ == '__main__':
    unittest.main()
