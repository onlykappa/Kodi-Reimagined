"""Saved links and Link history on a phone (boards v1.5/mobile-19 and mobile-21): the two layouts, the phone's own words, and which button does what. Host checks, not proof on a phone."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import tempfile
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.path[:0] = [str(BOOT / 'resources/lib'), str(BOOT)]
import catalogue_service  # noqa: E402
import link_history_page  # noqa: E402
import link_history_phone_page as links  # noqa: E402
import link_history_view  # noqa: E402
import pages  # noqa: E402
import portrait  # noqa: E402
import saved_links_page  # noqa: E402
import saved_links_phone_page as saved  # noqa: E402
import saved_links_view  # noqa: E402

P = types.SimpleNamespace(**vars(portrait))
FILES = dict(links.files(P), **{saved.WINDOW: saved.page(P, pages.foot_card)})
ROOTS = {name: ET.fromstring(xml) for name, xml in FILES.items()}
NOW = 1767100000


def ids(name):
    return {int(c.get('id')) for c in ROOTS[name].iter('control') if c.get('id')}


def state(**more):
    return dict({'unique_links': 9857, 'catalogue_available': True, 'state': 'up-to-date', 'last_successful_save': NOW - 60, 'has_google_drive_account': True, 'save_to_drive': True,
                 'save_automatically': True, 'last_import_at': NOW - 2 * 86400, 'last_import_added': 9857}, **more)


def said(asked=False, sheet=('', '', ''), **more):
    now = state(**more)
    props = saved_links_view.view(now, NOW, asked)
    props.update(zip(saved_links_page.SHEET_KEYS, sheet))
    return saved.words(props, now)


class Layout(unittest.TestCase):
    def test_every_button_the_programs_know_is_on_the_page(self):
        self.assertLessEqual({9001, saved.MAIN, saved.STOP, saved.DEVICE, saved.DRIVE, saved.AUTO, saved.IMPORT, saved.EXPORT, saved.FIRST, saved.SECOND}, ids(saved.WINDOW))
        self.assertLessEqual({9001, links.HOME, links.MAIN, links.STOP, links.VIEW, *links.MENU}, ids(links.WINDOWS['home']))
        self.assertLessEqual({9001, links.LIST, links.BARE, links.MAIN, links.STOP, *links.MENU}, ids(links.WINDOWS['all']))
        self.assertLessEqual({9001, links.PROVIDERS, links.MAIN, links.STOP, *links.MENU[:2]}, ids(links.WINDOWS['link']))

    def test_the_numbers_are_the_programs_own(self):
        for name in ('MAIN', 'DEVICE', 'DRIVE', 'AUTO', 'IMPORT', 'EXPORT'):
            self.assertEqual(getattr(saved, name), getattr(saved_links_page, name), name)
        self.assertEqual((links.HOME, links.LIST, links.PROVIDERS, links.MAIN, links.VIEW, links.MENU),
                         (link_history_page.FIVE, link_history_page.LIST, link_history_page.PROVIDERS, link_history_page.MAIN, link_history_page.VIEW, link_history_page.MENU))

    def test_no_number_twice_and_no_condition_kodi_cannot_read(self):
        for name, root in ROOTS.items():
            found = [c.get('id') for c in root.iter('control') if c.get('id')]
            self.assertEqual(sorted(found), sorted(set(found)), name)
            for bad in ('!(', '!!', '+ </', ' +  + ', '<visible> +'):
                self.assertNotIn(bad, FILES[name], name)

    def test_every_property_asked_for_is_filled(self):
        have = set(saved_links_view.KEYS) | set(saved.CARD_KEYS) | {'card.logo', 'card.red'}
        self.assertLessEqual(set(re.findall(r'Property\(((?:sl|card)\.[a-z0-9.]+)\)', FILES[saved.WINDOW])), have)
        for name in links.WINDOWS.values():
            self.assertLessEqual(set(re.findall(r'Window\(\)\.Property\(([a-z0-9.]+)\)', FILES[name])), set(link_history_view.KEYS) | {'lh.bare'}, name)

    def test_the_pages_are_made_with_the_skin_and_a_new_layout_reaches_a_phone(self):
        for name in FILES:
            self.assertIn(name, pages.HANDMADE)
        source = (BOOT / 'resources/lib/portrait.py').read_text(encoding='utf-8')
        for name in ('links_phone_parts.py', 'saved_links_phone_page.py', 'link_history_phone_page.py'):
            self.assertIn("'%s'" % name, source)

    def test_the_drive_mark_is_the_real_one_on_nothing(self):
        self.assertEqual(saved.textures(P)['drive_mark.png'][:4], b'\x89PNG')

    def test_a_long_file_name_stands_on_two_lines(self):
        self.assertEqual(links.file_lines('Short.mkv'), 'Short.mkv')
        self.assertEqual(links.file_lines('Public.Domain.Film.1920.1080p.BluRay.x264.mkv'), 'Public.Domain.Film.1920.1080p.[CR]BluRay.x264.mkv')
        for name in ('a' * 50, 'A.' * 60, 'one two ' * 20):
            self.assertTrue(all(len(part) <= links.LINE_LETTERS for part in links.file_lines(name).split('[CR]')), name)

    def test_nothing_is_the_iphones_alone(self):
        for name in ('links_phone_parts.py', 'saved_links_phone_page.py', 'link_history_phone_page.py'):
            code = (BOOT / 'resources/lib' / name).read_text(encoding='utf-8')
            for word in ('glassbar', 'ctypes', 'Files app', "'This iPhone"):
                self.assertNotIn(word, code)


class SavedWords(unittest.TestCase):
    def test_saved(self):
        got = said()
        self.assertTrue(got['sl.status'].startswith('Last saved to Drive[CR][B]'))
        self.assertEqual((got['sl.tone'], got['sl.auto.sub'], got['sl.button']), ('green', 'About every 5 minutes while Kodi is open', 'Save now'))
        self.assertEqual(got['sl.drive.sub'], 'Keeps a copy you can share with your other devices.')

    def test_nothing_saved_yet(self):
        got = said(unique_links=0, save_to_drive=False, last_import_at=0)
        self.assertEqual((got['sl.status'], got['sl.button.k'], got['sl.auto.sub'], got['sl.import']), ('Nothing saved yet.', 'off', 'Turn on \u201cThis phone and Google Drive\u201d first.', 'No import yet.'))

    def test_saving(self):
        got = said(state='saving', progress={'done': 40, 'total': 100})
        self.assertEqual((got['sl.status'], got['sl.button.k'], got['sl.bar'], got['sl.auto.sub']), ('Saving to Google Drive\u2026', 'stop', '40', 'Saving now \u00b7 40%'))

    def test_this_phone_only(self):
        got = said(save_to_drive=False)
        self.assertEqual((got['sl.status'], got['sl.button'], got['sl.auto.sub']), ('Saved on this phone only.', '', 'Only for Google Drive. This phone keeps the list as you search.'))

    def test_automatic_off(self):
        self.assertEqual(said(save_automatically=False)['sl.auto.sub'], 'Off. Saved only when you press Save now.')

    def test_google_drive_trouble(self):
        got = said(state='drive-unavailable')
        self.assertEqual((got['sl.status'], got['sl.tone'], got['sl.button']), ('Not saved to Drive', 'amber', 'Try again'))
        self.assertIn('Google Drive did not answer.', got['sl.error'])

    def test_no_account(self):
        got = said(has_google_drive_account=False, save_to_drive=False)
        self.assertEqual((got['sl.account'], got['sl.drive.sub'], got['sl.auto.sub']), ('no', 'No Google Drive account yet.', 'Off. Needs a Google Drive account.'))

    def test_a_list_that_cannot_be_read_is_not_called_saved(self):
        self.assertEqual(said(catalogue_available=False)['sl.tone'], 'amber')
        self.assertNotIn('Saved', said(catalogue_available=False)['sl.status'])

    def test_the_card_at_the_foot(self):
        self.assertEqual(said()['card.n'], '')
        self.assertEqual([said(sheet=('done', 'Import finished', 'x'))[k] for k in ('card.h', 'card.n', 'card.b1', 'card.b2')], ['Import finished', '1', 'OK', ''])
        self.assertEqual([said(sheet=('replace', 'Replace the exported file?', 'x'))[k] for k in ('card.n', 'card.b1', 'card.b2')], ['2', 'Replace', 'Keep it'])


class SavedButtons(unittest.TestCase):
    def test_only_replace_writes_over_the_file(self):
        ask, done = {'sl.sheet': 'replace'}, {'sl.sheet': 'done'}
        self.assertEqual([saved.action(c, ask) for c in (saved.FIRST, saved.SECOND, 9300)], ['right', 'left', 'left'])
        self.assertEqual([saved.action(c, done) for c in (saved.FIRST, 9300)], ['left', 'left'])
        self.assertEqual((saved.safe(ask), saved.safe(done), saved.action(saved.STOP, {}), saved.action(saved.IMPORT, {})), (saved.SECOND, saved.FIRST, 'main', ''))


class Gui(object):
    """Just enough of xbmcgui for one window: properties and lists."""
    made = []

    class ListItem(object):
        def __init__(self):
            self.p = {}

        def setLabel(self, value):
            self.p['label'] = value

        def setLabel2(self, value):
            self.p['label2'] = value

        def setProperty(self, name, value):
            self.p[name] = value

        def getProperty(self, name):
            return self.p.get(name, '')

    class List(object):
        def __init__(self):
            self.items, self.at = [], 0

        def size(self):
            return len(self.items)

        def getSelectedPosition(self):
            return self.at

        def getSelectedItem(self):
            return self.items[self.at] if self.items else None

        def getListItem(self, n):
            return self.items[n]

        def reset(self):
            self.items = []

        def addItems(self, items):
            self.items += items

        def selectItem(self, n):
            self.at = n

    class WindowXMLDialog(object):
        def __init__(self, xml, *rest):
            self.xml, self.props, self.lists, self.focused, self.open = xml, {}, {}, 0, True
            Gui.made.append(self)

        def setProperty(self, name, value):
            self.props[name] = value

        def clearProperty(self, name):
            self.props.pop(name, None)

        def getControl(self, ident):
            return self.lists.setdefault(ident, Gui.List())

        def setFocusId(self, ident):
            self.focused = ident

        def getFocusId(self):
            return self.focused

        def close(self):
            self.open = False

        def doModal(self):
            self.onInit()
            Gui.script(self)


def kodi(script, folder, windows=False):
    """The Kodi modules a page's run() imports; `script` presses the buttons of each window as it opens."""
    Gui.made, Gui.script = [], staticmethod(script)
    ran = []
    xbmc = types.SimpleNamespace(LOGINFO=1, log=lambda *a: None, executebuiltin=lambda text, *a: ran.append(text), Monitor=lambda: types.SimpleNamespace(abortRequested=lambda: False))
    addon = types.SimpleNamespace(Addon=lambda *a: types.SimpleNamespace(getAddonInfo=lambda name: folder))
    vfs = types.SimpleNamespace(translatePath=lambda path: folder, listdir=lambda path: None)
    gui = types.SimpleNamespace(WindowXMLDialog=Gui.WindowXMLDialog, ListItem=Gui.ListItem, Dialog=lambda: types.SimpleNamespace(yesno=lambda *a: True))
    import p2p_switch
    return ran, mock.patch.dict(sys.modules, xbmc=xbmc, xbmcgui=gui, xbmcaddon=addon, xbmcvfs=vfs), mock.patch.object(p2p_switch, 'windows', lambda *a: windows)


