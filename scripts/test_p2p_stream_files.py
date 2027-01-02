"""The streamed film's file (B3 of the 1.3 P2P review): it goes whichever of the engine and the app removes the torrent first, and nothing that is not certainly the stream's goes
with it. A pretend engine with real .torrent files in temporary folders; no Kodi, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib
import json
import os
import sys
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_p2p_engine_pause import ROOT, Stream          # noqa: E402
sys.path.insert(0, str(ROOT / 'migration/windows'))
import file_pick                                          # noqa: E402
import p2p_files                                          # noqa: E402
import p2p_streams                                        # noqa: E402
import peer_download as pd                                # noqa: E402
import source_contract                                    # noqa: E402


def bencode(value):
    if isinstance(value, int):
        return b'i%de' % value
    if isinstance(value, bytes):
        return b'%d:%s' % (len(value), value)
    if isinstance(value, list):
        return b'l' + b''.join(map(bencode, value)) + b'e'
    return b'd' + b''.join(bencode(k) + bencode(value[k]) for k in sorted(value)) + b'e'


def torrent(folder, name, files=None):
    """Writes <hash>.torrent as the engine does; -> its hash."""
    info = {b'name': name.encode('utf-8'), b'piece length': 16384, b'pieces': b'x' * 20}
    if files is None:
        info[b'length'] = 4
    else:
        info[b'files'] = [{b'length': 4, b'path': [p.encode('utf-8') for p in path.split('/')]} for path in files]
    ident = hashlib.sha1(bencode(info)).hexdigest()
    (folder / ('%s.torrent' % ident)).write_bytes(bencode({b'announce': b'udp://t.invalid', b'info': info}))
    return ident


class Files(Stream):
    def test_the_files_come_from_the_torrent_that_has_that_hash(self):
        _state, down, torrents = self.folders()
        one = torrent(torrents, 'Film.mkv')
        many = torrent(torrents, 'Show', ['S01/E01.mkv', 'notes.txt'])
        self.assertEqual(p2p_files.files_of(str(torrents), one, str(down)), [str(down / 'Film.mkv')])
        self.assertEqual(p2p_files.files_of(str(torrents), many, str(down)), [str(down / 'Show' / 'S01' / 'E01.mkv'), str(down / 'Show' / 'notes.txt')])
        (torrents / ('%s.torrent' % ('e' * 40))).write_bytes((torrents / ('%s.torrent' % one)).read_bytes())
        self.assertIsNone(p2p_files.files_of(str(torrents), 'e' * 40, str(down)))        # not that torrent's list
        for bad in ('..', 'a:b', 'x.'):
            self.assertIsNone(p2p_files.files_of(str(torrents), torrent(torrents, 'Show', [bad + '/f.mkv']), str(down)), bad)

    def ask(self, question, rows):
        """Elementum's question as file_pick.rpc_confirm gets it."""
        state, down, torrents = self.folders()
        settings = {'download_path': str(down), 'torrents_path': str(torrents)}
        text = {'30146': "Keep downloading '%s'?", '30269': "Delete downloaded files '%s'?"}[question]
        reply = types.SimpleNamespace(read=lambda: json.dumps([{'id': i, 'name': n} for i, n in rows]).encode())
        mods = {'xbmc': types.SimpleNamespace(log=lambda *a: None, LOGINFO=1),
                'xbmcvfs': types.SimpleNamespace(translatePath=lambda p: str(state) if p.startswith('special://profile') else p),
                'xbmcaddon': types.SimpleNamespace(Addon=lambda ident=None: types.SimpleNamespace(getSetting=lambda key: settings.get(key, '')))}
        with patch.dict(sys.modules, mods), patch('urllib.request.urlopen', lambda url, timeout=0: reply):
            return file_pick.rpc_confirm('Elementum', 'LOCALIZE[%s];;%s' % (question, rows[0][1]), text % rows[0][1])

    def streamed(self, name='Film.mkv', since=None):
        state, down, torrents = self.folders()
        ident = torrent(torrents, name)
        p2p_streams.note(str(state), ident, time.time() if since is None else since)
        (down / name).write_bytes(b'film')
        return ident

    def test_the_delete_question_is_yes_for_a_streams_own_files(self):
        ident = self.streamed()
        self.assertEqual(self.ask('30269', [(ident, 'Film.mkv')]), 1)
        self.assertEqual(self.ask('30146', [(ident, 'Film.mkv')]), 0)          # and it is still not kept downloading

    def test_it_is_no_for_a_download_an_older_file_a_shared_name_or_a_stranger(self):
        state = self.folders()[0]
        ident = self.streamed()
        self.assertEqual(self.ask('30269', [('f' * 40, 'Film.mkv')]), 0)                                  # not noted by a stream
        self.assertEqual(self.ask('30269', [(ident, 'Film.mkv'), ('f' * 40, 'Film.mkv')]), 0)             # which one is asked about cannot be told
        later = self.streamed('Old.mkv', since=time.time() + 60)                                           # the file was on the disk before the stream
        self.assertEqual(self.ask('30269', [(later, 'Old.mkv')]), 0)
        unknown = 'd' * 40
        p2p_streams.note(str(state), unknown)                                                             # no .torrent: its files cannot be told
        self.assertEqual(self.ask('30269', [(unknown, 'Other.mkv')]), 0)
        pd.remember_added(pd.added_path(state / pd.STATE_NAME), ident)                                    # now it is a download
        self.assertEqual(self.ask('30269', [(ident, 'Film.mkv')]), 0)
        self.assertEqual(self.ask('30146', [(ident, 'Film.mkv')]), 1)

    def test_the_delete_question_is_no_when_another_torrent_names_the_same_file(self):
        state, down, torrents = self.folders()
        ident = torrent(torrents, 'Show', ['E01.mkv'])
        torrent(torrents, 'Show', ['E01.mkv', 'E02.mkv'])      # not in the engine's list, but its .torrent is there
        p2p_streams.note(str(state), ident, time.time())
        (down / 'Show').mkdir()
        (down / 'Show' / 'E01.mkv').write_bytes(b'film')
        self.assertEqual(self.ask('30269', [(ident, 'Show')]), 0)

    def engine_removes_first(self, engine, ident):
        """Elementum's own close: it asks both questions, then removes the torrent, with the files only on a yes."""
        def stops():
            rows = [(ident, 'Film.mkv')]
            keep, delete = self.ask('30146', rows), self.ask('30269', rows)
            if not keep:
                engine.paused.pop(ident, None)
                if delete:
                    (self.down / 'Film.mkv').unlink()
        return stops

    def play(self, older=False):
        _state, down, torrents = self.folders()
        ident = torrent(torrents, 'Film.mkv')
        engine = self.pretend()
        if older:
            (down / 'Film.mkv').write_bytes(b'mine')

        def writes():
            engine.paused.pop('c' * 40, None)
            engine.paused[ident] = False
            (down / 'Film.mkv').write_bytes(b'film')
        with patch('test_p2p_engine_pause.STREAM', ident), patch.object(p2p_files, 'made', lambda path: 1.0 if older else time.time()):
            self.direct(engine, None, during=writes, stops=self.engine_removes_first(engine, ident))
        return engine, ident

    def test_the_film_is_gone_when_the_engine_removes_the_torrent_first(self):
        self.play()
        self.assertFalse((self.down / 'Film.mkv').exists())

    def test_a_file_that_was_there_before_the_stream_stays(self):
        engine, ident = self.play(older=True)
        self.assertTrue((self.down / 'Film.mkv').exists())
        self.assertFalse(any(route.startswith('delete/') for route in engine.sent))


