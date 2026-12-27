import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import io
import os
import sqlite3
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import install_help as helper
import zip_install


def make(folder, ident, requires=(), source=''):
    path = os.path.join(folder, ident + '.zip')
    needs = ''.join('<import addon="%s" version="%s"/>' % (i, v) for i, v in requires)
    meta = '<extension point="xbmc.addon.metadata"><source>%s</source></extension>' % source if source else ''
    with zipfile.ZipFile(path, 'w') as z:
        z.writestr('%s/addon.xml' % ident, '<addon id="%s" name="%s" version="1.0"><requires>%s</requires>%s</addon>' % (ident, ident, needs, meta))
    return path


class Env:
    """A stand-in for Kodi. answers: the button pressed on each card in turn."""

    def __init__(self, folder, answers=(), offered=(), urls=None, results=()):
        self.folder, self.answers, self.shown, self.done = folder, list(answers), [], []
        self.have, self.repo = {}, {i: 'repository.mine' for i in offered}
        self.urls, self.results, self.picked = urls or {}, list(results), None
        self.turned, self.lost, self.wants = [], 0, ()

    def about(self, path, info):
        pass

    def ask(self, spec):
        self.shown.append(spec['title'])
        return self.answers.pop(0) if self.answers else None

    def progress(self, spec):
        self.shown.append(spec['step'])

    def installed(self):
        return dict(self.have)

    def offered(self, needs):
        return {i: self.repo[i] for i, _ in needs if i in self.repo}

    def enable(self, ident, on):
        self.turned.append((ident, on))

    def stopped(self):
        return False

    def again(self):
        pass

    def name_of(self, ident):
        return ident

    def python_version(self):
        return '3.0.1', '3.0.0'

    def locate(self, address, part, minimum):
        return self.urls.get(part)

    def download(self, url, part, minimum):
        if self.lost:
            self.lost -= 1
            raise OSError('gone')
        return url and make(self.folder, part, self.wants) if url != 'bad' else None

    def pick_zip(self):
        return self.picked

    def install(self, path, info):
        ok = self.results.pop(0) if self.results else True
        if ok is True:
            self.done.append(info['id'])
            self.have[info['id']] = (info['version'], True)
        return ok, ''

    def free_bytes(self):
        return 10 ** 10

    def reachable(self):
        return True

    def drive(self):
        return 'C:'

    def can_open(self, info):
        return True

    def open(self, ident):
        self.done.append('open ' + ident)

    def installed_note(self, info):
        self.done.append('note')


SITE = 'https://github.com/Kodi-vStream/venom'


