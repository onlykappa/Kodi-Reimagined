"""One tap opens one page on Windows (page_guard.py, tapcircle.py, default.py, service.py, onboarding.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import contextlib
import importlib.util
import sys
import threading
import time
import types
import unittest
import unittest.mock
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.LIB), str(ROOT / 'migration/windows/ui')]
import page_guard
import tapcircle


class Home:
    def __init__(self):
        self.values = {}

    def getProperty(self, name):
        return self.values.get(name, '')

    def setProperty(self, name, value):
        self.values[name] = value

    def clearProperty(self, name):
        self.values.pop(name, None)


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class Taps(unittest.TestCase):
    def setUp(self):
        self.home, self.clock = Home(), Clock()

    def tap(self, page='debrid_signin_page', *words):
        guard = page_guard.Guard(self.home, page, words, self.clock, self.clock.sleep)
        return guard if guard.begin(beat=False) else None

    def test_five_taps_in_a_second_open_one(self):
        opened = []
        for _ in range(5):
            opened.append(self.tap())
            self.clock.now += .2
        self.assertEqual([bool(g) for g in opened], [True, False, False, False, False])
        self.assertEqual(self.home.getProperty(page_guard.PROPERTY), 'debrid_signin_page')

    def test_same_instant_opens_one(self):
        home, results = Home(), []
        gate = threading.Barrier(5)

        def tap():
            guard = page_guard.Guard(home, 'accounts_page')
            gate.wait()
            results.append(guard.begin(beat=False))
        threads = [threading.Thread(target=tap) for _ in range(5)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(results.count(True), 1)

    def test_another_page_or_other_words_still_open(self):
        self.assertTrue(self.tap())
        self.assertTrue(self.tap('accounts_page'))
        self.assertTrue(self.tap('more_signin_page', 'premiumize'))
        self.assertTrue(self.tap('more_signin_page', 'realdebrid'))
        self.assertFalse(self.tap('more_signin_page', 'realdebrid'))

    def test_closing_or_failing_lets_it_open_again(self):
        guard = self.tap()
        guard.end()
        self.assertEqual(self.home.values, {})
        guard = self.tap()
        guard.shown()
        self.assertNotIn(page_guard.PROPERTY, self.home.values)      # the circle goes when the page is there
        self.assertFalse(self.tap())                                 # a tap made just before
        guard.end()
        self.assertTrue(self.tap())

    def test_a_dead_script_never_blocks_its_page(self):
        self.assertTrue(self.tap())
        self.clock.now += page_guard.STALE + .1
        self.assertTrue(self.tap())

    def test_a_slow_page_keeps_its_mark(self):
        guard = self.tap()
        for _ in range(30):
            self.clock.now += 1
            guard._write()          # what the beat does every second
            self.assertFalse(self.tap())

    def test_late_copies_of_a_slow_start(self):
        guard = self.tap()                      # five taps; the page needs 6 s, the other scripts get going at 7, 8 and 9 s
        for _ in range(6):
            self.clock.now += 1
            guard._write()
        guard.shown()
        for _ in range(3):
            self.clock.now += 1
            self.assertFalse(self.tap())
        self.clock.now += 3.1
        self.assertTrue(self.tap())             # and after as long as it took, it can be opened from on top of itself

    def test_a_page_opened_again_from_on_top_of_itself(self):
        guard = self.tap('accounts_page')
        guard.shown()
        self.clock.now += page_guard.SETTLED + .1
        self.assertTrue(self.tap('accounts_page'))
        guard.end()                                                  # the older one must not wipe the newer one's mark
        self.assertFalse(self.tap('accounts_page'))

    def test_which_commands(self):
        self.assertEqual(page_guard.page_of('RunScript(service.kodi.ios.bootstrap,more_signin_page,premiumize)'), 'more_signin_page')
        self.assertEqual(page_guard.page_of('RunScript(service.kodi.windows.bootstrap,setpage,player)'), 'setpage')
        for other in ('RunScript(service.kodi.windows.bootstrap,hometab)', 'RunScript(service.kodi.windows.bootstrap,favourite,title=x)', 'RunScript(script.trakt,action=auth)',
                      'RunScript(service.kodi.ios.bootstrap,refresh_rows,tab=home)', 'RunScript(service.kodi.ios.bootstrap,tabs_sync)', 'RunScript(service.kodi.windows.bootstrap)',
                      'RunScript(service.kodi.ios.bootstrap,reimagined_values,open)', 'RunScript(service.kodi.windows.bootstrap,saturation,up)', 'ActivateWindow(settings)', ''):
            self.assertEqual(page_guard.page_of(other), '', other)

    def test_every_page_named_is_one_the_entries_know(self):
        default = (shared_files.BOOT / 'default.py').read_text(encoding='utf-8')
        service = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        self.assertEqual([p for p in page_guard.IOS_PAGES if "'%s'" % p not in default], [])
        self.assertEqual([p for p in page_guard.WINDOWS_PAGES if "'%s'" % p not in service], [])

    def test_every_page_a_command_names_is_one_the_entry_knows(self):
        """HOME PC, 2026-12-31: Open on a failed download did nothing. The entry did not know `transfers` and ran the repair script in its place."""
        import re
        known = {}
        exec('\n'.join(line for line in (shared_files.BOOT / 'default.py').read_text(encoding='utf-8').splitlines() if line.startswith('PAGES')), known)
        named = {}
        for folder in (shared_files.BOOT, ROOT / 'migration/windows'):
            for path in folder.rglob('*'):
                if path.suffix in ('.py', '.xml', '.json') and not path.name.startswith('test_'):
                    for page in re.findall(r"RunScript\(service\.kodi\.ios\.bootstrap,(\w+)", path.read_text(encoding='utf-8', errors='replace')):
                        named.setdefault(page, path.name)
        named.pop('premiumize_key_card', None)      # only in its own description: more_signin_page runs it
        self.assertIn('transfers', named)
        self.assertEqual({page: name for page, name in named.items() if page not in known['PAGES']}, {})


class Windows(unittest.TestCase):
    def open(self, clicks):
        """A page whose onInit takes .3 s; clicks: (seconds after the window came, control)."""
        clock, shown, pressed = Clock(), [], []

        class Base:
            def onInit(self):
                pass

            def onClick(self, control):
                pass

            def doModal(self):
                self.onInit()
                at = clock.now
                for after, control in clicks:
                    clock.now = at + after
                    self.onClick(control)

        class Page(page_guard.settled_window(Base, lambda: shown.append(1), clock)):
            def onInit(self):
                clock.now += .3

            def onClick(self, control):
                pressed.append(control)
        page = Page()
        page.doModal()
        self.assertEqual((shown, page.__dict__), ([1], {}))
        return pressed

    def test_presses_made_before_the_page_do_nothing_on_it(self):
        self.assertEqual(self.open([(0, 1), (.05, 2), (.2, 3), (5, 4)]), [3, 4])

    def test_rows_that_open_pages_put_the_circle_on(self):
        ran, home = [], Home()
        xbmc = types.SimpleNamespace(executebuiltin=lambda *a: ran.append(a))
        gui = types.SimpleNamespace(WindowXMLDialog=object, WindowXML=object)
        page_guard.install(xbmc, gui, types.SimpleNamespace(home=home, shown=None))
        xbmc.executebuiltin('Skin.Reset(x)')
        self.assertEqual(home.values, {})
        xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,torbox_signin_page)', True)
        self.assertEqual(home.getProperty(page_guard.PROPERTY), 'torbox_signin_page')
        self.assertEqual(len(ran), 2)


class Boxes(unittest.TestCase):
    """Kodi's own boxes count as the page being there: the circle never lies over the keyboard (Sir's PC, 2026-12-23)."""
    def test_the_circle_goes_before_each_kind_of_box(self):
        for owner, name, methods in (('gui', 'Dialog', page_guard.BOXES), ('gui', 'DialogProgress', ('create',)), ('xbmc', 'Keyboard', ('doModal',))):
            for method in methods:
                home, seen = Home(), []

                class Real:
                    def notification(self, *args):
                        seen.append(home.getProperty(page_guard.PROPERTY))

                    def __getattr__(self, asked):
                        return lambda *args, **kwargs: seen.append(home.getProperty(page_guard.PROPERTY)) or 'answer'
                gui = types.SimpleNamespace(WindowXMLDialog=object, WindowXML=object)
                kodi = types.SimpleNamespace(executebuiltin=lambda *a: None)
                setattr(gui if owner == 'gui' else kodi, name, Real)
                guard = page_guard.Guard(home, 'addons_repo_search', (), Clock(), lambda s: None)
                self.assertTrue(guard.begin(beat=False))
                page_guard.install(kodi, gui, guard)
                box = getattr(gui if owner == 'gui' else kodi, name)()
                if name == 'Dialog':
                    box.notification('a', 'b')              # a message in the corner is no page: the circle stays
                    self.assertEqual(seen, ['addons_repo_search'])
                    seen.clear()
                self.assertEqual(getattr(box, method)('x'), 'answer')
                self.assertEqual((method, seen, guard.state), (method, [''], 'shown'))
                guard.end()


class Refused(unittest.TestCase):
    """A press is dropped only while its page is opening or on the screen, and the log says why."""
    def test_every_reason_is_logged_without_typed_words(self):
        lines, home, clock = [], Home(), Clock()
        kodi = types.SimpleNamespace(log=lambda text, level: lines.append(text), LOGINFO=1)
        first = page_guard.Guard(home, 'addons_list', ('search',), clock, lambda s: None)
        self.assertTrue(first.begin(beat=False))
        again = page_guard.Guard(home, 'addons_list', ('search',), clock, lambda s: None)
        self.assertFalse(again.begin(beat=False))
        self.assertIn('still opening', again.why)
        first.shown()
        self.assertFalse(again.begin(beat=False))
        self.assertIn('on the screen', again.why)
        first.end()
        self.assertTrue(again.begin(beat=False))
        page_guard._refused(kodi, 'addons_list', ('search',), 'x')
        page_guard._refused(kodi, 'settings_search', ('something typed',), 'x')
        self.assertEqual(lines, ['Kodi Windows page: addons_list search not opened: x', 'Kodi Windows page: settings_search not opened: x'])


class SignIns(unittest.TestCase):
    def gate(self):
        self.home, self.dialog, self.now = Home(), 9000, [50.0]
        case = self

        class Monitor:
            def waitForAbort(self, seconds):
                case.now[0] += seconds
                case.step()
                return False
        self.steps = {}
        gui = types.SimpleNamespace(Window=lambda n: self.home, getCurrentWindowDialogId=lambda: self.dialog)
        return page_guard.OneAtATime(types.SimpleNamespace(Monitor=Monitor), gui, clock=lambda: self.now[0])

    def step(self):
        for at, dialog in self.steps.items():
            if self.now[0] >= at:
                self.dialog = dialog

    def test_five_taps_start_one_and_it_can_be_opened_again(self):
        gate = self.gate()
        self.assertEqual([gate.take() for _ in range(5)], [True] + [False] * 4)
        self.steps = {52: 12000, 60: 9000}          # its window comes after 2 s and is closed (Cancel) at 60
        gate._watch(9000)
        self.assertGreaterEqual(self.now[0], 60)
        self.assertFalse(gate.take())               # a tap Kodi had kept
        self.now[0] += .5
        self.assertTrue(gate.take())

    def test_a_sign_in_that_never_shows_lets_go(self):
        gate = self.gate()
        gate.take()
        gate._watch(9000)
        self.assertLess(self.now[0], 60)
        self.assertEqual(self.home.values, {})
        self.now[0] += .5
        self.assertTrue(gate.take())


class Lock(unittest.TestCase):
    def start(self, page, locks, gives=False, broken=False):
        asked, self.home = [], Home()
        state = {'master': False}

        def cond(name):
            if broken:
                raise RuntimeError
            return locks if name == 'System.HasLocks' else state['master']

        def run(command, *rest):
            asked.append((command, self.home.getProperty(page_guard.PROPERTY)))
            state['master'] = gives
        xbmc = types.SimpleNamespace(getCondVisibility=cond, executebuiltin=run, log=lambda *a: None, LOGWARNING=2)
        said = []
        gui = types.SimpleNamespace(Window=lambda n: self.home, WindowXMLDialog=object, WindowXML=object,
                                    Dialog=lambda: types.SimpleNamespace(notification=lambda *a: said.append(a)))
        guard = page_guard.start(xbmc, gui, page, (), page_guard.IOS_PAGES | page_guard.WINDOWS_PAGES)
        if guard:
            guard.end()
        return bool(guard), asked, len(said)

    def test_the_pin_is_asked_for_pages_with_accounts_or_settings(self):
        self.assertEqual(self.start('accounts_page', False), (True, [], 0))
        self.assertEqual(self.start('accounts_page', True, gives=True), (True, [('Mastermode', '')], 0))    # and no circle over Kodi's pad
        self.assertEqual(self.start('setpage', True), (False, [('Mastermode', '')], 0))
        self.assertEqual(self.home.values, {})                                                              # nothing half open: it can be pressed again
        self.assertEqual(self.start('notifications', True), (True, [], 0))
        self.assertEqual(self.start('setpage', True, broken=True), (False, [], 1))                          # shut, and it says so

    def test_a_failure_opens_a_page_without_the_tap_guard_but_never_past_the_lock(self):
        def run(page, locks, **broken):
            home, said, opened = Home(), [], []

            def cond(name):
                if 'cond' in broken:
                    raise RuntimeError
                return locks and name == 'System.HasLocks'

            def dialog():
                if 'say' in broken:
                    raise RuntimeError
                return types.SimpleNamespace(notification=lambda *a: said.append(a))

            def window(number):
                if 'window' in broken:
                    raise RuntimeError
                return home
            xbmc = types.SimpleNamespace(getCondVisibility=cond, executebuiltin=lambda *a: None, log=lambda *a: None, LOGWARNING=2, LOGINFO=1)
            gui = types.SimpleNamespace(Window=window, Dialog=dialog, WindowXMLDialog=object, WindowXML=object)
            with unittest.mock.patch.object(page_guard.Guard, 'begin', side_effect=RuntimeError) if 'begin' in broken else contextlib.nullcontext():
                return page_guard.start(xbmc, gui, page, (), page_guard.WINDOWS_PAGES), len(said)
        for broken in ('window', 'begin'):
            self.assertEqual(run('setpage', True, **{broken: 1}), (False, 0), broken)        # locked and no PIN given
            self.assertEqual(run('setpage', False, **{broken: 1}), (None, 0), broken)        # no lock: opens, only without the tap guard
            self.assertEqual(run('exit', True, **{broken: 1}), (None, 0), broken)            # not a page behind the lock
            self.assertEqual(run('setpage', True, cond=1, **{broken: 1}), (False, 1), broken)
        self.assertEqual(run('setpage', True, cond=1, say=1), (False, 0))

    def test_the_entries_keep_the_lock_when_the_guard_cannot_load(self):
        sys.path.append(str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
        spec = importlib.util.spec_from_file_location('kw_service', ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py')
        service = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(service)
        for locks, master, opens in ((False, False, True), (True, False, False), (True, True, True), (None, None, False)):
            def cond(name):
                if locks is None:
                    raise RuntimeError
                return locks if name == 'System.HasLocks' else master
            xbmc = types.SimpleNamespace(getCondVisibility=cond, log=lambda *a: None, LOGWARNING=2, LOGINFO=1)
            addon = types.SimpleNamespace(Addon=lambda ident: types.SimpleNamespace(getAddonInfo=lambda key: 'nowhere'))
            ran = []
            with unittest.mock.patch.dict(sys.modules, {'xbmc': xbmc, 'xbmcgui': types.SimpleNamespace(), 'xbmcaddon': addon, 'page_guard': None}), \
                    unittest.mock.patch.object(service, 'main', side_effect=ran.append):
                service.guarded(['service.py', 'setpage'])
            self.assertEqual(bool(ran), opens, (locks, master))
        default = (shared_files.BOOT / 'default.py').read_text(encoding='utf-8')
        self.assertLess(default.index('import page_guard'), default.index("System.HasLocks"))

    def test_no_name_is_misspelt(self):
        self.assertEqual(page_guard.LOCKED - page_guard.IOS_PAGES - page_guard.WINDOWS_PAGES, frozenset())



class RefusedByKodi(unittest.TestCase):
    """Sir's copy, 2026-12-23: Kodi refused the Interface page because a pop-up was still up; the script waited for ever and every later press was dropped as "still opening"."""

    def go(self, pop_up_until, arrives=True, moves=False):
        now, did = [0.0], []
        state = {'there': False}

        def show():
            did.append(('show', round(now[0], 1)))
            state['there'] = arrives
        window = types.SimpleNamespace(show=show, close=lambda: (did.append(('close', round(now[0], 1))), state.update(there=True)))
        page_guard.keep_opening(window, lambda: state['there'], lambda: now[0] < pop_up_until, lambda: 2 if moves and now[0] > .5 else 1,
                                clock=lambda: now[0], sleep=lambda s: now.__setitem__(0, now[0] + s))
        return did

    def test_asks_again_when_the_pop_up_is_gone(self):
        self.assertEqual(self.go(3), [('show', 3.0)])

    def test_gives_up_so_the_script_ends(self):
        self.assertEqual(self.go(99)[-1][0], 'close')

    def test_a_slow_page_that_is_there_is_left_alone(self):
        self.assertEqual(self.go(0, moves=True), [])

    def test_a_script_that_shows_nothing_does_not_hold_the_page_for_good(self):
        home, now = Home(), [100.0]
        stuck = page_guard.Guard(home, 'setpage', ('interface',), clock=lambda: now[0], sleep=lambda s: None)
        self.assertTrue(stuck.begin(beat=False))
        stuck.over = types.SimpleNamespace(wait=lambda s: now.__setitem__(0, now[0] + s) or now[0] > 300, is_set=lambda: False, set=lambda: None)
        stuck._beat()
        self.assertLess(now[0], 100 + page_guard.OPENING + 3)
        now[0] += page_guard.STALE + 1
        self.assertTrue(page_guard.Guard(home, 'setpage', ('interface',), clock=lambda: now[0], sleep=lambda s: None).begin(beat=False))


