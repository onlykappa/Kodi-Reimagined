import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
import install_watch as watcher


def line(words, at=None, level='error'):
    return '%s.000 T:1    %s <general>: CAddonInstallJob[plugin.video.a]: %s' % (time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(at)), level, words)


class Env:
    profile = ''

    def __init__(self, answers=(), logs=(), installs_after=None):
        self.answers, self.logs, self.shown, self.did = list(answers), list(logs), [], []
        self.now, self.installs_after = time.time(), installs_after

    def clock(self):
        return self.now

    def wait(self, seconds):
        self.now += seconds
        return False

    def new_log(self, back=0):
        env = self

        class Lines:
            def new(self):
                return env.logs.pop(0) if env.logs else ''
        return Lines()

    def open_page(self, ident):
        self.did.append('page')

    def version(self, ident):
        return '1.0' if self.installs_after and self.now > self.installs_after else ''

    def name_of(self, ident):
        return {'plugin.video.a': 'A'}.get(ident, ident)

    def ask(self, spec):
        self.shown.append(spec['title'])
        return self.answers.pop(0) if self.answers else None

    def kodi_install(self, ident):
        self.did.append('install')

    def pick_zip(self):
        return 'part.zip'

    def zip_id(self, path):
        return 'script.p'

    def install_file(self, path):
        self.did.append('file')
        return True

    def playing(self):
        return False

    newer = False

    def replaced(self):
        return self.newer

    def close_kodis_box(self, name):
        self.boxes = getattr(self, 'boxes', 0) + 1

    def free_bytes(self):
        return 10 ** 10

    def reachable(self):
        return False

    def drive(self):
        return 'C:'

    def remember(self, ident, found, update, title, text):
        self.did.append(title)

    def forget(self, ident):
        self.did.append('forget')


class Watch(unittest.TestCase):
    def go(self, env, update=False):
        return watcher.run_watch(env, 'plugin.video.a', update)

    def test_a_failure_during_a_film_closes_kodis_box_and_shows_no_card(self):
        env = Env()
        env.playing = lambda: True
        found = {'reason': watcher.why.OTHER, 'addon': 'plugin.video.a', 'part': '', 'version': '', 'at': 'x'}
        old, watcher.watch = watcher.watch, lambda *args: found
        try:
            self.assertEqual(self.go(env), found)
        finally:
            watcher.watch = old
        self.assertEqual((env.boxes, env.shown), (1, []))

    def test_a_good_install_gets_nothing_from_us(self):
        env = Env()
        env.installs_after = env.now + 2
        self.assertIsNone(self.go(env))
        self.assertEqual((env.shown, env.did), ([], ['forget']))

    def test_a_missing_part_chosen_by_hand_then_installed_again(self):
        env = Env(answers=[0], logs=[line('The dependency on script.p version 1.0 could not be satisfied.')])
        env.installs_after = env.now + 3
        self.go(env)
        self.assertEqual(env.shown, ['A needs script.p'])
        self.assertEqual(env.did, ['A was not installed', 'file', 'install', 'forget'])

    def test_a_download_is_tried_once_by_itself(self):
        env = Env(logs=[line('failed to download x'), line('failed to download x', time.time() + 2)])
        self.go(env)
        self.assertEqual(env.shown, ['No internet connection'])
        self.assertEqual(env.did, ['install', 'A was not installed'])

    def test_a_failed_update(self):
        env = Env(logs=[line('failed to download x')])
        self.go(env, update=True)
        self.assertEqual((env.shown, env.did), (['A did not update'], ['A was not updated']))

    def test_old_lines_shown_lines_and_other_add_ons_do_not_count(self):
        now = time.time()
        self.assertIsNone(watcher.failure(line('failed to download x', now - 100), 'plugin.video.a', now - 10))
        self.assertIsNone(watcher.failure(line('failed to download x'), 'plugin.video.b', now - 10))
        found = watcher.failure(line('something new went wrong'), 'plugin.video.a', now - 10)
        self.assertEqual(found['reason'], 'other')
        self.assertIsNone(watcher.failure(line('something new went wrong'), 'plugin.video.a', now - 10, found['at']))
        self.assertIsNone(watcher.failure(line('starting', level='info'), 'plugin.video.a', now - 10))

    def test_an_install_that_finished_before_the_watcher_began(self):
        text = line('x').split(' error')[0] + ' info <general>: CAddonMgr::FindAddon: plugin.video.a v3.3.0 installed'
        env = Env(logs=[text])
        start = env.now
        self.assertIsNone(self.go(env))
        self.assertLess(env.now - start, 5)
        self.assertEqual(env.did, ['forget'])
        self.assertFalse(watcher.went_in(text.replace('FindAddon:', 'FindAddons:'), 'plugin.video.a'))

    def test_a_newer_press_ends_the_older_watcher(self):
        env = Env()
        env.newer, start = True, env.now
        self.assertIsNone(self.go(env))
        self.assertLess(env.now - start, 5)

    def test_it_watches_for_a_quarter_of_an_hour(self):
        env = Env()
        start = env.now
        self.assertIsNone(self.go(env))
        self.assertGreaterEqual(env.now - start, watcher.LIMIT)
        self.assertEqual(env.did, [])          # nothing happened: the Notifications line keeps its card

    def test_the_log_is_read_on_from_where_it_was_and_whole_lines_only(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, 'kodi.log')
            path.write_bytes(b'old\n')
            log = watcher.Log(str(path))
            path.write_bytes(b'old\n' + b'busy\n' * 40000 + b'the line\nhalf')
            text = log.new()
            self.assertTrue(text.startswith('busy') and text.endswith('the line\n'))
            self.assertEqual(log.new(), '')
            path.write_bytes(b'new log\n')
            self.assertEqual(log.new(), 'new log\n')

    def test_the_notifications_line_always_does_something(self):
        with tempfile.TemporaryDirectory() as folder:
            env = Env()
            env.profile = folder
            freed = []
            env.open_page = lambda ident: env.did.append('page') if freed else self.fail('the page opened while still held')
            watcher.reopen(env, 'plugin.video.a', lambda: freed.append(1))     # nothing kept: the add-on's page
            watcher.keep(folder, 'plugin.video.a', {'found': {'reason': 'other', 'part': ''}, 'update': False})
            env.installs_after = env.now - 1                          # installed since: the page too
            watcher.reopen(env, 'plugin.video.a')
            self.assertEqual((env.did, env.shown), (['page', 'page'], []))
            env.installs_after, env.answers = None, [None]
            watcher.reopen(env, 'plugin.video.a')
            self.assertEqual(env.shown, ['A did not install'])


