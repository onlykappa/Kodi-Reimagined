import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'migration/windows/ui'))
sys.path.insert(0, str(root / 'migration/bundled-bootstrap/resources/lib'))
import peercard  # noqa: E402
import peer_card  # noqa: E402
import peer_window  # noqa: E402
import torrent_prompt  # noqa: E402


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
        self.assertEqual([out['Tile.%d.Value' % n] for n in (1, 2, 3)], ['0 of 24', '27 s', '3 s'])
        self.assertIn('version 1 of 3', out['Sub'])

    def test_buffering_tiles_and_dropped_line(self):
        s = self.state(number=2, engine={'pct': 58, 'peers': (9, 31), 'seeds': (3, 5), 'speed': 2400}, history=[{'label': 'x', 'code': 'nopeers', 'a': 30, 'number': 1}])
        out = peer_card.compose(s)
        self.assertEqual((out['Step'], out['Head']), ('3', 'Starting the picture'))
        self.assertEqual([out['Tile.%d.Label' % n] for n in (1, 2, 3)], ['Peers', 'Speed', 'Buffer'])
        self.assertEqual(out['Tile.1.Value'], '9 of 31')
        self.assertEqual(out['Drop'], 'Version 1 dropped: no peers answered in 30 s')

    def test_failed_card_words(self):
        out = peer_card.compose(self.state(mode='failed', history=[{'label': 'a', 'code': 'nopeers', 'a': 30, 'number': 1}, {'label': 'b', 'code': 'pack', 'a': 0, 'number': 2}]))
        self.assertEqual((out['Step'], out['Head']), ('0', 'No version started'))
        self.assertIn('2 versions tried', out['Sub'])
        self.assertEqual(out['Line.2.Sub'], 'Was a season pack, not one video')

    def test_question_uses_the_card_on_windows_and_the_plain_box_when_it_cannot_show(self):
        class Dialog:
            asked = 0

            def yesno(self, *a, **k):
                Dialog.asked += 1
                return True
        found = {'state': 'unknown', 'route': '', 'tunnels': []}
        with mock.patch.object(torrent_prompt.os, 'name', 'nt'), mock.patch.object(peer_window, 'ask', return_value=False) as ask:
            self.assertFalse(torrent_prompt.ask(found, Dialog(), stream=True, clock=lambda: 1000.0))
            self.assertEqual(ask.call_args[0][2], 'Cannot tell if a VPN is on')      # the wording is unchanged
        self.assertEqual(Dialog.asked, 0)
        torrent_prompt._approved.clear()
        with mock.patch.object(torrent_prompt.os, 'name', 'nt'), mock.patch.object(peer_window, 'ask', return_value=None):
            self.assertTrue(torrent_prompt.ask(found, Dialog(), stream=True, clock=lambda: 5000.0))     # no card: Kodi's own box
        self.assertEqual(Dialog.asked, 1)

    def test_no_bare_number_is_a_label(self):
        # Kodi reads a label that is only digits as a string id (the demo showed "Pi..." for "1")
        import re
        for text in re.findall(r'<label>([^<]*)</label>', peercard.xml()):
            self.assertFalse(text.strip().isdigit(), text)

    def test_show_addresses_link_is_centred(self):
        text = peercard.xml()
        link = text[text.index('<control type="button" id="9974">'):]
        link = link[:link.index('</control>')]
        self.assertIn('<align>center</align>', link)

    def test_elementums_own_box_is_drawn_invisible_while_the_card_is_up(self):
        import kodisettings
        edit = dict(kodisettings.EDITS['Dialog_DialogConfirm.xml'])
        new = next(v for k, v in edit.items() if 'Part_Dim_Overlay' in k)
        self.assertEqual(new.count('<visible>String.IsEmpty(Window(home).Property(%s))' % peer_window.CARD_UP), 2)     # the dim and the box
        self.assertIn('<onclick>SetProperty(%s,1,home)</onclick>' % peer_window.STOP_PROPERTY, new)     # Stop still works through the hidden box
        self.assertIn('<top>758</top>', new)      # where the card's Stop pill is: 540 - 660 / 2 + 548
        self.assertEqual(540 - 660 // 2 + 548, 758)
        self.assertEqual(peercard.STOP_PROPERTY, peer_window.STOP_PROPERTY)

    def test_never_on_the_phone(self):
        with mock.patch.object(peer_window.os, 'name', 'posix'):
            self.assertIsNone(peer_window.ask('h', 'b', 's', 'Stream'))
            self.assertIsNone(peer_window.another())
            self.assertIsNone(peer_window.progress())


if __name__ == '__main__':
    unittest.main()
