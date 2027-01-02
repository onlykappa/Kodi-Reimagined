"""The lines that waited for closed files while 1.3 was translated: each is shown in the chosen language, months included, and no VPN chip is drawn up to its edges.
German comes from the add-on's own strings.po, so a word missing there fails too."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import re
import sys
import time
import unittest
from pathlib import Path
from unittest.mock import patch
import shared_files

ROOT = Path(__file__).resolve().parents[1] / 'migration'
sys.path.insert(0, str(shared_files.BOOT / 'resources' / 'lib'))
import elementum_download                                                                            # noqa: E402
import own_pipeline                                                                                  # noqa: E402
import own_play                                                                                      # noqa: E402
import p2p_view                                                                                      # noqa: E402
import page_guard                                                                                    # noqa: E402
import reimagined_settings as rs                                                                     # noqa: E402
import reimagined_words                                                                              # noqa: E402
import stream_quality                                                                                # noqa: E402

LANGUAGES = ROOT / 'windows' / 'service.kodi.windows.bootstrap' / 'resources' / 'language'


def words(language):
    """{(context, English): the language's words} from its strings.po."""
    out = {}
    text = (LANGUAGES / ('resource.language.%s' % language) / 'strings.po').read_text(encoding='utf-8')
    for block in re.split(r'\n\s*\n', text):
        found = re.search(r'msgid "(.*)"\nmsgstr "(.*)"', block)
        if found and found.group(2):
            context = re.search(r'#\. ctx (\S+)', block)
            out[(context.group(1) if context else '', found.group(1))] = found.group(2)
    return out


GERMAN = words('de_de')


def german(text, context=''):
    return GERMAN.get((context, text), GERMAN.get(('', text), text))


class Spoken(unittest.TestCase):
    def setUp(self):
        for module in (elementum_download, own_pipeline, own_play, p2p_view, page_guard, rs, reimagined_words, stream_quality):
            patcher = patch.object(module, 't', german, create=True)
            patcher.start()
            self.addCleanup(patcher.stop)

    def german_of(self, english):
        self.assertIn(('', english), GERMAN, 'no German words for %r' % english)
        return GERMAN[('', english)]

    def test_the_peers_notices(self):
        for vpn, english in (('tunnel', '. Trying peers'), ('direct', '. A VPN is needed to stream from peers'), ('unknown', '. Use a VPN to stream from peers')):
            text = own_play.no_service_text('slow_fetch', vpn, True)
            self.assertTrue(text.endswith(self.german_of(english)), text)

    def test_the_line_about_the_connection(self):
        with patch.object(own_pipeline, 'mbps', lambda item, fit: 8.0):
            for heavy, english in ((True, 'Heavy, needs %s%d Mbit/s'), (False, 'Fits your connection, needs %s%d Mbit/s')):
                with patch.object(own_pipeline, 'heavy', lambda item, fit, heavy=heavy: heavy):
                    self.assertEqual(own_pipeline.fit_text({}, {'limit': 10.0, 'guessed': True}), self.german_of(english) % (GERMAN[('Mbit', 'about ')], 8))

    def test_copies_already_downloaded(self):
        import device_words
        with patch.object(device_words, 'this_device', lambda: 'this PC'):
            self.assertEqual(elementum_download.where({'source': 'local'}), self.german_of('on this PC'))
        self.assertEqual(elementum_download.where({'source': 'drive'}), self.german_of('on Google Drive'))
        self.assertEqual(elementum_download.mark_owned(['1. Pilot', '2. Two'], [True, False]), ['1. Pilot  \u00b7  ' + self.german_of('Downloaded'), '2. Two'])
        english = '%d of %d episodes of season %s are already downloaded. Elementum downloads the whole season. Download it?'
        self.assertEqual(elementum_download.season_question(2, 3, 8)[1], self.german_of(english) % (3, 8, 2))

    def test_the_lock_that_cannot_be_read(self):
        class Broken:
            LOGWARNING = 3

            def getCondVisibility(self, condition):
                raise RuntimeError('unreadable')

            def log(self, *args):
                pass

        said = []
        self.assertFalse(page_guard.unlocked(Broken(), None, lambda title, text: said.append((title, text))))
        self.assertEqual(said, [(self.german_of('The lock could not be checked'), self.german_of('Press it once more.'))])

    def test_the_settings_rows(self):
        self.assertEqual((rs.drive_value(1), rs.drive_value(2)), (self.german_of('1 account'), self.german_of('%d accounts') % 2))
        import debrid_choice
        import debrid_services as ds
        signed = {key: key == 'realdebrid' for key in ds.ORDER}
        self.assertEqual(rs.card_line(signed, debrid_choice.REALDEBRID, short=True), self.german_of('%s in use \u00b7 %s') % ('Real-Debrid', self.german_of('streaming & more')))
        self.assertIn('\u25cf ' + self.german_of('%s in use') % 'Real-Debrid', rs.debrid_value(signed, debrid_choice.REALDEBRID))

    def test_the_best_fit_pill(self):
        source = Path(stream_quality.__file__).read_text(encoding='utf-8')
        self.assertNotIn("'BEST FIT', 'best'", source)
        self.assertIn("t('BEST FIT'), 'best'", source)
        self.german_of('BEST FIT')

    def test_the_upload_notice(self):
        source = (shared_files.BOOT / 'service.py').read_text(encoding='utf-8')
        self.assertIn("(t('%d video in Kodi Downloads') if count==1 else t('%d videos in Kodi Downloads'))%count", source)
        self.german_of('%d video in Kodi Downloads')
        self.german_of('%d videos in Kodi Downloads')

    def test_the_day_the_home_address_was_saved(self):
        import vpn_check
        saved = time.mktime((2026, 3, 4, 12, 0, 0, 0, 0, -1))
        with patch.object(reimagined_words, 't', lambda text, context='': 'M\u00e4rz' if (text, context) == ('Mar', 'month') else german(text, context)):
            props = p2p_view.view('', True, {'state': vpn_check.ON, 'home': '192.0.2.1', 'now': '192.0.2.2', 'checks': [], 'adapter': ''}, saved=saved)['props']
        self.assertIn('4 M\u00e4rz', props['p.home.sub'])
        for name in ('p2p_view.py', 'vpn_flow.py'):
            self.assertNotIn("strftime('%d %b'", (Path(p2p_view.__file__).parent / name).read_text(encoding='utf-8'), name)


class Chips(unittest.TestCase):
    def test_every_chip_keeps_a_margin_in_every_language(self):
        english = ('VPN in use', 'Not your home', 'Stays on the VPN', 'No VPN in use', 'This is your home', 'Not tied to the VPN', 'Could not check')
        tight = []
        for language in ('de_de', 'es_es', 'fr_fr', 'it_it', 'pt_pt', 'en_gb'):
            table = words(language)
            for text in english:
                said = table.get(('', text), text)
                width = max(p2p_view.width(mark + ' ' + said, bold=True) for mark in '\u2713\u00d7?')
                drawn = width if width <= p2p_view.CHIP_W else width * 24 / 26      # the smaller font of a chip that is marked
                if drawn > 336 - 2 * 10:
                    tight.append((language, said, round(drawn)))
        self.assertEqual(tight, [])


if __name__ == '__main__':
    unittest.main()
