"""Whose torrent is it (B2 of the 1.3 P2P review): a stream's end, or a swarm dropped on the way, never deletes a download or anything it cannot be sure about. A pretend engine
and temporary folders; no Kodi, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import base64
import sys
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_p2p_engine_pause import NEW, STREAM, Stream     # noqa: E402  (also puts the app's lib on the path)
from test_p2p_stream_files import torrent                 # noqa: E402
import elementum_download as ed                           # noqa: E402
import p2p_files                                          # noqa: E402
import p2p_streams                                        # noqa: E402
import peer_download as pd                                # noqa: E402
import source_contract                                    # noqa: E402
ed._search_look = lambda quiet: None      # these tests are about the records of a download; the search's own gate has its tests (test_search_vpn.py, test_torrent_gate.py)

ENDS = (None, source_contract.CANCELED, source_contract.EMPTY)      # played to the end, cancelled, nothing started (the swarm is dropped)
BASE32 = base64.b32encode(bytes.fromhex(STREAM)).decode()           # the other way a magnet writes the same hash


class Owner(Stream):
    def deleted(self, engine):
        return any(route.startswith('delete/' + STREAM) for route in engine.sent)

    def fresh(self, *torrents):
        for name in ('tmp',):
            self.__dict__.pop(name, None)
        return self.pretend(*torrents)

    def add_download(self):
        state = self.folders()[0]
        pd.remember_added(pd.added_path(state / pd.STATE_NAME), STREAM)

    def test_the_streams_own_torrent_is_still_removed(self):
        for outcome in ENDS:
            engine = self.fresh()
            self.direct(engine, outcome)
            self.assertTrue(self.deleted(engine), outcome)
            self.assertEqual(p2p_streams.hashes(str(self.state)), set())

    def test_a_delete_the_engine_does_not_answer_keeps_the_streams_note(self):
        """Without it the torrent would load on, and go to Drive as if it had been a download."""
        engine = self.fresh()
        import p2p_engine_rest
        with patch.object(p2p_engine_rest, 'forget', lambda *a, **k: False):
            self.direct(engine, None)
        self.assertEqual(p2p_streams.hashes(str(self.state)), {STREAM})
        self.direct(self.pretend(), None)      # the same film again, and this time it answers
        self.assertEqual(p2p_streams.hashes(str(self.state)), set())

    def test_a_torrent_the_engine_already_had_is_left_alone(self):
        for outcome in ENDS:
            engine = self.fresh(STREAM)                   # a download going on, started on a route that keeps no record
            self.direct(engine, outcome)
            self.assertFalse(self.deleted(engine), outcome)
            self.assertTrue(engine.moving(STREAM), outcome)

    def test_a_finished_download_this_app_started_is_left_alone(self):
        for outcome in ENDS:
            engine = self.fresh()
            self.add_download()
            self.direct(engine, outcome)
            self.assertFalse(self.deleted(engine), outcome)

    def test_download_pressed_while_it_streams_keeps_it(self):
        engine = self.fresh()
        self.direct(engine, None, during=self.add_download)
        self.assertFalse(self.deleted(engine))
        self.assertIn(STREAM, engine.paused)

    def test_data_left_on_the_disk_from_before_is_never_deleted(self):
        # on the PC a .fastresume alone is no mark any more (the engine writes it again after a delete); the real file times decide (test_p2p_stream_files)
        for mark in (('down/.%s.parts' % STREAM,) if sys.platform == 'win32' else ('torrents/%s.fastresume' % STREAM, 'down/.%s.parts' % STREAM)):
            engine = self.fresh()
            self.folders()
            (self.tmp / mark).write_bytes(b'x')
            self.direct(engine, None)
            self.assertFalse(self.deleted(engine), mark)
            self.assertTrue(engine.paused[STREAM], mark)      # it stops downloading; its files stay

    def test_a_stream_the_engine_was_not_asked_about_in_time_still_stops(self):
        for outcome in ENDS:
            engine = self.fresh()
            engine.unanswered = 3                                   # every ask before the torrent is added
            self.direct(engine, outcome)
            self.assertFalse(self.deleted(engine), outcome)
            self.assertFalse(engine.moving(STREAM), outcome)        # no more loading or sharing
            self.assertTrue(engine.paused[STREAM], outcome)

    def test_an_engine_that_answers_a_moment_later_is_asked_again(self):
        engine = self.fresh()
        engine.unanswered = 2
        self.direct(engine, None)
        self.assertTrue(self.deleted(engine))

    def test_a_torrent_that_was_stopped_before_its_stream_is_stopped_again(self):
        for outcome in ENDS:
            engine = self.fresh(STREAM)
            engine.paused[STREAM] = True                            # by the person, or by the VPN guard
            self.direct(engine, outcome, during=lambda: engine.paused.__setitem__(STREAM, False))     # the player starts it
            self.assertFalse(self.deleted(engine), outcome)
            self.assertTrue(engine.paused[STREAM], outcome)

    def test_a_stream_loop_that_falls_over_leaves_nothing_loading(self):
        engine = self.fresh()

        def crash():
            raise ValueError('boom')
        with self.assertRaises(ValueError):
            self.direct(engine, None, during=crash)
        self.assertNotIn(STREAM, engine.paused)

    def test_an_engine_that_does_not_say_what_it_has_gets_nothing_deleted(self):
        engine = self.fresh()
        engine.rows = lambda: (_ for _ in ()).throw(OSError('busy'))
        engine.get = lambda url, timeout: (_ for _ in ()).throw(OSError('busy'))
        self.direct(engine, None)
        self.assertFalse(self.deleted(engine))

    def test_a_download_that_gives_up_removes_only_what_it_added(self):
        for had, keep in ((True, False), (False, True), (False, False)):
            engine = self.fresh(*([STREAM] if had else []))
            engine.moving = lambda ident: False                       # nobody to get it from
            clock = [0.0]
            deps = {'gate': lambda: None, 'state': pd.State(self.folders()[0] / pd.STATE_NAME), 'clock': lambda: clock[0],
                    'sleep': lambda s: clock.__setitem__(0, clock[0] + s), 'keep_files': lambda found: keep, 'older_files': lambda found, since, row: False}
            with patch('elementum_engine.ensure_here', lambda **k: True):
                pd._download([{'torrent_hash': STREAM, 'quality': '1080p'}], {}, {'title': 'Film', 'type': 'movie'}, deps, lambda: False, None)
            self.assertEqual(self.deleted(engine), not (had or keep), (had, keep))

    def cancelled_download(self, engine, ident, settings, during=lambda: None):
        """The Download button as it runs, cancelled once the swarm was asked for. `settings` None: the engine's folders cannot be read."""
        state, down, _torrents = self.folders()
        calls = []

        def cancel():
            calls.append(1)
            if ident in engine.paused or len(calls) > 3:
                during()
                return True
            return False

        def addon(name=None):
            if settings is None:
                raise RuntimeError('not there')
            return types.SimpleNamespace(getSetting=lambda key: settings.get(key, ''))
        clock = [0.0]
        deps = {'gate': lambda: None, 'state': pd.State(state / pd.STATE_NAME), 'clock': lambda: clock[0], 'sleep': lambda s: clock.__setitem__(0, clock[0] + s)}
        engine.moving = lambda i: False
        with patch('elementum_engine.ensure_here', lambda **k: True), patch.dict(sys.modules, {
                'xbmcaddon': types.SimpleNamespace(Addon=addon), 'xbmcvfs': types.SimpleNamespace(translatePath=lambda p: p),
                'direct_stream': types.SimpleNamespace(magnet_with_trackers=lambda h, c: 'magnet:?xt=urn:btih:' + h)}):
            pd._download([{'torrent_hash': ident, 'quality': '1080p'}], {}, {'title': 'Film', 'type': 'movie'}, deps, cancel, None)

    def test_a_cancelled_download_keeps_an_older_film_whose_torrent_is_gone(self):
        engine = self.fresh()
        _state, down, torrents = self.folders()
        ident = torrent(torrents, 'Film.mkv')
        (down / 'Film.mkv').write_bytes(b'an older download')       # nothing else is left of it: no torrent in the engine, no .fastresume
        time.sleep(p2p_files.SLACK + 0.2)
        self.cancelled_download(engine, ident, {'download_path': str(down), 'torrents_path': str(torrents)})
        self.assertNotIn('delete/' + ident, engine.sent)
        self.assertTrue(engine.paused[ident])                       # it stops, its files stay

    def test_a_cancelled_download_keeps_everything_when_it_cannot_check(self):
        engine = self.fresh()
        self.folders()
        ident = 'e' * 40
        self.cancelled_download(engine, ident, None)
        self.assertNotIn('delete/' + ident, engine.sent)
        self.assertTrue(engine.paused[ident])

    def test_a_cancelled_download_of_a_new_film_is_still_removed(self):
        engine = self.fresh()
        _state, down, torrents = self.folders()
        ident = torrent(torrents, 'New.mkv')
        self.cancelled_download(engine, ident, {'download_path': str(down), 'torrents_path': str(torrents)})
        self.assertIn('delete/' + ident, engine.sent)

    def test_no_torrent_file_for_a_torrent_with_a_size_keeps_everything(self):
        for outcome in ENDS:
            engine = self.fresh()
            engine.sizes[STREAM] = 2e9                  # the engine knows its files, but there is no .torrent where one is looked for
            self.direct(engine, outcome)
            self.assertFalse(self.deleted(engine), outcome)
            self.assertTrue(engine.paused[STREAM], outcome)

    def shared_name(self):
        """A torrent and another one of the engine's that names one of its files (a download Sir started meanwhile)."""
        _state, down, torrents = self.folders()
        ident = torrent(torrents, 'Show', ['E01.mkv'])
        torrent(torrents, 'Show', ['E01.mkv', 'E02.mkv'])
        (down / 'Show').mkdir()
        return down, torrents, ident

    def test_a_file_another_torrent_also_names_survives_the_end_of_a_stream(self):
        for outcome in ENDS:
            engine = self.fresh()
            down, _torrents, ident = self.shared_name()
            with patch('test_p2p_engine_pause.STREAM', ident):
                self.direct(engine, outcome, during=lambda: (down / 'Show' / 'E01.mkv').write_bytes(b'film'))
            self.assertNotIn('delete/' + ident, engine.sent, outcome)
            self.assertTrue(engine.paused[ident], outcome)          # it stops; the file stays

    def test_a_file_another_torrent_also_names_survives_a_download_that_gives_up(self):
        engine = self.fresh()
        down, torrents, ident = self.shared_name()
        settings = {'download_path': str(down), 'torrents_path': str(torrents)}
        self.cancelled_download(engine, ident, settings, during=lambda: (down / 'Show' / 'E01.mkv').write_bytes(b'film'))
        self.assertNotIn('delete/' + ident, engine.sent)
        self.assertTrue(engine.paused[ident])

    def test_an_unreadable_or_unrelated_other_torrent_does_not_keep_a_streams_film(self):
        engine = self.fresh()
        _state, down, torrents = self.folders()
        ident = torrent(torrents, 'Film.mkv')
        torrent(torrents, 'Other.mkv')
        (torrents / ('%s.torrent' % ('e' * 40))).write_bytes(b'not a torrent')
        with patch('test_p2p_engine_pause.STREAM', ident):
            self.direct(engine, None, during=lambda: (down / 'Film.mkv').write_bytes(b'film'))
        self.assertIn('delete/' + ident, engine.sent)

    def on_the_engines_route(self, link, route=lambda url: False, gate=lambda: None):
        """elementum_download.follow as a Download on Elementum's own route runs it, up to the request itself."""
        asked = []

        def open_(url, timeout=0):
            asked.append(url)
            return types.SimpleNamespace(read=lambda: b'', close=lambda: None)
        ed.follow(ed.PLUGIN + link, opener=types.SimpleNamespace(open=open_), route=route, gate=gate)
        return asked

    def test_a_download_on_the_engines_own_route_of_what_is_streaming_is_left_running(self):
        for link in ('/download?uri=magnet%3A%3Fxt%3Durn%3Abtih%3A' + STREAM.upper(), '/play?background=true&uri=magnet%3A%3Fxt%3Durn%3Abtih%3A' + BASE32,
                     '/download?uri=' + STREAM, '/play?resume=' + STREAM):
            engine = self.fresh()
            self.direct(engine, None, during=lambda: self.assertEqual(len(self.on_the_engines_route(link)), 1))
            self.assertFalse(self.deleted(engine), link)
            self.assertTrue(engine.moving(STREAM), link)             # it is a download now: it goes on

    def test_a_download_whose_hash_the_link_does_not_tell_stops_every_stream_from_deleting(self):
        for link in ('/download?uri=https%3A%2F%2Ft.invalid%2Ffilm.torrent', '/movie/1/download', '/play?tmdb=1&type=movie'):
            for outcome in ENDS:
                engine = self.fresh()
                self.direct(engine, outcome, during=lambda: self.on_the_engines_route(link))
                self.assertFalse(self.deleted(engine), (link, outcome))
                self.assertFalse(engine.moving(STREAM), (link, outcome))      # but nothing goes on loading behind a closed picture
                self.assertTrue(engine.paused[STREAM], (link, outcome))

    def test_a_download_of_another_torrent_leaves_the_streams_end_as_it_was(self):
        engine = self.fresh()
        self.direct(engine, None, during=lambda: self.on_the_engines_route('/download?uri=magnet%3A%3Fxt%3Durn%3Abtih%3A' + NEW))
        self.assertTrue(self.deleted(engine))

    def test_a_link_debrid_takes_or_the_person_declines_records_nothing(self):
        link = '/download?uri=' + STREAM

        def declined():
            raise ed.Canceled('no')

        def both():
            self.on_the_engines_route(link, route=lambda url: True)
            self.on_the_engines_route('/movie/1/download', route=lambda url: True)
            self.assertRaises(ed.Canceled, self.on_the_engines_route, link, gate=declined)
        engine = self.fresh()
        self.direct(engine, None, during=both)
        self.assertTrue(self.deleted(engine))

    def test_without_the_engines_folders_nothing_counts_as_the_streams_own(self):
        self.assertTrue(p2p_files.older_data(None, STREAM, time.time(), {'size': 0}))
        self.assertTrue(p2p_files.older_data(('x', str(self.folders()[2])), STREAM, time.time(), None))     # the engine does not say
        self.assertFalse(p2p_files.older_data(('x', str(self.folders()[2])), STREAM, time.time(), {'size': 0}))

    def test_the_cleanup_after_a_closed_app_skips_downloads(self):
        self.fresh()
        state = str(self.folders()[0])
        p2p_streams.note(state, STREAM)
        self.add_download()
        streamed, others = p2p_streams.split([{'id': STREAM}], state)
        self.assertEqual((streamed, [r['id'] for r in others]), ([], [STREAM]))


if __name__ == '__main__':
    unittest.main()
