"""Settings setup card (setup_items.py, setup_state.py, settings_page.setup_card; owner-approved docs/design/setup-items-in-settings-mockups.html)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.path.insert(0, str(BOOT / 'resources/lib'))
sys.path.insert(0, str(BOOT))
import native_notify as nn
import portrait
import setup_items as si
import setup_state as ss
import signin_dialogs as sd
import trakt_patch as tp
import setup_banner as sb
import debrid_account as da
import alldebrid
import source_health
import tempfile, os
from xml.dom import minidom
import settings_page


def fresh():
    return {'alldebrid': si.TODO, 'drive': si.TODO, 'trakt': si.TODO, 'notify': si.TODO}


class WindowsCard(unittest.TestCase):
    """Owner 2026-12-20: the PC's Settings card lists every Set up Kodi step, so a person who skipped the sheet (VPN, subtitles) can finish later."""
    def test_the_pc_lists_the_six_sheet_steps_in_order_and_the_phone_keeps_four(self):
        import onboarding_page
        self.assertEqual(set(i[0] for i in si.items(True)), set(onboarding_page.KEYS_WINDOWS) - {'download'})      # Where downloads go always has a place picked, so it is never left to finish
        self.assertEqual(si.max_rows(True), 6)
        self.assertEqual(si.items(False), si.ITEMS)
        self.assertEqual(si.max_rows(False), 4)

    def test_a_fresh_pc_shows_six_left_and_finished_steps_leave_the_count(self):
        states = dict(fresh(), home=si.TODO, subtitles=si.TODO)
        props = si.Tracker(windows=True).update(states, 0)
        self.assertEqual((props['KodiIOS.SetupV'], props['KodiIOS.SetupLeft']), ('6', '6 left'))
        self.assertEqual([props['KodiIOS.Setup.%d.name' % n] for n in range(1, 7)],
                         ['Google Drive', 'Debrid services', 'Home network', 'Watch history', 'Subtitles', 'Notifications'])
        self.assertIn('setup_home', props['KodiIOS.Setup.3.action'])
        self.assertIn('subtitlekey', props['KodiIOS.Setup.5.action'])
        tracker = si.Tracker(windows=True)
        tracker.update(states, 0)
        props = tracker.update(dict(states, home=si.DONE, subtitles=si.DONE), 1)
        self.assertEqual(props['KodiIOS.SetupLeft'], '4 left')                   # done rows are not counted
        self.assertEqual(props['KodiIOS.Setup.3.tag'], 'DONE \u2713')             # shown done for a moment ...
        props = tracker.update(dict(states, home=si.DONE, subtitles=si.DONE), 1 + si.DONE_SECONDS)
        self.assertEqual((props['KodiIOS.SetupV'], props['KodiIOS.SetupLeft']), ('4', '4 left'))   # ... then gone
        self.assertNotIn('Home network', [props['KodiIOS.Setup.%d.name' % n] for n in range(1, 7)])

    def test_home_network_and_subtitles_are_read_from_the_saved_files(self):
        import json, vpn_check, subtitle_sources
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(ss.windows_states(folder + os.sep), {'home': si.TODO})     # no key is not a step left: subtitles come without one
            with open(vpn_check.store_path(folder), 'w', encoding='utf-8') as f:
                json.dump({'address': '203.0.113.7', 'saved': 1766000000}, f)
            with open(os.path.join(folder, subtitle_sources.KEYS_FILE), 'w', encoding='utf-8') as f:
                json.dump({subtitle_sources.KEY_NAMES[0]: 'abc'}, f)
            self.assertEqual(ss.windows_states(folder + os.sep), {'home': si.DONE, 'subtitles': si.DONE})


