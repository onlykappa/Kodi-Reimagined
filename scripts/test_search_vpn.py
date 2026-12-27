"""An engine search fetches .torrent files over the PC's own route (nothing ties them to the VPN adapter), so with P2P on the VPN is looked at right before one. Unknown or none
= no search (Advisor, 2026-12-25). Windows."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import elementum_download as ed  # noqa: E402
import p2p_cards  # noqa: E402
import p2p_switch  # noqa: E402
import peer_permit  # noqa: E402
import torrent_gate  # noqa: E402
import torrent_prompt  # noqa: E402

SEARCHES = ('movie/27205/download', 'show/1399/season/1/episode/2/download', 'show/1399/season/1/download', 'show/1399/season/1/episode/2/play?silent=1',
            'search?q=anything')


class Opener:
    def __init__(self, redirects=()):
        self.asked, self.redirects = [], dict(redirects)

    def open(self, url, timeout=None):
        self.asked.append(url)
        to = self.redirects.pop(url.split(':18220/', 1)[1], None)
        if to:
            raise ed.urllib.error.HTTPError(url, 302, '', {'Location': ed.PLUGIN_PREFIX + '/' + to}, None)
        return types.SimpleNamespace(read=lambda: b'', close=lambda: None)


class Search(unittest.TestCase):
    def go(self, path, vpn=True, p2p=True, gate=None, redirects=(), look=None, debrid=False):
        opener, cards, looks, started = Opener(redirects), [], [], []

        def ask(found, dialog, log=None, stream=False):
            cards.append(stream)
            return vpn

        def silent(fresh=False):
            looks.append(fresh)
            return {'tunnel': vpn}
        gui = types.SimpleNamespace(Dialog=lambda: None)
        kodi = types.SimpleNamespace(log=lambda *a: None, LOGINFO=1)
        with patch.dict(sys.modules, {'xbmc': kodi, 'xbmcgui': gui}), patch.object(p2p_switch, 'allowed', lambda profile=None: p2p), patch.object(p2p_switch, 'windows', lambda: True), patch.object(torrent_prompt, 'ask', ask), patch.object(torrent_gate, 'debrid', lambda profile=None: debrid), patch.object(p2p_cards, 'blocked', lambda stream=False: cards.append(stream)), \
                patch.object(peer_permit, 'look', look or silent), patch.object(ed, '_record_download', lambda url: None):
            stopped = False
            try:
                ed.follow(ed.PLUGIN_PREFIX + '/' + path, opener=opener, route=lambda url: False, engine=lambda: started.append(1), gate=gate)
            except ed.Canceled:
                stopped = True
        return types.SimpleNamespace(stopped=stopped, asked=opener.asked, cards=cards, looks=looks, started=started)

    def test_no_vpn_means_the_engine_is_not_asked_and_not_started(self):
        for path in SEARCHES:
            seen = self.go(path, vpn=False)
            self.assertEqual((seen.stopped, seen.asked, seen.started, seen.cards), (True, [], [], [False]), path)

    def test_a_confirmed_vpn_lets_the_search_go(self):
        for path in SEARCHES:
            seen = self.go(path)
            self.assertEqual((seen.stopped, len(seen.asked), seen.cards), (False, 1, [False]), path)

    def test_with_a_debrid_service_nothing_changes(self):
        seen = self.go(SEARCHES[0], vpn=False, p2p=False, debrid=True)
        self.assertEqual((seen.stopped, len(seen.asked), seen.cards, seen.looks), (False, 1, [], []))

    def test_with_p2p_off_and_no_debrid_service_the_engine_does_not_search(self):
        for path in SEARCHES:
            seen = self.go(path, p2p=False)
            self.assertEqual((seen.stopped, seen.asked, seen.started, seen.cards, seen.looks), (True, [], [], [False], []), path)
            seen = self.go(path, p2p=False, gate=ed.background_gate)
            self.assertEqual((seen.stopped, seen.asked, seen.cards), (True, [], []), path)

    def test_an_automatic_download_looks_again_and_shows_no_card(self):
        seen = self.go(SEARCHES[1], vpn=False, gate=ed.background_gate)
        self.assertEqual((seen.stopped, seen.asked, seen.cards, seen.looks), (True, [], [], [True]))

    def test_a_look_that_fails_counts_as_no_vpn(self):
        def broken(fresh=False):
            raise OSError('no answer')
        seen = self.go(SEARCHES[1], gate=ed.background_gate, look=broken)
        self.assertEqual((seen.stopped, seen.asked), (True, []))

    def test_every_search_is_looked_at_also_one_reached_by_a_redirect(self):
        seen = self.go(SEARCHES[0], redirects={SEARCHES[0]: SEARCHES[1]})
        self.assertEqual((len(seen.asked), len(seen.cards)), (2, 2))

    def test_a_request_that_is_no_search_is_not_looked_at(self):
        seen = self.go('pause', vpn=False)
        self.assertEqual((seen.stopped, len(seen.asked), seen.cards), (False, 1, []))


if __name__ == '__main__':
    unittest.main()
