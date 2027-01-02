"""No part of a Windows card stands outside the 1920x1080 window (HOME PC, 2026-12-31: the bell could be switched unseen)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / 'migration/windows/ui'
sys.path[:0] = [str(ROOT / 'scripts'), str(UI)]
import shared_files
sys.path.insert(0, str(shared_files.LIB))


def load(name):
    spec = importlib.util.spec_from_file_location('windows_' + name, UI / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


inview, sheets, column, dpad, sysinfo = (load(n) for n in ('inview', 'sheets', 'column', 'dpad', 'sysinfo'))


def phone():
    """{name: bytes} of the phone's sheets, drawn by their own pages."""
    import portrait as p
    import sports_remind_page, upscale_main_page, library_item_page, playlist_sheet, notice_page, settings_category_page
    out = {}
    with mock.patch.object(p, 'ON_PC', True):      # as in the Windows build: on GitHub's Linux the pages are drawn for a phone, standing on the screen's foot
        for page in (sports_remind_page, upscale_main_page, library_item_page, playlist_sheet, notice_page):
            out.update({name.rsplit('/', 1)[-1]: data for name, data in page.files(p).items()})
    out = {name: data for name, data in out.items() if name in sheets.SHEETS}
    out['IOSNumberStepper.xml'] = settings_category_page.stepper_window(p).encode()
    return out


def window(body):
    return ET.fromstring('<window><controls>%s</controls></window>' % body)