class Card(unittest.TestCase):
    def test_fresh_phone_lists_four_and_everything_is_optional(self):
        # Owner, 2026-12-03: Google Drive and AllDebrid are optional too (downloads go to the phone's Files without Drive; torrents work without AllDebrid).
        props = si.Tracker().update(fresh(), 0)
        self.assertEqual((props['KodiIOS.SetupV'], props['KodiIOS.SetupHead'], props['KodiIOS.SetupLeft'], props['KodiIOS.SetupDot']), ('4', 'Finish setting up', '4 left', ''))
        self.assertEqual([props['KodiIOS.Setup.%d.kind' % n] for n in (1, 2, 3, 4)], ['grey'] * 4)
        self.assertEqual([props['KodiIOS.Setup.%d.tag' % n] for n in (1, 2)], ['OPTIONAL', 'OPTIONAL'])

    def test_a_signed_in_account_without_a_subscription_is_a_subscribe_row(self):
        props = si.Tracker().update({'alldebrid': si.SUBSCRIBE, 'drive': si.DONE, 'trakt': si.DONE, 'notify': si.DONE}, 0)
        self.assertEqual((props['KodiIOS.Setup.1.tag'], props['KodiIOS.Setup.1.kind'], props['KodiIOS.Setup.1.sub'], props['KodiIOS.SetupDot']), ('SUBSCRIBE', 'yellow', si.SUBSCRIBE_SUB, 'true'))
        self.assertIn('debrid_signin_page,subscribe', props['KodiIOS.Setup.1.action'])
        self.assertEqual(si.states_from(True, 'signed', True, None, alldebrid_unpaid=True)['alldebrid'], si.SUBSCRIBE)
        self.assertEqual(si.states_from(False, 'signed', True, None, alldebrid_unpaid=True)['alldebrid'], si.TODO)

    def test_nothing_to_do_is_no_card_and_no_dot(self):
        done = {k: si.DONE for k in fresh()}
        props = si.Tracker().update(done, 0)
        self.assertEqual((props['KodiIOS.SetupV'], props['KodiIOS.SetupDot'], props['KodiIOS.SetupCount']), ('', '', '0'))

    def test_a_finished_item_shows_done_for_five_seconds_then_leaves(self):
        t = si.Tracker()
        t.update(fresh(), 0)
        states = dict(fresh(), alldebrid=si.DONE)
        props = t.update(states, 10)
        self.assertEqual((props['KodiIOS.SetupV'], props['KodiIOS.Setup.2.kind'], props['KodiIOS.Setup.2.tag'], props['KodiIOS.SetupLeft']), ('4n', 'green', 'DONE ✓', '3 left'))
        self.assertEqual(props['KodiIOS.Setup.2.action'], '')   # a done row opens nothing
        self.assertTrue(t.waiting())
        props = t.update(states, 14.9)
        self.assertEqual(props['KodiIOS.SetupV'], '4n')
        props = t.update(states, 15)
        self.assertEqual((props['KodiIOS.SetupV'], props['KodiIOS.Setup.1.name']), ('3', 'Google Drive'))
        self.assertFalse(t.waiting())

    def test_last_item_done_says_all_done_and_hiding(self):
        t = si.Tracker()
        t.update({'alldebrid': si.DONE, 'drive': si.ATTENTION, 'trakt': si.DONE, 'notify': si.DONE}, 0)
        props = t.update({k: si.DONE for k in fresh()}, 1)
        self.assertEqual((props['KodiIOS.SetupHead'], props['KodiIOS.SetupLeft'], props['KodiIOS.SetupKind'], props['KodiIOS.SetupDot']), ('All done', 'hiding in 5s', 'green', ''))

    def test_expired_drive_is_a_yellow_card_of_its_own(self):
        props = si.Tracker().update({'alldebrid': si.DONE, 'drive': si.ATTENTION, 'trakt': si.DONE, 'notify': si.DONE}, 0)
        self.assertEqual((props['KodiIOS.SetupHead'], props['KodiIOS.SetupKind'], props['KodiIOS.Setup.1.tag'], props['KodiIOS.SetupDot']), ('Sign in needed', 'yellow', 'SIGN IN NEEDED', 'true'))

    def test_only_optional_items_left_means_no_dot(self):
        props = si.Tracker().update({'alldebrid': si.DONE, 'drive': si.DONE, 'trakt': si.TODO, 'notify': si.TODO}, 0)
        self.assertEqual((props['KodiIOS.SetupDot'], props['KodiIOS.SetupKind']), ('', 'grey'))

    def test_snoozed_items_are_hidden(self):
        props = si.Tracker().update(fresh(), 0, snoozed={'trakt', 'alldebrid'})
        self.assertEqual(props['KodiIOS.SetupV'], '2')
        self.assertEqual([props['KodiIOS.Setup.%d.name' % n] for n in (1, 2)], ['Google Drive', 'Notifications'])

    def test_unknown_state_is_not_shown(self):
        props = si.Tracker().update(dict(fresh(), notify=si.UNKNOWN), 0)
        self.assertEqual(props['KodiIOS.SetupV'], '3')


