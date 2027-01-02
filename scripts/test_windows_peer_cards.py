import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import time
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock
import shared_files

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'migration/windows/ui'))
sys.path.insert(0, str(shared_files.LIB))
import peercard  # noqa: E402
import peer_card  # noqa: E402
import peer_window  # noqa: E402
import torrent_prompt  # noqa: E402


class Heading(unittest.TestCase):
    def test_a_heading_too_long_for_its_line_stands_one_size_down(self):
        """PC, 2026-12-31: the card said "P2P must be turned on to" and the last word was gone."""
        import types
        import notifications_skin
        import p2p_cards
        import reimagined_wordsui as wordsui
        kept = {}

        class Dialog(object):
            def __init__(self, *a):
                kept.clear()

            def setProperty(self, key, value):
                kept[key] = value
        addon = types.SimpleNamespace(getAddonInfo=lambda what: '')
        with mock.patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(WindowXMLDialog=Dialog), 'xbmcaddon': types.SimpleNamespace(Addon=lambda name: addon)}):
            for heading, small in ((p2p_cards.HEADINGS[False], '1'), ('Turn on your VPN', None)):
                peer_window._window('rows', {'pe.heading': heading})
                self.assertEqual((kept['pe.heading'], kept.get('pe.small')), (heading, small))
        self.assertEqual(peer_window.HEADING_ROOM, peercard.INNER)
        for heading in p2p_cards.HEADINGS.values():
            self.assertLess(wordsui.widest(heading, 34), peercard.INNER)      # in all six languages


class Busy(unittest.TestCase):
    """The card that waits beside a piece of work (the P2P self-test)."""

    def run_busy(self, work, press=False):
        import threading
        import types

        class Window:
            """As Kodi does it: a close() before the window is up is lost, and doModal then waits for ever (here: 2 s, and it says so)."""
            answer, up, stuck = None, False, False

            def __init__(self):
                self.shut = threading.Event()

            def show(self):
                self.up = True

            def close(self):
                if self.up:
                    self.up = False
                    self.shut.set()

            def doModal(self):
                time.sleep(.2)
                self.up = True
                self.stuck = not self.shut.wait(2)

        window = Window()

        class Monitor:
            def waitForAbort(self, seconds):
                time.sleep(.01)
                if press:
                    window.answer = peer_window.CANCEL
                return False

        with mock.patch.dict(sys.modules, {'xbmc': types.SimpleNamespace(Monitor=Monitor)}), mock.patch.object(peer_window, 'available', return_value=True), \
                mock.patch.object(peer_window, '_window', return_value=window):
            return peer_window.busy({}, work), window

    def test_work_that_is_done_before_the_card_has_opened_still_closes_it(self):
        answer, window = self.run_busy(lambda cancelled: True)
        self.assertEqual((answer, window.up, window.stuck), (True, False, False))

    def test_cancel_returns_at_once_when_the_work_never_answers(self):
        import threading
        release = threading.Event()
        self.addCleanup(release.set)
        began = time.monotonic()
        answer, window = self.run_busy(lambda cancelled: release.wait(10), press=True)
        self.assertEqual((answer, window.up), (None, False))
        self.assertLess(time.monotonic() - began, 1.5)