class SavedPage(unittest.TestCase):
    def run_page(self, script, windows=False, now=None):
        calls = []
        now = now or state()
        with tempfile.TemporaryDirectory() as folder:
            ran, modules, device = kodi(script, folder, windows)
            data = saved_links_page.links_data
            with modules, device, mock.patch.object(data, 'saved_state', lambda profile: dict(now)), mock.patch.object(data, 'saved_save_now', lambda profile: calls.append('save')), \
                    mock.patch.object(data, 'saved_stop', lambda profile: calls.append('stop')), mock.patch.object(data, 'saved_configure', lambda profile, **c: (calls.append(c), now.update(c))):
                saved_links_page.run()
        return calls, ran, Gui.made[0]

    def test_a_phone_opens_its_own_page_and_windows_keeps_its_own(self):
        self.assertEqual(self.run_page(lambda page: None)[2].xml, saved.WINDOW)
        self.assertEqual(self.run_page(lambda page: None, windows=True)[2].xml, 'IOSWinSavedLinks.xml')

    def test_save_then_stop_with_the_phones_stop_button(self):
        def press(page):
            page.onClick(saved.MAIN)
            self.assertEqual(page.props['sl.button.k'], 'stop')
            page.onClick(saved.STOP)
        self.assertEqual(self.run_page(press)[0], ['save', 'stop'])

    def test_where_and_automatic(self):
        def press(page):
            page.onClick(saved.AUTO)
            page.onClick(saved.DEVICE)
            self.assertEqual(page.props['sl.status'], 'Saved on this phone only.')
        self.assertEqual(self.run_page(press)[0], [{'save_automatically': False}, {'save_to_drive': False}])

    def test_sign_in_opens_the_drive_page(self):
        calls, ran, _ = self.run_page(lambda page: page.onClick(saved.DRIVE), now=state(has_google_drive_account=False, save_to_drive=False))
        self.assertEqual((calls, ran), ([], ['RunScript(service.kodi.ios.bootstrap,drive_accounts_page)']))

    def test_export_over_an_older_file_asks_first(self):
        wrote = []

        def press(page):
            page.logic.ops = types.SimpleNamespace(state=lambda: state(), pick_folder=lambda: 'f', target=lambda folder: 'f/list', exists=lambda path: True,
                                                   export_file=lambda path: wrote.append(path) or {'path': path})
            page.onClick(saved.EXPORT)
            self.assertEqual((page.props['card.b1'], page.focused, wrote), ('Replace', saved.SECOND, []))
            page.onClick(saved.SECOND)
            self.assertEqual((page.props.get('card.n'), wrote), (None, []))
            page.onClick(saved.EXPORT)
            page.onClick(saved.FIRST)
        self.run_page(press)
        self.assertEqual(wrote, ['f/list'])