class State(unittest.TestCase):
    def test_states_from_what_the_phone_holds(self):
        s = si.states_from(True, 'refused', False, nn.NOT_ASKED)
        self.assertEqual(s, {'alldebrid': si.DONE, 'drive': si.ATTENTION, 'trakt': si.TODO, 'notify': si.TODO})
        self.assertEqual(si.states_from(False, 'signed', True, nn.ALLOWED)['notify'], si.DONE)
        self.assertEqual(si.states_from(False, 'none', True, None)['notify'], si.UNKNOWN)   # no framework: no row

    def test_trakt_state_survives_the_removed_account_rows(self):
        """ISSUE-612: Elementum and TMDb Helper have no Accounts row, but setup_state still asked for them (KeyError every 3 s on the phone)."""
        class Fake:
            def __init__(self, id):
                self.id = id

            def getSetting(self, key):
                return 'token' if (self.id, key) == ('plugin.video.themoviedb.helper', 'trakt_token') else ''

        class Kodi:
            @staticmethod
            def getCondVisibility(text):
                return 'themoviedb' in text

        class Addons:
            Addon = Fake
        self.assertEqual(ss.trakt_state(Kodi, Addons), (True, True))

    def test_trakt_state_follows_the_sign_in_to_tmdb_helpers_trakt_add_on(self):
        """TMDb Helper 6.22: the sign-in lives in an add-on of its own, and the Helper's old copy stays behind after signing out."""
        helper, own = 'plugin.video.themoviedb.helper', ss.HELPER_TRAKT

        def state(saved):
            class Addons:
                @staticmethod
                def Addon(ident):
                    return type('A', (), {'getSetting': staticmethod(lambda key: saved.get((ident, key), ''))})
            kodi = type('K', (), {'getCondVisibility': staticmethod(lambda text: helper in text or own in text)})
            return ss.trakt_state(kodi, Addons)
        old = {(helper, 'trakt_token'): 'made-up'}
        self.assertEqual(state(old), (True, True))                                                        # not taken over yet
        self.assertEqual(state({**old, (own, 'credentials_migrated'): 'true'}), (False, True))             # signed out since
        self.assertEqual(state({(own, 'credentials_migrated'): 'true', (own, 'token'): 'made-up'}), (True, True))

    def test_rig_sample_overrides(self):
        self.assertEqual(ss.sample_states('drive:attention; trakt:done,bogus:todo,notify:nope'), {'drive': si.ATTENTION, 'trakt': si.DONE})
        self.assertEqual(ss.snooze('trakt', 'notify'), 'notify,trakt')