class Cards(unittest.TestCase):
    """The desktop cards for streaming from peers (board p2p-dialogs.png): the window parses, every button exists, and the words come from the same state the iPhone card uses."""

    def test_window_is_valid_and_has_all_buttons(self):
        text = peercard.xml()
        ET.fromstring(text.split('?>', 1)[1])
        for ident in (peercard.STOP, peercard.ANOTHER, peercard.CLOSE, peercard.CANCEL, peercard.YES):
            self.assertIn('<control type="button" id="%d">' % ident, text)
        self.assertIn('SetProperty(%s,1,home)' % peer_window.STOP_PROPERTY, text)     # Stop works without a script callback
        self.assertEqual(peercard.STOP_PROPERTY, peer_window.STOP_PROPERTY)
        self.assertEqual(peercard.CANCEL, peer_window.CANCEL)     # the script and the skin agree on the ids
        self.assertEqual((peercard.STOP, peercard.YES, peercard.ANOTHER), (peer_window.STOP, peer_window.YES, peer_window.ANOTHER))

    def state(self, **kw):
        s = {'history': [], 'found': 3, 'total': 3, 'number': 1, 'label': '1080p · 2.1 GB', 'kicker': 'Avengers: Doomsday', 'mode': 'wait', 'engine': {}, 'waited': 27, 'limit': 30, 'left': 3}
        s.update(kw)
        return s

    def test_finding_peers_tiles(self):
        out = peer_card.compose(self.state(engine={'peers': (0, 24), 'seeds': (0, 0)}))
        self.assertEqual((out['Step'], out['Head']), ('1', 'Streaming from peers'))
        self.assertEqual([out['Tile.%d.%s' % (n, 'Label')] for n in (1, 2, 3)], ['Peers found', 'Waiting', 'Moves on in'])
        self.assertEqual([out['Tile.%d.Value' % n] for n in (1, 2, 3)], ['0', '27 s', '3 s'])      # nobody seen with the file yet; the 24 others are not counted
        self.assertIn('version 1 of 3', out['Sub'])

    def test_buffering_tiles_and_dropped_line(self):
        s = self.state(number=2, engine={'pct': 58, 'peers': (9, 31), 'seeds': (3, 5), 'speed': 2400}, history=[{'label': 'x', 'code': 'nopeers', 'a': 30, 'number': 1}])
        out = peer_card.compose(s)
        self.assertEqual((out['Step'], out['Head']), ('3', 'Starting the picture'))
        self.assertEqual([out['Tile.%d.Label' % n] for n in (1, 2, 3)], ['Peers', 'Speed', 'Buffer'])
        self.assertEqual(out['Tile.1.Value'], '3 of 5')
        self.assertEqual(out['Drop'], 'Version 1 dropped: no peers answered in 30 s')

    def test_failed_card_words(self):
        out = peer_card.compose(self.state(mode='failed', history=[{'label': 'a', 'code': 'nopeers', 'a': 30, 'number': 1}, {'label': 'b', 'code': 'pack', 'a': 0, 'number': 2}]))
        self.assertEqual((out['Step'], out['Head']), ('0', 'No version started'))
        self.assertIn('2 versions tried', out['Sub'])
        self.assertEqual(out['Line.2.Sub'], 'Was a season pack, not one video')

    def test_question_on_windows_never_offers_to_go_on_without_a_confirmed_vpn(self):
        import vpn_flow
        said = []

        class Dialog:
            def ok(self, *a, **k):     # no yesno on Windows: there is no way past the VPN check
                said.append(a[0])
        found = {'state': 'unknown', 'route': '', 'tunnels': []}
        for answer, result, boxes in ((True, True, 0), (False, False, 0), (None, False, 1)):     # None: the card could not show
            del said[:]
            with mock.patch.object(torrent_prompt.os, 'name', 'nt'), mock.patch.object(vpn_flow, 'question', return_value=answer), mock.patch.object(vpn_flow, 'profile', return_value=''):
                self.assertIs(torrent_prompt.ask(found, Dialog(), stream=True), result)
            self.assertEqual(len(said), boxes)

    def test_no_bare_number_is_a_label(self):
        # Kodi reads a label that is only digits as a string id (the demo showed "Pi..." for "1")
        import re
        for text in re.findall(r'<label>([^<]*)</label>', peercard.xml()):
            self.assertFalse(text.strip().isdigit(), text)

    def test_try_another_stream_on_the_failed_card_is_a_button_that_shows_it_is_selected(self):
        # Sir 2026-12-26: drawn as a line of text it read as "it didn't offer to try again"
        text = peercard.xml()
        for ident in (peercard.ANOTHER, peercard.CLOSE):
            button = text[text.index('<control type="button" id="%d">' % ident):]
            button = button[:button.index('</control>')]
            self.assertIn('pill_72.png', button)
            focused = button[button.index('<texturefocus'):button.index('</texturefocus>')]
            resting = button[button.index('<texturenofocus'):button.index('</texturenofocus>')]
            self.assertIn('FFFFFFFF', focused)
            self.assertIn('FF3A3A3C', resting)

    def test_show_addresses_link_is_centred(self):
        text = peercard.xml()
        link = text[text.index('<control type="button" id="9974">'):]
        link = link[:link.index('</control>')]
        self.assertIn('<align>center</align>', link)

    def test_elementums_own_box_is_drawn_invisible_while_the_card_is_up(self):
        import kodiconfirm
        new = kodiconfirm.include()
        self.assertEqual(new.count('<visible>String.IsEmpty(Window(home).Property(%s))' % peer_window.CARD_UP), 1)     # one group holds the dim and the box
        self.assertIn('<onclick>SetProperty(%s,1,home)</onclick>' % peer_window.STOP_PROPERTY, new)     # Stop still works through the hidden box
        self.assertIn('<top>787</top>', new)      # where the card's Stop pill is: 540 - 738 / 2 + 616
        self.assertEqual(540 - 738 // 2 + 616, 787)
        self.assertEqual(peercard.STOP_PROPERTY, peer_window.STOP_PROPERTY)

    def test_never_on_the_phone(self):
        with mock.patch.object(peer_window.os, 'name', 'posix'):
            self.assertIsNone(peer_window.ask('h', 'b', 's', 'Stream'))
            self.assertIsNone(peer_window.another())
            self.assertIsNone(peer_window.progress())


if __name__ == '__main__':
    unittest.main()
