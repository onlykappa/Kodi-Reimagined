"""Add-on notifications on Windows (approved board addon-windows-04-notifications): the card and the watcher that keeps every message. Host checks, not Kodi."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'migration/bundled-bootstrap/resources/lib'
BOOT = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
sys.path[:0] = [str(LIB), str(ROOT / 'migration/windows/ui'), str(BOOT)]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


toasts = load('v13b_toasts', ROOT / 'migration/windows/ui/toasts.py')
watch = load('v13b_toast_watch', BOOT / 'toast_watch.py')
WARNING = 'DefaultIconWarning.png'
VIDEO = ('Window.IsActive(fullscreenvideo)', 'Player.HasVideo')
OSD = VIDEO + ('Window.IsVisible(videoosd)',)


def true(cond, icon='', head='', text='', on=()):
    """Kodi's condition for one message ('!' binds one term, '+' and, '|' or)."""
    info = {'400': icon, '401': head, '402': text}

    def atom(m):
        a = m.group(0)
        got = re.match(r'String\.(\w+)\(Control\.GetLabel\((\d+)\)(?:,(.*))?\)$', a)
        if not got:
            return ' %s ' % (a in on)
        value, word = info[got.group(2)].lower(), (got.group(3) or '').lower()
        return ' %s ' % {'Contains': word in value, 'StartsWith': value.startswith(word), 'IsEmpty': not value, 'IsEqual': False}[got.group(1)]
    text_ = re.sub(r'Container\(\d+\)\.HasNext|[A-Z]\w*\.\w+\((?:[^()]|\([^()]*\))*\)(?:\.\w+)*|[A-Z]\w*\.[A-Z]\w*', atom, cond)
    return bool(eval(text_.replace('!', ' not ').replace('+', ' and ').replace('|', ' or ').replace('[', '(').replace(']', ')')))


class Card(unittest.TestCase):
    def setUp(self):
        self.root = ET.fromstring(toasts.window().split('\n', 2)[2])
        self.group = self.root.find('controls').find('control')
        self.shown = self.group.findtext('visible')

    def shows(self, *message, on=()):
        return true(self.shown, *message, on=on)

    def test_over_a_video_only_problems_and_games(self):
        self.assertTrue(self.shows('x/icon.png', 'DailyMotion.com', 'Added to Watch later'))
        self.assertFalse(self.shows('x/icon.png', 'DailyMotion.com', 'Added to Watch later', on=VIDEO))
        self.assertTrue(self.shows(WARNING, 'Google Drive', 'Could not sign in', on=VIDEO))
        self.assertTrue(self.shows('DefaultIconError.png', 'Google Drive', 'Could not sign in', on=OSD))
        for words in ('A source is ready. Tap to play.', 'Starts in 14 minutes.'):      # sports_reminders.due
            self.assertTrue(self.shows('DefaultIconInfo.png', 'Lakers vs Celtics', words, on=VIDEO))
        self.assertFalse(self.shows('DefaultIconInfo.png', 'Game of Thrones', 'Season 9 Episode 1 is out now.', on=VIDEO))
        self.assertFalse(self.shows('http://x/flags/us.png', 'TV', 'Channel list ready', on=VIDEO))    # a picture of a flag is not a game

    def test_housekeeping_stays_away_but_elementums_problems_show(self):
        self.assertFalse(self.shows('x.png', 'Elementum', 'Elementum daemon has started'))
        self.assertFalse(self.shows('x.png', 'Magneto Module', 'Error cleaning Settings.xml'))
        self.assertTrue(self.shows(WARNING, 'Elementum', 'The download engine did not answer'))

    def test_the_card_goes_under_the_round_buttons_and_a_long_one_waits(self):
        slide = next(a for a in self.group.findall('animation') if a.text == 'Conditional')
        dx, dy = (int(v) for v in slide.get('end').split(','))
        left, top = int(self.group.findtext('left')) + dx, int(self.group.findtext('top')) + dy
        self.assertEqual((left + toasts.CARD_W, top), (1920 - 90, 268))                   # board .stack.pl
        self.assertIn('Window.IsVisible(videoosd)', slide.get('condition'))
        two_lines = toasts.HEAD_Y + toasts.HEAD_MIN + toasts.GAP + 2 * 30 + toasts.CAP
        self.assertLessEqual(top + two_lines, toasts.MIDDLE)                              # what may show there stays clear of forward 10
        long_one = OSD + ('Container(%d).HasNext' % toasts.PROBE_TEXT_2,)
        self.assertFalse(self.shows(WARNING, 'A', 'b', on=long_one))
        self.assertTrue(self.shows(WARNING, 'A', 'b', on=tuple(c for c in long_one if 'videoosd' not in c)))
        held = self.root.find(".//control[@id='%d']/visible" % toasts.HELD).text
        self.assertTrue(true(held, WARNING, 'A', 'b', long_one))
        self.assertFalse(true(held, 'x.png', 'A', 'b', long_one))                         # an ordinary one is only kept on the page

    def test_exactly_one_kind_each(self):
        for message, want in (((WARNING, 'A', 'A source is ready'), 'NEEDS YOU'), (('special://skin/extras/icons/circle-down.png', 'A', ''), 'DOWNLOAD'),
                              (('DefaultIconInfo.png', 'A v B', 'A source is ready.'), 'KODI REIMAGINED'), (('x/icon.png', 'A', 'b'), 'ADD-ON'),
                              (('DefaultIconInfo.png', 'Library', 'b'), 'KODI REIMAGINED'), (('', 'Library', 'b'), 'KODI REIMAGINED')):
            names = [c.findtext('label') for c in self.group.findall('control') if c.get('type') == 'label' and c.findtext('label') != 'now' and
                     true(c.findtext('visible'), *message)]
            self.assertEqual(names, [want], message)

    def test_nothing_can_take_the_focus(self):
        self.assertFalse({c.get('type') for c in self.root.iter('control')} - {'group', 'grouplist', 'image', 'label', 'textbox'})
        self.assertIsNone(self.root.find('defaultcontrol'))

    def test_the_growing_background_follows_the_words(self):
        back, front = self.group.findall("control[@type='grouplist']")
        self.assertEqual([b.attrib for b in back.iter('height') if b.text == 'auto'], [b.attrib for b in front.iter('height') if b.text == 'auto'])
        self.assertEqual(toasts.HEAD_Y + toasts.HEAD_MIN + toasts.GAP + toasts.TEXT_MIN + toasts.CAP, toasts.CARD_H)
        self.assertLessEqual(toasts.CARD_Y + toasts.HEAD_Y + toasts.HEAD_MAX + toasts.GAP + toasts.TEXT_MAX + toasts.CAP, 1080)

    def test_the_watcher_reads_the_boxes_the_window_has(self):
        for name in ('TAP_ICON', 'TAP_HEAD', 'TAP_TEXT', 'HELD', 'DRAWN'):
            self.assertEqual(getattr(watch, name), getattr(toasts, name))
            self.assertIn(self.root.find(".//control[@id='%d']" % getattr(watch, name)), list(self.root.find('controls')))      # not inside the card, which may be hidden
        self.assertIn(watch.FOR, toasts.LOGO_FOR)
        self.assertIn(watch.LOGO, toasts.LOGO)

    def test_install_draws_its_pictures(self):
        with tempfile.TemporaryDirectory() as skin:
            (Path(skin) / '1080i').mkdir()
            (Path(skin) / '1080i/DialogNotification.xml').write_text('<window/>', encoding='utf-8')
            self.assertEqual(toasts.install(skin), ['DialogNotification.xml'])
            for name in toasts.TEXTURES:
                self.assertTrue((Path(skin) / 'extras/portrait' / name).is_file())