class Dropped(Stream):
    """The background loop removes a stream's torrent that stayed in the engine (laptop, 2026-12-31: the delete failed on an open file, and 577 MB stayed with no note)."""
    def left(self, older=False):
        state, down, torrents = self.folders()
        ident = torrent(torrents, 'Film', ['film.mkv', 'Screens/one.png'])
        (down / 'Film' / 'Screens').mkdir(parents=True)
        for name in ('film.mkv', 'Screens/one.png'):
            (down / 'Film' / name).write_bytes(b'film')
        p2p_streams.note(str(state), ident, time.time() + (60 if older else 0))
        return str(state), down, torrents, ident

    def test_a_file_that_was_open_at_the_delete_goes_a_little_later(self):
        state, down, torrents, ident = self.left()
        work = []

        def forget(h):
            os.remove(torrents / ('%s.torrent' % h))      # the engine forgets it, and the files stay
            return True
        with patch.object(p2p_files.os, 'name', 'nt'):
            self.assertTrue(p2p_files.drop(state, (str(down), str(torrents)), ident.upper(), forget, start=work.append))
            self.assertEqual((list(p2p_files.leftovers(state)), p2p_streams.hashes(state), (down / 'Film').exists()), ([ident], set(), True))
            with patch.object(p2p_files.finish, '__defaults__', ((1,), lambda s: None)):
                work[0]()
        self.assertEqual((list(down.iterdir()), p2p_files.leftovers(state)), ([], {}))

    def test_no_answer_keeps_the_streams_note_and_an_older_file_is_not_looked_after(self):
        state, down, torrents, ident = self.left()
        with patch.object(p2p_files.os, 'name', 'nt'):
            self.assertFalse(p2p_files.drop(state, (str(down), str(torrents)), ident, lambda h: False, start=self.fail))
            self.assertEqual(p2p_streams.hashes(state), {ident})
        p2p_files.remember(state, ident, None)
        p2p_streams.discard(state, ident)
        p2p_streams.note(state, ident, time.time() + 60)      # the files were there before this stream
        with patch.object(p2p_files.os, 'name', 'nt'):
            self.assertTrue(p2p_files.drop(state, (str(down), str(torrents)), ident, lambda h: True, start=self.fail))
        self.assertEqual((p2p_files.leftovers(state), (down / 'Film' / 'film.mkv').exists()), ({}, True))

    def test_the_next_start_takes_the_empty_folders_too_and_no_other(self):
        state, down, torrents, ident = self.left()
        p2p_files.sweep(state, (str(down), str(torrents)))
        self.assertEqual(list(down.iterdir()), [])
        state, down, torrents, ident = self.left()
        (down / 'Film' / 'mine.txt').write_bytes(b'x')
        p2p_files.sweep(state, (str(down), str(torrents)))
        self.assertEqual([p.name for p in (down / 'Film').iterdir()], ['mine.txt'])


