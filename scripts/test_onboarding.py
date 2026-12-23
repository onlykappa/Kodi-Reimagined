"""Fresh/upgrade launch receipts and the approved checklist's real account actions."""
import json
import ast
import sys
import tempfile
import threading
import time
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'migration/bundled-bootstrap'), str(ROOT/'migration/bundled-bootstrap/resources/lib')]
import onboarding
import onboarding_state as state
import onboarding_page as page


class Receipts(unittest.TestCase):
    def test_service_keeps_the_phone_awake_for_sign_in_and_waits_to_show_the_welcome_page(self):
        source = ROOT/'migration/bundled-bootstrap/service.py'
        run = next(n for n in ast.parse(source.read_text()).body if isinstance(n, ast.FunctionDef) and n.name == 'run')
        # Execute the real launch prefix against a small Kodi SDK fixture, stopping
        # before the first provider worker. No auth or network is involved.
        run.body = run.body[:next(i for i, n in enumerate(run.body) if isinstance(n, ast.FunctionDef) and n.name == 'sports_data_loop')]
        with tempfile.TemporaryDirectory() as folder:
            mark = str(time.time() - 1)
            gui = types.SimpleNamespace(Window=lambda _:types.SimpleNamespace(getProperty=lambda _:mark, setProperty=lambda *a:None))
            xbmc = types.SimpleNamespace(LOGINFO=1, LOGWARNING=2, log=lambda *a:None,
                getCondVisibility=lambda _:True, getSkinDir=lambda:'skin.arctic.fuse.3', getInfoLabel=lambda _: 'fixture',
                Monitor=lambda:types.SimpleNamespace(waitForAbort=lambda _:False))
            vfs = types.SimpleNamespace(translatePath=lambda _:folder)
            diagnostics = types.SimpleNamespace(configure=lambda *a:None, event=lambda *a, **k:None)
            keeps, reasons = [], []
            lib = types.SimpleNamespace(kodi_background_keep=keeps.append)
            def watch(keep, why, wait, log, **kwargs):
                reason = why();reasons.append(reason);keep(int(bool(reason)))
            def thread(target, args=(), kwargs=None, **options):
                return types.SimpleNamespace(start=lambda:target(*args, **(kwargs or {})))
            ns = dict(__file__=str(source), Path=Path, time=time, os=__import__('os'), sys=sys,
                      _TLS_ROOTS='', _IMPORT_SECONDS=0, _PARTS=[], diagnostics=diagnostics, FUSE='skin.arctic.fuse.3', LOCK='KodiIOS.Activating',
                      airplay=types.SimpleNamespace(library_path=lambda _:None, cached_load=lambda _:lib, playback_active=lambda *a:False),
                      updates=types.SimpleNamespace(updates_folder=lambda _:Path(folder)/'Updates'),
                      threading=types.SimpleNamespace(Thread=thread), background=types.SimpleNamespace(watch=watch))
            with patch.dict(sys.modules, {'xbmc':xbmc, 'xbmcgui':gui, 'xbmcvfs':vfs, 'xbmcaddon':types.SimpleNamespace(),
                                         'subtitle_fonts':types.SimpleNamespace(run=lambda *a:None)}), patch.object(onboarding, 'run') as shown:
                exec(compile(ast.fix_missing_locations(ast.Module(body=[run], type_ignores=[])), str(source), 'exec'), ns)
                ns['run']()
                # The welcome page is no longer shown in this launch prefix: it waits until every independent loop has started (build 925, iPhone 7: showing it first stopped the whole service).
                self.assertEqual(shown.call_count, 0)
                self.assertEqual(reasons, ['Google sign-in'])
                self.assertEqual(keeps, [1])  # the Safari callback can stay awake before initialization

    def test_service_shows_the_checklist_page_once_after_the_first_open_set_up(self):
        # The page now follows the "Getting Kodi ready" screen (test_getting_ready.py, test_service_start_order.py); it is shown only while welcome.json is still pending.
        text = (ROOT/'migration/bundled-bootstrap/service.py').read_text()
        self.assertIn("first_open='--recover' not in sys.argv and onboarding_state.pending(welcome_folder)", text)
        self.assertIn('if onboarding_state.pending(welcome_folder):', text)
        self.assertLess(text.index("stage('complete')"), text.index('import onboarding;onboarding.run()'))

    def test_fresh_launch_is_pending_even_after_initialization_finishes(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertTrue(state.pending(folder))
            Path(folder, 'status.json').write_text(json.dumps({'status':'COMPLETE'}))
            self.assertTrue(state.pending(folder))
            state.record(folder, 'shown')
            self.assertFalse(state.pending(folder))
            state.record(folder, 'deferred')
            self.assertFalse(state.pending(folder))

    def test_existing_build_885_profile_is_not_onboarded_again(self):
        with tempfile.TemporaryDirectory() as folder:
            token = Path(folder, 'account-fixture');token.write_text('keep this synthetic account')
            Path(folder, 'status.json').write_text(json.dumps({'status':'COMPLETE'}))
            self.assertFalse(state.pending(folder))
            self.assertFalse(Path(folder, state.NAME).exists())
            self.assertEqual(token.read_text(), 'keep this synthetic account')


class Screen(unittest.TestCase):
    def test_xml_keeps_allow_inside_card_and_separate_from_text(self):
        import portrait
        tree = ET.fromstring(page.page(portrait))
        allow = next(c for c in tree.iter('control') if c.findtext('label') == 'Allow ›')
        title = next(c for c in tree.iter('control') if c.findtext('label') == '[B]Notifications[/B]')
        self.assertLessEqual(int(allow.findtext('left')) + int(allow.findtext('width')), portrait.WIDTH - portrait.SIDE - 30)
        self.assertLess(int(title.findtext('left')) + int(title.findtext('width')), int(allow.findtext('left')))
        for ident in (9100, 9101, 9102, 9103, 9200, 9201):
            self.assertIsNotNone(tree.find(".//control[@id='%d']" % ident))
        footer = next(c for c in tree.iter('control') if c.find('bottom') is not None)
        for height in (1920, 2090):
            top = height - int(footer.findtext('bottom')) - int(footer.findtext('height'))
            self.assertGreater(top, 1500)  # clear of the Notifications card
            self.assertLess(top + 150 + 124, height)

    def test_page_follows_the_approved_simple_mockup(self):
        # docs/design/streaming-first-run-open-mockups.html screen 1 (owner-approved 2026-12-06, replacing the 2026-12-03 simple page): logo tiles, Streaming (AllDebrid or TorBox), one detail line per row, the P2P VPN note, Skip for now.
        import portrait
        text = page.page(portrait)
        labels = [c.findtext('label') for c in ET.fromstring(text).iter('control')]
        for want in ('Set up Kodi', 'Four quick steps. You can do them later.', 'Your media library', 'AllDebrid, TorBox, Real-Debrid, Premiumize', 'Trakt or Simkl, or both', '[B]Watch history[/B]', 'Choose ›',
                     'Episodes and games', '[B]Debrid services[/B]', '[B]No streaming service?[/B] A P2P VPN works too. Sources start a little slower.', 'Skip for now', 'Subscribe ›'):
            self.assertIn(want, labels)
        for gone in ('OPTIONAL', 'Optional', 'Skip any', 'Sign in to what you want', '[B]AllDebrid[/B]'):
            self.assertNotIn(gone, text)
        self.assertIn('brand_drive.png', text); self.assertIn('circle-check.png', text)      # Watch history: a red tick tile (was the Trakt logo)

    def test_a_signed_in_account_without_a_subscription_moves_the_button_on(self):
        import setup_state, tool_windows
        calls = []
        class Window:
            def __init__(self):self.props = {};self.closed = False
            def getProperty(self, key):return self.props.get(key, '')
            def setProperty(self, key, value):self.props[key] = value
            def clearProperty(self, key):self.props.pop(key, None)
            def close(self):self.closed = True
        home = Window()
        with tempfile.TemporaryDirectory() as folder:
            def show(cls, xml):
                w = cls();w.onInit()
                self.assertEqual(w.props['sub.1'], 'true');self.assertEqual(w.props['done.0'], 'true')
                self.assertEqual(w.props['primary'], 'Continue with Watch history')
                w.onClick(9101);w.stop.set()
            xbmc = types.SimpleNamespace(executebuiltin=calls.append, log=lambda *a:None, LOGWARNING=2)
            gui = types.SimpleNamespace(WindowXMLDialog=Window, Window=lambda _:home)
            states = {'drive': 'done', 'alldebrid': 'subscribe', 'trakt': 'todo', 'notify': 'todo'}
            with patch.dict(sys.modules, {'xbmc':xbmc, 'xbmcgui':gui, 'xbmcaddon':types.SimpleNamespace(), 'xbmcvfs':types.SimpleNamespace(translatePath=lambda _:folder)}), \
                 patch.object(setup_state, 'gather', return_value=states), patch.object(tool_windows, 'show', show), \
                 patch.object(threading.Thread, 'start', side_effect=RuntimeError("can't start new thread")):
                onboarding.run()
        self.assertEqual(calls, ['RunScript(service.kodi.ios.bootstrap,debrid_signin_page,subscribe)'])

    def test_the_checklist_comes_back_after_a_sign_in_closed_it_until_the_person_leaves(self):
        """PC 2026-12-12: Google Drive sign-in ended on Home. The page returns (once the sign-in's dialogs are gone) until Skip."""
        import setup_state, tool_windows
        calls, opened = [], []
        class Window:
            def __init__(self):self.props = {};self.closed = False
            def getProperty(self, key):return self.props.get(key, '')
            def setProperty(self, key, value):self.props[key] = value
            def clearProperty(self, key):self.props.pop(key, None)
            def close(self):self.closed = True
        home = Window()
        with tempfile.TemporaryDirectory() as folder:
            def show(cls, xml):
                w = cls();w.onInit();opened.append(1)
                if len(opened) == 1:w.onClick(9200);w.stop.set()      # a sign-in starts and the flow closes the page
                else:w.onClick(9201)                                  # back on the page: "Skip for now"
            class Monitor:
                def waitForAbort(self, seconds):return False
            xbmc = types.SimpleNamespace(executebuiltin=calls.append, log=lambda *a:None, LOGWARNING=2, Monitor=Monitor, getCondVisibility=lambda c:False)
            gui = types.SimpleNamespace(WindowXMLDialog=Window, Window=lambda _:home)
            with patch.dict(sys.modules, {'xbmc':xbmc, 'xbmcgui':gui, 'xbmcaddon':types.SimpleNamespace(), 'xbmcvfs':types.SimpleNamespace(translatePath=lambda _:folder)}), \
                 patch.object(setup_state, 'gather', return_value={}), patch.object(tool_windows, 'show', show), \
                 patch.object(threading.Thread, 'start', side_effect=RuntimeError("can't start new thread")):
                onboarding.run()
        self.assertEqual(len(opened), 2)

    def test_skip_does_not_bring_the_checklist_back(self):
        import setup_state, tool_windows
        opened = []
        class Window:
            def __init__(self):self.props = {};self.closed = False
            def getProperty(self, key):return self.props.get(key, '')
            def setProperty(self, key, value):self.props[key] = value
            def clearProperty(self, key):self.props.pop(key, None)
            def close(self):self.closed = True
        home = Window()
        with tempfile.TemporaryDirectory() as folder:
            def show(cls, xml):
                w = cls();w.onInit();opened.append(1);w.onClick(9200);w.onClick(9201)
            class Monitor:
                def waitForAbort(self, seconds):return False
            xbmc = types.SimpleNamespace(executebuiltin=lambda c:None, log=lambda *a:None, LOGWARNING=2, Monitor=Monitor, getCondVisibility=lambda c:False)
            gui = types.SimpleNamespace(WindowXMLDialog=Window, Window=lambda _:home)
            with patch.dict(sys.modules, {'xbmc':xbmc, 'xbmcgui':gui, 'xbmcaddon':types.SimpleNamespace(), 'xbmcvfs':types.SimpleNamespace(translatePath=lambda _:folder)}), \
                 patch.object(setup_state, 'gather', return_value={}), patch.object(tool_windows, 'show', show), \
                 patch.object(threading.Thread, 'start', side_effect=RuntimeError("can't start new thread")):
                onboarding.run()
        self.assertEqual(len(opened), 1)

    def test_drive_and_alldebrid_rows_use_their_own_existing_flows(self):
        self.assertIn('plugin.googledrive', onboarding.action_for(page.KEYS[0]))
        self.assertIn('debrid_choose_page', onboarding.action_for(page.KEYS[1]))
        self.assertIn('watch_history_page', onboarding.action_for(page.KEYS[2]))      # opens the Trakt / Simkl menu

    def test_actions_and_skip_work_without_a_refresh_thread(self):
        import setup_state, tool_windows, native_notify
        calls = []
        class Window:
            def __init__(self):self.props = {};self.closed = False
            def getProperty(self, key):return self.props.get(key, '')
            def setProperty(self, key, value):self.props[key] = value
            def clearProperty(self, key):self.props.pop(key, None)
            def close(self):self.closed = True
        home = Window()
        with tempfile.TemporaryDirectory() as folder:
            def show(cls, xml):
                w = cls();w.onInit()
                self.assertEqual(w.props['primary'], 'Start with Google Drive')
                for ident in (9200, 9101, 9102, 9103):w.onClick(ident)
                w.onClick(9201)
                self.assertTrue(w.closed);self.assertTrue(w.stop.is_set())
            xbmc = types.SimpleNamespace(executebuiltin=calls.append, log=lambda *a:None, LOGWARNING=2)
            gui = types.SimpleNamespace(WindowXMLDialog=Window, Window=lambda _:home)
            with patch.dict(sys.modules, {'xbmc':xbmc, 'xbmcgui':gui, 'xbmcaddon':types.SimpleNamespace(),
                                         'xbmcvfs':types.SimpleNamespace(translatePath=lambda _:folder)}), \
                 patch.object(setup_state, 'gather', return_value={}), patch.object(tool_windows, 'show', show), \
                 patch.object(native_notify, 'ask', side_effect=lambda:calls.append('permission')), \
                 patch.object(threading.Thread, 'start', side_effect=RuntimeError("can't start new thread")):
                onboarding.run()
            self.assertIn('plugin.googledrive', calls[0]);self.assertIn('debrid_choose_page', calls[1])
            self.assertIn('watch_history_page', calls[2]);self.assertEqual(calls[3], 'permission')
            self.assertFalse(state.pending(folder));self.assertFalse(home.getProperty('KodiIOS.OnboardingOpen'))


@unittest.skipUnless(__import__('os').name == 'nt', 'the Private streaming row is Windows only')
class HomeNetworkRow(unittest.TestCase):
    """Set up Kodi on the PC: Private streaming > Home network (board signin-home-network, 2026-12-20)."""

    def run_page(self, saved_at, press):
        import vpn_check, vpn_flow, peer_window, setup_state, tool_windows
        seen, calls, props = {}, [], {}
        class Window:
            def __init__(self):self.props = {};self.closed = False
            def getProperty(self, key):return self.props.get(key, '')
            def setProperty(self, key, value):self.props[key] = value
            def clearProperty(self, key):self.props.pop(key, None)
            def close(self):self.closed = True
        home = Window()
        class Now:     # runs the row's worker at once instead of on a thread
            def __init__(self, target=None, args=(), daemon=None, **kw):self.target, self.args = target, args
            def start(self):
                if getattr(self.target, '__name__', '') == 'open_home':self.target(*self.args)
        def show(cls, xml):
            w = cls();w.onInit()
            seen['done'] = w.props.get('done.2');seen['sub'] = w.props.get('homesub');seen['primary'] = w.props.get('primary')
            if press:w.onClick(9102)
            w.stop.set()
        with tempfile.TemporaryDirectory() as folder:
            xbmc = types.SimpleNamespace(executebuiltin=calls.append, log=lambda *a:None, LOGWARNING=2)
            gui = types.SimpleNamespace(WindowXMLDialog=Window, Window=lambda _:home)
            with patch.dict(sys.modules, {'xbmc':xbmc, 'xbmcgui':gui, 'xbmcaddon':types.SimpleNamespace(), 'xbmcvfs':types.SimpleNamespace(translatePath=lambda _:folder)}), \
                 patch.object(setup_state, 'gather', return_value={'drive':'done', 'alldebrid':'done'}), patch.object(tool_windows, 'show', show), \
                 patch.object(vpn_check, 'load_home', return_value=('203.0.113.9', saved_at) if saved_at else ('', 0.0)), \
                 patch.object(vpn_flow, 'learn', side_effect=lambda *a:calls.append('learn')), patch.object(vpn_flow, 'addresses', side_effect=lambda *a:calls.append('addresses')), \
                 patch.object(onboarding.threading, 'Thread', Now):
                onboarding.run()
        return seen, calls

    def test_not_saved_the_row_offers_learn_and_the_button_continues_with_it(self):
        seen, calls = self.run_page(0, True)
        self.assertEqual((seen['done'], seen['sub']), ('', ''))
        self.assertEqual(seen['primary'], 'Continue with Home network')
        self.assertEqual(calls, ['learn'])                       # the same card as before, now opened from the row

    def test_saved_the_row_is_ticked_with_the_date_and_opens_your_addresses(self):
        import datetime
        when = datetime.datetime(2026, 12, 19, 18, 30).timestamp()
        seen, calls = self.run_page(when, True)
        self.assertEqual(seen['done'], 'true')
        self.assertEqual(seen['sub'], 'Saved on this PC \u00b7 19 Dec. Peers see your VPN, not home.')
        self.assertEqual(seen['primary'], 'Done')
        self.assertEqual(calls, ['addresses'])

    def test_the_phones_checklist_is_unchanged(self):
        self.assertEqual(page.KEYS, ('drive', 'alldebrid', 'trakt', 'notify'))
        self.assertNotIn('home', page.KEYS)


if __name__ == '__main__':unittest.main()
