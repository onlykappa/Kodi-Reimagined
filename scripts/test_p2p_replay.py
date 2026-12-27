"""The regression of 2026-12-26, replayed with the real counts: the season pack with by far the most people was thrown out before anyone looked at it. From the list of search
results, through provider_fallback_hooks.direct(), to the first version handed to the engine. No Kodi, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import types
import unittest
import urllib.parse
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import backup_playback as bp  # noqa: E402
import p2p_direct  # noqa: E402
import p2p_engine_rest as er  # noqa: E402
import p2p_race  # noqa: E402
import peer_download  # noqa: E402
import provider_fallback_hooks as hooks  # noqa: E402

REQUEST = {'media_type': 'episode', 'title': 'Example Show', 'show_title': 'Example Show', 'season': 1, 'episode': 2, 'year': 1989, 'tmdb': '1', 'profile': {}}


def row(n, name, size_gb, live, claimed=20):
    h = '%040x' % n
    return {'provider': 'local', 'name': name, 'torrent_hash': h, 'magnet': 'magnet:?xt=urn:btih:' + h, 'seeders': claimed, 'quality': '1080p', 'size': size_gb * 1e9, '_live': live}


def singles():
    return [row(n, 'Example.Show.S01E02.1080p.WEB-%d' % n, size, (live, 3), claimed) for n, size, live, claimed in
            ((1, 1.5, 10, 11), (2, 1.2, 13, 15), (3, 1.4, 10, 13), (4, 0.5, 12, 181))]


SEASON = row(9, 'Example.Show.S01.1080p.x265', 6.2, (184, 70), 188)      # last night's: small episodes
SERIES = row(8, 'Example Show Complete Series 1080p', 701.0, (28, 94), 30)


class Replay(unittest.TestCase):
    def first(self, rows, remembered=()):
        """-> ('play' | 'race', hashes): what is handed to the engine first."""
        events = []
        with tempfile.TemporaryDirectory() as folder:
            for r in remembered:
                p2p_race.remember_pack(folder, r)
            class Player:
                running, at = False, 0.0

                def play(self, url, headers, resume=0):
                    events.append(('play', urllib.parse.unquote(url).split('btih:')[1][:40]))
                    Player.running = True

                def time(self):
                    Player.at += 0.6
                    return Player.at if Player.running else 0.0

                def stop(self):
                    Player.running = False

            class Engine:
                def __init__(self, *a, **k):
                    pass

                def torrents(self):
                    return []

            def race(group, *a, **k):
                events.append(('race', [r['torrent_hash'] for r in group], (k.get('strong') or {}).get('torrent_hash')))
                return group[0], [], True

            def apply(candidates, found):
                for c in candidates:
                    c['live'] = c['_live']
                return len(candidates), 0, len(candidates)
            home = types.SimpleNamespace(setProperty=lambda *a: None, clearProperty=lambda *a: None, getProperty=lambda k: '')
            mods = {'xbmcgui': types.SimpleNamespace(Window=lambda i: home, DialogProgress=lambda: types.SimpleNamespace(create=lambda *a: None, update=lambda *a: None,
                                                                                                                        close=lambda: None, iscanceled=lambda: False)),
                    'xbmc': types.SimpleNamespace(log=lambda *a: None, LOGINFO=1, getInfoLabel=lambda k: '', sleep=lambda ms: None, getCondVisibility=lambda c: False,
                                                  Monitor=lambda: None, Player=lambda: None, executebuiltin=lambda c: None),
                    'xbmcvfs': types.SimpleNamespace(translatePath=lambda p: folder if p.startswith('special://profile') else p),
                    'xbmcaddon': types.SimpleNamespace(Addon=lambda ident=None: types.SimpleNamespace(getSetting=lambda key: '', setSetting=lambda k, v: None)),
                    'elementum_download': types.SimpleNamespace(_torrent_gate=lambda stream=False: None, ENGINE='http://engine'),
                    'swarm_scan': types.SimpleNamespace(scan=lambda rows, **k: {}, apply=apply, rescue=lambda rows: (0, 0), report=lambda: ''),
                    'debrid_account': types.SimpleNamespace(shared_health=lambda: None), 'peer_card': None, 'peer_window': None}
            with patch.dict(sys.modules, mods), patch.object(bp, 'KodiPlayer', Player), patch.object(peer_download, 'Engine', Engine), patch.object(p2p_race, 'run', race), \
                    patch.object(er, 'call', lambda *a, **k: True), patch.object(er, 'wake', lambda *a, **k: True), patch.object(er, 'rest_if_idle', lambda *a, **k: True), \
                    patch.object(er, 'watch', lambda *a, **k: None), patch.object(er, 'gone_watch', lambda: None), patch.object(er, 'vpn_confirmed', lambda: True), \
                    patch.object(hooks.time, 'sleep', lambda s: None), \
                    patch.object(p2p_direct, 'DIRECT', False):      # who is raced and in which order; the opening has its own tests (test_p2p_direct.py)
                hooks.direct({'candidates': [dict(c) for c in rows], 'candidate': dict(rows[0])}, dict(REQUEST))
        return events[0]

    def packed(self, got, pack):
        self.assertEqual((got[0], got[1][0], got[2], len(got[1])), ('race', pack['torrent_hash'], pack['torrent_hash'], 5))

    @unittest.skipUnless(os.name == 'nt', 'the pack rule is Windows only')
    def test_last_nights_list_races_the_184_season_pack_beside_the_single_ones(self):
        self.packed(self.first(singles() + [SERIES, SEASON]), SEASON)

    @unittest.skipUnless(os.name == 'nt', 'the pack rule is Windows only')
    def test_this_mornings_list_races_the_series_pack(self):
        self.packed(self.first(singles() + [SERIES]), SERIES)

    @unittest.skipUnless(os.name == 'nt', 'the pack rule is Windows only')
    def test_a_pack_alone_goes_straight_to_the_engine_too(self):
        self.assertEqual(self.first([SEASON]), ('race', [SEASON['torrent_hash']], SEASON['torrent_hash']))


    @unittest.skipUnless(os.name == 'nt', 'the pack rule is Windows only')
    def test_a_remembered_pack_named_like_one_episode_counts_as_a_pack(self):
        hidden = row(7, 'Example.Show.S01E02.1080p.WEB', 2.0, (184, 70))      # by name and size one episode; seen to hold many videos before
        self.packed(self.first(singles() + [hidden], remembered=[hidden]), hidden)


if __name__ == '__main__':
    unittest.main()