class InView(unittest.TestCase):
    def skin(self, folder, pages):
        skin = Path(folder)
        (skin / 'portrait').mkdir(), (skin / '1080i').mkdir()
        for name, data in pages.items():
            (skin / 'portrait' / name).write_bytes(data)
            (skin / '1080i' / name).write_text(column.wrap(data.decode('utf-8')), encoding='utf-8')
        return skin

    def test_it_reads_where_a_part_ends_as_kodi_lays_it_out(self):
        button = '<control type="button" id="5"><left>0</left><top>%d</top><width>100</width><height>100</height><label>Go</label></control>'
        self.assertEqual(inview.window(window(button % 900)), [])
        self.assertEqual(inview.window(window(button % 1040)), [('button 5 "Go"', 0, 1040, 100, 1140)])
        foot = '<control type="group"><bottom>0</bottom><width>1080</width><height>2090</height>%s</control>'
        self.assertEqual(inview.window(window(foot % (button % 1500))), [])                 # the phone's page stands on the window's foot
        self.assertEqual(inview.window(window(foot % (button % 800)))[0][2], -210)          # so its upper half is above the window
        small = '<control type="group"><top>0</top><height>1400</height>%s<animation effect="zoom" start="70" end="70" center="960,0" condition="true">Conditional</animation></control>'
        self.assertEqual(inview.window(window(small % (button % 1300))), [])
        moved = '<control type="group">%s<animation effect="slide" end="0,-500" condition="Window.IsActive(x)">Conditional</animation></control>'
        self.assertEqual(inview.window(window(moved % (button % 1300))), [])                # in view in one of its places
        self.assertEqual(inview.window(window('<control type="grouplist"><height>1000</height>%s</control>' % (button % 1300))), [])      # a list scrolls
        self.assertEqual(len(inview.window(window('<control type="list" id="7"><top>300</top><height>1000</height></control>'))), 1)      # the list itself does not

    def test_the_phone_sheets_are_cards_in_view_and_the_phone_keeps_its_own(self):
        pages = phone()
        self.assertEqual(set(pages), set(sheets.SHEETS) | {'IOSNumberStepper.xml'})
        with tempfile.TemporaryDirectory() as folder:
            skin = self.skin(folder, pages)
            self.assertEqual(set(inview.cut_off(skin)), set(sheets.SHEETS))      # before: these five, and not the stepper
            (skin / 'portrait/IOSNumberStepper.xml').rename(skin / 'stepper')
            for name in sheets.PAGES:
                (skin / 'portrait' / name).write_text('<window><controls><control type="group"><left>0</left><top>0</top><height>900</height></control></controls></window>')
            sheets.install(skin)
            for name in sheets.PAGES:
                (skin / 'portrait' / name).unlink(), (skin / '1080i' / name).unlink()
            self.assertEqual({p.name: p.read_bytes() for p in (skin / 'portrait').iterdir()}, {n: d for n, d in pages.items() if n in sheets.SHEETS})
            load('fullwidth').install(skin), dpad.install(skin), dpad.install_focus(skin)
            self.assertEqual(inview.cut_off(skin), {})
            self.assertEqual(dpad.problems(skin), [])
            self.assertEqual(dpad.offscreen(skin), [])
            for name in sheets.SHEETS:
                root = ET.parse(str(skin / '1080i' / name)).getroot()
                ids = lambda r: {n.get('id') for n in r.iter('control') if n.get('id')}
                self.assertEqual(ids(ET.fromstring(pages[name])) - ids(root), ids(ET.fromstring(pages[name])) & {'9099', '9499'}, name)      # only the layer behind it went
                self.assertIn('9098', ids(root), name)                                       # a click beside it closes
                default, _, edges = dpad.graph(ET.tostring(root, encoding='unicode'))
                self.assertIn(root.findtext('defaultcontrol'), ids(root), name)

    def test_a_short_message_has_a_short_card_in_the_middle(self):
        """notifications.sheet_drop says how much room a message leaves; the card is that much less high and stays centred."""
        import portrait as p
        import notice_page
        root = ET.fromstring(sheets.wrap(notice_page.sheet(p), sheets.SHEETS[sheets.NOTICE], sheets.NOTICE))
        holder = next(g for g in root.iter('control') if any('Property(drop)' in (a.get('condition') or '') for a in g.findall('animation')))
        backs = [n for n in holder.findall('control') if n.get('type') == 'image' and n.findtext('width') == '1080']
        told = {a.get('condition'): int(a.get('end').split(',')[1]) for a in holder.findall('animation') if 'Property(drop)' in (a.get('condition') or '')}
        self.assertEqual(len(backs), len(told) + 1)
        for back in backs:
            when = back.findtext('visible')
            high = int(back.findtext('height'))
            self.assertLessEqual(abs(told.get(when, 0) - (1490 - high) / 2), 1, when)        # as far down as it is less high, halved
        self.assertEqual(max(int(b.findtext('height')) for b in backs), 1490)
        drop = 840      # one line, Play and Technical details
        when = next(c for c in told if 'Property(drop),%d)' % drop in c)
        self.assertEqual(int(next(b for b in backs if b.findtext('visible') == when).findtext('height')), 1780 - drop)

    def test_go_to_home_at_the_end_of_the_first_set_up_is_in_view(self):
        onboarding = load('onboarding')
        for name, page in onboarding.pages().items():
            text = page if isinstance(page, str) else page.decode('utf-8')
            self.assertEqual(inview.window(ET.fromstring(text.split('?>', 1)[-1])), [], name)

    def test_every_line_of_system_information_is_in_view(self):
        rows = ''.join('<control type="label" id="%d"><left>98</left><top>%d</top><width>884</width><height>104</height></control>'
                       '<control type="image"><left>98</left><top>%d</top><width>1696</width><height>2</height></control>' % (n, 810 + 104 * (n - 2), 913 + 104 * (n - 2)) for n in range(2, 12))
        page = ('<window><controls><control type="group"><control type="image"><left>54</left><top>790</top><width>1740</width><height>1080</height></control>%s</control>'
                '<control type="textbox" id="30"><left>74</left><top>340</top><width>1700</width><height>1630</height></control>'
                '<control type="label"><left>54</left><top>1980</top><width>1740</width><height>50</height><label>Kodi $INFO[System.BuildVersionShort]</label></control></controls></window>') % rows
        root = ET.fromstring(page)
        self.assertEqual(len(inview.window(root)), 10)      # seven lines and the last one cut, the text, the version
        once = sysinfo.widen(page)
        self.assertEqual(inview.window(ET.fromstring(once)), [])
        self.assertEqual(sysinfo.widen(once), once)


if __name__ == '__main__':
    unittest.main()
