import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(shared_files.BOOT))
import portrait  # noqa: E402
import settings_page  # noqa: E402
import trailer_phone_page as page  # noqa: E402


class PhoneTrailer(unittest.TestCase):
    def test_the_screen_has_the_windows_controls_and_is_a_phone_page(self):
        root = ET.fromstring(page.page(portrait).split('\n', 1)[1])
        ids = [c.get('id') for c in root.iter('control') if c.get('id')]
        self.assertEqual(len(ids), len(set(ids)))
        for ident in ('9001', '9300', '9301', '9302', '9311', '9312', '9321', '9322', '9400'):
            self.assertIn(ident, ids)
        self.assertIn(portrait.FOLDER + '/IOSTrailer.xml', settings_page.files(portrait, lambda n: b'<window><controls /></window>'))

    def test_the_videos_row_opens_it(self):
        self.assertIn('RunScript(service.kodi.ios.bootstrap,trailer)', portrait.info_row(5, 'videos', 'x', True))
        import default
        self.assertIn('trailer', default.PAGES)

    def test_without_the_youtube_add_on_it_says_so_and_offers_no_dead_button(self):
        text = page.page(portrait)
        self.assertIn('Trailers are not in this app yet.', text)
        root = ET.fromstring(text.split('\n', 1)[1])
        again = next(c for c in root.iter('control') if c.get('id') == '9321')
        self.assertEqual(again.findtext('visible'), 'String.IsEmpty(Window().Property(tr.absent))')
        source = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/trailer_page.py').read_text(encoding='utf-8')
        self.assertIn("self.setProperty('tr.absent', '1')", source)

    def test_one_ring_while_a_trailer_loads(self):
        """Kodi's own circle opened over the page's ring. Only its drawing goes: a tap must still close it and never be swallowed."""
        import pages
        root = ET.fromstring(pages.busy_dialog('x', 'p_pill').split('\n', 1)[1])
        away = '!Window.IsVisible(IOSTrailer.xml)'
        rings = [g for g in root.iter('control') if g.get('type') == 'group' and any((c.findtext('texture') or '').endswith('/ring.png') for c in g.findall('control'))]
        self.assertEqual([away in g.findtext('visible') for g in rings], [True])
        tap = next(c for c in root.iter('control') if c.get('id') == '9851')
        self.assertNotIn(away, tap.findtext('visible'))

    def test_while_a_trailer_is_looked_up_only_the_pages_own_back_answers_and_it_stops_no_script(self):
        """Kodi's Back on its loading circle ends the YouTube add-on by force, twice just before a crash; a tap that only closed the circle let a second trailer start inside the first."""
        import pages
        runner = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/trailer_page.py').read_text(encoding='utf-8')
        self.assertIn("'KodiIOS.Trailer.Resolving', 'KodiIOS.Trailer.Leave'", runner)
        root = ET.fromstring(pages.trailer_back(pages.busy_dialog('x', 'p_pill'), portrait).split('\n', 1)[1])
        buttons = {c.get('id'): c for c in root.iter('control') if c.get('type') == 'button'}
        looks = '!String.IsEmpty(Window(home).Property(KodiIOS.Trailer.Resolving))'
        self.assertEqual([v.text for v in buttons['9851'].findall('visible')][1:], ['![%s]' % looks])      # with the trailer page closed too: the look-up still runs
        self.assertEqual(buttons['9852'].findtext('visible'), looks)
        self.assertEqual([c.text for c in buttons['9852'].findall('onclick')], ['SetProperty(KodiIOS.Trailer.Leave,1,home)'])
        for this, other in (('9852', '9853'), ('9853', '9852')):      # Kodi's own Back (Android's key, two fingers): said, and the move to the other button ends it there
            self.assertEqual([b.text for b in buttons[this].findall('onback')], ['SetProperty(KodiIOS.Trailer.Leave,1,home)', other])
            self.assertEqual(buttons[this].findtext('visible'), looks)
        self.assertFalse([i for i, b in buttons.items() if b.find('onback') is not None and i not in ('9852', '9853')])      # any other circle: Back is Kodi's, as ever
        place = lambda c: [int(c.findtext(k)) for k in ('left', 'top', 'width', 'height')]
        group = next(g for g in ET.fromstring(page.page(portrait).split('\n', 1)[1]).iter('control') if g.get('type') == 'group' and any(c.get('id') == '9001' for c in g.findall('control')))
        arrow = place(next(c for c in group.findall('control') if c.get('id') == '9001'))
        self.assertEqual(place(buttons['9852']), [arrow[0] + int(group.findtext('left')), arrow[1] + int(group.findtext('top'))] + arrow[2:])      # over the page's own arrow

    def test_four_lines_fit_under_a_portrait(self):
        self.assertGreaterEqual(portrait.CAPTION_H, 4 * 37 + 10)
        row = ET.fromstring('<r>%s</r>' % portrait.info_row(0, 'crew', 'Crew', False))
        rows = next(c for c in row.iter('control') if c.get('type') == 'list')
        self.assertGreaterEqual(int(rows.findtext('height')), 10 + 330 + 10 + portrait.CAPTION_H)


if __name__ == '__main__':
    unittest.main()
