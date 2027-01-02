"""Notifications: every tap area is exactly its part of a row (owner, 2026-11-29: "you have to tap lower than what you want"; the old single
button reached 208 units into the row below), a row's posters and titles (docs/design/notifications-redesign-mockups.html, boards A and B)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.dont_write_bytecode = True
sys.path.insert(0, str(BOOT / 'resources/lib'))
sys.path.insert(0, str(BOOT))
import notifications_skin as ns  # noqa: E402
import notice_help  # noqa: E402
import portrait  # noqa: E402


def tree():
    return ET.fromstring(portrait.notices_page().split('\n', 2)[2])


class Taps(unittest.TestCase):
    def test_no_tap_area_reaches_beyond_its_part(self):
        root = tree()
        checked = 0
        for group in root.iter('control'):
            if group.get('type') != 'group' or group.findtext('height') is None:
                continue
            height = int(group.findtext('height'))
            for c in group.findall("control[@type='button']"):
                ident = int(c.get('id') or 0)
                if ns.TAP_HEAD < ident <= ns.TAP_HEAD + portrait.NOTICE_ROWS or ns.TAP_TEXT < ident <= ns.TAP_TEXT + portrait.NOTICE_ROWS or ns.TAP_END < ident <= ns.TAP_END + portrait.NOTICE_ROWS:
                    top = int(c.findtext('top') or 0)
                    self.assertEqual((top, int(c.findtext('height'))), (0, height), 'tap %d must be exactly its part' % ident)
                    checked += 1
        self.assertGreaterEqual(checked, portrait.NOTICE_ROWS * 3)   # a title part per height form, a text part per form, an end part

    def test_every_row_has_its_three_kinds_of_tap_area(self):
        xml = portrait.notices_page()
        for n in (1, portrait.NOTICE_ROWS):
            for base in (ns.TAP_HEAD, ns.TAP_TEXT, ns.TAP_END):
                self.assertIn('id="%d"' % (base + n), xml)

    def test_fix_has_a_full_size_target_of_its_own(self):
        root = tree()
        fix = [c for c in root.iter('control') if c.get('type') == 'button' and c.get('id') == str(ns.TAP_FIX + 1)]
        self.assertEqual([(c.findtext('top'), c.findtext('height')) for c in fix], [('0', '118')])
        self.assertEqual(ns.FIX_H, 118)

    def test_the_id_ranges_of_a_row_do_not_overlap_other_controls(self):
        rows = portrait.NOTICE_ROWS
        ranges = [set(range(base + 1, base + rows + 1)) for base in (ns.TAP_HEAD, ns.TAP_TEXT, ns.TAP_END, ns.TAP_FIX)]
        for i, a in enumerate(ranges):
            for b in ranges[i + 1:]:
                self.assertFalse(a & b)
        others = {int(c.get('id')) for c in tree().iter('control') if c.get('id') and c.get('type') == 'button'} - set().union(*ranges)
        self.assertFalse(others & set().union(*ranges))

class WayToTryAgain(unittest.TestCase):
    def test_a_failure_from_before_notices_had_a_way_finds_its_download(self):
        jobs = [{'id': 'a', 'status': 'failed', 'title': 'Example: Part Two', 'ended': 1000.0}, {'id': 'b', 'status': 'failed', 'title': 'Example: Part Two', 'ended': 5000.0},
                {'id': 'c', 'status': 'done', 'title': 'Other', 'ended': 5000.0}]
        way = lambda **more: notice_help.download_action(dict({'title': "Couldn't download this", 'text': 'Example: Part Two: Choose another source.', 'time': 5000.4, 'action': ''}, **more), jobs)
        self.assertEqual(way(), 'RunScript(service.kodi.ios.bootstrap,transfers,history,b)')
        self.assertEqual(way(time=1000.2), 'RunScript(service.kodi.ios.bootstrap,transfers,history,a)')
        self.assertEqual([way(time=3000), way(text='Other: made-up'), way(title='Saved to this PC'), way(action='RunScript(x)')], ['', '', '', ''])


class Titles(unittest.TestCase):
    def test_colour_tags_and_capitals_are_cleaned(self):
        self.assertEqual(notice_help.clean_title('[COLOR yellow]THE FURTHER MIS-ADVENTURES OF CLIFF BOOTH (2026)[/COLOR]'), 'The Further Mis-Adventures of Cliff Booth (2026)')
        self.assertEqual(notice_help.clean_title('The Hunger Games: Sunrise on the Reaping (2026)'), 'The Hunger Games: Sunrise on the Reaping (2026)')
        self.assertEqual(notice_help.clean_title('Sign in to Google Drive again'), 'Sign in to Google Drive again')
        self.assertEqual(notice_help.clean_title('[B]Elementum[/B]'), 'Elementum')
        self.assertEqual(notice_help.clean_title(''), '')

    def test_which_notices_get_a_poster(self):
        self.assertEqual(notice_help.poster_name({'kind': 'general', 'title': 'THE FURTHER MIS-ADVENTURES OF CLIFF BOOTH (2026)'}), 'The Further Mis-Adventures of Cliff Booth (2026)')
        self.assertEqual(notice_help.poster_name({'kind': 'problem', 'title': "Couldn't download", 'text': 'Man Of Steel: AllDebrid blocked this sign-in'}), 'Man Of Steel')
        self.assertEqual(notice_help.poster_name({'kind': 'general', 'title': 'Elementum', 'text': 'Not Found'}), '')
        self.assertEqual(notice_help.poster_name({'kind': 'problem', 'title': "Couldn't download this", 'text': 'Breaking Bad \u00b7 S01 E06: Choose another source.'}), '')      # a PC download's failure shows the warning glyph
        self.assertEqual(notice_help.poster_name({'kind': 'update', 'title': 'Build 827 is available'}), '')

    def test_the_list_row_gets_its_poster_and_cleaned_title(self):
        import notifications
        import time
        now = time.time()
        items = [{'kind': 'general', 'title': '[COLOR yellow]THE FURTHER MIS-ADVENTURES OF CLIFF BOOTH (2026)[/COLOR]', 'text': 'Removed 2 duplicate sources from list', 'time': now - 100},
                 {'kind': 'general', 'title': 'Add-ons', 'text': 'Add-on updates available', 'time': now - 200}]
        props, shown = notifications.message_properties(items, 'all', now=now, posters=lambda name: '/art/%s.jpg' % name[:3])
        self.assertEqual(props['msg.1.title'], 'The Further Mis-Adventures of Cliff Booth (2026)')
        self.assertEqual(props['msg.1.poster'], '/art/The.jpg')
        self.assertEqual(props['msg.2.poster'], '')
        self.assertEqual((props['msg.2.icon'], props['msg.2.tint']), ('circle-down.png', '2EBF5AF2'))   # add-on updates are purple
        props, _ = notifications.message_properties(items, 'all', now=now)
        self.assertEqual(props['msg.1.poster'], '')


class Details(unittest.TestCase):
    def props(self, item, records=(), **kw):
        import notifications
        return notifications.detail_properties(item, list(records), profile=None, **kw)[0]

    def test_a_movie_notice_gets_its_poster_and_no_banner(self):
        item = {'kind': 'general', 'title': 'THE FURTHER MIS-ADVENTURES OF CLIFF BOOTH (2026)', 'text': 'Removed 2 duplicate sources from list', 'time': 100}
        p = self.props(item, posters=lambda name: '/art/poster.jpg')
        self.assertEqual((p['title'], p['poster'], p['banner.title']), ('The Further Mis-Adventures of Cliff Booth (2026)', '/art/poster.jpg', ''))
        self.assertIn('2 repeated links were removed', p['happened'])
        self.assertEqual(self.props(item)['poster'], '')

    def test_states_have_a_banner(self):
        waiting = self.props({'kind': 'problem', 'title': "Couldn't download to Google Drive", 'text': 'Man Of Steel: AllDebrid blocked this sign-in', 'time': 100})
        self.assertEqual((waiting['banner.title'], waiting['banner.color']), ('Waiting, not stopped', 'FFFF9F0A'))
        signin = self.props({'kind': 'problem', 'title': 'Sign in to Google Drive again', 'text': 'x', 'time': 100})
        self.assertEqual((signin['banner.title'], signin['banner.icon']), ('Needs you', 'triangle-exclamation.png'))
        done = self.props({'kind': 'drive', 'title': 'Uploaded to Google Drive', 'text': '3 videos in Kodi Downloads', 'time': 100})
        self.assertEqual(done['banner.title'], 'Done')

    def test_sign_in_lists_what_waits(self):
        item = {'kind': 'problem', 'title': 'Sign in to Google Drive again', 'text': 'x', 'time': 100}
        p = self.props(item, waiting=lambda: [('Man Of Steel', 'Copy to Google Drive'), ('Dune: Part Two', 'Copy to Google Drive')], posters=lambda name: '/art/%s.jpg' % name[:3])
        self.assertEqual((p['list.title'], p['list.0.title'], p['list.1.title'], p['list.2.title']), ('WAITING FOR IT \u00b7 2', 'Man Of Steel', 'Dune: Part Two', ''))
        self.assertEqual((p['list.0.pos'], p['list.1.pos']), ('first', 'last'))
        self.assertEqual(p['list.0.poster'], '/art/Man.jpg')

    def test_app_update_names_the_build_and_lists_what_is_new(self):
        item = {'kind': 'update', 'title': 'Kodi-iOS-Customized-Touch-r10 (build 827) is available', 'text': 'Tap to update', 'time': 100, 'installed': 825,
                'notes': ['Sports opens on the first tap', 'Game info under the sources'], 'action': 'RunScript(x)'}
        p = self.props(item)
        self.assertEqual(p['title'], 'Update available: build 827')
        self.assertIn('You have build 825', p['happened'])
        self.assertEqual((p['list.title'], p['list.0.title'], p['fix0.label']), ('WHAT IS NEW', 'Sports opens on the first tap', 'Update now'))

    def test_addon_updates_count_and_elementum_toast(self):
        p = self.props({'kind': 'general', 'title': 'Add-ons', 'text': 'Add-on updates available', 'folded': 6, 'time': 100})
        self.assertEqual((p['title'], p['fix0.action']), ('6 add-on updates', 'addon_updates'))
        t = self.props({'kind': 'general', 'title': 'Elementum', 'text': 'Not Found', 'time': 100})
        self.assertEqual((t['list.title'], t['fix0.action']), ('WHAT YOU CAN TRY', 'problems'))

    def test_the_update_notice_keeps_the_build_and_notes(self):
        import tempfile
        import notices
        import updates
        self.assertEqual(updates.release_notes('## Build 827\n- Sports opens on the first tap\n* **Game info** under the sources\nprose\n- c\n- d\n- e'),
                         ['Sports opens on the first tap', 'Game info under the sources', 'c', 'd'])
        with tempfile.TemporaryDirectory() as profile:
            item = notices.add(profile, 'update', 'Kodi-iOS (build 827) is available', 'Tap to update', 'RunScript(x)', extra={'installed': 825, 'notes': ['a'], 'title': 'ignored'})
            self.assertEqual((item['installed'], item['notes'], item['title']), (825, ['a'], 'Kodi-iOS (build 827) is available'))
            self.assertEqual(notices.load(profile)[0]['installed'], 825)

    def test_only_log_lines_about_the_notice_stay(self):
        import notices
        item = {'kind': 'general', 'title': 'THE FURTHER MIS-ADVENTURES OF CLIFF BOOTH (2026)', 'text': 'Removed 2 duplicate sources from list'}
        records = [{'text': 'Kodi iOS crew: version window check failed (PermissionError)', 'level': 'warning', 'time': 1}, {'text': 'GetDirectory - Error getting special://home/addons', 'level': 'error', 'time': 2},
                   {'text': 'Removed 2 duplicate sources from list', 'level': 'info', 'time': 3}, {'text': 'Searching sources for Cliff Booth', 'level': 'info', 'time': 4}]
        kept = [r['text'] for r in notices.relevant(item, records)]
        self.assertEqual(kept, ['Removed 2 duplicate sources from list', 'Searching sources for Cliff Booth'])
        self.assertEqual(len(notices.relevant({'title': 'Kodi iOS Automatic Setup', 'text': ''}, records)), 4)   # nothing to tell lines apart: keep them

    def test_the_sheet_comes_down_by_what_it_does_not_need(self):
        import notifications
        import notice_page
        full = self.props({'kind': 'problem', 'title': "Couldn't download to Google Drive", 'text': 'Man Of Steel: AllDebrid blocked this sign-in', 'time': 100}, posters=lambda n: '/p.jpg')
        short = self.props({'kind': 'general', 'title': 'Elementum', 'text': 'Not Found', 'time': 100})
        self.assertGreaterEqual(int(short['drop']), int(full['drop']))
        self.assertEqual(int(full['drop']) % notice_page.DROP_STEP, 0)
        self.assertEqual(notifications.sheet_drop({'tl.1.text': 'x', 'banner.title': 'b', 'poster': 'p', 'list.title': 'l', 'list.0.title': 'a', 'list.1.title': 'b', 'list.2.title': 'c', 'list.3.title': 'd',
                                                   'fix0.label': 'a', 'fix1.label': 'b', 'fix2.label': 'c', 'tech.available': 'true'}), '0')   # too long for the sheet: it scrolls
        xml = notice_page.sheet(portrait)
        self.assertIn('Window().Property(drop),30)', xml)


if __name__ == '__main__':
    unittest.main()
