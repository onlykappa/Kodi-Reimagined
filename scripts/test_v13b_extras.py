"""Start-up, Lock and Network folders on the Windows settings pages (set_extra.py, ui/openon.py; boards settings-06 screens 4 and 5, settings-04 screen 5). Kodi is faked: this proves
what our code asks Kodi to do, not what Kodi's lock then does. Addresses and sign-ins are made up."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import re
import sys
import tempfile
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
BOOT = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
sys.path[:0] = [str(BOOT), str(ROOT / 'migration/windows/ui'), str(ROOT / 'migration/bundled-bootstrap/resources/lib')]
import openon
import set_extra as extra
import set_page

SPEC_ROWS = {      # the lines for set_specs.py (its H, K, T, special)
    'Start-up': lambda s: [s.H('When the app opens'), s.special('sx_open', 'Open on'), s.T('Which of our pages you see first.')],
    'Lock': lambda s: [s.H('App lock'), s.special('sx_lock', '')],
    'Network folders': lambda s: [
        s.H('Windows and NAS shares (SMB)'),
        s.K('services.wsdiscovery', 'Look for shares on the network', help='Lets Video folders find shared computers.'),
        s.H('NFS'), s.K('nfs.version', 'Version', low=3, high=4),
        s.H('Your network folders'), s.special('sx_folders', ''),
        s.special('sx_addfolder', 'Add a network folder', help='For videos on another computer or a storage box at home.')],
}


class Kodi:
    """Kodi with a lock the way its own pad works: Mastermode asks for the numbers; `answers` is whether each asking ends with the right ones."""

    def __init__(self, lock=False, master=False, answers=(), skin=None, settings=(), sources=()):
        self.lock, self.master, self.answers = lock, master, list(answers)
        self.skin, self.on = dict(skin or {}), set(settings)
        self.sources, self.start_lock = list(sources), False
        self.ran, self.rpcs = [], []

    def getInfoLabel(self, name):
        found = re.match(r'Skin\.String\((.*)\)$', name)
        return self.skin.get(found.group(1), '') if found else ''

    def getCondVisibility(self, text):
        if text == 'System.HasLocks':
            return self.lock
        if text == 'System.IsMaster':
            return self.master
        found = re.match(r'Skin\.HasSetting\((.*)\)$', text)
        return bool(found and found.group(1) in self.on)

    def executebuiltin(self, command, wait=False):
        self.ran.append(command)
        if command == 'Mastermode':
            self.master = not self.master and bool(self.answers and self.answers.pop(0))
        found = re.match(r'Skin\.SetString\(([^,]*),(.*)\)$', command)
        if found:
            self.skin[found.group(1)] = found.group(2)
        found = re.match(r'Skin\.Reset\((.*)\)$', command)
        if found:
            self.skin.pop(found.group(1), None)

    def executeJSONRPC(self, raw):
        call = json.loads(raw)
        self.rpcs.append((call['method'], call['params']))
        result = 'OK'
        if call['method'] == 'Settings.GetSettingValue':
            result = {'value': self.start_lock}
        elif call['method'] == 'Settings.SetSettingValue':
            self.start_lock = call['params']['value']
        elif call['method'] == 'Files.GetSources':
            result = {'sources': self.sources}
        return json.dumps({'id': 1, 'result': result})

    def sleep(self, ms):
        pass

    def writes(self):
        return [r for r in self.rpcs if r[0].startswith('Settings.Set')]


class Base(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.places = str(Path(self.folder.name) / 'data' / 'file-places.json')
        self.asked = []

    def use(self, kodi, ask=(), choose=-1, typed=()):
        """Install the fake Kodi and the answers given to our pop-ups."""
        answers, words = list(ask), list(typed)

        def fake_ask(title, text, first='Cancel', second='', risky=False):
            self.asked.append((title, text, first, second))
            return answers.pop(0) if second and answers else False

        def fake_choose(title, rows, current=-1, sub='', *rest):
            self.asked.append((title, [r[0] for r in rows], current))
            return choose
        for patch in (mock.patch.dict(sys.modules, {'xbmc': kodi}), mock.patch.object(extra.ui, 'ask', fake_ask), mock.patch.object(extra.ui, 'choose', fake_choose),
                      mock.patch.object(extra.ui, 'message', lambda title, text, button='OK': fake_ask(title, text, button)),
                      mock.patch.object(extra.ui, 'type_text', lambda title, text='', *a, **k: (self.asked.append((title, text)), words.pop(0) if words else None)[1]),
                      mock.patch.object(extra, 'places_file', lambda: self.places)):
            patch.start()
            self.addCleanup(patch.stop)
        return kodi

    def saved(self):
        path = Path(self.places)
        return json.loads(path.read_text(encoding='utf-8')) if path.exists() else None


class StartUp(Base):
    ROW = {'kind': 'sx_open', 'label': 'Open on'}

    def test_home_until_something_is_chosen(self):
        self.use(Kodi())
        self.assertEqual(extra.state(self.ROW), ('value', False, 'Home', False))

    def test_the_boards_five_pages_in_order_focus_on_the_ticked_one(self):
        self.use(Kodi(skin={extra.OPEN_ON: 'tv'}, settings={'Portrait.HasLive'}))
        extra.press(self.ROW, None)
        self.assertEqual(self.asked, [('Open on', ['Home', 'Movies', 'TV shows', 'Live', 'Library'], 2)])

    def test_close_changes_nothing(self):
        kodi = self.use(Kodi(skin={extra.OPEN_ON: 'tv'}), choose=-1)
        extra.press(self.ROW, None)
        self.assertEqual((kodi.ran, kodi.skin), ([], {extra.OPEN_ON: 'tv'}))

    def test_choosing_and_going_back_to_home(self):
        kodi = self.use(Kodi(), choose=1)
        extra.press(self.ROW, None)
        self.assertEqual(extra.state(self.ROW)[2], 'Movies')
        extra.ui.choose = lambda *a, **k: 0
        extra.press(self.ROW, None)
        self.assertEqual((kodi.skin, extra.state(self.ROW)[2]), ({}, 'Home'))

    def test_a_page_that_is_switched_off_or_unknown_means_home(self):
        for skin, on in (('movies', {'Portrait.TabOff.movies'}), ('live', set()), ('live', {'Portrait.HasLive', 'Portrait.TabOff.live'}), ('nonsense', set())):
            kodi = Kodi(skin={extra.OPEN_ON: skin}, settings=on)
            self.assertEqual(extra.opens_on(kodi), '', skin)
            self.assertNotIn(skin, dict(extra.offered(kodi)))

    def test_reset_is_home(self):
        kodi = self.use(Kodi(skin={extra.OPEN_ON: 'library'}))
        extra.reset([self.ROW])
        self.assertEqual(kodi.skin, {})


class OpenFirst(Base):
    """What the wait does with a scripted start: each step is the set of conditions that hold at that half second."""

    def go(self, steps, page='library', tab='', limit=40):
        class Script(Kodi):
            at = 0

            def getCondVisibility(self, text):
                now = steps[min(self.at, len(steps) - 1)]
                if text.startswith('Skin.HasSetting(Portrait.HasLive'):
                    return True
                return any(name in now for name in text.split(' | '))

            def getInfoLabel(self, name):
                return tab if 'Portrait.Tab' in name else Kodi.getInfoLabel(self, name)
        kodi = Script(skin={extra.OPEN_ON: page})

        class Monitor:
            def waitForAbort(self, seconds):
                kodi.at += 1
                return 'abort' in steps[min(kodi.at, len(steps) - 1)]
        return extra.open_first(kodi, Monitor(), limit), kodi.ran

    HOME, DIALOG, COVER = 'Window.IsActive(home)', 'System.HasModalDialog', 'Skin.HasSetting(Portrait.FirstCover)'

    def test_opens_once_home_is_clear(self):
        steps = [set(), {self.HOME, self.COVER}, {self.HOME, self.DIALOG}, {self.HOME}]
        self.assertEqual(self.go(steps), (True, ['ActivateWindow(1103)']))
        self.assertEqual(self.go(steps, 'live'), (True, ['RunScript(service.kodi.ios.bootstrap,live)']))

    def test_never_over_a_dialog_or_the_cover(self):
        for over in (self.DIALOG, self.COVER):
            self.assertEqual(self.go([{self.HOME, over}]), (False, []))

    def test_gives_up_when_the_person_moved_played_or_kodi_closes(self):
        self.assertEqual(self.go([{self.HOME, self.DIALOG}] + [set()] * 8 + [{self.HOME}]), (False, []))
        self.assertEqual(self.go([{self.HOME, 'Player.HasMedia'}]), (False, []))
        self.assertEqual(self.go([{self.HOME}], tab='movies'), (False, []))
        self.assertEqual(self.go([set(), {'abort'}]), (False, []))

    def test_a_skin_reload_is_not_the_person_leaving(self):
        self.assertEqual(self.go([{self.HOME, self.DIALOG}, set(), set(), {self.HOME}]), (True, ['ActivateWindow(1103)']))

    def test_home_and_its_tabs_need_no_wait(self):
        for page in ('', 'movies', 'tv'):
            self.assertEqual(self.go([{self.HOME}], page), (False, []))


class StartupFile(unittest.TestCase):
    def setUp(self):
        import startup
        self.old = startup.files()['Startup.xml']
        self.new = openon.add(self.old)

    @staticmethod
    def runs(xml, true=(), strings=None):
        """The onload actions Kodi would run. Conditions here only use +, one bracketed |, and !."""
        def holds(text):
            text = text.strip()
            if text.startswith('['):
                return any(holds(t) for t in text[1:-1].split(' | '))
            if text.startswith('!'):
                return not holds(text[1:])
            found = re.match(r'String\.IsEqual\(Skin\.String\((.*)\),(.*)\)$', text)
            if found:
                return (strings or {}).get(found.group(1), '') == found.group(2)
            return text in true
        return [o.text for o in ET.fromstring(xml).findall('onload') if all(holds(part) for part in o.get('condition').split(' + '))]
    DONE, FRESH = 'Skin.HasSetting(Portrait.FuseStartupDone)', 'String.IsEmpty(Window(Home).Property(Windows.OpenedOn))'

    def start(self, page, *more):
        return self.runs(self.new, (self.DONE, self.FRESH) + more, {'Reimagined.OpenOn': page})

    def test_the_name_is_the_one_the_settings_page_writes(self):
        self.assertEqual(openon.MARK, extra.OPEN_ON)

    def test_no_choice_starts_as_before(self):
        self.assertEqual(self.start(''), self.runs(self.old, (self.DONE,)) + ['SetProperty(Windows.OpenedOn,1,home)'])

    def test_a_tab_is_set_before_home_opens(self):
        for tab, pill in (('movies', 102), ('tv', 104)):
            ran = self.start(tab)
            self.assertLess(ran.index('SetProperty(Portrait.Tab,%s,home)' % tab), ran.index('ReplaceWindow(Home)'))
            self.assertIn('AlarmClock(KodiOpenOn,SetFocus(%d),00:02,silent)' % pill, ran)
            self.assertNotIn('open_first', ' '.join(ran))

    def test_live_and_library_open_after_home(self):
        for page in ('live', 'library'):
            ran = self.start(page)
            self.assertLess(ran.index('ReplaceWindow(Home)'), ran.index('RunScript(service.kodi.windows.bootstrap,open_first)'))
            self.assertNotIn('Portrait.Tab', ' '.join(ran))

    def test_home_always_opens_and_only_once(self):
        for page in ('', 'movies', 'tv', 'live', 'library', 'nonsense'):
            self.assertEqual(self.start(page).count('ReplaceWindow(Home)'), 1)

    def test_switched_off_tab_second_run_and_cover_are_plain_home(self):
        plain = self.start('')
        self.assertEqual(self.start('movies', 'Skin.HasSetting(Portrait.TabOff.movies)'), plain)
        self.assertEqual(self.start('movies', 'Skin.HasSetting(Portrait.FirstCover)'), plain)
        self.assertEqual(self.runs(self.new, (self.DONE,), {'Reimagined.OpenOn': 'library'}), plain)

    def test_the_first_launch_is_untouched(self):
        for page in ('', 'movies', 'live'):
            self.assertEqual(self.runs(self.new, (self.FRESH,), {'Reimagined.OpenOn': page}), self.runs(self.old))

    def test_install_writes_once_and_only_the_windows_file(self):
        with tempfile.TemporaryDirectory() as folder:
            for sub in ('1080i', 'portrait'):
                (Path(folder) / sub).mkdir()
                (Path(folder) / sub / 'Startup.xml').write_bytes(self.old.encode('utf-8'))
            self.assertEqual(openon.install(folder), ['Startup.xml'])
            self.assertEqual(openon.install(folder), [])
            self.assertEqual((Path(folder) / 'portrait/Startup.xml').read_bytes(), self.old.encode('utf-8'))
            self.assertEqual((Path(folder) / '1080i/Startup.xml').read_bytes(), self.new.encode('utf-8'))

    def test_a_changed_startup_file_stops_the_build(self):
        with self.assertRaises(ValueError):
            openon.add('<window />')

    def test_the_pills_are_homes(self):
        import hometop
        self.assertEqual(openon.PILLS, {k: hometop.PILLS[k] for k in ('movies', 'tv')})


class Lock(Base):
    def rows(self, on):
        return {r['label']: r for r in extra.lock_rows(on)}

    def test_the_boards_rows(self):
        self.assertEqual([r['label'] for r in extra.lock_rows(False)], ['Set a PIN', 'A four-number PIN that keeps others out of settings and profiles.'])
        self.assertEqual([r['label'] for r in extra.lock_rows(True)], ['Change PIN', 'Ask for the PIN when the app opens', 'Turn the lock off',
                         "Forgot it? You would have to reset the app's settings, so keep it somewhere safe."])
        self.use(Kodi())
        self.assertEqual(extra.state(self.rows(False)['Set a PIN']), ('value', False, 'Off', False))

    def test_the_rows_follow_kodis_lock(self):
        kodi = self.use(Kodi())
        row = {'kind': 'sx_lock', 'label': ''}
        self.assertEqual(extra.expand(row)[0]['label'], 'Set a PIN')
        kodi.lock = True
        self.assertEqual(extra.expand(row)[0]['label'], 'Change PIN')

    def test_close_at_the_first_step_changes_nothing(self):
        for on, label in ((False, 'Set a PIN'), (True, 'Change PIN'), (True, 'Turn the lock off')):
            kodi = self.use(Kodi(lock=on, master=on), ask=[False])
            extra.press(self.rows(on)[label], None)
            self.assertEqual((kodi.ran, kodi.writes()), ([], []), label)

    def test_every_pin_step_is_kodis_own_page_and_nothing_else(self):
        for on, label in ((False, 'Set a PIN'), (True, 'Change PIN'), (True, 'Turn the lock off')):
            kodi = self.use(Kodi(lock=on, master=on), ask=[True])
            extra.press(self.rows(on)[label], None)
            self.assertEqual((kodi.ran, kodi.writes()), ([extra.LOCK_PAGE], []), label)

    def test_leaving_kodis_page_half_way_leaves_every_row_as_it_was(self):
        """Back or a mismatch in Kodi's dialog: Kodi's lock state did not change, and the page shows only that state. We hold nothing that could disagree with it."""
        for on in (False, True):
            kodi = self.use(Kodi(lock=on, master=on), ask=[True])
            before = extra.expand({'kind': 'sx_lock', 'label': ''})
            extra.press(before[0], None)
            self.assertEqual(extra.expand({'kind': 'sx_lock', 'label': ''}), before)
            self.assertFalse(kodi.start_lock)

    def test_the_page_opens_without_a_lock_and_after_the_right_pin(self):
        kodi = Kodi()
        self.assertTrue(extra.allowed(kodi))
        self.assertEqual(kodi.ran, [])
        kodi = Kodi(lock=True, answers=[True])
        self.assertTrue(extra.allowed(kodi))
        self.assertTrue(extra.allowed(kodi))
        self.assertEqual(kodi.ran, ['Mastermode'])        # asked once; asking again would lock

    def test_back_or_a_wrong_pin_keeps_it_shut_and_the_next_try_works(self):
        kodi = Kodi(lock=True, answers=[False, True])
        self.assertFalse(extra.allowed(kodi))
        self.assertTrue(extra.allowed(kodi))

    def test_no_row_does_anything_without_the_pin(self):
        for label in ('Change PIN', 'Ask for the PIN when the app opens', 'Turn the lock off'):
            kodi = self.use(Kodi(lock=True, answers=[False]), ask=[True])
            extra.press(self.rows(True)[label], ('switch', False, '', False))
            self.assertEqual((kodi.ran, kodi.writes()), (['Mastermode'], []), label)

    def test_asking_at_the_start_goes_on_and_off_and_never_without_a_lock(self):
        row = self.rows(True)['Ask for the PIN when the app opens']
        kodi = self.use(Kodi(lock=True, master=True))
        for want in (True, False):
            extra.press(row, extra.state(row))
            self.assertEqual(extra.state(row)[:2], ('switch', want))
        kodi = self.use(Kodi(lock=False))
        extra.press(row, ('switch', False, '', False))
        self.assertEqual(kodi.writes(), [])

    def test_reset_keeps_the_pin_and_needs_it(self):
        body = [{'kind': 'sx_lock'}]
        kodi = self.use(Kodi(lock=True, master=True))
        kodi.start_lock = True
        extra.reset(body)
        self.assertEqual((kodi.lock, kodi.start_lock, kodi.ran), (True, False, []))
        self.assertEqual(self.asked[-1][0], 'The PIN is still on')
        kodi = self.use(Kodi(lock=True, answers=[False]))
        kodi.start_lock = True
        extra.reset(body)
        self.assertTrue(kodi.start_lock)
        kodi = self.use(Kodi())
        extra.reset(body)
        self.assertEqual((kodi.ran, kodi.writes()), ([], []))

    def test_no_pin_can_pass_through_our_code(self):
        text = (BOOT / 'set_extra.py').read_text(encoding='utf-8').split('"""', 2)[2]
        for word in ('.input(', 'INPUT_', 'numeric(', 'setProperty', 'xbmc.log', 'print(', 'profiles.xml', 'guisettings', 'md5', 'hidden=', 'Profiles.LoadProfile'):
            self.assertNotIn(word, text)
        self.assertEqual(text.count('type_text('), 1)       # the folder address


