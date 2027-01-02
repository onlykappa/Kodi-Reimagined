"""The first-open sign-in flow (board docs/design/first-run-signin-mockups.html, owner-approved 2026-12-22): Welcome, Set up Kodi, the Debrid picker and You're all set, phone and PC."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import re
import sys
import tempfile
import threading
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(shared_files.BOOT), str(shared_files.LIB)]
import firstrun
import onboarding
import onboarding_page as page
import onboarding_state as state
import portrait

spec = importlib.util.spec_from_file_location('windows_onboarding_test', ROOT/'migration/windows/ui/onboarding.py')
wo = importlib.util.module_from_spec(spec);spec.loader.exec_module(wo)
import reimagined_wordsui as wordsui
wordsui.read_in_english(wo, 'page', 'welcome', 'picker', 'watch_history', 'allset')       # the PC's pages are read in English here; test_words.py reads them in every language

SERVICES = 'AllDebrid, TorBox, Real-Debrid, Premiumize'
PHONE_STATES = {'alldebrid': 'done', 'drive': 'done', 'trakt': 'done', 'notify': 'todo'}


def font_sizes():
    text = (ROOT/'migration/windows/ui/home.py').read_text(encoding='utf-8')
    sizes = {name: int(size) for name, size in re.findall(r"\('(wd_[a-z_]+)', '[A-Za-z-]+\.ttf', (\d+)\)", text)}
    sizes.update({name: size for name, _file, size in portrait.FONTS if name.startswith('p_')})
    return sizes


def plain(text):
    return re.sub(r'\[/?B\]', '', text or '')


def labels(xml):
    return [c for c in ET.fromstring(xml).iter('control') if c.get('type') == 'label']


class Rules(unittest.TestCase):
    def test_steps_and_groups_follow_the_board(self):
        self.assertEqual([t for t, _ in firstrun.PHONE_GROUPS], ['STREAMING', 'LIBRARY', 'WATCH HISTORY', 'MORE'])
        self.assertEqual([t for t, _ in firstrun.WINDOWS_GROUPS], ['STREAMING', 'LIBRARY & DOWNLOADS', 'WATCH HISTORY', 'MORE'])
        self.assertEqual(firstrun.keys(False), ('alldebrid', 'download', 'trakt', 'notify'))   # 1.5: Where downloads are stored took Google Drive's row (Sir, 2026-12-28)
        self.assertEqual(firstrun.keys(True), ('alldebrid', 'drive', 'download', 'trakt', 'home', 'subtitles', 'notify'))
        self.assertEqual((len(firstrun.COUNTED_PHONE), len(firstrun.COUNTED_WINDOWS)), (4, 4))      # "x of 4 done" on both

    def test_debrid_services_line_is_exact_on_the_pc_and_the_phone_follows_the_board(self):
        self.assertEqual(firstrun.row_text('alldebrid', True), ('Debrid services', SERVICES, 'Choose \u203a'))
        self.assertEqual(firstrun.row_text('alldebrid', False)[1], 'Pick one of four')

    def test_progress_and_the_white_button(self):
        for windows in (False, True):
            self.assertEqual(firstrun.progress_line({}, windows), '0 of 4 done')
            self.assertEqual(firstrun.primary({}, windows), 'Skip for now')
            self.assertEqual(firstrun.later({}, windows), "I'll do this later")
            states = {'alldebrid': 'done', 'drive' if windows else 'download': 'done', 'trakt': 'done'}
            self.assertEqual(firstrun.progress_line(states, windows), '3 of 4 done')
            self.assertEqual(firstrun.primary(states, windows), 'Continue')
            self.assertEqual(firstrun.later(states, windows), 'Skip the rest')
        self.assertEqual(firstrun.progress({'alldebrid': 'subscribe', 'drive': 'attention'}, False)[0], 0)      # signed in but not usable is not done
        self.assertEqual(firstrun.progress({'home': 'done', 'notify': 'done'}, True)[0], 1)                      # on the PC Notifications is optional and not counted

    def test_a_finished_row_names_the_account(self):
        names = firstrun.names({'alldebrid': 'done', 'drive': 'done', 'trakt': 'done'}, False, 'Real-Debrid', 'Trakt')
        self.assertEqual(names, {'alldebrid': 'Real-Debrid in use', 'trakt': 'Trakt'})      # the phone's Google Drive row is now the download place\n        self.assertEqual(firstrun.primary({'download': 'done'}, False), 'Skip for now')   # This iPhone alone is not something the person set up
        self.assertEqual(firstrun.names({'alldebrid': 'done'}, True, 'Real-Debrid', '')['alldebrid'], 'Real-Debrid')
        self.assertEqual(firstrun.names({'trakt': 'done'}, True, '', '')['trakt'], 'Signed in')
        self.assertEqual(firstrun.debrid_name({'torbox': True, 'realdebrid': True}, 'realdebrid'), 'Real-Debrid')
        self.assertEqual(firstrun.debrid_key({'torbox': True}, 'off'), 'torbox')
        self.assertEqual(firstrun.watch_name(True, True), 'Trakt and Simkl')

    def test_the_summary_lists_only_what_is_set_up(self):
        rows = firstrun.summary_rows({'alldebrid': 'done', 'drive': 'done', 'trakt': 'done'}, False, 'realdebrid', 'Real-Debrid', 'trakt', 'Trakt', 'drive')
        self.assertEqual([(r['name'], r['sub'], r['status']) for r in rows],
                         [('Real-Debrid', 'Streams and downloads', 'In use'), ('Google Drive', 'Downloads go here', 'Signed in'), ('Trakt', 'Watch history', 'Signed in')])
        self.assertEqual(firstrun.summary_rows({'alldebrid': 'todo', 'drive': 'refused'}, False), [])      # skipped steps are not listed; they wait in Finish setting up
        pc = firstrun.summary_rows({'drive': 'done'}, True, place='pc')
        self.assertEqual([r['name'] for r in pc], ['Google Drive', 'This PC'])
        props = firstrun.summary_properties(rows)
        self.assertEqual((props['count'], props['sum.1.name'], props['sum.4.name'], props['sum.2.logo']), ('3', 'Real-Debrid', '', 'brand_drive.png'))
        self.assertEqual(props['sum.1.icon'], 'bolt.png')      # a service without a logo file: a neutral tile with its glyph
        self.assertEqual(props['sum.1.tint'], firstrun.NEUTRAL)

    def test_the_picker_has_the_four_services_and_marks_the_one_in_use(self):
        rows = firstrun.picker_rows({}, True)
        self.assertEqual([(r['name'], r['sub'], r['action']) for r in rows],
                         [('AllDebrid', 'Code sign-in', 'Sign in'), ('TorBox', 'Code sign-in', 'Sign in'), ('Real-Debrid', 'Code sign-in', 'Sign in'), ('Premiumize', 'API key \u00b7 also adds your cloud', 'Add key')])
        phone = firstrun.picker_rows({}, False)
        self.assertEqual([r['sub'] for r in phone], ['', '', '', 'Also adds your cloud'])
        signed = firstrun.picker_rows({'torbox': True, 'realdebrid': True}, False, 'torbox')
        self.assertEqual([(r['action'], r['done']) for r in signed], [('Sign in', False), ('In use \u2713', True), ('Signed in \u2713', True), ('Add key', False)])
        self.assertEqual(firstrun.NO_SERVICE, 'No service \u00b7 use a P2P VPN')

    def test_logo_files_are_only_used_when_the_app_has_them(self):
        self.assertEqual(firstrun.missing_logos(), [])      # the four services' own logos ship in resources/logos (brand_icons.py)
        import brand_icons
        made = brand_icons.files(lambda *a:b'')
        self.assertIn('extras/portrait/' + firstrun.LOGO['drive'], made)
        for key, logo in firstrun.SERVICE_LOGO.items():
            self.assertTrue(logo is None or 'extras/portrait/' + logo in made, key)
            self.assertTrue(made['extras/portrait/' + logo].startswith(b'\x89PNG'), key)


class Layout(unittest.TestCase):
    def test_every_page_parses_on_phone_and_pc(self):
        for draw in (page.page, page.welcome, page.picker, page.allset):
            ET.fromstring(draw(portrait))
        for name, xml in wo.pages().items():
            ET.fromstring(xml)
        self.assertEqual(sorted(wo.pages()), sorted([firstrun.SETUP, firstrun.WELCOME, firstrun.PICK, firstrun.ALLSET, firstrun.WATCH]))

    def test_phone_files_are_written_for_both_skin_folders_and_owned_by_1080i(self):
        ns = types.SimpleNamespace(**vars(portrait))
        made = page.files(ns)
        for name in (firstrun.SETUP, firstrun.WELCOME, firstrun.PICK, firstrun.ALLSET, page.STORE_WINDOW):
            self.assertIn('portrait/' + name, made);self.assertIn('1080i/' + name, made)
            self.assertIn(name, portrait.OWN_1080I)

    def test_phone_set_up_page_ids_and_properties(self):
        text = page.page(portrait)
        tree = ET.fromstring(text)
        for ident in range(9100, 9104):
            self.assertIsNotNone(tree.find(".//control[@id='%d']" % ident), ident)
        self.assertIsNotNone(tree.find(".//control[@id='9200']"))
        for want in ('done.0', 'name.1', 'sub.0', 'count', 'progress', 'primary'):
            self.assertIn('Property(%s)' % want, text)
        for n in range(1, 5):
            self.assertIn('String.IsEqual(Window.Property(count),%d)' % n, text)      # the bar has one fill for each count
        self.assertIn('Where downloads are stored', text)      # 1.5: this row took Google Drive's place (approved mobile sign-in board)
        store = page.store(portrait)
        ET.fromstring(store)
        for want in ('brand_drive.png', 'brand_premiumize.png', 'This iPhone', 'st.1.tick', 'st.3.sign'):
            self.assertIn(want, store)
        for other in ('brand_trakt.png', 'brand_alldebrid', 'brand_torbox', 'brand_realdebrid', 'brand_premiumize'):
            self.assertNotIn(other, text)      # only Google Drive uses a real logo on this page

    def test_pc_set_up_page_has_every_step_and_the_debrid_line_fits_whole(self):
        xml = wo.pages()[firstrun.SETUP]
        tree = ET.fromstring(xml)
        for ident in list(range(9100, 9107)) + [9200, 9201]:
            self.assertIsNotNone(tree.find(".//control[@id='%d']" % ident), ident)
        sizes = font_sizes()
        line = next(c for c in labels(xml) if c.findtext('label') == SERVICES)
        width, size = int(line.findtext('width')), sizes[line.findtext('font')]
        self.assertLessEqual(len(SERVICES) * size * 0.6, width, 'the Debrid services line would be cut: %d units for %d letters at %d' % (width, len(SERVICES), size))
        self.assertEqual(line.findtext('scroll'), 'false')
        # the line, and the name or action on its right, stay inside the card and clear of each other
        name = next(c for c in labels(xml) if c.findtext('label') == '[B]Debrid services[/B]')
        actions = [c for c in labels(xml) if 'Window.Property(name.0)' in (c.findtext('label') or '')]
        self.assertTrue(actions)
        for action in actions:
            self.assertLess(int(line.findtext('left')) + width, int(action.findtext('left')))
            self.assertLessEqual(int(action.findtext('left')) + int(action.findtext('width')), wo.CARD_L + wo.CARD_W)
        self.assertEqual(int(name.findtext('top')) - 10, int(line.findtext('top')) - 52)      # same row
        # every fixed label fits its box (the conservative 0.6 em per letter)
        for c in labels(xml):
            text = plain(c.findtext('label'))
            if '$INFO' in text or not text:
                continue
            self.assertLessEqual(len(text) * sizes[c.findtext('font')] * 0.6, int(c.findtext('width')), text)

    def test_pc_card_and_rows_fit_the_1080_window(self):
        rows = sum(len(g) for _, g in firstrun.WINDOWS_GROUPS)
        height = wo.TOP + len(firstrun.WINDOWS_GROUPS) * (wo.HEAD_H + 4 + wo.GROUP_GAP) + rows * wo.ROW_H
        self.assertLessEqual(height, 1080 - 40)
        self.assertLessEqual(wo.CARD_L + wo.CARD_W, 1920 - 80)
        self.assertGreater(wo.CARD_L, wo.MARGIN + wo.LEFT_W + 40)      # clear of the left column

    def test_phone_labels_fit(self):
        sizes = font_sizes()
        for draw in (page.page, page.welcome, page.picker, page.allset):
            for c in labels(draw(portrait)):
                text = plain(c.findtext('label'))
                if '$INFO' in text or not text or c.findtext('wrapmultiline') == 'true':
                    continue
                self.assertLessEqual(len(text) * sizes[c.findtext('font')] * 0.6, int(c.findtext('width')) + 1, text)

    def test_welcome_has_get_started_and_no_restore_line_while_the_app_has_no_restore_flow(self):
        self.assertEqual(firstrun.RESTORE_ACTION, '')
        phone, pc = page.welcome(portrait), wo.pages()[firstrun.WELCOME]
        self.assertIn('Welcome to Kodi Reimagined', phone);self.assertIn('Get started', phone)
        self.assertIn('Window.Property(welcome.title)', pc);self.assertIn('Window.Property(welcome.start)', pc)     # set at run time (firstrun.welcome_words)
        self.assertEqual(firstrun.welcome_words()['welcome.title'], 'Welcome to Kodi Reimagined')
        for xml in (phone, pc):
            self.assertNotIn('Restore', xml);self.assertNotIn('9201', xml)
        self.assertIn('id="%d"' % wo.LANGUAGE_ROW, pc);self.assertNotIn('Window.Property(language)', phone)     # the quiet language row, PC only
        self.assertIn('Films, shows and live sports in one place. Ready in about two minutes.', page.welcome(portrait))
        self.assertIn('Sign in to the services you use and you are ready in about two minutes.', firstrun.welcome_words()['welcome.text'])

    def test_restore_line_appears_when_a_restore_flow_is_set(self):
        with patch.object(firstrun, 'RESTORE_ACTION', 'RunScript(restore)'):
            self.assertIn('I already have a backup \u00b7 Restore', page.welcome(portrait))
            self.assertIn('Window.Property(welcome.restore)', wo.welcome())

    def test_picker_pages(self):
        for xml in (page.picker(portrait), wo.picker()):
            tree = ET.fromstring(xml)
            for n in range(4):
                self.assertIsNotNone(tree.find(".//control[@id='%d']" % (page.PICK_BASE + n)))
            self.assertIsNotNone(tree.find(".//control[@id='%d']" % page.PICK_NONE))
            for want in ('AllDebrid', 'TorBox', 'Real-Debrid', 'Premiumize'):
                self.assertIn(want, xml)
            for key in ('alldebrid', 'torbox', 'realdebrid', 'premiumize'):
                self.assertIn('brand_%s.png' % key, xml)      # each service wears its own logo
        self.assertIn('No service \u00b7 use a P2P VPN', wo.picker())
        self.assertIn('Continue without a service', page.picker(portrait))
        self.assertNotIn('P2P', page.picker(portrait))      # shut on a phone
        self.assertIn('Also adds your cloud', page.picker(portrait))
        self.assertIn('API key \u00b7 also adds your cloud', wo.picker())
        self.assertIn('Pick your debrid service', wo.picker())
        self.assertIsNotNone(ET.fromstring(wo.pages()[firstrun.PICK]).find(".//control[@id='9001']"))

    def test_a_logo_file_replaces_the_neutral_tile(self):
        with patch.dict(firstrun.SERVICE_LOGO, {'torbox': 'brand_torbox.png', 'realdebrid': None}):
            xml = page.picker(portrait)
        self.assertIn('brand_torbox.png', xml)
        self.assertNotIn('brand_realdebrid', xml)

    def test_pc_watch_history_sheet_turns_the_row_word_green_once_signed_in(self):
        """Owner 2026-12-22: after signing in to Simkl the sheet's row never turned green, though the page behind did."""
        xml = wo.watch_history()
        for n in (0, 1):
            self.assertIn('Window.Property(wh.%d.done),true)' % n, xml)
        self.assertIn('FF30D158', xml)

    def test_pc_watch_history_sheet_is_drawn_like_the_picker_and_walks_with_the_d_pad(self):
        xml = wo.pages()[firstrun.WATCH]
        tree = ET.fromstring(xml)
        for ident in (9001, 9741, 9742, 9749):
            self.assertIsNotNone(tree.find(".//control[@id='%d']" % ident), ident)
        for want in ('Watch history', 'Pick one \u00b7 you can switch later.', 'brand_trakt.png', 'Done', 'Control.HasFocus(9741)'):
            self.assertIn(want, xml)
        self.assertNotIn('Pick one or both', xml)
        down = lambda ident: tree.find(".//control[@id='%d']/ondown" % ident).text
        self.assertEqual([down(9001), down(9741), down(9742)], ['9741', '9742', '9749'])
        self.assertEqual(tree.find(".//control[@id='9741']/onup").text, '9001')
        picker = ET.fromstring(wo.pages()[firstrun.PICK])
        self.assertEqual(picker.find(".//control[@id='9001']/ondown").text, str(page.PICK_BASE))      # Back sits above the first row

    def test_all_set_pages(self):
        for xml in (page.allset(portrait), wo.allset()):
            tree = ET.fromstring(xml)
            self.assertIsNotNone(tree.find(".//control[@id='9200']"))
            self.assertIn('Go to Home', xml);self.assertIn('Add more any time in Settings \u203a Accounts', xml)
            self.assertIn('Property(sum.1.name)', xml)
        self.assertLessEqual(296 + firstrun.SLOTS * 96, 984)      # the rows end above Go to Home on the PC

    def test_pc_navigation_reaches_every_control(self):
        tree = ET.fromstring(wo.pages()[firstrun.SETUP])
        first = tree.find(".//control[@id='9100']")
        self.assertEqual(first.findtext('ondown'), '9101');self.assertEqual(first.findtext('onleft'), '9200')
        self.assertEqual(tree.find(".//control[@id='9200']").findtext('onright'), '9100')

    def test_install_writes_the_four_pc_windows_once(self):
        with tempfile.TemporaryDirectory() as skin:
            (Path(skin)/'1080i').mkdir()
            self.assertEqual(sorted(wo.install(skin)), sorted([firstrun.SETUP, firstrun.WELCOME, firstrun.PICK, firstrun.ALLSET, firstrun.WATCH]))
            self.assertEqual(wo.install(skin), [])
            self.assertTrue((Path(skin)/'1080i'/firstrun.WELCOME).read_text(encoding='utf-8').startswith('<?xml'))


