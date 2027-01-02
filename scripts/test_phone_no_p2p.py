"""Sir, 2026-12-27 (Version 1.5): the phones have no P2P. Nothing goes to trackers, the DHT or other peers, no engine starts, no P2P or VPN question is asked, and a
debrid service still searches. Windows keeps P2P."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.path.insert(0, str(BOOT / 'resources/lib'))

import engine_want
import p2p_switch
import peer_download
import peer_permit
import provider_fallback_hooks
import retired_addons
import torrent_gate


class Phone(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)
        (self.folder / 'p2p_use.json').write_text(json.dumps({'on': True}), encoding='utf-8')      # a phone that turned P2P on in an older build
        phone = patch.object(p2p_switch, 'windows', lambda: False)
        phone.start()
        self.addCleanup(phone.stop)
        self.addCleanup(self.temp.cleanup)

    def test_the_switch_is_off_and_cannot_be_turned_on(self):
        self.assertFalse(p2p_switch.on(self.folder))
        self.assertFalse(p2p_switch.allowed(self.folder))
        self.assertFalse(p2p_switch.peers(self.folder))
        self.assertFalse(p2p_switch.write(True, self.folder))
        self.assertTrue(p2p_switch.with_debrid(self.folder))      # no seeder numbers anywhere

    def test_no_tracker_and_no_dht_socket(self):
        with patch.object(peer_permit, 'look', lambda **k: {'tunnel': True, 'address': '10.0.0.2'}):
            self.assertEqual(peer_permit.permit(), (False, ''))

    def test_no_engine_and_no_peers_route(self):
        self.assertFalse(engine_want.ask(self.folder))
        self.assertFalse(provider_fallback_hooks.direct_wanted())
        self.assertFalse(peer_download.wanted())

    def test_every_other_way_to_an_engine_is_shut_too(self):
        import notices
        import p2p_engine_rest
        asked = []
        opened = lambda *a, **k: asked.append(a)
        self.assertTrue(engine_want.off())
        with patch('urllib.request.urlopen', opened):
            with self.assertRaises(OSError):
                peer_download.Engine('http://127.0.0.1:18220').torrents()
            self.assertEqual(notices.torrent_list(), [])
            self.assertFalse(p2p_engine_rest.wake(open_url=opened))
            self.assertFalse(p2p_engine_rest.call('resume', opened))
            self.assertFalse(provider_fallback_hooks.direct({'candidate': {}}, {}))      # own_play's way to other people: no card and no question
        self.assertEqual(asked, [])

    def test_an_old_link_to_the_p2p_page_says_it_comes_later(self):
        did = []
        with patch.dict(sys.modules, {'xbmc': types.SimpleNamespace(executebuiltin=did.append)}), patch.object(sys, 'path', [str(BOOT)] + sys.path):
            import p2p_page
            p2p_page.run()
        self.assertEqual(did, ['RunScript(service.kodi.ios.bootstrap,coming_soon,p2p)'])

    def test_the_gate_is_shut_also_when_a_part_is_missing(self):
        import elementum_download
        fakes = {'xbmc': types.SimpleNamespace(log=lambda *a: None), 'xbmcgui': None, 'vpn_hint': None}      # None: the import fails
        with patch.dict(sys.modules, fakes), patch.object(p2p_switch, 'windows', lambda: False):
            self.assertRaises(elementum_download.Canceled, elementum_download._torrent_gate, 'magnet:?xt=urn:btih:' + 'a' * 40)

    def test_the_torrent_search_is_shut_without_a_debrid_service_and_no_card_opens(self):
        with patch.object(p2p_switch, 'debrid_name', lambda profile=None: ''):
            self.assertFalse(torrent_gate.may_search(self.folder))
            with patch.dict(sys.modules, {'p2p_cards': None}):      # opening a P2P card would be an ImportError here
                self.assertFalse(torrent_gate.ask(profile=self.folder))

    def test_a_debrid_service_still_searches(self):
        with patch.object(p2p_switch, 'debrid_name', lambda profile=None: 'AllDebrid'):
            self.assertTrue(torrent_gate.may_search(self.folder))

    def test_the_engine_addons_of_an_older_build_go_once(self):
        addons = self.folder / 'addons'
        for name in ('plugin.video.elementum', 'script.elementum.burst', 'script.module.requests'):
            (addons / name).mkdir(parents=True)
        calls = []
        args = (lambda method, params: calls.append(params.get('addonid')), self.folder / 'state', lambda text: None, addons, self.folder / 'data')
        self.assertEqual(retired_addons.remove_p2p_once(*args), 'removed')
        self.assertEqual(sorted(p.name for p in addons.iterdir()), ['script.module.requests'])
        self.assertEqual(retired_addons.remove_p2p_once(*args), 'already done')


def bencoded(value):
    if isinstance(value, int):
        return b'i%de' % value
    if isinstance(value, bytes):
        return b'%d:%s' % (len(value), value)
    if isinstance(value, list):
        return b'l%se' % b''.join(map(bencoded, value))
    return b'd%se' % b''.join(bencoded(k) + bencoded(v) for k, v in sorted(value.items()))


class OldPhone(unittest.TestCase):
    """An older phone that had the engine: no video is deleted, a busy folder is tried again, and finished films stay in the Library."""
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.addons, self.data, self.state = self.root / 'addons', self.root / 'addon_data', self.root / 'state'
        for name in retired_addons.PHONE_P2P:
            (self.addons / name).mkdir(parents=True)
        self.engine = self.data / 'plugin.video.elementum'
        self.engine.mkdir(parents=True)
        phone = patch.object(p2p_switch, 'windows', lambda: False)
        phone.start()
        self.addCleanup(phone.stop)

    def remove(self):
        return retired_addons.remove_p2p_once(lambda m, p: None, self.state, lambda text: None, self.addons, self.data)

    def test_a_busy_folder_is_tried_again_at_the_next_start(self):
        real = retired_addons.shutil.rmtree

        def busy(path, *a, **k):
            if str(path).endswith('script.elementum.burst'):
                raise OSError('in use')
            return real(path, *a, **k)
        with patch.object(retired_addons.shutil, 'rmtree', busy):
            self.assertEqual(self.remove(), 'waiting')
        self.assertFalse((self.state / retired_addons.PHONE_MARKER).exists())
        self.assertEqual(self.remove(), 'removed')
        self.assertEqual(list(self.addons.iterdir()), [])

    def test_unreadable_engine_settings_wait_with_the_addons_off(self):
        settings = self.engine / 'settings.xml'
        settings.write_text('<settings><setting id="download_path">x', encoding='utf-8')
        off = []
        def rpc(method, params):
            off.append((params['addonid'], params['enabled']))
        self.assertEqual(retired_addons.remove_p2p_once(rpc, self.state, lambda text: None, self.addons, self.data), 'waiting')
        self.assertEqual(sorted(off), sorted((name, False) for name in retired_addons.PHONE_P2P))
        self.assertTrue(settings.is_file())
        self.assertFalse((self.state / 'engine_folders.json').exists())
        self.assertEqual(len(list(self.addons.iterdir())), len(retired_addons.PHONE_P2P))

    def test_a_note_that_cannot_be_finished_leaves_no_half_file(self):
        import engine_leftovers
        (self.engine / 'settings.xml').write_text('<settings><setting id="download_path">%s</setting></settings>' % self.root, encoding='utf-8')

        def half(record, handle):
            handle.write('{')
            raise OSError('full')
        with patch.object(engine_leftovers.json, 'dump', half):
            self.assertEqual(self.remove(), 'waiting')
        self.assertFalse((self.state / 'engine_folders.json').exists())
        self.assertEqual(self.remove(), 'removed')

    def test_a_video_in_the_engine_data_folder_is_never_deleted(self):
        video = self.engine / 'Downloads' / 'A film.mkv'
        video.parent.mkdir()
        video.write_bytes(b'x')
        self.assertEqual(self.remove(), 'removed')
        self.assertEqual(video.read_bytes(), b'x')

    def test_a_finished_film_in_elementum_downloads_stays_in_the_library(self):
        downloads, torrents = self.root / 'Elementum Downloads', self.root / 'torrents'
        downloads.mkdir()
        torrents.mkdir()
        for name, have in (('Done.mkv', b'\x01\x01'), ('Half.mkv', b'\x01\x00')):
            (downloads / name).write_bytes(b'x' * 6)
            stem = name[:-4]
            (torrents / (stem + '.torrent')).write_bytes(bencoded({b'info': {b'name': name.encode(), b'piece length': 4, b'length': 6}}))
            (torrents / (stem + '.fastresume')).write_bytes(bencoded({b'pieces': have}))
        (self.engine / 'settings.xml').write_text('<settings><setting id="download_path">%s</setting><setting id="torrents_path">%s</setting></settings>' % (downloads, torrents), encoding='utf-8')
        self.assertEqual(self.remove(), 'removed')
        self.assertFalse(self.engine.exists())

        def no_engine(ident):
            if ident == 'plugin.video.elementum':
                raise RuntimeError('not installed')
        xbmcvfs = types.SimpleNamespace(translatePath=lambda p: str(self.state) + '/' if 'addon_data' in p else str(self.root / 'home'))
        sys.path.insert(0, str(ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'))
        import ios_downloaded
        with patch.dict(sys.modules, {'xbmcaddon': types.SimpleNamespace(Addon=no_engine), 'xbmcvfs': xbmcvfs}):
            self.assertEqual(ios_downloaded.completed_files('movie'), [str((downloads / 'Done.mkv').resolve())])
            self.assertIsNone(ios_downloaded.find_downloaded('movie', 'Half', strict=True))
            self.assertEqual(ios_downloaded.find_downloaded('movie', 'Done', strict=True), str(downloads / 'Done.mkv'))
        self.assertTrue((downloads / 'Half.mkv').is_file())


class Windows(unittest.TestCase):
    def test_windows_keeps_its_engine_addons(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(p2p_switch, 'windows', lambda: True):
            addon = Path(temp) / 'addons/plugin.video.elementum'
            addon.mkdir(parents=True)
            self.assertEqual(retired_addons.remove_p2p_once(None, Path(temp) / 'state', print, Path(temp) / 'addons', ''), 'skipped')
            self.assertTrue(addon.is_dir())


if __name__ == '__main__':
    unittest.main()