class StartUp(unittest.TestCase):
    def test_warm_ups_wait_for_a_page(self):
        sys.path.append(str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
        import give_way
        home, clock, case = Home(), Clock(), self

        class Kodi:
            def abortRequested(self):
                return False

            def waitForAbort(self, seconds=0):
                clock.now += seconds
                if clock.now >= 1003:
                    home.clearProperty(page_guard.PROPERTY)
                return False
        self.assertEqual(give_way.PROPERTY, page_guard.PROPERTY)
        gentle = give_way.Monitor(Kodi(), home, clock)
        self.assertFalse(gentle.waitForAbort(1))
        self.assertEqual(clock.now, 1001)                       # nothing opening: no extra wait
        home.setProperty(page_guard.PROPERTY, 'addons')
        self.assertFalse(gentle.waitForAbort(0))
        self.assertAlmostEqual(clock.now, 1003 + give_way.AFTER, delta=.7)
        Kodi.waitForAbort = lambda self, seconds=0: setattr(clock, 'now', clock.now + seconds)
        home.setProperty(page_guard.PROPERTY, 'addons')
        began = clock.now
        gentle.rest()
        self.assertLess(clock.now - began, give_way.LIMIT + 1)  # never held for good

    def test_the_torrent_lock_comes_first(self):
        text = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        run = text[text.index('\ndef run():'):]
        self.assertIn('engine_net.lock(', text[text.index('\ndef shut_engine('):text.index('\ndef run():')])
        # PC 2026-12-26: the idle library fix was first put in the phone's setup, which Windows never runs; it belongs here, before the engine starts.
        self.assertIn('bootstrap.elementum_idle_library(', text[text.index('\ndef shut_engine('):text.index('\ndef run():')])
        self.assertLess(run.index('shut_engine('), run.index('give_way'))


class Circle(unittest.TestCase):
    def test_the_skin_answers_before_python(self):
        text = ('<item><onclick>RunScript(service.kodi.windows.bootstrap,setpage,player)</onclick></item><onclick condition="x">RunScript(service.kodi.ios.bootstrap,live)</onclick>'
                '<onclick>RunScript(service.kodi.ios.bootstrap,refresh_rows,tab=home)</onclick>')
        out = tapcircle.answer(text, page_guard)
        self.assertIn('<item><onclick>SetProperty(KodiWindows.Opening,setpage,home)</onclick><onclick>RunScript(', out)
        self.assertIn('<onclick condition="x">SetProperty(KodiWindows.Opening,live,home)</onclick><onclick condition="x">RunScript(', out)
        self.assertEqual(out.count('SetProperty'), 2)
        self.assertEqual(tapcircle.answer(out, page_guard), out)

    def test_a_press_on_sports_is_answered_like_every_page(self):
        """2026-12-30: Sports had its own look at double taps, so it was left out here, and with that it had no circle and the warm-ups did not step aside while it opened."""
        press = '<onclick>RunScript(service.kodi.ios.bootstrap,sports)</onclick>'
        self.assertEqual(tapcircle.answer(press, page_guard), '<onclick>SetProperty(KodiWindows.Opening,sports,home)</onclick>' + press)
        text = (shared_files.BOOT / 'default.py').read_text(encoding='utf-8')
        own, line, guard = (text.index(part) for part in ("mark='KodiIOS.Opening.'+page", "if os.name=='nt' and page=='sports':twice=False", 'import page_guard'))
        self.assertTrue(own < line < guard)         # one of the two decides: the older look would end a second press with the circle still on

    def test_the_circle_always_goes(self):
        root = ET.fromstring(tapcircle.window(page_guard.PROPERTY).split('?>', 1)[1])
        self.assertEqual(root.findtext('onload'), 'AlarmClock(kwopening,ClearProperty(KodiWindows.Opening,home),00:08,silent)')
        self.assertEqual({c.get('type') for c in root.iter('control')}, {'image'})        # nothing to press, nothing to focus

    def test_the_phone_does_not_use_it(self):
        text = (shared_files.BOOT / 'default.py').read_text(encoding='utf-8')
        self.assertIn("if os.name=='nt':", text)
        self.assertLess(text.index("if os.name=='nt':"), text.index('import page_guard'))


if __name__ == '__main__':
    unittest.main()
