"""safe_update_win.py and setup_again.py: the real work behind the cards of the safe update, with a made-up app folder. No Kodi, no network, no installer is started."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
sys.path[:0] = [str(BOOT), str(shared_files.LIB)]
import safe_update as s
import safe_update_win as w
import setup_again
import setup_copy
import updater

NOTE = {'build': 300, 'to': '1.6', 'from': '1.5', 'copy': ''}


class Case(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / 'App'
        self.master = self.root / 'portable_data/userdata'
        self.top = self.master.parent
        for name, text in ((w.PYTHON, 'x'), ('kodi.exe', 'x'), ('addons/ours/addon.xml', 'x'), ('portable_data/addons/mine/addon.xml', 'x'), ('portable_data/userdata/guisettings.xml', 'mine'),
                           ('addons/%s/build.json' % updater.ID, '{"build": 299}'), ('portable_data/userdata/addon_data/%s/%s' % (updater.ID, updater.ASSET), 'setup')):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding='utf-8')
        self.said, self.started = [], []
        self.ops = w.Ops(self.root, self.master, self.said.append, lambda: self.started.append('quit'), start=self.run_it, keep=lambda pid: self.started.append('keep %d' % pid))

    def run_it(self, line, **more):
        self.started.append((line, more))
        return types.SimpleNamespace(pid=77)


class TheWork(Case):
    def test_only_in_our_own_folder_with_what_going_back_needs(self):
        self.assertTrue(w.possible(self.root, self.master))
        self.assertFalse(w.possible(self.root, self.root / 'elsewhere/userdata'))
        (self.root / w.PYTHON).unlink()
        self.assertFalse(w.possible(self.root, self.master))

    def test_the_copy_is_made_stopped_and_forgotten(self):
        self.assertEqual(self.ops.save(lambda done, total: True), {'ok': False, 'error': 'stopped'})
        out = self.ops.save(lambda done, total: False)
        copy = Path(out['copy'])
        names = {p.relative_to(copy / 'files').as_posix() for p in (copy / 'files').rglob('*') if p.is_file()}
        self.assertEqual(names, {'userdata/guisettings.xml', 'addons/mine/addon.xml'})      # not the installer itself: it runs when this is put back
        for other in (self.top, copy / 'files', copy.parent / 'setup-other'):
            self.ops.forget(other)
        self.assertTrue(copy.is_dir() and self.master.is_dir())
        self.ops.forget(out['copy'])
        self.assertFalse(copy.exists())

    def test_the_installer_is_started_after_the_note(self):
        seen = []
        self.ops.start = lambda line, **more: seen.append((line, s.read(str(self.top))))
        self.ops.install('C:/x/Setup.exe', NOTE)
        self.assertEqual(seen, [(['C:/x/Setup.exe', '/safe=1', '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/DIR=%s' % self.root], NOTE)])

        def refuses(line, **more):
            raise OSError('no')
        self.ops.start = refuses
        with self.assertRaises(OSError):
            self.ops.install('C:/x/Setup.exe', NOTE)
        self.assertEqual(s.read(str(self.top)), {})      # nothing began: nothing to say at the next start

    def test_the_names_are_the_installer_s_too(self):
        import windows_installer_safe as inst
        self.assertEqual((inst.STORE, inst.PYTHON.replace('\\', '/'), inst.RESULT), ('portable_data\\' + w.STORE, w.PYTHON, setup_again.RESULT.replace('/', '\\')))

    def test_try_again_waits_outside(self):
        self.assertIsNone(self.ops.load('x'))
        (line, more), *after = self.started
        self.assertEqual((line, after), ([str(self.root / w.PYTHON), '-I', '-B', str(BOOT / 'setup_again.py'), str(self.root)], ['keep 77', 'quit']))      # marked before Kodi quits: its exit guard would end it

    def test_once_on_it_stays_on(self):
        """The file says since which build; null: no build with it is out yet, and then it is off."""
        since = json.loads((ROOT / 'migration/windows/safe-update-since.json').read_text(encoding='utf-8'))['first_build_with_safe_update']
        self.assertTrue(since is None or type(since) is int and since > 0, since)
        self.assertIs(updater.SAFE, since is not None, 'SAFE in updater.py and safe-update-since.json change together, and only from off to on')

    def test_today_s_update_starts_setup_without_the_safe_words(self):
        self.assertNotIn('/safe', ' '.join(updater.command('Setup.exe')))


class TheNextStart(Case):
    def start(self, build, result=None, note=NOTE):
        if note:
            s.write(str(self.top), note)
        if result is not None:
            (self.top / s.RESULT).write_text(result, encoding='utf-8')
        (self.root / 'addons' / updater.ID / 'build.json').write_text(json.dumps({'build': build}), encoding='utf-8')
        shown, told, waits = [], [], [0, 0, 1]
        xbmc = types.SimpleNamespace(getSkinDir=lambda: w.SKIN, getCondVisibility=lambda cond: waits.pop(0), log=lambda *a: None, LOGINFO=1, executebuiltin=lambda text: None)
        gui = types.SimpleNamespace(NOTIFICATION_INFO='i', Dialog=lambda: types.SimpleNamespace(notification=lambda *a: told.append(a[:2])))

        def opening(make):
            page = make(lambda props: shown.append(props), lambda ident: None, lambda percent: None, lambda work: work(), lambda: shown.append('closed'))
            page.open()
            self.page = page
        s.started(str(self.master / 'addon_data' / updater.ID), build)
        self.answer = w.afterwards(xbmc, gui, types.SimpleNamespace(waitForAbort=lambda seconds: False), self.root, self.master, opening)
        return shown, told

    def left(self):
        return [n for n in (s.NOTE, s.RESULT) if (self.top / n).exists()]

    def test_without_an_update_nothing_is_said(self):
        self.assertEqual((self.start(299, note=None), self.answer), (([], []), ''))

    def test_the_card_needs_our_skin_which_is_switched_on_first(self):
        """A real Kodi whose settings the new version had spoiled came up in its own plain skin: 'XML File for Window is missing', and no card."""
        for works in (True, False):
            s.write(str(self.top), NOTE)
            (self.top / s.RESULT).write_text('copy not loaded', encoding='utf-8')
            skin, asked, did, opened = ['skin.estuary'], [], [], []

            def press(text):
                did.append(text)
                asked.clear()
                skin[0] = w.SKIN

            def look(condition):
                return bool(asked) if 'yesnodialog' in condition else True
            xbmc = types.SimpleNamespace(LOGINFO=1, log=lambda *a: None, getSkinDir=lambda: skin[0], getCondVisibility=look, executebuiltin=press,
                                         executeJSONRPC=lambda text: asked.append(text) if works else None)
            with mock.patch.object(updater, 'installed_build', return_value=299):
                said = w.afterwards(xbmc, None, types.SimpleNamespace(waitForAbort=lambda seconds: False), self.root, self.master, lambda make: opened.append(skin[0]))
            self.assertEqual((said, opened, did), (s.NOCOPY, [w.SKIN], ['SendClick(10100,11)']) if works else ('', [], []))
            self.assertEqual(self.left(), [s.NOTE, s.RESULT])      # still wants its answer

    def test_nothing_is_said_or_answered_before_this_build_has_started_well(self):
        """Until then the installer may put the old version back; that start needs the note for its card (seen in a real Kodi: no card came)."""
        s.write(str(self.top), NOTE)
        told, waits = [], []
        gui = types.SimpleNamespace(NOTIFICATION_INFO='', Dialog=lambda: types.SimpleNamespace(notification=lambda *a: told.append(a[:2])))
        xbmc = types.SimpleNamespace(LOGINFO=1, log=lambda *a: None, getCondVisibility=lambda c: True)
        with mock.patch.object(updater, 'installed_build', return_value=300):
            said = w.afterwards(xbmc, gui, types.SimpleNamespace(waitForAbort=lambda seconds: waits.append(1) or len(waits) > 5), self.root, self.master)
        self.assertEqual((said, told, self.left(), len(waits)), ('', [], [s.NOTE], 6))

    def test_a_good_update_is_a_small_message_and_older_copies_go(self):
        store = self.top / w.STORE
        copies = [setup_copy.save(self.master, store, now=1790000000 + n)['copy'] for n in (0, 100)]
        self.assertEqual(self.start(300), ([], [('Updated to Version 1.6', 'Everything is as you left it.')]))
        self.assertEqual((self.left(), [os.path.exists(c) for c in copies]), ([], [False, True]))

    def test_nothing_came_of_it(self):
        copy = setup_copy.save(self.master, self.top / w.STORE)['copy']
        shown, told = self.start(299, note=dict(NOTE, copy=copy))
        self.assertEqual((shown[0]['up.state'], shown[0]['up.sub'], told, self.left(), os.path.exists(copy)), (s.FAILED, 'Nothing was changed.', [], [], False))
        with mock.patch.object(updater, 'releases', side_effect=OSError):
            self.page.press(s.TRY)      # there is no update in hand yet: it looks first
        self.assertEqual([x['up.state'] for x in shown], [s.FAILED, s.CHECKING, s.NOCHECK])

    def test_went_back_stays_until_it_is_answered(self):
        shown, _ = self.start(299, 'copy loaded')
        self.assertEqual((shown[0]['up.state'], shown[0]['up.title'], self.left()), (s.BACK, 'Went back to Version 1.5', [s.NOTE, s.RESULT]))
        self.page.press(s.BACK_CLOSE)
        self.assertEqual((shown[-1], self.left()), ('closed', []))

    def test_without_the_copy_there_is_a_choice(self):
        shown, _ = self.start(299, 'copy not loaded')
        self.assertEqual((shown[0]['up.state'], shown[0]['up.title']), (s.NOCOPY, 'Back on Version 1.5'))
        self.page.leave()
        self.assertEqual(self.left(), [s.NOTE, s.RESULT])      # Back is no answer
        self.page.press(s.COPY_LEAVE)
        self.assertEqual(self.left(), [])


class TryAgain(Case):
    def again(self, answers, **more):
        started, asked = [], []

        def put_back():
            asked.append(1)
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer
        code = setup_again.main(str(self.root), put_back, lambda line, **k: started.append(line), sleep=lambda seconds: None, **more)
        result = self.top / s.RESULT
        return code, result.read_text(encoding='utf-8') if result.exists() else None, len(asked), started

    def test_it_says_how_it_went_and_opens_kodi(self):
        kodi = [[os.path.join(str(self.root), 'kodi.exe'), '-p']]
        self.assertEqual(self.again([0]), (0, 'copy loaded', 1, kodi))
        self.assertEqual(self.again([5, OSError(), 0]), (0, 'copy loaded', 3, kodi))
        self.assertEqual(self.again([3] * 5), (3, 'copy not loaded', 5, kodi))

    def test_nothing_is_touched_while_kodi_is_open(self):
        (self.root / 'kodi.exe').unlink()
        (self.root / 'kodi.exe').mkdir()      # as with a running program: it cannot be opened for writing
        self.assertEqual(self.again([], seconds=0), (2, None, 0, []))

    @unittest.skipUnless(os.name == 'nt', 'putting back from outside is for Windows')
    def test_the_real_copy_comes_back(self):
        self.ops.save(lambda done, total: False)
        settings = self.master / 'guisettings.xml'
        settings.write_text('touched by the new version', encoding='utf-8')
        lib = self.root / 'addons/service.kodi.ios.bootstrap/resources/lib'
        lib.mkdir(parents=True)
        started = []
        with mock.patch('builtins.print'):
            self.assertEqual(setup_again.main(str(self.root), start=lambda line, **k: started.append(line), sleep=lambda seconds: None), 0)
        self.assertEqual((settings.read_text(encoding='utf-8'), len(started)), ('mine', 1))


if __name__ == '__main__':
    unittest.main()
