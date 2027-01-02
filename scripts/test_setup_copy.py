"""The setup copy (setup_copy.py) on made-up profiles: what goes in and what never does, that nothing private is said, and that a stop at any moment leaves the old or the new setup."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import setup_copy as sc

BOOT, ENGINE = 'addon_data/service.kodi.ios.bootstrap/', 'addon_data/plugin.video.elementum/'
SECRET, TITLE = 'SECRETKEY123', 'Night Film'
TOKEN = BOOT + 'premiumize.token'


class Kill(BaseException):
    """The power goes: nothing in the code gets to tidy up."""


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.top = os.path.realpath(tmp.name)
        self.user, self.store = os.path.join(self.top, 'portable_data', 'userdata'), os.path.join(self.top, 'setup-copies')
        self.said = []
        quick = mock.patch.object(sc.os, 'fsync', lambda handle: None)      # waiting for the disk is not what is tested, and there are hundreds of stops
        quick.start()
        self.addCleanup(quick.stop)
        self.file('guisettings.xml', '<settings>old</settings>')
        self.file('favourites.xml', TITLE)
        self.file(TOKEN, SECRET)
        self.file(BOOT + 'link-history.json', '{"links": []}')
        self.base('Database/MyVideos131.db', 'old')

    def path(self, rel):
        return os.path.join(self.user, *rel.split('/'))

    def file(self, rel, data=b'x', top=None):
        path = os.path.join(top or self.user, *rel.split('/'))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'wb') as handle:
            handle.write(data.encode() if isinstance(data, str) else data)
        return path

    def large(self, rel, size):
        path = self.file(rel)
        with open(path, 'r+b') as handle:
            handle.truncate(size)
        return path

    def base(self, rel, word):
        path = self.file(rel, b'')
        con = sqlite3.connect(path)
        con.execute('create table film (name)')
        con.execute('insert into film values (?)', (word,))
        con.commit()
        con.close()
        return path

    def save(self, **more):
        more.setdefault('stopped', lambda: True)
        more.setdefault('reserve', 0)
        return sc.save(self.user, self.store, '1.5', log=self.said.append, **more)

    def back(self, copy, in_use=lambda: False, **more):
        return sc.put_back(copy, self.user, in_use, log=self.said.append, reserve=0, **more)

    def names(self, copy):
        return sorted(row[0].split('/', 1)[1] if row[0].startswith('userdata/') else row[0] for row in sc._data(copy)['files'])

    def missing(self, copy):
        return dict(sc._data(copy)['missing'])

    def state(self, folder=None):
        folder = folder or self.user
        out = {}
        for where, _, files in os.walk(folder):
            for name in files:
                with open(os.path.join(where, name), 'rb') as handle:
                    out[os.path.relpath(os.path.join(where, name), folder).replace(os.sep, '/')] = handle.read()
        return out


class GoesIn(Case):
    def test_a_copy_has_everything_and_gets_its_name_only_when_whole(self):
        self.file('something new/no list knows.dat')
        out = self.save()
        self.assertTrue(out['ok'], out)
        self.assertEqual(self.names(out['copy']), sorted(self.state()))
        self.assertEqual((sc.newest(self.store), os.listdir(self.store)), (out['copy'], [os.path.basename(out['copy'])]))
        self.assertEqual(sc._check(out['copy'])['version'], '1.5')

    def test_what_comes_back_by_itself_stays_out(self):
        for rel in ('Thumbnails/a/1.jpg', 'Database/Textures13.db', ENGINE + 'bin/windows_x64/elementum.exe', ENGINE + 'cache.db', BOOT + 'live_cache/1.xml', BOOT + 'umbrella-opening/a/0.blk',
                    BOOT + 'search-cache.json', BOOT + 'provider-titles.json.lock', 'addon_data/plugin.video.themoviedb.helper/database_07/ItemDetails.db',
                    'addon_data/plugin.video.themoviedb.helper/blur_v3/a.jpg', 'addon_data/plugin.video.kodi.ios.watch/listings/r1.json', 'kodi.log', 'a/__pycache__/b.pyc'):
            self.file(rel)
        self.assertEqual(self.names(self.save()['copy']), sorted(['Database/MyVideos131.db', 'favourites.xml', 'guisettings.xml', TOKEN, BOOT + 'link-history.json']))

    def test_a_database_in_use_is_copied_whole_with_what_is_still_in_its_side_file(self):
        path = self.base('Database/TV46.db', 'one')
        con = sqlite3.connect(path)
        self.addCleanup(con.close)
        con.execute('pragma journal_mode=wal')
        con.execute("insert into film values ('two')")
        con.commit()
        self.assertGreater(os.path.getsize(path + '-wal'), 0)
        copy = self.save()['copy']
        kept = sqlite3.connect(os.path.join(copy, 'files', 'userdata', 'Database', 'TV46.db'))
        self.assertEqual(kept.execute('select name from film').fetchall(), [('one',), ('two',)])
        kept.close()

    def test_a_spoiled_database_is_named_missing_and_the_rest_is_saved(self):
        self.file('Database/Epg16.db', b'SQLite format 3\0' + b'z' * 5000)
        out = self.save()
        self.assertEqual((out['ok'], self.missing(out['copy'])), (True, {'userdata/Database/Epg16.db': 'unreadable'}))

    def test_a_file_that_keeps_changing_is_not_taken_half(self):
        busy = self.path('favourites.xml')
        real, count = os.stat, [0]

        def moving(path, *args, **kwargs):
            if str(path) == busy:
                count[0] += 1
                os.utime(busy, ns=(count[0] * 10 ** 9, count[0] * 10 ** 9))
            return real(path, *args, **kwargs)
        with mock.patch.object(sc.os, 'stat', moving):
            copy = self.save()['copy']
        self.assertEqual(self.missing(copy), {'userdata/favourites.xml': 'changing'})

    def test_own_add_ons_go_in_and_the_apps_own_do_not(self):
        addons = os.path.join(self.top, 'portable_data', 'addons')
        for rel in ('mine/addon.xml', 'ours/addon.xml', 'packages/a.zip', 'temp/b'):
            self.file(rel, top=addons)
        copy = self.save(addons=addons, shipped=['ours'])['copy']
        self.assertEqual([n for n in self.names(copy) if n.startswith('addons/')], ['addons/mine/addon.xml'])
        os.remove(os.path.join(addons, 'mine', 'addon.xml'))
        self.assertTrue(self.back(copy, addons=addons)['ok'])
        self.assertTrue(os.path.isfile(os.path.join(addons, 'mine', 'addon.xml')))


class StaysOut(Case):
    def test_films_and_downloads_never_go_in_wherever_they_are(self):
        self.file('Films here/Sintel.srt')
        self.file('Films here/Sintel.mkv')
        self.file('deep/down/Kodi Downloads/Movies/A.nfo')
        self.file('addon_data/other/B.MP4')
        self.file(BOOT + 'download_route.json', json.dumps({'pc_folder': self.path('Films here')}))
        self.file(ENGINE + 'settings.xml', '<settings><setting id="download_path">special://profile/torrents &amp; more/</setting></settings>')
        self.file('torrents & more/C.part1')
        self.file('told/D.nfo')
        names = self.names(self.save(downloads=[self.path('told')])['copy'])
        self.assertEqual([n for n in names if re.search('Sintel|A.nfo|B.MP4|C.part1|D.nfo', n)], [])
        self.assertIn(ENGINE + 'settings.xml', names)

    def test_a_download_folder_chosen_inside_or_above_the_settings_never_empties_the_copy(self):
        self.file('addon_data/Movies/A.nfo')
        for folder in (self.user, self.top, self.path('addon_data'), self.path(BOOT.rstrip('/')), self.path('Database')):
            names = self.names(self.save(downloads=[folder])['copy'])
            self.assertTrue({TOKEN, 'Database/MyVideos131.db', 'guisettings.xml'} <= set(names), folder)
        self.assertNotIn('addon_data/Movies/A.nfo', self.names(self.save(downloads=[self.path('addon_data')])['copy']))

    def test_links_and_junctions_are_not_followed(self):
        away = os.path.join(self.top, 'away')
        self.file('private.txt', top=away)
        link = self.path('elsewhere')
        if os.name == 'nt':
            subprocess.run(['cmd', '/c', 'mklink', '/J', link, away], check=True, stdout=subprocess.DEVNULL)
        else:
            os.symlink(away, link)
        self.assertTrue(os.path.isfile(os.path.join(link, 'private.txt')))
        self.assertFalse([n for n in self.names(self.save()['copy']) if 'private' in n])
        os.rmdir(link) if os.name == 'nt' else os.remove(link)

    def test_one_large_unknown_file_stays_out_and_only_its_size_is_said(self):
        self.large('odd/' + TITLE + '.bin', 51 * sc.MB)
        with mock.patch.object(sc, 'KNOWN', re.compile('Database/MyVideos131.db$')):
            names = self.names(self.save()['copy'])
        self.assertNotIn('odd/' + TITLE + '.bin', names)
        self.assertIn('setup copy: one file of 51 MB left out', self.said)

    def test_a_large_library_does_go_in(self):
        with mock.patch.object(sc, 'LIMIT', 10):
            self.assertIn('Database/MyVideos131.db', self.names(self.save()['copy']))

    def test_the_engines_own_files_only_while_it_is_stopped(self):
        self.file(ENGINE + 'storm.db', b'bolt')
        self.file(ENGINE + 'settings.xml', '<settings/>')
        copy = self.save()['copy']
        self.assertIn(ENGINE + 'storm.db', self.names(copy))
        self.said.clear()
        copy = self.save(stopped=lambda: False)['copy']
        self.assertEqual(self.missing(copy), {'userdata/' + ENGINE + 'storm.db': 'engine'})
        self.assertIn(ENGINE + 'settings.xml', self.names(copy))
        self.assertEqual([line for line in self.said if 'engine' in line], ['setup copy: the engine is running, its own files are left out'])
        self.file(ENGINE + 'storm.db', b'present')
        self.assertTrue(self.back(copy)['ok'])
        self.assertEqual(self.state()[ENGINE + 'storm.db'], b'present')

    def test_an_engine_that_starts_while_it_is_copied_does_not_count(self):
        self.file(ENGINE + 'storm.db', b'bolt')
        answers = iter([True, False])
        self.assertEqual(self.missing(self.save(stopped=lambda: next(answers))['copy']), {'userdata/' + ENGINE + 'storm.db': 'engine'})

    @unittest.skipUnless(os.name == 'nt', 'the engine is only on Windows')
    def test_a_running_program_is_seen_without_touching_it(self):
        self.assertTrue(sc.engine_stopped(self.user))
        program = self.path(ENGINE + 'bin/windows_x64/elementum.exe')
        os.makedirs(os.path.dirname(program))
        shutil.copy(os.path.join(os.environ['SystemRoot'], 'System32', 'ping.exe'), program)
        self.assertTrue(sc.engine_stopped(self.user))
        running = subprocess.Popen([program, '-n', '20', '127.0.0.1'], stdout=subprocess.DEVNULL)
        try:
            self.assertFalse(sc.engine_stopped(self.user))
        finally:
            running.kill()
            running.wait(10)
        for _ in range(100):
            if sc.engine_stopped(self.user):
                break
            time.sleep(0.05)
        self.assertTrue(sc.engine_stopped(self.user))
        os.remove(program)


class Private(Case):
    def test_no_name_path_or_value_is_ever_said(self):
        self.file(ENGINE + 'storm.db', b'bolt')
        self.large(TITLE + '.bin', 51 * sc.MB)
        self.file('Database/Epg16.db', b'SQLite format 3\0' + b'z' * 5000)
        copy = self.save(stopped=lambda: False)['copy']
        self.back(copy)
        self.back(copy, in_use=lambda: True)
        with mock.patch.object(sc, '_move', side_effect=PermissionError(13, 'no', self.path(TOKEN))):
            self.back(copy)
            self.save()
        with mock.patch.object(sc, '_room', side_effect=OSError(28, 'full', self.path(TOKEN))):
            self.save()
        with open(os.path.join(copy, 'files', 'userdata', *TOKEN.split('/')), 'ab') as handle:
            handle.write(b'!')
        self.back(copy)
        said = '\n'.join(self.said)
        self.assertGreater(len(self.said), 8)
        for word in (SECRET, TITLE, 'premiumize', 'token', 'userdata', 'elementum', '.db', '.xml', os.path.basename(self.top), '/', '\\'):
            self.assertNotIn(word.lower(), said.lower())

    def test_the_copy_never_lies_where_the_files_app_or_the_setup_is(self):
        self.assertEqual(sc.save(self.user, self.path('copies'), reserve=0)['error'], 'place')
        with mock.patch.object(sc.os, 'name', 'posix'):
            self.assertEqual(sc.save(self.user, os.path.join(self.top, 'Documents', 'x'), reserve=0)['error'], 'place')
        self.assertFalse(os.path.exists(self.path('copies')))

    def test_the_same_rights_as_the_setup(self):
        if os.name == 'nt':
            me = os.environ['USERNAME']
            subprocess.run(['icacls', self.user, '/inheritance:r', '/grant:r', me + ':(OI)(CI)F'], check=True, stdout=subprocess.DEVNULL)      # stricter than the folder it lies in
            copy = self.save()['copy']

            def who(path):
                text = subprocess.run(['icacls', path], check=True, stdout=subprocess.PIPE).stdout.decode('utf-8', 'replace')
                return sorted(set(re.findall(r'([^\\\s:]+):\(', text.replace(path, ''))))
            for path in (self.store, copy, os.path.join(copy, 'files', 'userdata', *TOKEN.split('/')), os.path.join(copy, 'list.json')):
                self.assertEqual(who(path), who(self.user))
            shutil.rmtree(self.path('addon_data'))
            self.assertTrue(self.back(copy)['ok'])
            for rel in (TOKEN, 'guisettings.xml', 'addon_data'):
                self.assertEqual(who(self.path(rel)), who(self.user))
        else:
            os.chmod(self.user, 0o700)
            os.chmod(self.path(TOKEN), 0o600)
            copy = self.save()['copy']
            self.assertEqual([os.stat(p).st_mode & 0o777 for p in (self.store, copy, os.path.join(copy, 'files', 'userdata', *TOKEN.split('/')), os.path.join(copy, 'list.json'))],
                             [0o700, 0o700, 0o600, 0o600])

    def test_rights_that_cannot_be_made_the_same_mean_no_copy(self):
        with mock.patch.object(sc, '_same_rights', side_effect=sc.Refused('rights')):
            self.assertEqual(self.save(), {'ok': False, 'error': 'rights'})
        self.assertEqual(sc.newest(self.store), '')

    def test_no_report_or_log_code_reads_the_copies(self):
        for _, path in shared_files.walk():
            if path.name not in ('setup_copy.py', 'safe_update_win.py', 'setup_again.py'):      # who makes them and who puts them back
                self.assertNotIn('setup-copies', path.read_text(encoding='utf-8', errors='replace'))


class SavingStops(Case):
    def test_a_stop_at_every_step_leaves_no_copy_that_looks_whole(self):
        before, good, number = self.state(), self.save()['copy'], 0
        while True:
            number += 1
            left = [number]

            def step(what):
                left[0] -= 1
                if not left[0]:
                    raise Kill()
            try:
                with mock.patch.object(sc, '_step', step):
                    self.save()
                break
            except Kill:
                pass
            for name in os.listdir(self.store):
                if sc.NAME.match(name):
                    sc._check(os.path.join(self.store, name))
            self.assertTrue(sc.newest(self.store) >= good)
            self.assertEqual(self.state(), before)
        self.assertGreater(number, 6)
        self.assertEqual([n for n in os.listdir(self.store) if n.startswith(sc.NEW)], [])      # the next one tidied up

    def test_no_room_changes_nothing(self):
        self.assertEqual(self.save(reserve=1 << 60), {'ok': False, 'error': 'room'})
        self.assertFalse(os.path.exists(self.store))
        with mock.patch.object(sc, '_copy_plain', side_effect=OSError(28, 'full')):
            self.assertEqual(self.save()['error'], 'room')
        self.assertEqual(os.listdir(self.store), [])


class PutsBack(Case):
    def changed(self):
        """A copy, and then a newer version that changed, added and removed things."""
        copy = self.save()['copy']
        self.file('guisettings.xml', '<settings>new</settings>')
        os.remove(self.path('favourites.xml'))
        os.remove(self.path('Database/MyVideos131.db'))
        self.base('Database/MyVideos131.db', 'new')
        self.file('Database/MyVideos131.db-wal', b'of the newer database')
        self.file('added later.json', '{}')
        self.file('addon_data/plugin.video.themoviedb.helper/database_07/ItemDetails.db', b'picked pictures')
        return copy

    def film(self):
        con = sqlite3.connect(self.path('Database/MyVideos131.db'))
        try:
            return con.execute('select name from film').fetchall()
        finally:
            con.close()

    def test_only_what_is_in_the_copy_is_replaced(self):
        copy = self.changed()
        inside = self.state(copy)
        self.assertEqual(self.back(copy), {'ok': True, 'files': 5})
        now = self.state()
        self.assertEqual((now['guisettings.xml'], now['favourites.xml'], self.film()), (b'<settings>old</settings>', TITLE.encode(), [('old',)]))
        self.assertEqual((now['added later.json'], now['addon_data/plugin.video.themoviedb.helper/database_07/ItemDetails.db']), (b'{}', b'picked pictures'))
        self.assertNotIn('Database/MyVideos131.db-wal', now)      # it belonged to the newer database and would spoil this one
        self.assertFalse(os.path.exists(self.path(sc.WORK)))
        self.assertEqual(self.state(copy), inside)

    def test_not_while_kodi_runs(self):
        copy = self.changed()
        before = self.state()
        self.assertEqual(self.back(copy, in_use=lambda: True), {'ok': False, 'error': 'in use'})
        answers = iter([False, True])                             # Kodi is started while the files are laid ready
        self.assertEqual(self.back(copy, in_use=lambda: next(answers))['error'], 'in use')
        self.assertFalse(self.state().keys() - before.keys() - {n for n in self.state() if n.startswith(sc.WORK)})
        self.assertEqual({k: v for k, v in self.state().items() if not k.startswith(sc.WORK)}, before)
        self.assertTrue(self.back(copy)['ok'])

    def test_a_damaged_copy_is_seen_before_the_first_file(self):
        for spoil in ('value', 'gone', 'list', 'way out'):
            copy = self.changed()
            before, moved = self.state(), []
            target = os.path.join(copy, 'files', 'userdata', *TOKEN.split('/'))
            if spoil == 'value':
                Path(target).write_text('SECRETKEY124')
            elif spoil == 'gone':
                os.remove(target)
            else:
                held = json.loads(Path(copy, 'list.json').read_text())
                held['data']['files'][0][0] = 'userdata/../../out.txt' if spoil == 'way out' else 'userdata/other'
                if spoil == 'way out':
                    held['sum'] = sc._sealed(held['data'])
                Path(copy, 'list.json').write_text(json.dumps(held))
            with mock.patch.object(sc, '_move', side_effect=lambda *a: moved.append(a)):
                self.assertEqual(self.back(copy), {'ok': False, 'error': 'damaged'}, spoil)
            self.assertEqual((moved, self.state()), ([], before), spoil)
            shutil.rmtree(self.store)
            self.file('favourites.xml', TITLE)

    def test_a_link_in_the_way_is_not_written_through(self):
        copy = self.changed()
        away = os.path.join(self.top, 'away')
        shutil.move(self.path('Database'), away)
        if os.name == 'nt':
            subprocess.run(['cmd', '/c', 'mklink', '/J', self.path('Database'), away], check=True, stdout=subprocess.DEVNULL)
        else:
            os.symlink(away, self.path('Database'))
        before = self.state(away)
        self.assertEqual(self.back(copy)['error'], 'blocked')
        self.assertEqual(self.state(away), before)
        os.rmdir(self.path('Database')) if os.name == 'nt' else os.remove(self.path('Database'))

    def test_a_stop_at_every_step_leaves_the_old_or_the_new_setup(self):
        copy = self.changed()
        old = self.state()
        safe = os.path.join(self.top, 'safe')
        shutil.copytree(self.user, safe)
        self.assertTrue(self.back(copy)['ok'])
        new = self.state()
        self.assertNotEqual(old, new)
        ends, number = [], 0
        while True:
            number += 1
            shutil.rmtree(self.user)
            shutil.copytree(safe, self.user)
            if not self.stopped_at(number, lambda: self.back(copy)):
                break
            again = 0
            while True:                                      # and the mending itself is stopped at each of its steps too
                again += 1
                if not self.stopped_at(again, lambda: sc.recover(self.user, lambda: False)):
                    break
            now = self.state()
            self.assertIn(now, (old, new), 'stopped at step %d' % number)
            ends.append('old' if now == old else 'new')
            self.assertEqual(sc.recover(self.user, lambda: False), 'nothing')
        self.assertGreater(len(ends), 25)
        self.assertEqual(ends, sorted(ends, reverse=True))      # old, old, ... new, new: one moment decides
        self.assertEqual(set(ends), {'old', 'new'})

    def stopped_at(self, number, work):
        left = [number]

        def step(what):
            left[0] -= 1
            if not left[0]:
                raise Kill()
        with mock.patch.object(sc, '_step', step):
            try:
                work()
                return False
            except Kill:
                return True

    def test_what_mending_says_is_what_stands(self):
        copy = self.changed()
        old = self.state()
        said = set()
        for number in range(1, 200):
            if not self.stopped_at(number, lambda: self.back(copy)):
                break
            answer = sc.recover(self.user, lambda: False)
            self.assertEqual(answer, 'old' if self.state() == old else 'new')
            said.add(answer)
            if answer == 'new':
                break
        self.assertEqual(said, {'old', 'new'})

    def test_a_file_made_after_a_mending_that_was_cut_short_stays(self):
        copy = self.changed()                                    # favourites.xml is in the copy and not on the disk
        self.stopped_at(20, lambda: self.back(copy))

        def step(what):
            if what == 'while clearing':
                raise Kill()
        with mock.patch.object(sc, '_step', step), self.assertRaises(Kill):
            sc.recover(self.user, lambda: False)
        self.file('favourites.xml', 'made by the person just now')
        self.assertEqual(sc.recover(self.user, lambda: False), 'old')
        self.assertEqual(self.state()['favourites.xml'], b'made by the person just now')

    def test_a_held_file_puts_everything_back_as_it_was(self):
        copy = self.changed()
        before, real, count = self.state(), sc._move, [0]

        def held(source, target):
            count[0] += 1
            if count[0] == 6:
                raise PermissionError(13, 'held')
            return real(source, target)
        with mock.patch.object(sc, '_move', held):
            self.assertEqual(self.back(copy), {'ok': False, 'error': 'failed'})
        self.assertEqual(self.state(), before)

    def test_kodi_started_halfway_waits_for_the_next_time(self):
        copy = self.changed()
        before = self.state()
        self.stopped_at(20, lambda: self.back(copy))
        self.assertEqual(sc.recover(self.user, lambda: True), 'halfway')
        self.assertEqual(sc.recover(self.user, lambda: False), 'old')
        self.assertEqual(self.state(), before)

    def test_older_copies_go_but_one_that_could_not_be_put_back_stays(self):
        copies = [self.save(now=1e9 + n * 60)['copy'] for n in range(3)]
        with mock.patch.object(sc, '_room', side_effect=sc.Refused('room')):
            self.back(copies[0])
        self.assertEqual(sc.keep_newest(self.store), 1)
        self.assertEqual([os.path.isdir(c) for c in copies], [True, False, True])


class OutsideKodi(Case):
    """As Windows' installer could use it: another program, another Python, nothing of ours beside it."""
    def test_from_the_command_line(self):
        shutil.copy(sys.executable, os.path.join(self.top, 'kodi.exe'))      # a program that does not run
        os.makedirs(os.path.join(self.top, 'portable_data', 'addons'))
        alone = shutil.copy(sc.__file__, os.path.join(self.top, 'setup_copy.py'))

        def run(what):
            return subprocess.run([sys.executable, '-I', '-B', alone, what, self.top, self.store, '1.4'], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        with_room = shutil.disk_usage(self.top).free > 300 * sc.MB
        self.assertTrue(with_room)
        out = run('save')
        self.assertEqual(out.returncode, 0, out.stdout)
        self.file('guisettings.xml', 'new')
        if os.name == 'nt':
            out = run('put-back')
            self.assertEqual(out.returncode, 0, out.stdout)
            self.assertEqual(self.state()['guisettings.xml'], b'<settings>old</settings>')
            self.assertEqual(run('recover').returncode, 0)
        self.assertNotIn(SECRET.encode(), out.stdout)


if __name__ == '__main__':
    unittest.main()