class Page(unittest.TestCase):
    def test_every_variant_has_unique_ids_and_a_condition(self):
        ids = [settings_page.setup_id(v, k) for v, (n, _) in enumerate(settings_page.SETUP_VARIANTS) for k in range(1, n + 1)]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertFalse(set(ids) & {r[0] for g in settings_page.ROOT for r in g})

    def test_card_is_drawn_under_the_profile_and_before_the_groups(self):
        xml = settings_page.root_list(portrait)
        self.assertLess(xml.index('id="9101"'), xml.index('id="%d"' % settings_page.setup_id(0, 1)))
        self.assertLess(xml.index('id="%d"' % settings_page.setup_id(7, 4)), xml.index('id="9111"'))
        self.assertIn('Window(Home).Property(KodiIOS.SetupV)', xml)

    def test_navigation_enters_and_leaves_the_card(self):
        moves = settings_page.setup_moves(settings_page.nav(settings_page.root_ids()))
        down = dict((t, c) for c, t in moves[9101][1])
        self.assertIn(settings_page.setup_id(0, 1), down)
        self.assertEqual(moves[settings_page.setup_id(3, 1)][0], [('', 9101)])
        self.assertIn(9111, [t for _, t in moves[settings_page.setup_id(7, 4)][1]])
        self.assertIn(settings_page.setup_id(7, 4), [t for _, t in moves[9111][0]])

    def test_gear_shows_the_dot_while_something_is_required(self):
        self.assertIn('KodiIOS.SetupDot', portrait.gear(0, 0))


class DriveDialog(unittest.TestCase):
    def test_drive_sign_in_dialog_gets_remind_me_later(self):
        text = (ROOT / 'scripts/build_customized_ipa.py').read_text()
        self.assertIn('id=\\"1005\\"', text)
        self.assertIn('<label>Remind me later</label>', text)
        self.assertIn('control_id == 1005', text)


class AllDebridRefused(unittest.TestCase):
    def test_a_refused_saved_sign_in_is_yellow_with_its_own_action(self):
        states = si.states_from(True, 'signed', True, nn.ALLOWED, alldebrid_refused=True)
        self.assertEqual(states['alldebrid'], si.ATTENTION)
        props = si.Tracker().update(states, 0)
        self.assertEqual((props['KodiIOS.Setup.1.key'], props['KodiIOS.Setup.1.kind'], props['KodiIOS.Setup.1.tag']), ('alldebrid', 'yellow', 'SIGN IN NEEDED'))
        self.assertIn('debrid_signin_page,again', props['KodiIOS.Setup.1.action'])
        self.assertEqual(si.states_from(False, 'signed', True, nn.ALLOWED, alldebrid_refused=True)['alldebrid'], si.TODO)   # no key at all stays plain red

    def test_the_refusal_is_remembered_until_something_works(self):
        with tempfile.TemporaryDirectory() as folder:
            health = source_health.Health(os.path.join(folder, 'h.json'))
            da.record(health, alldebrid.Problem('blocked', 'AUTH_BLOCKED'))
            self.assertEqual(da.auth_problem(health.data), 'AUTH_BLOCKED')
            self.assertEqual(da.auth_problem(source_health.Health(os.path.join(folder, 'h.json')).data), 'AUTH_BLOCKED')   # saved
            da.record(health, alldebrid.Problem('busy', 'MAINTENANCE'))   # a busy server does not change it
            self.assertEqual(da.auth_problem(health.data), 'AUTH_BLOCKED')
            da.record(health)
            self.assertEqual(da.auth_problem(health.data), '')
            da.record(health, alldebrid.Problem('full', 'MAGNET_TOO_MANY'))   # a limit is not the account
            self.assertEqual(da.auth_problem(health.data), '')


