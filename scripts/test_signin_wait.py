"""A sheet that opens a sign-in waits until that sign-in has ENDED (Sir's phone, 2027-01-01: the sheet stood in front again with "Not signed in" although the sign-in had worked).
Kodi's executebuiltin(command, True) comes back as soon as a script was started; the made-up Kodi here does the same."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import runpy
import sys
import threading
import types
import unittest
from unittest.mock import patch
import shared_files

sys.path[:0] = [str(shared_files.BOOT), str(shared_files.LIB)]
import page_wait
import watch_history_ui as ui

OURS = 'RunScript(service.kodi.ios.bootstrap,simkl_signin_page)'
MARK = page_wait.WAITS + 'simkl_signin_page'
TRAKT = 'IOSSignInTrakt.xml'


class Kodi:
    """plan: what happens in each later tenth of a second, {number: function}. What was asked for is only noted: nothing waits for it, as in Kodi."""
    def __init__(self, plan=None, quits=10 ** 9):
        self.props, self.windows, self.asked, self.plan, self.ticks, self.quits = {}, set(), [], plan or {}, 0, quits
        home = types.SimpleNamespace(getProperty=lambda k: self.props.get(k, ''), clearProperty=lambda k: self.props.pop(k, None),
                                     setProperty=lambda k, v: self.props.__setitem__(k, v))
        self.gui = types.SimpleNamespace(Window=lambda _: home)
        self.xbmc = types.SimpleNamespace(executebuiltin=lambda c, wait=False: self.asked.append(c), Monitor=lambda: types.SimpleNamespace(waitForAbort=self.tick),
                                          getCondVisibility=lambda c: c[len('Window.IsActive('):-1] in self.windows, log=lambda *a: None, LOGINFO=1, LOGWARNING=2)

    def tick(self, _seconds):
        self.ticks += 1
        self.plan.get(self.ticks, lambda: None)()
        return self.ticks >= self.quits

    def word(self, word):
        return lambda: self.props.__setitem__(MARK, word)

    def wait(self, action=OURS, **more):
        with patch.dict(sys.modules, {'xbmcgui': self.gui}):
            return page_wait.until_done(self.xbmc, action, **more)


class Waiting(unittest.TestCase):
    def test_a_page_of_ours_is_over_when_it_says_so(self):
        kodi = Kodi()
        kodi.plan = {20: kodi.word('open'), 900: kodi.word('')}      # a minute and a half in the sign-in, longer than any start may take
        self.assertTrue(kodi.wait())
        self.assertEqual((kodi.ticks, kodi.asked), (900, [OURS]))

    def test_a_page_that_never_came_does_not_hold_the_sheet(self):
        kodi = Kodi()
        self.assertFalse(kodi.wait())
        self.assertLess(kodi.ticks, 200)
        self.assertNotIn(MARK, kodi.props)

    def test_the_sign_in_of_another_add_on_is_followed_by_its_window(self):
        kodi = Kodi()
        kodi.plan = {30: lambda: kodi.windows.add(TRAKT), 700: kodi.windows.clear}
        self.assertTrue(kodi.wait('RunScript(script.trakt,action=auth_info)', window=TRAKT))
        self.assertEqual(kodi.ticks, 700)
        self.assertEqual(kodi.props, {})

    def test_closing_the_sheet_or_kodi_ends_the_wait(self):
        stop = threading.Event()
        kodi = Kodi({5: stop.set})
        self.assertFalse(kodi.wait(stop=stop))
        self.assertEqual(kodi.ticks, 5)
        kodi = Kodi(quits=7)
        self.assertFalse(kodi.wait())
        self.assertEqual(kodi.ticks, 7)

    def test_the_page_starter_says_open_and_then_over_also_after_an_error(self):
        source = shared_files.BOOT / 'default.py'
        for fails in (False, True):
            kodi = Kodi()
            kodi.props[MARK] = 'asked'
            seen = []

            def run(path, run_name=''):
                seen.append((_os.path.basename(path), kodi.props.get(MARK)))
                if fails:
                    raise RuntimeError('page')
            quiet = types.SimpleNamespace(attach=lambda *a: None, event=lambda *a, **k: None, log_exception=lambda *a, **k: None)
            guard = types.SimpleNamespace(start=lambda *a: None)
            modules = {'xbmc': kodi.xbmc, 'xbmcgui': kodi.gui, 'xbmcvfs': types.SimpleNamespace(translatePath=lambda p: p), 'diagnostics': quiet, 'page_guard': guard}
            code = compile(source.read_text(encoding='utf-8'), str(source), 'exec')
            with patch.dict(sys.modules, modules), patch.object(sys, 'argv', ['default.py', 'simkl_signin_page']), patch.object(sys, 'path', list(sys.path)), patch.object(runpy, 'run_path', run):
                try:
                    exec(code, {'__name__': '__main__', '__file__': str(source)})
                except RuntimeError:
                    self.assertTrue(fails)
            self.assertEqual(seen, [('simkl_signin_page.py', 'open')])
            self.assertFalse(kodi.props.get(MARK))

    def test_a_page_nobody_waits_for_leaves_no_mark(self):
        text = (shared_files.BOOT / 'default.py').read_text(encoding='utf-8')
        self.assertIn('if home.getProperty(mark):home.setProperty(mark,word)', text)
        self.assertIn("'%s'+page" % page_wait.WAITS, text)


class Sheet(unittest.TestCase):
    def run_sheet(self, answers, signs):
        """(what the sheet said each time it was shown, what was opened). signs: what go() leaves behind, one per press: (came, service signed in)."""
        signed, shown, went, answers, signs = {'trakt': False, 'simkl': False}, [], [], iter(answers), iter(signs)

        def choose(spec):
            shown.append([row['status'] for row in spec['rows']])
            return next(answers)

        def go(action):
            went.append(action)
            came, key = next(signs)
            if key:
                signed[key] = True
            return came
        ui.run(choose, go, lambda: dict(signed))
        return shown, went

    def test_a_sign_in_that_worked_takes_the_sheet_away(self):
        self.assertEqual(self.run_sheet([1], [(True, 'simkl')]), ([['add', 'add']], [ui.SIMKL_SIGN_IN]))

    def test_a_cancelled_one_brings_it_back_with_the_true_state(self):
        self.assertEqual(self.run_sheet([0, -1], [(True, None)]), ([['add', 'add']] * 2, [ui.TRAKT_SIGN_IN]))

    def test_nothing_came_so_no_sheet_stands_over_a_late_sign_in(self):
        self.assertEqual(self.run_sheet([0], [(False, None)]), ([['add', 'add']], [ui.TRAKT_SIGN_IN]))


class Callers(unittest.TestCase):
    def test_no_page_of_ours_believes_that_kodi_waits_for_a_script(self):
        for name in ('watch_history_page', 'debrid_choose_page', 'download_route_page', 'onboarding'):
            text = (shared_files.BOOT / (name + '.py')).read_text(encoding='utf-8')
            self.assertNotRegex(text, r'executebuiltin\((?!DOWNLOAD)[^\n]*, ?True\)', name)

    def test_the_pcs_sheet_closes_after_a_sign_in_and_stays_after_a_cancelled_one(self):
        import firstrun, tool_windows, watch_history_page
        for works in (True, False):
            signed, closed, props = {'trakt': False, 'simkl': False}, [], {}

            class Window:
                def setProperty(self, k, v): props[k] = v
                def close(self): closed.append(1)

            def go(action, stop):
                signed['simkl'] = works
                return True

            def show(cls, xml):
                self.assertEqual(xml, firstrun.WATCH)
                sheet = cls()
                sheet.onInit()
                sheet.onClick(9742)
            inline = lambda target, args=(), daemon=None: types.SimpleNamespace(start=lambda: target(*args))
            with patch.object(tool_windows, 'show', show), patch.object(threading, 'Thread', inline):
                opened = watch_history_page._sheet_on_pc(Kodi().xbmc, types.SimpleNamespace(WindowXMLDialog=Window), lambda: dict(signed), dict, str, go)
            self.assertEqual((opened, bool(closed)), (['simkl'], works))


if __name__ == '__main__':
    unittest.main()
