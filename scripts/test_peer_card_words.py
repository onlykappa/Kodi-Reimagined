"""The P2P card after the merge of the P2P fixes and the language work (1.3): its sentences go through the word list AND count with the engine's real buffer. German, 24 MB:
translated text and 24, never the old fixed 12, on the wait line, the buffer tile and the details. A stand-in xbmcaddon reads the real German strings.po; no Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
ADDON = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import peer_card as pc  # noqa: E402
import reimagined_words as words  # noqa: E402

GERMAN = {number: text for number, _, _, text in words.entries(ADDON / 'resources/language/resource.language.de_de/strings.po')}


def session(**more):
    base = {'history': [], 'number': 1, 'total': 3, 'found': 3, 'label': '1080p', 'kicker': 'Film', 'mb': 24, 'waited': 4, 'limit': 30, 'mode': 'wait', 'vpn_text': 'Looks active',
            'network_text': 'Other', 'engine': {'pct': 50, 'speed': 2048.0, 'peers': (3, 9), 'seeds': (2, 4)}}
    base.update(more)
    return base


@unittest.skipUnless(os.name == 'nt', 'translated words are the Windows edition')
class German(unittest.TestCase):
    def setUp(self):
        addon = types.SimpleNamespace(getAddonInfo=lambda key: str(ADDON), getLocalizedString=lambda number: GERMAN.get(number, ''))
        for patch in (mock.patch.dict(sys.modules, {'xbmcaddon': types.SimpleNamespace(Addon=lambda ident: addon)}), mock.patch.object(words, '_ids', None)):
            patch.start()
            self.addCleanup(patch.stop)

    def german(self, english):
        text = words.t(english)
        self.assertNotEqual(text, english, 'no German word for %r' % english)
        return text

    def test_the_wait_line_the_buffer_tile_and_the_details_count_with_the_real_buffer(self):
        out = pc.compose(session())
        line = self.german('%.1f of %d MB') % (12.0, 24)
        self.assertIn(line, [out.get('Line.%d.Sub' % n, '').split(' · ')[0] for n in range(1, 6)], out)
        self.assertEqual(out['Tile.3.Label'], self.german('Buffer'))
        self.assertEqual(out['Tile.3.Value'], self.german('%.0f of %d MB') % (12.0, 24))
        rows = dict(json.loads(out['DetailRows']))
        self.assertEqual(rows[self.german('Start buffer')], self.german('%.1f of %d MB') % (12.0, 24))

    def test_the_same_after_a_dropped_version(self):
        out = pc.compose(session(history=[{'label': '2160p', 'code': 'nopeers', 'a': 30, 'number': 1}], number=2))
        wanted = self.german(' · %.1f of %d MB') % (12.0, 24)
        self.assertTrue([n for n in range(1, 6) if wanted in out.get('Line.%d.Sub' % n, '')], out)

    def test_nothing_arrived_yet_names_the_real_need(self):
        out = pc.compose(session(engine={'pct': 0, 'speed': 0.0, 'peers': (3, 9), 'seeds': (2, 4)}))
        self.assertIn(self.german('%d MB needed') % 24, [out.get('Line.%d.Sub' % n, '') for n in range(1, 6)], out)

    def test_what_the_card_knows_about_the_vpn_is_translated_once(self):
        rows = dict(json.loads(pc.compose(session())['DetailRows']))
        self.assertEqual(rows['VPN'], self.german('Looks active'))
        self.assertEqual(pc.compose(session())['Chip'], self.german('VPN looks active'))


if __name__ == '__main__':
    unittest.main()