class VerifyKey(unittest.TestCase):
    def reply(self, body):
        import json as _json
        return lambda method, url, data=None, headers=None, timeout=30: _json.dumps(body).encode()

    def test_a_blocked_key_is_found_by_one_small_call_and_a_good_answer_clears_it(self):
        with tempfile.TemporaryDirectory() as folder:
            health = source_health.Health(os.path.join(folder, 'h.json'))
            blocked = self.reply({'status': 'error', 'error': {'code': 'AUTH_BLOCKED', 'message': 'blocked'}})
            self.assertFalse(da.verify('KEY', health, request=blocked))
            self.assertEqual(da.auth_problem(health.data), 'AUTH_BLOCKED')
            good = self.reply({'status': 'success', 'data': {'user': {}}})
            self.assertTrue(da.verify('KEY', health, request=good))
            self.assertEqual(da.auth_problem(health.data), '')

    def test_what_the_check_found_is_logged(self):
        import setup_state
        said = []
        with tempfile.TemporaryDirectory() as folder:
            health = source_health.Health(os.path.join(folder, 'h.json'))
            da.verify('KEY', health, request=self.reply({'status': 'error', 'error': {'code': 'AUTH_BLOCKED', 'message': 'x'}}))
            self.assertEqual(da.verify.last, 'refused: AUTH_BLOCKED')
            da.verify('KEY', health, request=self.reply({'status': 'success', 'data': {}}))
            self.assertEqual(da.verify.last, 'accepted')

    def test_no_key_asks_nothing(self):
        import setup_state
        self.assertIsNone(setup_state.verify_alldebrid(request=lambda *a, **k: b''))


class AccountsPage(unittest.TestCase):
    def test_accounts_shows_alldebrid_yellow_when_it_refused_the_saved_key(self):
        import accounts
        service = next(x for x in accounts.SERVICES if x['key'] == 'alldebrid')
        ok = accounts.status(service, True, lambda k: '', own=lambda k: True)
        self.assertEqual((ok['signed'], ok['text']), (True, 'Signed in'))
        bad = accounts.status(service, True, lambda k: '', own=lambda k: True, own_refused=True)
        self.assertEqual((bad['signed'], bad.get('attention'), bad['text']), (False, True, 'Sign in required'))
        self.assertIn('debrid_signin_page,again', bad['action'])
        self.assertEqual(accounts.status(service, True, lambda k: '', own=lambda k: False, own_refused=True)['text'], 'Not signed in')   # no key at all: plain