class Private(unittest.TestCase):
    def test_codes_keys_and_addresses_are_not_kept(self):
        for title, text, secret in (
                ('Trakt', 'Enter code AB12CD34 at trakt.tv/activate', 'AB12CD34'), ('Your PIN: 4821', '', '4821'), ('Pair', 'Go to the site and enter KXWPQRTZ', 'KXWPQRTZ'),
                ('Debrid', 'Sign in with 93-AF-20', '93-AF-20'), ('Playlist', 'Loaded http://host.example/get.php?x=1', 'host.example'),
                ('Server', 'Cannot reach 192.168.1.20:8080', '192.168'), ('Mail', 'Signed in as someone@example.com', 'someone'), ('Files', 'Saved to C:\\Users\\Name\\x.mkv', 'Name'),
                ('Box', 'Lost box.lan:9000', 'box.lan'), ('Info', 'Using 0123456789abcdef0123456789abcdef', '0123456789abcdef'), ('Dns', 'home.example.net is down', 'home.example')):
            self.assertNotIn(secret, ' '.join(watch.clean(title, text)), text)

    def test_ordinary_words_stay(self):
        for title, text in (('DailyMotion.com', 'Added to Watch later'), ('Google Drive', 'Could not sign in'), ('Lakers vs Celtics', 'Starts in 14 minutes.'),
                            ('Elementum', 'Sign in needed for 1080p'), ('Show S02E05', '3 sources found, 2160p')):
            self.assertEqual(watch.clean(title, text), (title, text))
        self.assertEqual(watch.clean('[B]A[/B]', '[COLOR red]b[/COLOR][CR]c'), ('A', 'b c'))


