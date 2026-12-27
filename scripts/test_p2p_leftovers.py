"""Kodi closed in the middle of a stream (B4 of the 1.3 P2P review): at the next start the PC removes what the stream left, without the engine and without the network, and
nothing that is not certainly the stream's. Real .torrent files in temporary folders; no Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib
import os
import sys
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_p2p_stream_files import bencode, torrent      # noqa: E402
from test_p2p_engine_pause import ROOT, Stream          # noqa: E402
import p2p_files                                        # noqa: E402
import p2p_streams                                      # noqa: E402
import peer_download as pd                              # noqa: E402


class Leftovers(Stream):
    def left(self, name='Film.mkv', files=None, since=None, noted=True):
        """A stream that was cut short: its note, its .torrent and .fastresume, its files and .parts."""
        state, down, torrents = self.folders()
        ident = torrent(torrents, name, files)
        if noted:
            p2p_streams.note(str(state), ident, time.time() if since is None else since)
        (torrents / ('%s.fastresume' % ident)).write_bytes(b'r')
        (down / ('.%s.parts' % ident)).write_bytes(b'p')
        for path in ([name] if files is None else [name + '/' + f for f in files]):
            (down / path).parent.mkdir(parents=True, exist_ok=True)
            (down / path).write_bytes(b'film')
        return ident

    def sweep(self):
        state, down, torrents = self.folders()

        def no_network(*a, **k):
            raise AssertionError('the engine or the network was asked')
        with patch('urllib.request.urlopen', no_network), patch('socket.socket', no_network):
            return p2p_files.sweep(str(state), (str(down), str(torrents)))

    def there(self):
        return sorted(p.relative_to(self.down).as_posix() for p in self.down.rglob('*') if p.is_file())

    def test_the_streams_files_go_and_the_folder_stays(self):
        self.left('Show', ['S01/E01.mkv'])
        self.assertEqual(self.sweep(), 2)
        self.assertEqual(self.there(), [])
        self.assertTrue((self.down / 'Show' / 'S01').is_dir())
        self.assertEqual(sorted(p.name for p in self.torrents.iterdir()), [])
        self.assertEqual(p2p_streams.hashes(str(self.state)), set())

    def test_a_download_is_left_alone(self):
        ident = self.left()
        pd.remember_added(pd.added_path(self.state / pd.STATE_NAME), ident)
        self.assertEqual(self.sweep(), 0)
        self.assertEqual(self.there(), ['.%s.parts' % ident, 'Film.mkv'])

    def test_what_no_stream_noted_is_left_alone_whatever_its_name(self):
        ident = self.left(noted=False)
        (self.down / 'Other.mkv').write_bytes(b'mine')
        self.assertEqual(self.sweep(), 0)
        self.assertEqual(self.there(), ['.%s.parts' % ident, 'Film.mkv', 'Other.mkv'])

    def test_a_file_from_before_the_stream_stays(self):
        ident = self.left(since=time.time() + 60)
        self.assertEqual(self.sweep(), 0)
        self.assertEqual(self.there(), ['.%s.parts' % ident, 'Film.mkv'])

    def test_a_file_another_torrent_also_names_stays(self):
        ident = self.left()
        info = {b'name': b'Film.mkv', b'piece length': 32768, b'pieces': b'y' * 20, b'length': 4}      # a download of another copy, saved under the same name
        other = hashlib.sha1(bencode(info)).hexdigest()
        (self.torrents / ('%s.torrent' % other)).write_bytes(bencode({b'info': info}))
        self.assertNotEqual(other, ident)
        self.assertEqual(self.sweep(), 0)
        self.assertEqual(self.there(), ['.%s.parts' % ident, 'Film.mkv'])

    def test_another_torrent_that_cannot_be_read_keeps_the_files(self):
        ident = self.left()
        (self.torrents / ('%s.torrent' % ('d' * 40))).write_bytes(b'not a torrent')
        self.assertEqual(self.sweep(), 0)
        self.assertEqual(self.there(), ['.%s.parts' % ident, 'Film.mkv'])

    def test_without_the_torrent_file_nothing_is_guessed(self):
        ident = self.left()
        (self.torrents / ('%s.torrent' % ident)).unlink()
        self.assertEqual(self.sweep(), 0)
        self.assertEqual(self.there(), ['.%s.parts' % ident, 'Film.mkv'])
        self.assertEqual(p2p_streams.hashes(str(self.state)), set())

    def test_a_file_in_use_is_tried_again_next_time(self):
        ident = self.left()
        real = os.remove
        with patch('os.remove', lambda path: (_ for _ in ()).throw(PermissionError()) if path.endswith('Film.mkv') else real(path)):
            self.sweep()
        self.assertEqual(p2p_streams.hashes(str(self.state)), {ident})
        self.assertEqual(self.sweep(), 2)
        self.assertEqual(self.there(), [])

    def cut_with_the_film_in_use(self):
        ident = self.left()
        real = os.remove
        with patch('os.remove', lambda path: (_ for _ in ()).throw(PermissionError()) if path.endswith('Film.mkv') else real(path)):
            self.sweep()
        return ident

    def test_a_file_saved_under_that_name_after_the_cut_is_never_deleted(self):
        ident = self.cut_with_the_film_in_use()
        (self.down / 'Film.mkv').write_bytes(b'mine')
        later = time.time() + 60
        os.utime(self.down / 'Film.mkv', (later, later))
        self.assertEqual(self.sweep(), 0)
        self.assertEqual(self.there(), ['.%s.parts' % ident, 'Film.mkv'])
        self.assertTrue((self.torrents / ('%s.fastresume' % ident)).exists())      # so a later stream of it knows data was kept

    def test_an_old_note_is_no_longer_the_streams(self):
        ident = self.cut_with_the_film_in_use()
        state = str(self.state)
        self.assertEqual(p2p_streams.claim(state, ident, [], [], time.time()), 'kept')

    def test_a_stream_of_a_cut_torrent_deletes_nothing_and_leaves_the_note(self):
        state = self.folders()[0]
        p2p_streams.note(str(state), 'c' * 40, time.time())
        p2p_streams.mark_cut(str(state))
        engine = self.pretend()
        self.direct(engine, None)
        self.assertFalse(any(route.startswith('delete/') for route in engine.sent))
        self.assertEqual(p2p_streams.hashes(str(state)), {'c' * 40})

    def test_the_notes_are_old_from_the_start_even_when_the_engine_cannot_be_asked(self):
        ident = self.left()
        props = {}
        home = types.SimpleNamespace(getProperty=lambda k: props.get(k, ''), setProperty=props.__setitem__)

        def missing(name):
            raise RuntimeError('no such add-on')
        with self.assertRaises(RuntimeError):
            p2p_files.at_start(None, types.SimpleNamespace(Addon=missing), types.SimpleNamespace(Window=lambda i: home),
                               types.SimpleNamespace(translatePath=lambda p: str(self.state)), lambda text: None)
        self.assertIn(ident, p2p_streams.cuts(str(self.state)))

    def test_it_runs_once_in_a_session(self):
        self.left()
        props = {}
        home = types.SimpleNamespace(getProperty=lambda k: props.get(k, ''), setProperty=props.__setitem__)
        settings = {'download_path': str(self.down), 'torrents_path': str(self.torrents)}
        args = (None, types.SimpleNamespace(Addon=lambda ident: types.SimpleNamespace(getSetting=lambda k: settings.get(k, ''))),
                types.SimpleNamespace(Window=lambda i: home),
                types.SimpleNamespace(translatePath=lambda p: str(self.state) if p.startswith('special://profile') else p), lambda text: None)
        self.assertEqual(p2p_files.at_start(*args), 2)
        self.left()
        self.assertEqual(p2p_files.at_start(*args), 0)

    def test_the_pc_service_calls_it_when_it_shuts_the_engine_at_the_start(self):
        text = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').read_text(encoding='utf-8')
        shut = text[text.index('\ndef shut_engine('):text.index('\ndef run():')]
        self.assertIn('p2p_files.at_start(', shut)


if __name__ == '__main__':
    unittest.main()