def row(n, tone='working'):
    return {'title': 'movie:tt%d' % n, 'link': 'h%d' % n, 'name': 'Film.%d.1080p.mkv' % n, 'title_name': 'Film', 'year': 2000, 'quality': '1080p', 'size': 2 << 30, 'state': tone,
            'providers': [{'name': 'one', 'last': NOW, 'times': 1}], 'first': NOW, 'last': NOW}


class History(unittest.TestCase):
    ROWS = [row(n, 'broken' if n % 10 == 0 else 'working') for n in range(1, 121)]

    def run_page(self, script, argument='', windows=False):
        self.checked = []

        def some(profile, offset, count, provider, tone):
            found = [r for r in self.ROWS if tone is None or r['state'] == tone]
            return len(found), found[offset:offset + count]
        data = link_history_page.links_data
        with tempfile.TemporaryDirectory() as folder:
            ran, modules, device = kodi(script, folder, windows)
            fake = dict(history_count=lambda profile, provider, tone: sum(1 for r in self.ROWS if r['state'] == tone), history_rows=some, history_stamp=lambda profile: 1, history_ever=lambda profile: (359, 0),
                        history_one=lambda profile, title, link: next((r for r in self.ROWS if r['link'] == link), None), provider_names=lambda profile: {'one': ('debrid', 'One')},
                        check_links=lambda profile, state, title, link, only: self.checked.append((title, link, only)), history_remove=lambda profile, link: self.checked.append(('gone', link)))
            with modules, device, mock.patch.multiple(data, **fake), mock.patch.object(link_history_page.Ops, 'ago', lambda self, then, now: 'today'):
                link_history_page.run(argument)
        return ran, [page.xml for page in Gui.made]

    def test_a_phone_opens_its_own_pages_and_windows_keeps_its_own(self):
        self.assertEqual(self.run_page(lambda page: None)[1], [links.WINDOWS['home']])
        self.assertEqual(self.run_page(lambda page: None, windows=True)[1], ['IOSWinLinks.xml'])

    def test_the_newest_five_and_the_way_to_all(self):
        def press(page):
            if page.xml == links.WINDOWS['home']:
                shown = page.lists[links.HOME].items
                self.assertEqual([i.p['last'] for i in shown], ['', '', '', '', '1'])
                self.assertIn('One', shown[0].p['label2'])
                page.onClick(links.VIEW)
            else:
                self.assertEqual((page.props['lh.bare'], page.lists[links.BARE].size(), links.LIST in page.lists), ('1', 50, False))
        self.assertEqual(self.run_page(press)[1], [links.WINDOWS['home'], links.WINDOWS['all']])

    def test_broken_only_shows_the_card_and_its_list(self):
        def press(page):
            self.assertEqual((page.props['lh.bare'], page.props['lh.sel'], page.lists[links.LIST].size()), ('', 'r', 12))
            page.onClick(links.MENU[0])
            self.assertEqual((page.props['lh.bare'], page.lists[links.BARE].size()), ('1', 50))
        self.run_page(press, 'all:r')

    def test_one_providers_links_keep_the_card(self):
        self.run_page(lambda page: self.assertEqual((page.props['lh.bare'], page.lists[links.LIST].size()), ('', 50)), 'links:debrid:one')

    def test_the_long_list_reads_on_and_does_not_redraw_for_every_row(self):
        def press(page):
            painted = []
            page.logic.paint = lambda props, items: painted.append(len(items))
            for at in range(0, 29):
                page.logic.moved(at)
            self.assertEqual(painted, [])
            page.logic.moved(40)
            self.assertEqual(painted, [100])
        self.run_page(press, 'all')

    def test_a_row_opens_its_link_and_that_page_checks_or_removes_it(self):
        def press(page):
            if page.xml == links.WINDOWS['all']:
                page.onClick(links.BARE)
            else:
                self.assertEqual(page.props['lh.film'], 'Film (2000)')
                page.onClick(links.MAIN)
                page.onClick(links.MENU[1])
        self.assertEqual(self.run_page(press, 'all')[1], [links.WINDOWS['all'], links.WINDOWS['link']])
        self.assertEqual(self.checked, [('movie:tt1', 'h1', None), ('gone', 'h1')])


class Saving(unittest.TestCase):
    def test_a_phone_runs_the_drive_save_and_nothing_else(self):
        with tempfile.TemporaryDirectory() as folder:
            service, ran, waits = catalogue_service.Service(folder), [], iter([False, False, False, True])
            service.sync.step = lambda: ran.append('save') or 0
            service.direct.step = service.discovery.step = lambda: ran.append('other') or 0
            clock = iter(range(0, 10000, 5))
            import ticker
            real = ticker.Ticker
            with mock.patch.object(ticker, 'Ticker', lambda wait, log=None: real(wait, clock=lambda: next(clock), log=log)):
                service.run_saving(lambda seconds: next(waits))
        self.assertEqual(set(ran), {'save'})

    def test_the_phones_service_starts_it_and_windows_does_not_twice(self):
        code = (BOOT / 'service.py').read_text(encoding='utf-8')
        self.assertRegex(code, r"if os\.name!='nt':[^\n]*\n  try:\n   import catalogue_service")


if __name__ == '__main__':
    unittest.main()