class Flow(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.zip = make(self.tmp, 'plugin.video.v', [('xbmc.python', '3.0.0'), ('repository.v', '')], SITE)

    def go(self, env):
        return helper.flow(env, self.zip, zip_install.inspect)

    def test_a_part_from_a_new_place_is_asked_first(self):
        env = Env(self.tmp, answers=[1], urls={'repository.v': 'https://x'})
        self.assertEqual((self.go(env), env.done), (helper.CLOSED, []))
        self.assertEqual(env.shown, ['plugin.video.v needs one more add-on'])

    def test_install_both(self):
        env = Env(self.tmp, answers=[0, 1], urls={'repository.v': 'https://x'})
        self.assertEqual(self.go(env), helper.INSTALLED)
        self.assertEqual(env.done, ['repository.v', 'plugin.video.v'])
        self.assertEqual(env.shown[-3:], ['STEP 1 OF 2', 'STEP 2 OF 2', 'plugin.video.v is ready'])

    def test_a_part_that_cannot_be_found_is_chosen_by_hand_and_the_first_carries_on(self):
        env = Env(self.tmp, answers=[0])
        env.picked = make(self.tmp, 'repository.v')
        self.assertEqual(self.go(env), helper.INSTALLED)
        self.assertEqual(env.done, ['repository.v', 'plugin.video.v'])
        self.assertEqual(env.shown[-3:], ['STEP 1 OF 2', 'STEP 2 OF 2', 'plugin.video.v is ready'])

    def test_the_wrong_file(self):
        env = Env(self.tmp, answers=[0, 0])
        env.picked = make(self.tmp, 'repository.other')      # the file list opens again each time it is wrong
        self.assertEqual((self.go(env), env.done), (helper.CLOSED, []))
        self.assertEqual(env.shown.count('This file cannot be used'), 2)

    def test_parts_from_your_own_repositories_are_not_asked_about(self):
        env = Env(self.tmp, answers=[1], offered=['repository.v'])
        self.assertEqual(self.go(env), helper.INSTALLED)
        self.assertEqual(env.shown, ['STEP 1 OF 1', 'plugin.video.v is ready'])

    def test_one_retry_by_itself_then_the_card(self):
        env = Env(self.tmp, offered=['repository.v'], results=[False, False])
        self.assertEqual(self.go(env), helper.CLOSED)
        self.assertEqual(env.shown[-1], 'plugin.video.v did not install')
        env = Env(self.tmp, answers=[1], offered=['repository.v'], results=[False, True])
        self.assertEqual(self.go(env), helper.INSTALLED)

    def test_stopped(self):
        env = Env(self.tmp, offered=['repository.v'], results=[None])
        self.assertEqual(self.go(env), helper.STOPPED)
        self.assertEqual(env.shown[-1], 'Installation stopped')

    def test_made_for_a_newer_kodi_installs_nothing(self):
        self.zip = make(self.tmp, 'plugin.video.n', [('xbmc.python', '3.9.0')])
        env = Env(self.tmp)
        self.assertEqual((self.go(env), env.done), (helper.CLOSED, []))

    def test_made_for_an_older_kodi_installs_nothing(self):
        self.zip = make(self.tmp, 'plugin.video.old', [('xbmc.python', '2.25.0')])
        env = Env(self.tmp)
        self.assertEqual((self.go(env), env.done), (helper.CLOSED, []))

    def test_reads_kodis_python_range(self):
        path = os.path.join(self.tmp, 'addon.xml')
        Path(path).write_text('<addon id="xbmc.python" version="3.0.1"><backwards-compatibility abi="3.0.0"/></addon>')
        self.assertEqual(helper.python_range(path), ('3.0.1', '3.0.0'))
        self.assertEqual(helper.python_range(path + 'x'), ('', ''))

    def test_a_damaged_file(self):
        Path(self.zip).write_bytes(b'no')
        self.assertEqual(self.go(Env(self.tmp, answers=[0])), helper.ANOTHER)


class Parts(unittest.TestCase):
    setUp = Flow.setUp
    go = Flow.go

    def test_a_connection_lost_while_fetching_offers_try_again(self):
        env = Env(self.tmp, answers=[0, 0, 1], urls={'repository.v': 'https://x'})
        env.lost, env.reachable = 1, lambda: False
        self.assertEqual(self.go(env), helper.INSTALLED)
        self.assertIn('No internet connection', env.shown)

    def test_a_fetched_file_that_is_wrong_is_not_called_the_persons_file(self):
        env = Env(self.tmp, answers=[0, 1], urls={'repository.v': 'bad'})
        self.assertEqual(self.go(env), helper.CLOSED)
        self.assertEqual(env.shown[-1], 'plugin.video.v did not install')

    def test_a_part_of_a_part(self):
        env = Env(self.tmp, answers=[0], urls={'repository.v': 'https://x'})
        env.wants = [('script.deeper', '')]
        self.assertEqual((self.go(env), env.done), (helper.CLOSED, []))

    def test_an_older_part_counts_as_missing(self):
        self.zip = make(self.tmp, 'plugin.video.o', [('script.a', '2.0')])
        env = Env(self.tmp, offered=['script.a'])
        env.have['script.a'] = ('1.0', True)
        self.assertEqual((self.go(env), env.done), (helper.CLOSED, []))

    def test_a_part_that_is_off_is_turned_on_and_back_off_if_nothing_came_of_it(self):
        self.zip = make(self.tmp, 'plugin.video.o', [('script.a', '1.0')])
        env = Env(self.tmp, answers=[1])
        env.have['script.a'] = ('1.0', False)
        self.assertEqual((self.go(env), env.turned), (helper.INSTALLED, [('script.a', True)]))
        env = Env(self.tmp, answers=[1], results=[False, False])
        env.have['script.a'] = ('1.0', False)
        self.assertEqual((self.go(env), env.turned), (helper.CLOSED, [('script.a', True), ('script.a', False)]))

    def test_install_again_after_stop(self):
        env = Env(self.tmp, answers=[0, 1], offered=['repository.v'], results=[None, True])
        self.assertEqual(self.go(env), helper.INSTALLED)

    def test_a_huge_zip_is_refused_before_it_is_read(self):
        import install_fetch
        self.addCleanup(setattr, install_fetch, 'UNPACKED', install_fetch.UNPACKED)
        install_fetch.UNPACKED = 1
        env = Env(self.tmp, answers=[1])
        self.assertEqual((self.go(env), env.done), (helper.CLOSED, []))


class Route(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addons = os.path.join(tmp.name, 'addons')
        os.makedirs(self.addons)
        self.root = tmp.name
        self.zip = make(tmp.name, 'a.b')

    def go(self, seen=True, cancelled=False):
        return helper.install_zip(self.addons, self.zip, zip_install.inspect(self.zip), zip_install, lambda: None, lambda c, s, x=None: c(),
                                  lambda: {'a.b'} if seen else set(), lambda p: None, lambda i: None, lambda: cancelled, lambda w: None)

    def test_in_completely_or_not_at_all(self):
        self.assertEqual(self.go(seen=False), (False, ''))
        self.assertEqual(os.listdir(self.addons), [])
        self.assertEqual(self.go(cancelled=True), (None, ''))
        self.assertEqual(self.go(), (True, ''))
        self.assertEqual(os.listdir(self.addons), ['a.b'])

    def test_an_installed_one_stays_as_it_was(self):
        os.makedirs(os.path.join(self.addons, 'a.b'))
        Path(self.addons, 'a.b', 'old.txt').write_text('old')
        self.assertEqual(self.go(seen=False), (False, ''))
        self.assertEqual(os.listdir(os.path.join(self.addons, 'a.b')), ['old.txt'])


class FullDisk(unittest.TestCase):
    def test_no_room_for_the_spare_copy(self):
        with tempfile.TemporaryDirectory() as root:
            addons = os.path.join(root, 'addons')
            os.makedirs(os.path.join(addons, 'a.b'))

            def copy(a, b):
                os.makedirs(b)
                raise OSError(28, 'No space left')

            self.assertEqual(helper.keeping_the_old(addons, 'a.b', lambda: self.fail('installed'), lambda w: None, copytree=copy), (helper.FULL, ''))
            self.assertEqual(os.listdir(root), ['addons'])
            self.assertEqual(os.listdir(addons), ['a.b'])
        env = Env('', results=[helper.FULL])
        env.free_bytes = lambda: 12 * 2 ** 20
        self.assertEqual(helper._put(env, 'x', {}, 'a', []), helper.CLOSED)
        self.assertEqual(env.shown, ['Not enough space on C:'])
        env = Env('', results=[helper.FULL])
        env.have['x'] = ('1.0', True)
        self.assertEqual(helper._put(env, 'x', {'id': 'x'}, 'a', []), helper.CLOSED)
        self.assertEqual(env.shown, ['a did not update'])


class Leftovers(unittest.TestCase):
    def test_tidied_and_the_only_copy_brought_back(self):
        with tempfile.TemporaryDirectory() as root:
            addons = os.path.join(root, 'addons')
            os.makedirs(os.path.join(addons, 'kept.one'))
            os.makedirs(os.path.join(root, 'kr-install-a', 'new'))
            os.makedirs(os.path.join(root, 'kr-install-b', 'old'))
            Path(root, 'kr-install-b', 'old', 'addon.xml').write_text('<addon id="lost.one"/>')
            os.makedirs(os.path.join(root, 'kr-old-c', 'gone.one'))
            self.assertEqual(sorted(helper.tidy(addons)), ['gone.one', 'lost.one'])
            self.assertEqual(sorted(os.listdir(addons)), ['gone.one', 'kept.one', 'lost.one'])
            self.assertEqual(os.listdir(root), ['addons'])

    def test_a_running_install_is_not_touched(self):      # tidy runs only at the service's start, never from a press
        import inspect
        self.assertNotIn('tidy', inspect.getsource(helper.run))
        service = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        self.assertEqual(service.count('install_help.tidy('), 1)
        self.assertLess(service.index('shut_engine(xbmc, xbmcgui, root, monitor)\n'), service.index('install_help.tidy('))


class Picture(unittest.TestCase):
    def test_the_add_ons_own_icon(self):
        with tempfile.TemporaryDirectory() as folder:
            path = make(folder, 'a.b')
            self.assertEqual(helper.picture(path, 'a.b', folder), '')
            with zipfile.ZipFile(path, 'a') as z:
                z.writestr('a.b/icon.png', b'x')
            self.assertEqual(os.path.basename(helper.picture(path, 'a.b', folder)), 'icon.png')


class Repositories(unittest.TestCase):
    def test_reads_kodis_database(self):
        with tempfile.TemporaryDirectory() as folder:
            base = sqlite3.connect(os.path.join(folder, 'Addons33.db'))
            base.executescript('create table addons(id integer, addonID text, version text); create table repo(id integer, addonID text); create table addonlinkrepo(idRepo integer, idAddon integer);'
                               "insert into addons values(1,'script.a','2.0'); insert into repo values(7,'repository.r'); insert into addonlinkrepo values(7,1);")
            base.commit()
            base.close()
            self.assertEqual(helper.from_repositories(folder, [('script.a', '1.0'), ('script.b', '')]), {'script.a': 'repository.r'})
            self.assertEqual(helper.from_repositories(folder, [('script.a', '3.0')]), {})
            self.assertEqual(helper.from_repositories(folder, []), {})


class SharedRoute(unittest.TestCase):
    def test_found_beside_kodi_on_a_fresh_install(self):
        import types
        import addons_zip
        with tempfile.TemporaryDirectory() as folder:
            os.makedirs(os.path.join(folder, 'xbmc', 'service.kodi.ios.bootstrap'))
            Path(folder, 'xbmc', 'service.kodi.ios.bootstrap', 'addon_zip.py').write_text('x')
            where = {'special://home/addons/': os.path.join(folder, 'home'), 'special://xbmc/addons/': os.path.join(folder, 'xbmc')}
            vfs = types.SimpleNamespace(translatePath=lambda s: os.path.join(where[s.split('service')[0]], 'service.kodi.ios.bootstrap', ''))
            self.assertTrue(addons_zip.shared_zip_path(vfs).startswith(where['special://xbmc/addons/']))


class OldAddon(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addons = os.path.join(tmp.name, 'addons')
        self.folder = os.path.join(self.addons, 'a.b')
        os.makedirs(self.folder)
        Path(self.folder, 'old.txt').write_text('old')
        self.root, self.log = tmp.name, []

    def broken(self):      # what the shared route does on a failed update: writes over it, then removes the folder
        import shutil
        shutil.rmtree(self.folder)
        return False, 'no'

    def test_a_failed_update_leaves_the_old_add_on(self):
        helper.keeping_the_old(self.addons, 'a.b', self.broken, self.log.append)
        self.assertEqual(os.listdir(self.folder), ['old.txt'])
        self.assertEqual(os.listdir(self.root), ['addons'])

    def held(self, a, b):
        raise OSError('held')

    def kept(self):
        return next(n for n in os.listdir(self.root) if n.startswith('kr-old-'))

    def half(self):      # an install that leaves a partial folder behind
        Path(self.folder, 'old.txt').unlink()
        Path(self.folder, 'half.txt').write_text('h')
        return False, ''

    def test_the_copy_stays_while_the_folder_is_not_whole(self):
        self.assertEqual(helper.keeping_the_old(self.addons, 'a.b', self.half, self.log.append, rename=self.held), (helper.KEPT, ''))
        self.assertEqual(os.listdir(os.path.join(self.root, self.kept(), 'a.b')), ['old.txt'])
        self.assertIn(self.kept(), self.log[0])
        self.assertEqual(helper.tidy(self.addons, rename=self.held), [])      # still held at the next start: the copy stays
        self.assertEqual(os.listdir(os.path.join(self.root, self.kept(), 'a.b')), ['old.txt'])
        self.assertEqual(helper.tidy(self.addons), ['a.b'])
        self.assertEqual((os.listdir(self.folder), os.listdir(self.root)), (['old.txt'], ['addons']))

    def test_quit_in_the_middle_of_putting_back(self):
        def cut(a, b):
            os.rename(a, b)
            raise KeyboardInterrupt      # Kodi ends the script between the two renames

        with self.assertRaises(KeyboardInterrupt):
            helper.keeping_the_old(self.addons, 'a.b', self.half, self.log.append, rename=cut)
        self.assertFalse(os.path.exists(self.folder))
        self.assertEqual(helper.tidy(self.addons), ['a.b'])
        self.assertEqual(os.listdir(self.folder), ['old.txt'])

    def test_a_finished_or_unstarted_copy_changes_nothing(self):
        os.makedirs(os.path.join(self.root, 'kr-old-x', 'a.b'))
        Path(self.root, 'kr-old-x', 'done').write_text('')
        os.makedirs(os.path.join(self.root, 'kr-old-y', 'copying'))
        os.makedirs(os.path.join(self.root, 'kr-gone-z', 'a.b'))
        self.assertEqual(helper.tidy(self.addons), [])
        self.assertEqual((os.listdir(self.folder), os.listdir(self.root)), (['old.txt'], ['addons']))



class Nameless(Env):
    """Our zip install leaves an add-on's own words unread until Kodi restarts."""

    def __init__(self, folder, answers=()):
        Env.__init__(self, folder, answers, urls={'repository.v': 'https://x'})
        self.marked, self.restarted, self.quiet = [], 0, False

    def nameless(self):
        return ['plugin.video.v']

    def later(self, idents):
        self.marked += idents

    def restart(self):
        self.restarted += 1


class Words(Flow):
    def test_restart_now_instead_of_open(self):
        env = Nameless(self.tmp, answers=[0, 0])
        self.assertEqual(self.go(env), helper.INSTALLED)
        self.assertEqual((env.shown[-1], env.restarted, env.marked), ('plugin.video.v is installed', 1, ['plugin.video.v']))
        self.assertNotIn('open plugin.video.v', env.done)

    def test_later_only_marks_it(self):
        env = Nameless(self.tmp, answers=[0, 1])
        self.go(env)
        self.assertEqual((env.restarted, env.marked), (0, ['plugin.video.v']))

    def test_a_part_fetched_on_the_way_shows_no_card(self):
        env = Nameless(self.tmp, answers=[0])
        env.quiet = True
        self.go(env)
        self.assertNotIn('plugin.video.v is installed', env.shown)


if __name__ == '__main__':
    unittest.main()