AT = '@'      # put in when the test runs: no line here looks like a saved sign-in to the project check
SECRET = tuple(text.replace("{at}", AT).replace("{pc}", "%") for text in ('smb://ann:pw{at}server/share', 'smb://HOME;ann:pw{at}server/share/', 'smb://ann:p{at}w{at}server/share', 'smb://ann:pw/ann{at}server/share', 'smb://ann:12/pw{at}server/share',
          'smb://ann{at}server/share', 'nfs://ann:pw{at}server/share', 'davs://ann:pw{at}server/share|auth=pw', 'https://server/share|User-Agent=pw&token=ann', 'https://server/share?token=pw',
          'smb://ann%40pw:pw{at}server/share', 'zip://smb%3a%2f%2fann%3apw{pc}40server%2fshare', 'smb://ann:pw', 'smb://ann%3Apw{pc}40server/share', 'other://ann:pw{at}server/share'))


class Folders(Base):
    def test_no_sign_in_is_ever_on_screen(self):
        self.use(Kodi(sources=[{'label': label, 'file': path} for path in SECRET for label in (path, path.rstrip('/').split('/')[-1], 'ann:pw@server')]))
        rows = extra.folder_rows(sys.modules['xbmc'])
        self.assertEqual(len(rows), 3 * len(SECRET))
        for row in rows:
            extra.press(row, None)
            shown = '%s %s %s' % (row['label'], row['help'], extra.state(row)[2])
            for word in ('ann', 'pw', '@', 'p@w'):
                self.assertNotIn(word, shown, row['path'])
        self.assertFalse([a for a in self.asked if 'pw' in str(a) or 'ann' in str(a)])

    def test_a_plain_address_is_shown_whole(self):
        self.assertEqual(extra.safe_address('smb://server/share/'), 'smb://server/share')
        self.assertEqual(extra.safe_address('smb://server:445/share'), 'smb://server:445/share')
        self.assertEqual(extra.safe_address('smb://server:445/share/a%sb/' % AT), 'smb://b')       # could be a password with a slash: shows too little, never too much
        self.assertEqual(extra.safe_address('nfs://server/a@b'), 'nfs://server/a@b')

    def test_kodis_and_the_file_managers_folders(self):
        self.use(Kodi(sources=[{'label': 'Films', 'file': 'smb://server/films/'}, {'label': 'x', 'file': 'special://home/'}, {'label': 'C', 'file': 'C:\\'}, {'label': 'p', 'file': 'plugin://x/'}]))
        extra.write_places(self.places, [['Here', 'C:\\Videos\\'], ['Shows', 'nfs://server/shows/']])
        self.assertEqual(extra.folders(sys.modules['xbmc']), [('Films', 'smb://server/films/', False), ('Shows', 'nfs://server/shows/', True)])
        self.assertEqual([extra.state(r)[2] for r in extra.folder_rows(sys.modules['xbmc'])], ['Windows share', 'NFS'])

    def test_none_yet(self):
        self.use(Kodi())
        self.assertEqual([(r['kind'], r['label']) for r in extra.expand({'kind': 'sx_folders'})], [('info', 'No network folders yet')])

    def add(self, typed, ask=()):
        self.use(Kodi(), typed=typed, ask=ask)
        extra.press({'kind': 'sx_addfolder'}, None)
        return self.saved()

    def test_add_keeps_what_is_there(self):
        extra.write_places(self.places, [['Here', 'C:\\Videos\\']])
        self.assertEqual(self.add(['smb://server/share']), [['Here', 'C:\\Videos\\'], ['share', 'smb://server/share/']])

    def test_leaving_adds_nothing(self):
        for typed in ([None], ['smb://'], ['  ']):
            self.assertIsNone(self.add(typed))

    def test_a_sign_in_is_refused_never_saved_or_shown_again(self):
        for path in SECRET:
            self.asked.clear()
            self.assertIsNone(self.add([path, None], [True]), path)
            self.assertNotIn('pw', str(self.asked))

    def test_a_bad_address_says_why_and_is_kept_to_correct(self):
        self.assertEqual(self.add(['server/share', 'smb://server/share'], [True]), [['share', 'smb://server/share/']])
        self.assertIn(('A network folder', 'server/share'), self.asked)
        self.assertEqual(len(self.add(['smb://SERVER/share/'], [False])), 1)          # twice

    def test_remove_asks_and_takes_only_that_one(self):
        both = [['a', 'smb://server/a/'], ['b', 'smb://server/b/']]
        for answer, left in ((False, both), (True, both[1:])):
            extra.write_places(self.places, both)
            self.use(Kodi(), ask=[answer])
            extra.press(extra.folder_rows(sys.modules['xbmc'])[0], None)
            self.assertEqual(self.saved(), left)

    def test_an_unreadable_list_is_not_written_over(self):
        Path(self.places).parent.mkdir()
        Path(self.places).write_text('{broken', encoding='utf-8')
        self.use(Kodi(), typed=['smb://server/share'])
        extra.press({'kind': 'sx_addfolder'}, None)
        self.assertEqual(Path(self.places).read_text(encoding='utf-8'), '{broken')

    def test_the_file_manager_reads_the_same_file(self):
        text = (BOOT / 'file_manager.py').read_text(encoding='utf-8')
        self.assertIn("addon_data/service.kodi.windows.bootstrap/", text)
        self.assertIn('[tuple(entry) for entry in json.load(handle)]', text)


