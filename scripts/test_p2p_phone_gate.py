"""The phone's path (os.name is not 'nt'). Sir, 2026-12-27 (Version 1.5): the phones have no P2P. Whatever the network and whatever a person would answer, nothing is sent to trackers,
the DHT or a download engine for a torrent, and no question is shown. The real gate is used; only Kodi and the network are fakes."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys, types, unittest
from pathlib import Path
from unittest.mock import patch
import shared_files
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.LIB)]
import cache_tune, dht_peers, elementum_download, p2p_switch, peer_download, peer_permit, swarm_scan, torrent_prompt
import provider_fallback_hooks as hooks

HASH = 'a' * 40
WIFI = ('192.0.2.10', [('en0', '192.0.2.10')])
VPN = ('10.2.0.2', [('en0', '192.0.2.10'), ('utun4', '10.2.0.2')])
CANCEL, YES, NOTHING, BROKEN = False, True, None, RuntimeError('the box could not be shown')


class Phone(unittest.TestCase):
    def setUp(self):
        torrent_prompt._approved.clear()
        peer_permit.forget()
        swarm_scan._REMEMBERED.clear()
        self.network = WIFI
        self.answer = CANCEL
        self.asked = []
        self.events = []
        window = {}
        home = types.SimpleNamespace(setProperty=window.__setitem__, getProperty=lambda k: window.get(k, ''), clearProperty=lambda k: window.pop(k, None))
        test = self

        class Dialog:
            def yesno(self, *a, **k):
                test.asked.append(k.get('nolabel'))
                test.events.append('asked')
                if isinstance(test.answer, Exception):
                    raise test.answer
                return test.answer

            def notification(self, *a, **k):
                pass
        fakes = {'xbmcaddon': types.SimpleNamespace(Addon=lambda *a: None),
                 'xbmc': types.SimpleNamespace(log=lambda *a: None, LOGINFO=1),
                 'xbmcgui': types.SimpleNamespace(Window=lambda i: home, Dialog=Dialog, NOTIFICATION_INFO='info')}
        for p in (patch.dict(sys.modules, fakes),
                  patch.object(torrent_prompt.os, 'name', 'posix'),
                  patch.object(p2p_switch, 'windows', lambda: False),
                  patch.object(cache_tune, 'local_address', lambda: self.network[0]),
                  patch.object(cache_tune, 'interfaces', lambda: self.network[1]),
                  patch('socket.socket', side_effect=AssertionError('a socket was opened'))):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(lambda: (torrent_prompt._approved.clear(), peer_permit.forget(), swarm_scan._REMEMBERED.clear()))


class Stream(Phone):
    def run_stream(self):
        note = self.events.append
        fakes = {'backup_playback': types.SimpleNamespace(Playback=lambda p: 0, KodiPlayer=lambda: 0),
                 'p2p_rules': types.SimpleNamespace(STATUS='s', MAX_TRIES=3, rank=lambda c, health=None: c, explain=lambda c, h: {}, stream_best=lambda *a, **k: note('engine stream') or ('x', 'playing')),
                 'p2p_engine_rest': types.SimpleNamespace(wake=lambda **k: note('engine wake') or True, watch=lambda *a, **k: 0, rest=lambda **k: True, call=lambda *a, **k: True, forget=lambda *a, **k: 0),
                 'swarm_scan': types.SimpleNamespace(scan=lambda c: note('trackers') or {}, apply=lambda c, g: (0, 0, 0), rescue=lambda c: note('dht') or (0, 0), report=lambda: ''),
                 'debrid_account': types.SimpleNamespace(shared_health=lambda: {})}
        with patch.dict(sys.modules, fakes):
            return hooks.direct({'candidates': [{'torrent_hash': HASH}], 'candidate': {'torrent_hash': HASH}}, {})

    def test_nothing_starts_and_nothing_is_asked(self):
        for self.answer, self.network in ((YES, WIFI), (YES, VPN), (CANCEL, WIFI)):
            self.assertFalse(self.run_stream())
        self.assertEqual(self.events, [])


class Download(Phone):
    def test_a_download_never_reaches_peers_or_the_engine(self):
        self.answer, self.network = YES, VPN
        self.assertFalse(peer_download.wanted())
        kind, _ = peer_download._download([{'torrent_hash': HASH}], {}, {}, {}, lambda: False, None)
        self.assertEqual(kind, peer_download.CANCELED)
        opener = types.SimpleNamespace(open=lambda *a, **k: self.events.append('engine'))
        with self.assertRaises(elementum_download.Canceled):
            elementum_download.follow(elementum_download.PLUGIN_PREFIX + '/download?uri=magnet', opener=opener, route=lambda url: False)
        self.assertEqual(self.events, [])


class Scans(Phone):
    """The seeder counts on the quality card: trackers and the DHT."""
    def test_no_tracker_and_no_dht_even_with_a_vpn(self):
        self.network = VPN
        with patch.object(swarm_scan, 'scrape_one', side_effect=AssertionError('a tracker was asked')):
            self.assertEqual(swarm_scan.scan([{'torrent_hash': HASH}], scrape=swarm_scan.scrape_one, trackers=['udp://tracker.example:80']), {})
        self.assertEqual(dht_peers.lookup(HASH), set())
        self.assertEqual(peer_permit.permit(), (False, ''))
        with self.assertRaises(elementum_download.Canceled):
            elementum_download._torrent_gate(stream=True)
        self.assertEqual(self.events, [])


if __name__ == '__main__':
    unittest.main()
