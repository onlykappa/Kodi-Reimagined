"""Real iPhone notifications (native_notify.py, notify_test.py, the framework's r8 functions): the bridge with a fake framework, the schedules, the settings button."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import datetime
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.path.insert(0, str(BOOT / 'resources/lib'))
sys.path.insert(0, str(BOOT))
import native_notify as nn
import anticipated as bell
import sports_reminders as sr


def setUpModule():      # these are the iPhone's notifications: on a Windows PC the module would take the PC's own branch
    patcher = mock.patch.object(nn, '_windows', lambda: False)
    patcher.start()
    unittest.addModuleCleanup(patcher.stop)


class FakeLib:
    def __init__(self, state=nn.ALLOWED):
        self.state, self.posted, self.cancelled, self.asked = state, [], [], 0
    def kodi_notify_status(self):
        return self.state
    def kodi_notify_ask(self):
        self.asked += 1
        self.state = nn.ALLOWED
    def kodi_notify_post(self, ident, title, text, epoch):
        self.posted.append((ident.decode(), title.decode(), text.decode(), epoch))
        return 1
    def kodi_notify_cancel(self, ident):
        self.cancelled.append(ident.decode())


class Bridge(unittest.TestCase):
    def tearDown(self):
        nn.use(None)

    def test_without_the_framework_everything_is_quietly_false(self):
        nn.use(None); nn._lib[1] = True   # looked, found nothing
        self.assertFalse(nn.available()); self.assertIsNone(nn.status()); self.assertFalse(nn.ask()); self.assertFalse(nn.send('a', 'b')); self.assertFalse(nn.cancel('x'))

    def test_send_posts_with_its_id_title_text_and_time(self):
        lib = FakeLib(); nn.use(lib)
        self.assertTrue(nn.send('Severance', 'Season 3 · Episode 1 is out today.', 1800000000, 'ep-1'))
        self.assertEqual(lib.posted, [('ep-1', 'Severance', 'Season 3 · Episode 1 is out today.', 1800000000.0)]); self.assertEqual(lib.asked, 0)

    def test_the_first_send_asks_ios_for_permission(self):
        lib = FakeLib(nn.NOT_ASKED); nn.use(lib)
        self.assertTrue(nn.send('a', 'b')); self.assertEqual(lib.asked, 1)

    def test_an_empty_message_is_not_sent_and_a_generated_id_is_stable(self):
        lib = FakeLib(); nn.use(lib)
        self.assertFalse(nn.send('', '')); self.assertEqual(lib.posted, [])
        self.assertEqual(nn.ident_for('a', 1), nn.ident_for('a', 1)); self.assertNotEqual(nn.ident_for('a', 1), nn.ident_for('a', 2))

    def test_a_failing_framework_never_raises(self):
        class Bad(FakeLib):
            def kodi_notify_post(self, *a):
                raise OSError('x')
        nn.use(Bad()); self.assertFalse(nn.send('a', 'b'))

    def test_morning_is_nine_local_on_that_day(self):
        got = datetime.datetime.fromtimestamp(nn.morning('2026-12-05'))
        self.assertEqual((got.year, got.month, got.day, got.hour, got.minute), (2026, 12, 5, 9, 0))


class Schedules(unittest.TestCase):
    def tearDown(self):
        nn.use(None)

    EPS = [{'season': 3, 'episode': 1, 'date': '2999-12-05'}, {'season': 3, 'episode': 2, 'date': '2999-12-12'}, {'season': 3, 'episode': 3, 'date': None}]

    def test_alert_me_schedules_each_dated_episode_for_its_morning(self):
        lib = FakeLib(); nn.use(lib)
        self.assertEqual(bell.schedule_alerts('9', 'Severance', self.EPS, True, nn, datetime.date(2026, 11, 29)), 2)
        self.assertEqual([p[0] for p in lib.posted], ['ep-9-3-1', 'ep-9-3-2']); self.assertEqual(lib.posted[0][2], 'Season 3 · Episode 1 is out today.')
        self.assertEqual(datetime.datetime.fromtimestamp(lib.posted[0][3]).hour, 9)

    def test_switching_it_off_cancels_them(self):
        lib = FakeLib(); nn.use(lib)
        bell.schedule_alerts('9', 'Severance', self.EPS, False, nn, datetime.date(2026, 11, 29))
        self.assertEqual(lib.cancelled, ['ep-9-3-1', 'ep-9-3-2']); self.assertEqual(lib.posted, [])

    def test_the_before_reminder_is_scheduled_with_ios_and_cancelled(self):
        lib = FakeLib(); nn.use(lib)
        start = int(time.time()) + 3600
        game = {'id': 'g1', 'away': {'name': 'Nets'}, 'home': {'name': 'Hornets'}, 'joiner': 'at', 'league': 'nba', 'start': start}
        with tempfile.TemporaryDirectory() as profile:
            sr.set_reminder(profile, game, on_source=False, before=True)
            self.assertEqual(lib.posted[0][:3], ('sport-before-g1', 'Nets at Hornets', 'Starts in 15 minutes.')); self.assertEqual(lib.posted[0][3], float(start - sr.BEFORE))
            sr.set_reminder(profile, game, on_source=False, before=False)
        self.assertEqual(lib.cancelled, ['sport-before-g1'])

    def test_a_game_that_starts_within_fifteen_minutes_schedules_nothing(self):
        lib = FakeLib(); nn.use(lib)
        self.assertFalse(sr.native_before('g2', 'X', int(time.time()) + 300, True)); self.assertEqual(lib.posted, [])

    def test_the_periodic_check_schedules_the_alert_shows_upcoming_episodes_only(self):
        import tempfile, episode_watch as watch
        calls = []
        with tempfile.TemporaryDirectory() as profile:
            bell.flip(profile, '9', 'Arcane', 'alert', {'season': 3, 'episode': 1}, now=1000)
            bell.flip(profile, '10', 'Other', 'auto', {'season': 1, 'episode': 1}, now=1000)   # auto-download only: no alert, nothing scheduled
            shows = {'9': {'id': 9, 'status': 'Returning Series', 'seasons': [], 'next_episode_to_air': None}, '10': {'id': 10, 'status': 'Returning Series', 'seasons': [], 'next_episode_to_air': None}}
            watch.sweep(profile, lambda i: shows[i], lambda i, n: {'episodes': []}, lambda s, r: False, lambda s, r: 'queued', clock=lambda: 5000.0,
                        schedule=lambda show, details: calls.append(show['tmdb']))
        self.assertEqual(calls, ['9'])

    def test_a_failing_schedule_never_stops_the_check(self):
        import tempfile, episode_watch as watch
        logged = []
        def boom(show, details):
            raise OSError('x')
        with tempfile.TemporaryDirectory() as profile:
            bell.flip(profile, '9', 'Arcane', 'alert', {'season': 3, 'episode': 1}, now=1000)
            watch.sweep(profile, lambda i: {'id': 9, 'status': 'Returning Series', 'seasons': [], 'next_episode_to_air': None}, lambda i, n: {'episodes': []}, lambda s, r: False, lambda s, r: 'queued',
                        clock=lambda: 5000.0, schedule=boom, log=lambda event, **k: logged.append(event))
        self.assertIn('alert_schedule_failed', logged); self.assertNotIn('check_deferred', logged)

    def test_the_runtime_passes_its_schedule_to_the_check(self):
        text = (BOOT / 'resources/lib/episode_watch_runtime.py').read_text()
        self.assertIn('schedule=schedule', text); self.assertIn('anticipated.schedule_alerts(', text)


class TestButton(unittest.TestCase):
    def tearDown(self):
        nn.use(None)

    def run_it(self, lib):
        import notify_test
        nn.use(lib)
        shown, logged = [], []
        class Dialog:
            def ok(self, heading, text):
                shown.append(text)
        class Gui:
            Dialog = staticmethod(lambda: Dialog())
        class Xbmc:
            LOGINFO = 1
            log = staticmethod(lambda text, level=0: logged.append(text))
        clock = [0.0]
        def tick(seconds):
            clock[0] += seconds
        sent = notify_test.run(Xbmc, Gui, wait=tick, clock=lambda: clock[0])
        return sent, shown, logged

    def test_allowed_sends_a_notification_ten_seconds_later(self):
        lib = FakeLib(); sent, shown, logged = self.run_it(lib)
        self.assertTrue(sent); self.assertIn('10 seconds', shown[0]); self.assertEqual(lib.posted[0][:3], ('kodi-test', 'Kodi', 'Test notification: iPhone alerts work.'))
        self.assertEqual(lib.posted[0][3], 10.0); self.assertTrue(any('sent' in t for t in logged))

    def test_not_asked_asks_first(self):
        lib = FakeLib(nn.NOT_ASKED); sent, shown, logged = self.run_it(lib)
        self.assertTrue(sent); self.assertEqual(lib.asked, 1)

    def test_refused_says_where_to_turn_it_on(self):
        lib = FakeLib(nn.REFUSED); sent, shown, logged = self.run_it(lib)
        self.assertFalse(sent); self.assertIn('iPhone Settings', shown[0]); self.assertEqual(lib.posted, [])

    def test_without_the_framework_it_says_so(self):
        nn._lib[0], nn._lib[1] = None, True
        import notify_test
        self.assertEqual(notify_test.message(None)[1], False); self.assertIn('framework', notify_test.message(None)[0])

    def test_the_setting_and_page_exist(self):
        settings = (BOOT / 'resources/settings.xml').read_text()
        self.assertIn('RunScript(service.kodi.ios.bootstrap,notify_test)', settings)
        self.assertIn('msgctxt "#32033"', (BOOT / 'resources/language/resource.language.en_gb/strings.po').read_text())
        self.assertIn("'notify_test'", (BOOT / 'default.py').read_text())


class DriveSignIn(unittest.TestCase):
    """The Accounts page's yellow "Sign in required", its sheet, and the Open link button of the Drive sign-in dialog (owner, 2026-11-29)."""
    def test_the_drive_row_needs_attention_only_for_the_refused_sign_in(self):
        import accounts
        saved = [{'name': 'Sample', 'access_tokens': {'refresh_token': 'old'}}]
        mark = accounts.token_mark('old')
        self.assertTrue(accounts.refused(mark, saved)); self.assertFalse(accounts.refused(mark, [{'name': 'Sample', 'access_tokens': {'refresh_token': 'new'}}]))   # signing in again ends it
        self.assertFalse(accounts.refused('', saved)); self.assertTrue(accounts.refused('1', saved)); self.assertFalse(accounts.refused('1', []))
        service = next(x for x in accounts.SERVICES if x.get('drive'))
        got = accounts.status(service, True, lambda k: '', saved, drive_signed_out=True)
        self.assertEqual((got['signed'], got.get('attention'), got['text'], got['action']), (False, True, 'Sign in required', accounts.ATTENTION))
        fine = accounts.status(service, True, lambda k: '', saved)
        self.assertEqual((fine['signed'], fine.get('attention'), fine['text']), (True, None, 'Sample'))
        props = accounts.properties([got if x is service else accounts.status(x, False, lambda k: '') for x in accounts.SERVICES], 'Me')
        n = accounts.SERVICES.index(service) + 1
        self.assertEqual((props['acct.%d.attention' % n], props['acct.%d.signed' % n]), ('true', ''))

    def test_the_skin_draws_the_attention_state_yellow(self):
        import portrait, settings_page
        xml = settings_page.account_row(portrait, 4, 100, False, ([], []), 1080) if hasattr(settings_page, 'account_row') else ''
        self.assertIn('acct.4.attention', xml); self.assertIn(settings_page.YELLOW, xml)

    def test_the_sheet_and_the_open_link_button(self):
        import drive_attention
        spec = drive_attention.spec()
        self.assertEqual(spec['sub'], 'Sign in required'); self.assertEqual(spec['rows'][0]['label'], 'Sign in again'); self.assertTrue(spec['rows'][1]['inert'])
        self.assertIn('_add_account', drive_attention.SIGN_IN)
        calls = []
        class Xbmc:
            executebuiltin = staticmethod(lambda text: calls.append(text))
        import choice_sheet
        orig = choice_sheet.choose
        choice_sheet.choose = lambda spec, xbmcgui=None: 0
        try:
            drive_attention.run(Xbmc, object())
        finally:
            choice_sheet.choose = orig
        self.assertEqual(calls, [drive_attention.SIGN_IN])
        import importlib.util
        sys.path.insert(0, str(ROOT / 'scripts'))
        spec_b = importlib.util.spec_from_file_location('build_customized_ipa', ROOT / 'scripts/build_customized_ipa.py'); b = importlib.util.module_from_spec(spec_b); spec_b.loader.exec_module(b)
        names = [p[0] for p in b.DRIVE_PATCHES]
        self.assertIn('clouddrive/common/ui/dialog.py', names); self.assertIn('resources/skins/default/1080i/pin-dialog.xml', names)
        joined = b''.join(p[2] for p in b.DRIVE_PATCHES if p[0].endswith(('dialog.py', 'pin-dialog.xml')))
        self.assertIn(b'open_url,url=%s', joined); self.assertIn(b'Open link', joined); self.assertIn(b'id="1004"', joined)

    def test_open_url_only_hands_ios_web_addresses(self):
        import native_open
        class Lib:
            seen = []
            def kodi_open_url(self, address):
                self.seen.append(address.decode()); return 1
        lib = Lib(); native_open.use(lib)
        try:
            self.assertTrue(native_open.open_url('https://example.com/authorize')); self.assertEqual(lib.seen, ['https://example.com/authorize'])
            for bad in ('', 'javascript:alert(1)', 'file:///etc/passwd', 'https://a b', 'plugin://x'):
                self.assertFalse(native_open.open_url(bad), bad)
        finally:
            native_open.use(None); native_open._lib[1] = True
        self.assertFalse(native_open.open_url('https://example.com'))   # no framework: nothing happens

    def test_the_script_logs_and_the_framework_exports_it(self):
        import open_url
        logs = []
        class Xbmc:
            LOGINFO = 1
            log = staticmethod(lambda text, level=0: logs.append(text))
        self.assertFalse(open_url.run(Xbmc, ['url=https://example.com'])); self.assertIn('not opened', logs[0])
        self.assertIn('kodi_open_url', (ROOT / 'migration/glassbar-ios/build-glassbar.sh').read_text())


class Framework(unittest.TestCase):
    def test_the_build_script_exports_the_four_functions_and_links_the_framework(self):
        text = (ROOT / 'migration/glassbar-ios/build-glassbar.sh').read_text()
        for name in ('kodi_notify_ask', 'kodi_notify_status', 'kodi_notify_post', 'kodi_notify_cancel'):
            self.assertIn('visibility("default"))) ' , text); self.assertRegex(text, r'__attribute__\(\(visibility\("default"\)\)\) \w+ %s\(' % name)
        self.assertIn('-framework UserNotifications', text); self.assertIn('#import <UserNotifications/UserNotifications.h>', text)
        lock = json.loads((ROOT / 'migration/glassbar-ios/source-lock.json').read_text())
        self.assertEqual(lock['framework_release']['tag'], 'kodi-glassbar-r11')   # r9 (built on macOS 2026-11-29, kodi_notify_* and kodi_open_url exported)   # built on macOS 2026-11-29 (the four kodi_notify_* functions are exported); pinned with its sha256


if __name__ == '__main__':
    unittest.main()
