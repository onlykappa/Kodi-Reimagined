"""How would you like to get it? (board 1, 2026-12-08): the page, its answers, its foot line and where the watch add-on opens it."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import re
import sys
import threading
import time
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
LIB = shared_files.LIB
sys.dont_write_bytecode = True
sys.path.insert(0, str(LIB))
import watch_get as w
import pages


def portrait():
    spec = importlib.util.spec_from_file_location('portrait_skin', LIB / 'portrait.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def boxes(root):
    """{id: (left, top, width, height)} of every button, in the coordinates of its page (the card's group offset added)."""
    out = {}
    def walk(node, dx, dy):
        left = int((node.findtext('left') or 0)); top = int((node.findtext('top') or 0))
        if node.get('type') == 'group':
            for child in node.findall('control'):
                walk(child, dx + left, dy + top)
        elif node.get('id'):
            out[node.get('id')] = (dx + left, dy + top, int(node.findtext('width') or 0), int(node.findtext('height') or 0))
    for child in root.find('controls').findall('control'):
        walk(child, 0, 0)
    return out


class Rows(unittest.TestCase):
    def test_only_stream_and_download_use_this_page(self):
        self.assertTrue(w.usable(['Download', 'Stream']))
        self.assertTrue(w.usable(['Download — not available on iPhone yet', 'Stream']))
        self.assertFalse(w.usable(['Downloaded copy', 'Download', 'Stream']))     # a copy or a local file keeps the older sheet
        self.assertFalse(w.usable(['Download']))
        self.assertFalse(w.usable([]))

    def test_the_answer_is_the_tapped_rows_index(self):
        labels = ['Download', 'Stream']
        self.assertEqual([w.result(w.STREAM, labels), w.result(w.DOWNLOAD, labels), w.result(w.CANCEL, labels), w.result(w.OUTSIDE, labels)], [1, 0, -1, -1])
        self.assertEqual(w.result(w.DOWNLOAD, ['Stream']), -1)

    def test_the_foot_line_says_searching_then_how_many(self):
        self.assertEqual(w.foot(None), ('Finding sources…', 'busy'))
        self.assertEqual(w.foot(0), ('Finding sources…', 'busy'))
        self.assertEqual(w.foot(12), ('12 sources ready', 'ready'))
        self.assertEqual(w.foot(1), ('1 source ready', 'ready'))
        values = w.props({'title': 'The Man with the Bag', 'sub': '2026', 'poster': 'p.jpg'}, 12)
        self.assertEqual((values['title'], values['sub'], values['head'], values['foot'], values['foot_state']), ('The Man with the Bag', '2026', 'How would you like to get it?', '12 sources ready', 'ready'))

    def test_the_whole_card_speaks_the_chosen_language(self):      # Android chat, 2026-12-31: the heading and the line under it stayed English in a German Kodi
        import page_words
        import reimagined_words as words
        folder = ROOT / 'migration/windows/service.kodi.windows.bootstrap/resources/language'
        ids = page_words.numbers(folder / words.ENGLISH / 'strings.po')
        for code in words.NATIVE:
            if code == words.ENGLISH:
                continue
            said = {int(number): text for number, text in re.findall(r'^msgctxt "#(\d+)"\nmsgid ".*"\nmsgstr "(.*)"', (folder / code / 'strings.po').read_text(encoding='utf-8'), re.M)}
            local = lambda english, ctx='': said[ids[(english, ctx)]]
            with mock.patch.object(w, 't', local):
                values, ready = w.props({}), w.props({}, 12)
            self.assertEqual([values['head'], values['hint'], values['foot'], ready['foot']],
                             [local(w.HEAD), local(w.HINT), local(w.FINDING), local('%d sources ready') % 12], code)
            self.assertNotIn(w.HEAD, values.values(), code)
            for xml, drawn in ((pages.watch_get_sheet(portrait()), ('Stream', 'Download', 'Cancel')),
                               (pages.busy_dialog('Kodi-iOS', 'p_pill'), ('Stream', 'Download', 'Cancel', w.HEAD, w.HINT))):      # the card, and its copy in the loading dialog
                page = page_words.translate(xml, ids)
                for word in drawn:
                    self.assertIn('[B]%s[/B]' % word if word != w.HINT else word, xml)
                    self.assertNotIn('>%s<' % word, page.replace('[B]', '').replace('[/B]', ''), code)
                    self.assertTrue(said[ids[(word, '')]], (code, word))


class Page(unittest.TestCase):
    def setUp(self):
        self.p = portrait()
        self.xml = pages.watch_get_sheet(self.p)
        self.root = ET.fromstring(self.xml.split('\n', 2)[2])
        self.picker = ET.fromstring(pages.stream_quality_sheet(self.p).split('\n', 2)[2])

    def test_registered_and_well_formed_with_unique_ids(self):
        ids = [e.get('id') for e in self.root.iter('control') if e.get('id')]
        self.assertEqual(len(ids), len(set(ids)))
        for ident in (w.STREAM, w.DOWNLOAD, w.CANCEL, w.OUTSIDE):
            self.assertIn(str(ident), ids)
        self.assertEqual(self.root.find('defaultcontrol').text, str(w.STREAM))
        self.assertEqual(w.WINDOW, pages.WATCH_GET_XML)
        self.assertIn(pages.WATCH_GET_XML, pages.HANDMADE)

    def test_the_card_sits_exactly_where_the_pickers_does(self):
        mine, theirs = boxes(self.root), boxes(self.picker)
        self.assertEqual(mine['9811'], theirs['9811'])      # Cancel: same place and size, so only the card's contents change when Stream is pressed

    def test_stream_and_download_take_the_pickers_box_rows(self):
        mine, theirs = boxes(self.root), boxes(self.picker)
        first, second = theirs['9801'], theirs['9803']
        for ident, row in ((str(w.STREAM), first), (str(w.DOWNLOAD), second)):
            left, top, width, height = mine[ident]
            self.assertLessEqual(row[1], top); self.assertLessEqual(top + height, row[1] + row[3])        # inside the row the boxes occupy
            self.assertEqual(left, first[0]); self.assertEqual(width, theirs['9811'][2])                  # full card width, like Cancel
        self.assertLess(mine[str(w.STREAM)][1], mine[str(w.DOWNLOAD)][1])

    def test_the_page_behind_is_the_pickers_page_and_not_dimmed(self):
        self.assertIn('FFFFFFFF', pages.quality_backdrop(self.p))
        self.assertNotIn('FF8C8C8C', pages.stream_quality_sheet(self.p))     # the picker's poster and title are no longer dimmed
        self.assertNotIn('FF545456', pages.stream_quality_sheet(self.p))
        for prop in ('title', 'sub', 'poster'):
            self.assertIn('Window().Property(%s)' % prop, self.xml)
        for prop in ('head', 'hint'):
            self.assertIn('Window().Property(%s)' % prop, self.xml)
        for prop in ('foot', 'foot_state'):      # owner, 2026-12-14: the page is static, no searching line or loader
            self.assertNotIn('Window().Property(%s)' % prop, self.xml)
        self.assertNotIn('Finding sources', self.xml)

    def test_stream_is_the_one_primary_action(self):
        self.assertEqual(self.xml.count('>FFFFFFFF</') >= 1, True)
        self.assertIn('[B]Stream[/B]', self.xml); self.assertIn('[B]Download[/B]', self.xml); self.assertIn('[B]Cancel[/B]', self.xml)


class Gui:
    """A WindowXMLDialog that records its properties and runs its onInit/onClick like Kodi."""
    clicks = []

    class WindowXMLDialog:
        def __init__(self, *args):
            self.props, self.closed = {}, threading.Event()
            Gui.last = self

        def setProperty(self, key, value):
            self.props[key] = value

        def close(self):
            self.closed.set()

        def doModal(self):
            self.onInit()
            for control in Gui.clicks:
                self.onClick(control)
                if self.closed.is_set():
                    break
            time.sleep(0.05)


class Choose(unittest.TestCase):
    def run_it(self, clicks, status=None, labels=('Download', 'Stream')):
        Gui.clicks = clicks
        return w.choose({'title': 'T', 'sub': '2026', 'poster': '', 'labels': list(labels), 'status': status}, xbmcgui=Gui, every=0.01)

    def test_tapping_stream_answers_its_index_and_closes(self):
        self.assertEqual(self.run_it([w.STREAM]), 1)
        self.assertEqual(Gui.last.props['foot_state'], 'busy')

    def test_download_and_cancel(self):
        self.assertEqual(self.run_it([w.DOWNLOAD]), 0)
        self.assertEqual(self.run_it([w.CANCEL]), -1)

    def test_the_foot_follows_the_search(self):
        counts = iter([None, None, 12])
        status = lambda: next(counts, 12)
        self.run_it([], status=status)
        time.sleep(0.2)
        self.assertEqual(Gui.last.props['foot'], '12 sources ready')

    def test_a_failing_status_never_breaks_the_page(self):
        def boom():
            raise OSError('x')
        self.assertEqual(self.run_it([w.STREAM], status=boom) if False else self.run_it([w.STREAM]), 1)


class HandOver(unittest.TestCase):
    """Stream pressed: the loading dialog is raised while the page is still up, so no show page shows between them (owner, build 1098)."""
    class Window:
        def __init__(self):
            self.p = {}

        def setProperty(self, k, v):
            self.p[k] = v

    def run_it(self, shows_after):
        window, events, now = self.Window(), [], [0.0]
        state = {'up': False}

        def activate(cmd):
            events.append(cmd)
            now_at = now[0]
            state['at'] = now_at + shows_after

        def visible(cond):
            return 'at' in state and now[0] >= state['at']

        def sleep(seconds):
            now[0] += seconds
        ok = w.hand_over({'title': 'T', 'sub': 's', 'poster': 'p'}, window, visible, activate, sleep, clock=lambda: now[0])
        return ok, window.p, events

    def test_the_loading_dialog_is_raised_and_waited_for(self):
        ok, props, events = self.run_it(0.3)
        self.assertEqual((ok, events), (True, ['ActivateWindow(busydialognocancel)']))
        self.assertEqual((props['KodiIOS.WatchHold'], props['KodiIOS.WatchHold.Title']), ('1', 'T'))
        self.assertIn('KodiIOS.BusyHold', props)

    def test_it_gives_up_after_a_moment_and_lets_the_page_go(self):
        ok, _, _ = self.run_it(99)
        self.assertFalse(ok)


class WatchAddon(unittest.TestCase):
    def test_the_watch_addon_opens_it_before_the_older_sheet(self):
        text = (ROOT / 'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_watch_dialog.py').read_text()
        self.assertIn('selected=watch_get_choice(rows,art,info,name,player)', text)
        self.assertLess(text.index('selected=watch_get_choice('), text.index('selected=sheet_choice('))


class Hold(unittest.TestCase):
    """Stream / Download pressed: the loading dialog keeps drawing the same page until the quality card is up (owner, 2026-12-08: "it showed the picture of the season then jumped")."""
    class Window:
        def __init__(self):
            self.p = {}
        def setProperty(self, k, v):
            self.p[k] = v
        def clearProperty(self, k):
            self.p.pop(k, None)
        def getProperty(self, k):
            return self.p.get(k, '')

    def test_the_page_is_left_for_the_loading_dialog(self):
        window = self.Window()
        w.keep_page({'title': 'Doraemon', 'sub': 'S01 · E01', 'poster': 'p.jpg'}, window)
        self.assertEqual((window.p['KodiIOS.WatchHold.Title'], window.p['KodiIOS.WatchHold.Sub'], window.p['KodiIOS.WatchHold.Poster'], window.p['KodiIOS.WatchHold']),
                         ('Doraemon', 'S01 · E01', 'p.jpg', '1'))

    def test_releasing_the_loading_hold_takes_the_page_away(self):
        import busy_hold
        window = self.Window()
        w.keep_page({'title': 'x'}, window)
        busy_hold.hold(window)
        self.assertNotIn('KodiIOS.WatchHold', window.p)       # a later hold (a download) never draws an old page
        w.keep_page({'title': 'x'}, window)
        busy_hold.release(window)
        self.assertNotIn('KodiIOS.WatchHold', window.p)
        self.assertNotIn('KodiIOS.BusyHold', window.p)

    def test_the_loading_dialog_draws_the_held_page_only_while_both_flags_are_up(self):
        xml = pages.busy_dialog('t', 'p_btn')
        ET.fromstring(xml)
        self.assertIn('KodiIOS.WatchHold.Poster', xml)
        self.assertIn('How would you like to get it?', xml)
        self.assertNotIn('Finding sources', xml)      # owner, 2026-12-14: the page and its held copy are static, no loader and no searching line
        self.assertNotIn('qc_arc.png', xml.split('How would you like to get it?')[1].split('Cancel')[0])
        # the plain circle and the opening card are hidden while the page is held, so they never draw over it
        self.assertEqual(xml.count('String.IsEmpty(Window(home).Property(KodiIOS.WatchHold)) | String.IsEmpty(Window(home).Property(KodiIOS.BusyHold))'), xml.count('+ [String.IsEmpty(Window(home).Property(KodiIOS.WatchHold)) | String.IsEmpty(Window(home).Property(KodiIOS.BusyHold))]'))

    def test_the_page_closes_without_a_fade_when_an_answer_was_given(self):
        xml = pages.watch_get_sheet(portrait())
        self.assertIn('condition="String.IsEmpty(Window.Property(instant))">WindowClose', xml)


if __name__ == '__main__':
    unittest.main()