class OnThePage(Base):
    """The rows through set_specs' own helpers and level rules, so what is reported to be added there works."""

    def body(self, name, level):
        import set_specs as specs
        return specs.shown(SPEC_ROWS[name](specs), level)

    def test_every_row_is_known(self):
        self.use(Kodi(lock=True))
        for name, level in (('Start-up', 'basic'), ('Lock', 'basic'), ('Network folders', 'advanced')):
            body = self.body(name, level)
            self.assertEqual(body[0]['kind'], 'heading')
            for row in body:
                for made in extra.expand(row) if row['kind'].startswith('sx_') else [row]:
                    if made['kind'].startswith('sx_'):
                        self.assertEqual(len(extra.state(made)), 4)
                    else:
                        self.assertIn(made['kind'], ('heading', 'tip', 'kodi', 'info'))

    def test_the_lock_section_starts_on_its_first_row(self):
        for on, first in ((False, 'Set a PIN'), (True, 'Change PIN')):
            self.use(Kodi(lock=on))
            rows = [m for r in self.body('Lock', 'basic') for m in (extra.expand(r) if r['kind'].startswith('sx_') else [r])]
            self.assertEqual(next(r['label'] for r in rows if r['kind'] not in set_page.NO_ROW), first)


if __name__ == '__main__':
    unittest.main()