class Keeping(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.notices = watch.quiet_notices(str(LIB))

    def keep(self, icon, title, text, now=1000.0):
        return watch.keep(self.notices, self.folder.name, icon, title, text, now)

    def items(self):
        return self.notices.load(self.folder.name)

    def test_kept_once_and_never_shown_again(self):
        import notices
        with patch.object(notices, 'toast') as shared:
            self.assertTrue(self.keep(WARNING, 'Google Drive', 'Could not sign in'))
            self.assertFalse(self.keep(WARNING, 'Google Drive', 'Could not sign in', 1200.0))
            shared.assert_not_called()
        self.assertFalse(self.notices.toast('problem', 'x'))
        self.assertIsNot(self.notices, notices)
        self.assertEqual([(i['kind'], i['title']) for i in self.items()], [('problem', 'Google Drive')])

    def test_the_apps_own_message_is_not_kept_twice(self):
        long_text = 'word ' * 60
        self.notices.add(self.folder.name, 'download', 'Saved to this PC', long_text, now=995.0)
        self.assertFalse(self.keep('special://skin/extras/icons/circle-down.png', 'Saved to this PC', long_text[:200]))     # notices.toast cuts it
        self.assertEqual(len(self.items()), 1)

    def test_a_counting_message_is_one_row(self):
        for n in range(5):
            self.keep('x.png', 'Downloader', 'Film %d%%' % (n * 10), 1000.0 + n)
        self.assertEqual([i['text'] for i in self.items()], ['Film 40%'])

    def test_housekeeping_is_not_news(self):
        self.assertFalse(self.keep('', 'Elementum', 'Elementum daemon has started'))
        self.assertFalse(self.keep('', 'Add-ons', 'Add-on updates available'))
        self.assertTrue(self.keep('', 'Elementum', 'Search finished'))

    def test_no_log_lines_next_to_a_code(self):
        self.keep('', 'Trakt', 'Enter code AB12CD34')
        self.assertIs(self.items()[0]['log'], False)


class Looking(unittest.TestCase):
    def setUp(self):
        self.recorded, self.shown = [], []
        self.w = watch.Watch(lambda *m: self.recorded.append(m[1]), lambda *m: self.shown.append(m[1]), lambda *m: None)

    def look(self, title, now, controls=False, held=False, drawn=True):
        self.w.look({'icon': 'i', 'title': title, 'text': 't', 'held': held, 'drawn': drawn} if title else None, controls, now)

    def test_every_message_that_was_replaced_is_recorded(self):
        for n, title in enumerate(('A', 'A', 'B', 'C', None, 'A')):
            self.look(title, n)
        self.assertEqual(self.recorded, ['A', 'B', 'C', 'A'])
        self.assertEqual(self.shown, [])

    def test_a_long_one_waits_for_the_controls_and_is_shown_once(self):
        self.look('A', 1, controls=True, held=True, drawn=False)
        self.look(None, 2, controls=True)
        self.assertEqual(self.shown, [])
        self.look(None, 3)
        self.look('A', 4)
        self.look(None, 5)
        self.assertEqual((self.shown, self.recorded), (['A'], ['A']))

    def test_a_newer_message_takes_its_place_and_an_old_one_is_let_go(self):
        self.look('A', 1, controls=True, held=True, drawn=False)
        self.look('B', 2, controls=True)
        self.look(None, 3)
        self.look('C', 4, controls=True, held=True, drawn=False)
        self.look(None, 5, controls=True)
        self.look(None, 5 + watch.AGAIN + 1)
        self.assertEqual(self.shown, [])

    def test_drawn_after_all_is_not_repeated(self):
        self.look('A', 1, controls=True, held=True, drawn=False)
        self.look('A', 2)
        self.look(None, 3)
        self.assertEqual(self.shown, [])


class Running(unittest.TestCase):
    def test_a_message_goes_from_the_window_to_the_page(self):
        words = {410: 'DefaultIconInfo.png', 411: 'Example add-on', 412: 'Added to Watch later'}
        props, logs = {}, []

        class Control:
            def __init__(self, ident): self.ident = ident
            def getText(self): return words[self.ident]
            def isVisible(self): return self.ident == watch.DRAWN

        class Window:
            def __init__(self, ident): pass
            def getControl(self, ident): return Control(ident)
            def setProperty(self, key, value): props[key] = value
            def clearProperty(self, key): props.pop(key, None)

        class Monitor:
            left = 3
            def waitForAbort(self, seconds):
                self.left -= 1
                return self.left < 0
        gui = type('gui', (), {'Window': Window})
        kodi = type('kodi', (), {'getCondVisibility': staticmethod(lambda c: c == watch.UP),
                                 'executeJSONRPC': staticmethod(lambda q: '{"result":{"addons":[{"name":"Example add-on","thumbnail":"image://logo/"}]}}')})
        with tempfile.TemporaryDirectory() as profile:
            watch.run(kodi, gui, Monitor(), profile, str(LIB), logs.append)
            self.assertEqual([(i['title'], i['text']) for i in watch.quiet_notices(str(LIB)).load(profile)], [('Example add-on', 'Added to Watch later')])
        self.assertEqual(props, {watch.FOR: 'Example add-on', watch.LOGO: 'image://logo/'})
        self.assertEqual(logs, [])


if __name__ == '__main__':
    unittest.main()