class Window:
    def __init__(self):
        self.props = {};self.closed = False
    def getProperty(self, key):return self.props.get(key, '')
    def setProperty(self, key, value):self.props[key] = value
    def clearProperty(self, key):self.props.pop(key, None)
    def close(self):self.closed = True


class Flow(unittest.TestCase):
    """onboarding.run() against a small Kodi fixture; `script` gets (window file, window) for each page shown."""

    def run_flow(self, script, states=None, windows=False, first=True, gather=None, signed=None):
        import setup_state, tool_windows
        shown, calls = [], []
        home = Window()
        class Monitor:
            def waitForAbort(self, seconds):return False
        with tempfile.TemporaryDirectory() as folder:
            if not first:state.record(folder, 'shown')
            def show(cls, xml):
                w = cls();shown.append((xml, w))
                w.onInit();script(xml, w)
                if hasattr(w, 'stop'):w.stop.set()
            xbmc = types.SimpleNamespace(executebuiltin=lambda c, *a:calls.append(c), log=lambda *a:None, LOGWARNING=2, Monitor=Monitor, getCondVisibility=lambda c:False)
            gui = types.SimpleNamespace(WindowXMLDialog=Window, Window=lambda _:home, getCurrentWindowDialogId=lambda:9999)
            mods = {'xbmc': xbmc, 'xbmcgui': gui, 'xbmcaddon': types.SimpleNamespace(), 'xbmcvfs': types.SimpleNamespace(translatePath=lambda _:folder)}
            with patch.dict(sys.modules, mods), patch.object(onboarding, 'on_windows', return_value=windows), \
                 patch.object(setup_state, 'gather', side_effect=gather or (lambda *a:dict(states or {}))), patch.object(tool_windows, 'show', show), \
                 patch.object(setup_state, 'own_signed', side_effect=lambda key:bool((signed or {}).get(key))), \
                 patch.object(setup_state, 'trakt_state', return_value=(False, False)), \
                 patch.object(threading.Thread, 'start', side_effect=RuntimeError("can't start new thread")):
                onboarding.run()
            receipt = (Path(folder)/state.NAME).read_text() if (Path(folder)/state.NAME).exists() else ''
        self.assertFalse(home.getProperty('KodiIOS.OnboardingOpen'))
        return shown, calls, receipt

    def test_first_open_shows_welcome_then_set_up_and_skip_goes_to_home(self):
        def script(xml, w):
            if xml == firstrun.WELCOME:w.onClick(9200)
            elif xml == firstrun.SETUP:
                self.assertEqual((w.props['progress'], w.props['primary'], w.props['count']), ('1 of 4 done', 'Skip for now', '1'))
                w.onClick(9200)
        shown, calls, receipt = self.run_flow(script)
        self.assertEqual([x for x, _ in shown], [firstrun.WELCOME, firstrun.SETUP])      # Skip for now: straight to Home, no summary
        self.assertIn('deferred', receipt)

    def test_back_on_welcome_leaves_without_the_checklist(self):
        shown, calls, receipt = self.run_flow(lambda xml, w:w.close())
        self.assertEqual([x for x, _ in shown], [firstrun.WELCOME])
        self.assertIn('deferred', receipt)

    def test_a_later_visit_skips_the_welcome(self):
        shown, _, _ = self.run_flow(lambda xml, w:w.onClick(9200), first=False)
        self.assertEqual([x for x, _ in shown], [firstrun.SETUP])

    def test_continue_shows_the_summary_and_go_to_home_finishes(self):
        seen = {}
        def script(xml, w):
            if xml == firstrun.WELCOME:w.onClick(9200)
            elif xml == firstrun.SETUP:
                seen['setup'] = dict(w.props)
                w.onClick(9200)
            elif xml == firstrun.ALLSET:
                seen['allset'] = dict(w.props);w.onClick(9200)
        states = {'alldebrid': 'done', 'drive': 'done', 'trakt': 'done', 'notify': 'todo'}
        shown, calls, receipt = self.run_flow(script, states, signed={'realdebrid': True, 'simkl': True})
        self.assertEqual([x for x, _ in shown], [firstrun.WELCOME, firstrun.SETUP, firstrun.ALLSET])
        s = seen['setup']
        self.assertEqual((s['progress'], s['primary'], s['count'], s['done.0'], s['name.0'], s['name.1'], s['name.2']), ('3 of 4 done', 'Continue', '3', 'true', 'Real-Debrid in use', 'Google Drive', 'Simkl'))
        a = seen['allset']
        self.assertEqual((a['sum.1.name'], a['sum.1.status'], a['sum.2.name'], a['sum.3.name'], a['sum.4.name']), ('Real-Debrid', 'In use', 'Google Drive', 'Simkl', ''))
        self.assertIn('deferred', receipt)      # 3 of 4: the skipped step stays in Finish setting up

    def test_everything_done_records_complete(self):
        states = {'alldebrid': 'done', 'drive': 'done', 'trakt': 'done', 'notify': 'done'}
        def script(xml, w):
            if xml in (firstrun.WELCOME, firstrun.SETUP, firstrun.ALLSET):w.onClick(9200)
        shown, _, receipt = self.run_flow(script, states, signed={'alldebrid': True})
        self.assertEqual(len(shown), 3);self.assertIn('complete', receipt)

    def test_rows_open_their_existing_flows(self):
        import native_notify
        def script(xml, w):
            if xml == firstrun.SETUP:
                for ident in (9101, 9102, 9103):w.onClick(ident)
                w.onClick(9200)
            elif xml == page.STORE_WINDOW:
                self.assertEqual((w.props['st.1.tick'], w.props['st.2.sign'], w.props['st.2.sub']), ('true', 'true', 'Sign in to use it'))
                w.onClick(page.STORE_BASE + 1)      # Google Drive is not signed in: its sign-in opens
        with patch.object(native_notify, 'ask', side_effect=lambda:calls_extra.append('permission')):
            calls_extra = []
            shown, calls, _ = self.run_flow(script, first=False)
        self.assertIn('drive_accounts_page', calls[0]);self.assertIn('watch_history_page', calls[1])      # Drive signs in from the store page, the way Accounts does;self.assertEqual(calls_extra, ['permission'])

    def test_debrid_row_opens_the_picker_and_a_done_row_does_nothing(self):
        def script(xml, w):
            if xml == firstrun.SETUP:w.onClick(9100);w.onClick(9200)
            elif xml == firstrun.PICK:w.onClick(page.PICK_NONE);self.assertTrue(w.closed)
        shown, calls, _ = self.run_flow(script, first=False)
        self.assertEqual([x for x, _ in shown], [firstrun.SETUP, firstrun.PICK])
        shown, _, _ = self.run_flow(lambda xml, w:(w.onClick(9100), w.onClick(9200)), {'alldebrid': 'done'}, first=False)
        self.assertEqual([x for x, _ in shown], [firstrun.SETUP, firstrun.ALLSET])      # the tap did nothing (no picker); the white button said Continue

    def test_the_pc_rows(self):
        def script(xml, w):
            if xml == firstrun.SETUP:
                self.assertEqual(w.props['act.2'], 'Google Drive \u203a');self.assertEqual(w.props['later'], 'Skip the rest')
                w.onClick(9102);w.onClick(9201)
        with patch('download_route.current', return_value='drive'), patch('download_route.pc_available', return_value=True), \
             patch('vpn_check.load_home', return_value=('', 0.0)):
            shown, calls, _ = self.run_flow(script, {'drive': 'done'}, windows=True, first=False)
        self.assertEqual(calls, [onboarding.DOWNLOAD_ACTION]);self.assertEqual(calls[0], 'RunScript(service.kodi.ios.bootstrap,download_route_page)')

    def test_a_step_that_fails_lets_the_pc_rows_go(self):
        import page_guard
        now = [0.0]
        gates = []
        class Gate(page_guard.OneAtATime):
            def __init__(self, xbmc, gui):
                super().__init__(xbmc, gui, clock=lambda:now[0]);gates.append(self)
        def script(xml, w):
            if xml != firstrun.SETUP:return
            for key in ('download', 'home', 'subtitles', 'trakt'):
                now[0] += 1
                with patch.object(sys.modules['xbmc'], 'executebuiltin', side_effect=RuntimeError('busy')):
                    try:w.onClick(9100 + firstrun.keys(True).index(key))
                    except RuntimeError:pass
                self.assertFalse(gates[-1].busy, key)
                now[0] += 1
                self.assertTrue(gates[-1].take(), key);gates[-1].finished()
            now[0] += 1
            with patch.object(sys.modules['xbmcgui'], 'getCurrentWindowDialogId', side_effect=RuntimeError('no window')):w.onClick(9100 + firstrun.keys(True).index('download'))
            self.assertFalse(gates[-1].busy)
            w.onClick(9201)
        with patch('download_route.current', return_value='drive'), patch('download_route.pc_available', return_value=True), \
             patch('vpn_check.load_home', return_value=('', 0.0)), patch.object(page_guard, 'OneAtATime', Gate):
            self.run_flow(script, windows=True, first=False)
        self.assertEqual(len(gates), 1)

    def test_picker_signs_in_through_the_existing_pages_and_the_first_becomes_in_use(self):
        import debrid_choose_page, debrid_services
        built = []
        class Ops(debrid_choose_page.Ops):
            signed_now = {}
            def signed(self):return dict(Ops.signed_now)
            def sign_in(self, key):
                built.append(key);Ops.signed_now[key] = True
        used = []
        def script(xml, w):
            if xml == firstrun.SETUP:w.onClick(9100);w.onClick(9200)
            elif xml == firstrun.PICK:
                self.assertEqual(w.props['pick.0.action'], 'Sign in');self.assertEqual(w.props['pick.3.action'], 'Add key')
                w.onClick(page.PICK_BASE + 2)
                self.assertTrue(w.closed)       # signed in: back to Set up Kodi
        with patch.object(debrid_choose_page, 'Ops', Ops), patch.object(debrid_services, 'after_sign_in', side_effect=lambda *a:used.append(a[0])):
            shown, _, _ = self.run_flow(script, first=False)
        self.assertEqual(built, ['realdebrid']);self.assertEqual(used, ['realdebrid'])

    def test_a_cancelled_sign_in_keeps_the_picker_open(self):
        import debrid_choose_page
        class Ops(debrid_choose_page.Ops):
            def signed(self):return {}
            def sign_in(self, key):pass
        def script(xml, w):
            if xml == firstrun.SETUP:w.onClick(9100);w.onClick(9200)
            elif xml == firstrun.PICK:w.onClick(page.PICK_BASE);self.assertFalse(w.closed)
        with patch.object(debrid_choose_page, 'Ops', Ops):
            self.run_flow(script, first=False)

    def test_each_picker_row_uses_the_service_own_sign_in_page(self):
        import debrid_choose_page
        calls = []
        ops = debrid_choose_page.Ops('xbmc', '')
        with patch('page_wait.until_done', lambda xbmc, action:calls.append((action, xbmc == 'xbmc'))):      # comes back when that page has ended
            for key, *_ in firstrun.PICK_SERVICES:ops.sign_in(key)
        self.assertEqual(calls, [('RunScript(service.kodi.ios.bootstrap,debrid_signin_page)', True), ('RunScript(service.kodi.ios.bootstrap,torbox_signin_page)', True),
                                 ('RunScript(service.kodi.ios.bootstrap,more_signin_page,realdebrid)', True), ('RunScript(service.kodi.ios.bootstrap,more_signin_page,premiumize)', True)])


if __name__ == '__main__':unittest.main()