class Card(unittest.TestCase):
    def test_the_keyboard_pass_adds_no_second_close(self):
        sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
        import dpad
        import installcard
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / '1080i').mkdir()
            installcard.install(folder)
            path = Path(folder, '1080i', installcard.NAME)
            before = path.read_text(encoding='utf-8')
            dpad.install(folder)
            self.assertEqual(path.read_text(encoding='utf-8'), before)
            self.assertEqual([n for n, _ in dpad.problems(folder)], [])

    def test_a_name_from_the_repository_list(self):
        import sqlite3
        import install_help
        with tempfile.TemporaryDirectory() as folder:
            base = sqlite3.connect(str(Path(folder, 'Addons33.db')))
            base.execute('create table addons (id integer primary key, addonID text, name text, version text)')
            base.execute("insert into addons (addonID, name) values ('a.b', 'A B')")
            base.commit()
            base.close()
            self.assertEqual(install_help.repository_name(folder, 'a.b'), 'A B')
            self.assertEqual(install_help.repository_name(folder, 'c.d'), '')


class RealKodi(unittest.TestCase):
    """The real Env over install_help.Kodi, with xbmc stand-ins: a stand-in Env hid an override that broke Choose the file."""

    def env(self):
        import types
        import addons_zip
        import install_help
        ran = []
        xbmc = types.SimpleNamespace(executebuiltin=ran.append, Monitor=lambda: None)
        vfs = types.SimpleNamespace(translatePath=lambda p: tempfile.gettempdir())
        old, addons_zip.shared_zip_module = addons_zip.shared_zip_module, lambda v: types.SimpleNamespace(zip_install=None)
        try:
            addon = types.SimpleNamespace(Addon=lambda i='': types.SimpleNamespace(getAddonInfo=lambda key: ''))
            return watcher.environment(xbmc, types.SimpleNamespace(), vfs, addon)(), install_help, ran
        finally:
            addons_zip.shared_zip_module = old

    def test_the_zip_routes_install_is_not_replaced(self):
        env, install_help, ran = self.env()
        self.assertIs(type(env).install, install_help.Kodi.install)
        asked = []
        env.install_addon = asked.append
        env.kodi_install('plugin.video.a')
        self.assertEqual(asked, ['plugin.video.a'])

    def test_kodis_download_box_is_answered_only_when_it_is_about_this_add_on(self):
        import types
        import install_help
        for text, clicks in (('you must download an add-on:\nA B', ['SendClick(10100,11)']), ('Delete Something Else?', [])):
            ran = []
            xbmc = types.SimpleNamespace(executebuiltin=ran.append, getInfoLabel=lambda label: text, sleep=lambda ms: None,
                                         getCondVisibility=lambda condition: condition == 'Window.IsActive(yesnodialog)')
            install_help.install_from_repository(xbmc, 'a.b', 'A B')
            self.assertEqual(ran, ['InstallAddon(a.b)'] + clicks)

    def test_a_chosen_file_is_checked_before_it_is_opened(self):
        env, _, _ = self.env()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, 'x.zip')
            path.write_bytes(b'not a zip')
            self.assertEqual(env.zip_id(str(path)), '')          # zip_install is None: it was never asked


class Wiring(unittest.TestCase):
    def test_the_page_starts_the_watcher_with_the_press(self):
        sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
        import addondetail
        text = addondetail.page()
        self.assertIn('watch_install,$INFO[ListItem.Property(Addon.ID)]', text)
        self.assertLess(text.index('watch_update'), text.index('<onclick>SendClick(8)</onclick>'))


class SameAddon(unittest.TestCase):
    """A repository's page of an add-on installed from elsewhere."""

    class Env:
        def __init__(self, version):
            self.opened, self._version = [], version

        def version(self, ident):
            return self._version

        def open_page(self, ident):
            self.opened.append(ident)

        def sleep(self, seconds):
            pass

    def run_page(self, version, label, seen=0.0):
        env = self.Env(version)
        watcher.installed_page(env, 'plugin.video.x', lambda: label, 'Uninstall', seen, 100.0)
        return env.opened

    def test_installed_from_elsewhere_shows_its_own_page(self):
        self.assertEqual(self.run_page('1.0', 'Install'), ['plugin.video.x'])

    def test_its_own_page_a_missing_addon_and_a_second_time_are_left_alone(self):
        self.assertEqual(self.run_page('1.0', 'Uninstall'), [])
        self.assertEqual(self.run_page('', 'Install'), [])
        self.assertEqual(self.run_page('1.0', ''), [])
        self.assertEqual(self.run_page('1.0', 'Install', seen=95.0), [])


if __name__ == '__main__':
    unittest.main()