class SignInPages(unittest.TestCase):
    def test_pages_parse_and_keep_the_ids_the_addons_code_uses(self):
        for spec in (sd.DRIVE, sd.TRAKT):
            xml = sd.window(portrait, spec)
            doc = minidom.parseString(xml.encode())
            ids = {c.getAttribute('id') for c in doc.getElementsByTagName('control') if c.getAttribute('id')}
            self.assertTrue({str(spec['open']), str(spec['later']), str(spec['cancel']), str(spec['new']), str(spec['hidden'][1])} <= ids)
            self.assertIn('Open link', xml)
            self.assertIn('Remind me later', xml)
            self.assertIn('Cancel', xml)
            self.assertIn('Get a new code', xml)
        self.assertIn('id="204"', sd.window(portrait, sd.TRAKT))   # the code label Trakt's own dialog fills
        self.assertIn('trakt.tv/activate', sd.window(portrait, sd.TRAKT))
        self.assertIn('KodiIOS.opened', sd.window(portrait, sd.DRIVE))
        self.assertIn('Integer.IsLess(Window().Property(KodiIOS.secs),120)', sd.window(portrait, sd.DRIVE))   # the ways out are hidden for the first minute after Open link
        self.assertNotIn('KodiIOS.secs', sd.window(portrait, sd.TRAKT))
        self.assertIn('SetProperty(KodiIOS.opened,true)', sd.window(portrait, sd.TRAKT))
        self.assertEqual(sd.spaced('12717F'), '1 2 7 1 7 F')
        self.assertEqual(sd.minutes(112), 'Expires in 1:52')

    def test_pages_are_written_with_the_portrait_files(self):
        self.assertEqual(set(sd.files(portrait)), {'portrait/IOSSignInDrive.xml', 'portrait/IOSSignInTrakt.xml', 'portrait/IOSSignInTMDb.xml', 'portrait/IOSSignInAllDebrid.xml', 'portrait/IOSSignInTorBox.xml',
                                                   'portrait/IOSSignInRealDebrid.xml', 'portrait/IOSSignInPremiumize.xml', 'portrait/IOSSignInSimkl.xml'})

    def test_drive_dialog_patches_exist(self):
        text = (ROOT / 'scripts/build_customized_ipa.py').read_text()
        self.assertIn('from drive_direct_patch import replacements', text)
        text += (ROOT / 'scripts/drive_direct_patch.py').read_text()
        for needle in ('control_id == 1006', "KodiIOS.secs", 'int(remaining) % 3 == 0', "self.setProperty('KodiIOS.opened', 'true')", 'AlarmClock(drivesignin', 'IOSSignInDrive.xml', "KodiIOS.code", "KodiIOS.expires", 'except Exception:\\n            return QRDialogProgress("pin-dialog.xml"'):
            self.assertIn(needle, text)

    def test_build_patches_trakt_inside_the_app(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('build_ipa', ROOT / 'scripts/build_customized_ipa.py')
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
        with tempfile.TemporaryDirectory() as root:
            folder = Path(root) / 'script.trakt'
            os.makedirs(folder / 'resources/lib')
            (folder / 'addon.xml').write_text('<addon id="script.trakt" version="3.9.0">')
            (folder / 'resources/lib/traktapi.py').write_text(tp.OLD + tp.PROMPT)
            (folder / 'resources/lib/service.py').write_text(tp.DISPATCH)
            entries = build.patch_trakt(Path(root))
            self.assertEqual(len(entries), 2)
            self.assertIn('KodiIOS.OnboardingOpen', (folder / 'resources/lib/service.py').read_text())
            self.assertIn('IOSSignInTrakt.xml', (folder / 'resources/lib/traktapi.py').read_text())
            self.assertEqual(build.patch_trakt(Path(root) / 'nothing'), [])

    def test_trakt_patch_only_touches_the_pinned_version(self):
        with tempfile.TemporaryDirectory() as folder:
            os.makedirs(os.path.join(folder, 'resources/lib'))
            open(os.path.join(folder, 'addon.xml'), 'w').write('<addon id="script.trakt" version="3.9.0">')
            open(os.path.join(folder, 'resources/lib/traktapi.py'), 'w').write('x\n' + tp.OLD + tp.PROMPT + 'y\n')
            self.assertEqual(tp.apply(folder), 'patched')
            self.assertEqual(tp.apply(folder), 'already')
            self.assertIn('IOSSignInTrakt.xml', open(os.path.join(folder, 'resources/lib/traktapi.py')).read())
            open(os.path.join(folder, 'addon.xml'), 'w').write('<addon id="script.trakt" version="4.0.0">')
            self.assertIn('not the pinned', tp.apply(folder))
            self.assertEqual(tp.apply(''), 'no Trakt folder')


class Banner(unittest.TestCase):
    ROWS = [{'key': 'alldebrid', 'kind': 'red', 'action': 'A'}, {'key': 'drive', 'kind': 'yellow', 'action': 'D'}, {'key': 'trakt', 'kind': 'grey', 'action': 'T'}]

    def test_yellow_first_then_red_and_never_for_optional(self):
        self.assertEqual(sb.pick(self.ROWS)['key'], 'drive')
        self.assertEqual(sb.pick(self.ROWS)['title'], 'Google Drive needs you to sign in')
        self.assertEqual(sb.pick(self.ROWS[:1])['title'], 'Sign in to AllDebrid')
        self.assertIsNone(sb.pick(self.ROWS[2:]))
        self.assertEqual(sb.properties(None)['KodiIOS.SetupBanner.title'], '')

    def test_not_now_hides_it_for_a_day(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(sb.hidden_until(folder), 0.0)
            sb.dismiss(folder, 1000)
            self.assertEqual(sb.hidden_until(folder), 1000 + 24 * 3600)

    def test_home_draws_the_banner_only_on_home_with_its_two_buttons(self):
        xml = portrait.setup_banner('home')
        self.assertIn('id="9261"', xml)
        self.assertIn('id="9262"', xml)
        self.assertEqual(portrait.setup_banner('tv'), '')
        self.assertEqual(portrait.setup_banner('movies'), '')


if __name__ == '__main__':
    unittest.main()