class Late(unittest.TestCase):
    """What the engine's delete left because the player still held it (PC 2026-12-25: "The directory is not empty")."""
    def run_finish(self, prepare, held=0, waits=(1, 1)):
        import tempfile
        holder = tempfile.TemporaryDirectory()
        self.addCleanup(holder.cleanup)
        root = Path(holder.name)
        download, torrents, state = root / 'download', root / 'torrents', str(root / 'state')
        (download / 'stream').mkdir(parents=True)
        torrents.mkdir()
        video = download / 'stream' / 'film.mkv'
        video.write_text('x')
        entry = {'paths': [str(video)], 'after': time.time()}
        p2p_files.remember(state, 'a' * 40, entry)
        left, remove = [held], os.remove

        def hold(path):
            if str(path) == str(video) and left[0] > 0:
                left[0] -= 1
                raise PermissionError('in use')
            remove(path)
        naming = []
        with patch.object(p2p_files.os, 'remove', hold), patch.object(p2p_files, '_others', lambda *a, **k: set(naming)):
            done = p2p_files.finish(state, entry['paths'], str(download), str(torrents), 'a' * 40, entry['after'], lambda: False, waits=waits,
                                    sleep=lambda s: prepare(video, naming))
            yield done, video, state, str(download), str(torrents)

    def test_a_file_let_go_later_is_removed_with_its_empty_folder_and_the_note(self):
        for done, video, state, *_ in self.run_finish(lambda v, n: None, held=1):
            self.assertEqual((done, video.parent.exists(), p2p_files.leftovers(state)), (True, False, {}))

    def test_another_torrent_that_now_names_the_same_path_keeps_the_file(self):
        for done, video, *_ in self.run_finish(lambda v, n: n.append(os.path.normcase(str(v)))):
            self.assertTrue(video.exists())

    def test_a_file_of_that_name_made_after_the_delete_stays(self):
        def rewrite(video, naming):
            later = time.time() + 30
            os.utime(video, (later, later))
        for done, video, *_ in self.run_finish(rewrite):
            self.assertTrue(video.exists())

    def test_still_held_after_the_last_wait_the_note_stays_and_the_next_start_removes_it(self):
        for done, video, state, download, torrents in self.run_finish(lambda v, n: None, held=9):
            self.assertEqual((done, video.exists(), list(p2p_files.leftovers(state))), (False, True, ['a' * 40]))
        # the loop is over, so nothing holds the file any more: the next start
        p2p_files.sweep(state, (download, torrents))
        self.assertEqual((video.exists(), p2p_files.leftovers(state)), (False, {}))

    def test_a_resume_note_alone_does_not_keep_a_version_streamed_before_and_parts_still_do(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            resume, parts = Path(folder) / ('a' * 40 + '.fastresume'), Path(folder) / ('.%s.parts' % ('a' * 40))
            resume.write_text('x')
            with patch.object(p2p_streams, 'theirs', lambda *a: False), patch.object(p2p_streams.os, 'name', 'nt'):
                for _again in (1, 2):
                    state = str(Path(folder) / ('state%d' % _again))
                    self.assertEqual(p2p_streams.claim(state, 'a' * 40, [], [str(resume), str(parts)], time.time()), 'ours')
                parts.write_text('x')
                self.assertEqual(p2p_streams.claim(str(Path(folder) / 'other'), 'a' * 40, [], [str(resume), str(parts)], time.time()), 'kept')

    def test_the_resume_note_goes_with_the_files(self):
        for done, video, state, download, torrents in self.run_finish(lambda v, n: (Path(v).parent.parent.parent / 'torrents' / ('a' * 40 + '.fastresume')).write_text('x')):
            with patch.object(p2p_files.os, 'name', 'nt'):
                pass
        self.assertEqual(os.path.exists(os.path.join(torrents, 'a' * 40 + '.fastresume')), os.name != 'nt')

    def test_a_torrent_downloaded_since_keeps_its_file_and_loses_the_note(self):
        for done, video, state, download, torrents in self.run_finish(lambda v, n: None, held=9):
            self.assertFalse(done)
        with patch.object(p2p_streams, 'theirs', lambda *a: True):
            p2p_files.sweep(state, (download, torrents))
        self.assertEqual((video.exists(), p2p_files.leftovers(state)), (True, {}))


if __name__ == '__main__':
    unittest.main()
