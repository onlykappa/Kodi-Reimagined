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
    def __init__(self, answers=(), logs=(), installs_after=None):
        self.answers, self.logs, self.shown, self.did = list(answers), list(logs), [], []
        self.now, self.installs_after = time.time(), installs_after

    def clock(self):
        return self.now

    def wait(self, seconds):
        self.now += seconds
        return False

    def log(self):
        return self.logs.pop(0) if self.logs else ''

    def version(self, ident):
        return '1.0' if self.installs_after and self.now > self.installs_after else ''

    def name_of(self, ident):
        return {'plugin.video.a': 'A'}.get(ident, ident)

    def ask(self, spec):
        self.shown.append(spec['title'])
        return self.answers.pop(0) if self.answers else None

    def install(self, ident):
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

    def test_old_lines_and_other_add_ons_do_not_count(self):
        since = time.time()
        self.assertIsNone(watcher.failure(line('failed to download x', since - 100), 'plugin.video.a', since - 5))
        self.assertIsNone(watcher.failure(line('failed to download x'), 'plugin.video.b', since - 5))
        self.assertEqual(watcher.failure(line('something new went wrong'), 'plugin.video.a', since - 5)['reason'], 'other')
        self.assertIsNone(watcher.failure(line('starting', level='info'), 'plugin.video.a', since - 5))

    def test_the_log_is_read_from_its_end_only(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, 'kodi.log')
            path.write_bytes(b'a' * 100 + b'the end')
            self.assertEqual(watcher.tail(str(path), 7), 'the end')

    def test_the_card_is_kept_for_the_notifications_line(self):
        with tempfile.TemporaryDirectory() as folder:
            watcher.keep(folder, 'a.b', {'update': False})
            self.assertEqual(watcher.saved(folder), {'a.b': {'update': False}})
            watcher.keep(folder, 'a.b', None)
            self.assertEqual(watcher.saved(folder), {})


class Wiring(unittest.TestCase):
    def test_the_page_starts_the_watcher_with_the_press(self):
        sys.path.insert(0, str(ROOT / 'migration/windows/ui'))
        import addondetail
        text = addondetail.page()
        self.assertIn('watch_install,$INFO[ListItem.Property(Addon.ID)]', text)
        self.assertLess(text.index('watch_update'), text.index('<onclick>SendClick(8)</onclick>'))


if __name__ == '__main__':
    unittest.main()
