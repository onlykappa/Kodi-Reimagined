"""Simkl alongside Trakt, the screens (board docs/design/simkl-mockups.html, screens 1-4): Accounts' Watch history group, the Simkl code sheet and its flow, the Simkl page, the Watch history
step of first run / Finish setting up, and search. A fake Simkl API and a fake simkl_settings module stand in for the network and the sync code (simkl_settings.py is written elsewhere)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
import sys
import tempfile
import threading
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
import shared_files

ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.path.insert(0, str(BOOT / 'resources/lib'))
import accounts  # noqa: E402
import more_token  # noqa: E402
import portrait  # noqa: E402
import settings_page  # noqa: E402
import settings_search  # noqa: E402
import setup_items  # noqa: E402
import signin_dialogs as sd  # noqa: E402
import simkl_api  # noqa: E402
import simkl_page_ui as ui  # noqa: E402
import simkl_signin_ui as flow  # noqa: E402
import watch_history_ui as wh  # noqa: E402
import watch_history_choice as wc  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, shared_files.path(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


win_accounts = load('win_accountspage', 'migration/windows/ui/accountspage.py')
win_simkl = load('win_simklpage', 'migration/windows/ui/simklpage.py')
win_signin = load('win_signin', 'migration/windows/ui/signin.py')
win_onboarding = load('win_onboarding', 'migration/windows/ui/onboarding.py')
import reimagined_wordsui as wordsui
wordsui.read_in_english(win_onboarding, 'page')
SVC = {s['key']: s for s in accounts.SERVICES}
TOKEN = 'tok-SECRET-123'


def parse(text):
    return ET.fromstring(text.split('?>', 1)[1] if text.startswith('<?xml') else text)


def ids(root):
    return [c.get('id') for c in root.iter('control') if c.get('id')]


class FakeSettings(object):
    """The simkl_settings module as the sync code will expose it."""
    def __init__(self):
        self.values = {}
        self.synced = []
        self.when = 0

    def get(self, profile, key):
        return self.values.get(key, ui.DEFAULTS[key])

    def set(self, profile, key, value):
        self.values[key] = value

    def last_sync(self, profile):
        return self.when

    def sync_now(self, profile):
        self.synced.append(profile)


class FakeApi(object):
    """simkl_api with a scripted PIN flow; remembers what was saved."""
    Problem = simkl_api.Problem

    def __init__(self, polls=(('signed_in', TOKEN),), client='cid', start=None, name='user_a', saved_ok=True):
        self.polls, self.client, self.start, self.name, self.saved_ok = list(polls), client, start, name, saved_ok
        self.saved = []
        self.asked = 0

    def client_id(self):
        return self.client

    def start_device(self, request=None):
        if isinstance(self.start, Exception):
            raise self.start
        self.asked += 1
        return {'device_code': 'DEV', 'user_code': '8F3K-QX2M', 'verification_url': 'https://simkl.com/pin', 'verification_url_complete': 'https://simkl.com/pin/8F3KQX2M',
                'expires_in': 900, 'interval': 2}

    def poll_device(self, device_code, request=None):
        state, token = self.polls.pop(0) if len(self.polls) > 1 else self.polls[0]
        return state, ({'access': token, 'refresh': 'REFRESH-1', 'expires_at': 12345} if state == 'signed_in' else {})

    def save_token(self, profile, token, account='', refresh='', expires_at=0):
        self.saved.append((token, account, refresh, expires_at))
        return self.saved_ok

    def account(self, profile, request=None):
        return self.name


class Sheets(object):
    """choose(): the code sheet answers `code_answer` (the worker closes it by itself in real life); a choice sheet answers from `answers`."""
    def __init__(self, answers=(), wait_for_close=True):
        self.specs, self.answers, self.wait = [], list(answers), wait_for_close
        self.closed = threading.Event()

    def __call__(self, spec):
        self.specs.append(spec)
        if spec.get('signin'):
            if self.wait:
                self.closed.wait(5)
            return -1
        return self.answers.pop(0) if self.answers else -1

    def close(self):
        self.closed.set()


def run_flow(api, sheets, **kw):
    notes = []
    result = flow.run(sheets, sheets.close, lambda *a: notes.append(a), profile='p', sleep=lambda s: None, api=api, **kw)
    return result, notes


class AccountsGroup(unittest.TestCase):
    def test_trakt_moved_into_watch_history_with_simkl(self):
        self.assertEqual(accounts.SECTIONS[accounts.WATCH], 'Watch history')
        self.assertEqual([s['key'] for s in accounts.SERVICES if s['section'] == accounts.WATCH], ['trakt', 'simkl'])
        self.assertEqual([s['key'] for s in accounts.SERVICES if s['section'] == accounts.STORAGE], ['drive', 'premiumize'])

    def test_simkl_row_not_signed_in_and_signed_in(self):
        out = accounts.status(SVC['simkl'], True, lambda k: '', own=lambda k: False)
        self.assertEqual((out['signed'], out['text'], out['button']), (False, 'Not signed in', 'Sign in'))
        self.assertIn('simkl_signin_page', out['action'])
        on = accounts.status(SVC['simkl'], True, lambda k: '', own=lambda k: k == 'simkl', simkl_name='user_a')
        self.assertEqual((on['signed'], on['text'], on['button']), (True, 'user_a \u00b7 syncing', ''))
        self.assertIn('simkl_page', on['action'])
        self.assertEqual(accounts.status(SVC['simkl'], True, lambda k: '', own=lambda k: True)['text'], 'Signed in')

    def test_both_services_can_be_on_and_trakt_is_unchanged(self):
        reader = lambda k: {'user': 'kappa', 'authorization': 't'}.get(k, '')
        trakt = accounts.status(SVC['trakt'], True, reader, own=lambda k: k == 'simkl')
        self.assertEqual((trakt['signed'], trakt['text']), (True, 'kappa'))
        self.assertTrue(accounts.status(SVC['simkl'], True, reader, own=lambda k: k == 'simkl')['signed'])

    def test_sign_in_again_shows_on_the_accounts_row_and_the_simkl_page(self):
        row = accounts.status(SVC['simkl'], True, lambda k: '', own=lambda k: True, simkl_name='user_a', simkl_again=True)
        self.assertEqual((row['signed'], row['text'], row['action']), (False, 'Sign in again', SVC['simkl']['sign_in']))
        self.assertTrue(row['attention'])
        self.assertEqual(accounts.status(SVC['simkl'], True, lambda k: '', own=lambda k: False, simkl_again=True)['text'], 'Not signed in')
        card = ui.props('p', now=1000, module=FakeSettings(), name='user_a', use='simkl', again=True)
        self.assertIn('Sign in again', card['card.line'])
        self.assertNotIn('last sync', card['card.line'])

    def test_simkl_is_a_letter_tile(self):
        self.assertEqual((SVC['simkl']['letter'], SVC['simkl']['tint']), ('S', 'FFD1D1D6'))

    def test_phone_accounts_page_has_the_group_the_rows_and_unique_ids(self):
        text = settings_page.accounts_page(portrait)
        root = parse(text)
        found = ids(root)
        self.assertEqual(len(found), len(set(found)))
        for n in (4, 6):
            self.assertIn(str(9600 + n), found)
        self.assertIn('Watch history', text)
        self.assertIn('Only one is in use at a time. The other one waits.', text); self.assertNotIn('can both be on', text)
        self.assertIn('brand_simkl.png', text)

    def test_windows_accounts_page_has_watch_history_and_optional_keeps_subtitles(self):
        text = win_accounts.page()
        root = parse(text)
        found = [i for i in ids(root) if i != '9631']      # 9631 is shared by the third playlist row and Subtitles (already so before Simkl)
        self.assertEqual(len(found), len(set(found)))
        self.assertIn('9604', found)
        self.assertIn('9606', found)
        self.assertIn('9631', ids(root))
        self.assertLess(text.index('WATCH HISTORY'), text.index('OPTIONAL'))
        self.assertLess(text.index('OPTIONAL'), text.index('Subtitles'))
        self.assertIn('brand_simkl.png', text)


class SignInSheet(unittest.TestCase):
    def test_spec_and_both_windows(self):
        self.assertEqual(sd.SIMKL_SIGNIN['title'], 'Sign in to Simkl')
        self.assertIn('simkl.com/pin', sd.SIMKL_SIGNIN['sub'])
        self.assertIn('portrait/IOSSignInSimkl.xml', sd.files(portrait))
        phone = sd.window(portrait, sd.SIMKL_SIGNIN)
        pc = win_signin.window(sd.SIMKL_SIGNIN)
        for text in (phone, pc):
            root = parse(text)
            found = ids(root)
            self.assertEqual(len(found), len(set(found)))
            for ident in ('1003', '1004'):
                self.assertIn(ident, found)
            self.assertIn('Sign in to Simkl', text)
            self.assertIn('YOUR CODE', text)
            self.assertIn('Open link', text)
            self.assertIn('[B]S[/B]', text)
        self.assertIn('Copy code', pc)
        self.assertNotIn('Copy code', phone)
        self.assertIn('on your phone or computer', pc)
        self.assertIn(sd.SIMKL_SIGNIN, win_signin.specs())


class SignInFlow(unittest.TestCase):
    def test_pin_spec_is_the_code_sheet(self):
        spec = flow.pin_spec('8F3K-QX2M', 900, can_open=True)
        self.assertEqual(spec['heading'], 'Sign in to Simkl')
        self.assertEqual((spec['signin']['window'], spec['signin']['code'], spec['signin']['expires']), ('IOSSignInSimkl.xml', '8F3K-QX2M', 'Works for 15 minutes'))
        self.assertEqual(spec['button'], 'Cancel')
        self.assertIn('Open link', [r['label'] for r in spec['rows']])

    def test_signed_in_saves_the_token_and_the_name_and_says_done(self):
        api = FakeApi()
        sheets = Sheets()
        result, notes = run_flow(api, sheets)
        self.assertEqual(result, 'signed-in')
        self.assertEqual(api.saved, [(TOKEN, '', 'REFRESH-1', 12345), (TOKEN, 'user_a', 'REFRESH-1', 12345)])
        self.assertEqual([s['heading'] for s in sheets.specs], ['Sign in to Simkl', 'Signed in to Simkl'])
        self.assertIn('user_a', sheets.specs[-1]['sub'])
        self.assertIn('Done', sheets.specs[-1]['button'])
        self.assertNotIn(TOKEN, repr(sheets.specs) + repr(notes))

    def test_not_set_up_says_so_and_asks_nothing(self):
        api = FakeApi(client='')
        sheets = Sheets()
        result, notes = run_flow(api, sheets)
        self.assertEqual(result, 'not-set-up')
        self.assertEqual(sheets.specs[0]['heading'], 'Simkl is not set up yet')
        self.assertEqual((api.asked, api.saved), (0, []))
        # the real module with no client id: nothing raises, nothing is requested
        self.assertEqual(flow.run(Sheets(), lambda: None, lambda *a: None, request=lambda *a: 1 / 0, api=types.SimpleNamespace(client_id=lambda: '')), 'not-set-up')

    def test_not_set_up_inside_start_device(self):
        api = FakeApi(start=simkl_api.Problem('Simkl is not set up yet.', 'not_set_up'))
        result, _ = run_flow(api, Sheets())
        self.assertEqual(result, 'not-set-up')

    def test_expired_offers_a_new_code_and_can_then_sign_in(self):
        api = FakeApi(polls=[('expired', ''), ('signed_in', TOKEN)])
        sheets = Sheets(answers=[0, -1])      # Get a new code, then (the signed-in sheet) Done
        result, _ = run_flow(api, sheets)
        self.assertEqual(result, 'signed-in')
        self.assertEqual(api.asked, 2)
        self.assertEqual([s['heading'] for s in sheets.specs], ['Sign in to Simkl', 'That code ran out', 'Sign in to Simkl', 'Signed in to Simkl'])
        self.assertIn('Get a new code', [r['label'] for r in sheets.specs[1]['rows']])

    def test_slow_down_adds_five_seconds_to_the_wait(self):
        api = FakeApi(polls=[('slow_down', ''), ('waiting', ''), ('signed_in', TOKEN)])
        sleeps = []
        sheets = Sheets()
        result = flow.run(sheets, sheets.close, lambda *a: None, profile='p', sleep=sleeps.append, api=api)
        self.assertEqual(result, 'signed-in')
        self.assertEqual(len(sleeps), 14)      # 2 s, then 7 s (2 + 5) after slow_down: two more polls at 7 s each

    def test_invalid_client_stops_and_says_not_set_up(self):
        api = FakeApi(polls=[('invalid_client', '')])
        sheets = Sheets(answers=[-1])
        result, notes = run_flow(api, sheets)
        self.assertEqual(result, 'not-set-up')
        self.assertEqual(sheets.specs[-1]['heading'], 'Simkl is not set up yet')
        self.assertEqual(api.saved, [])

    def test_expired_and_cancelled_on_the_expired_sheet(self):
        result, _ = run_flow(FakeApi(polls=[('expired', '')]), Sheets(answers=[-1]))
        self.assertEqual(result, 'expired')

    def test_network_errors_say_so_and_offer_try_again(self):
        api = FakeApi(polls=[('error', '')])
        sheets = Sheets(answers=[-1])
        result, _ = run_flow(api, sheets)
        self.assertEqual(result, 'network')
        self.assertEqual(sheets.specs[1]['heading'], "Can't reach Simkl")
        self.assertIn('Try again', [r['label'] for r in sheets.specs[1]['rows']])
        self.assertEqual(api.saved, [])

    def test_cannot_start_the_pin(self):
        api = FakeApi(start=simkl_api.Problem('Simkl could not be reached.', 'network'))
        sheets = Sheets(answers=[-1])
        result, _ = run_flow(api, sheets)
        self.assertEqual((result, sheets.specs[0]['heading']), ('network', "Can't reach Simkl"))

    def test_cancel_stops_the_polling_and_saves_nothing(self):
        api = FakeApi(polls=[('waiting', '')])
        sheets = Sheets(wait_for_close=False)      # the person presses Cancel at once
        result, _ = run_flow(api, sheets)
        self.assertEqual(result, 'canceled')
        self.assertEqual(api.saved, [])

    def test_open_link_opens_simkl_pin_and_keeps_the_sheet(self):
        opened = []
        api = FakeApi(polls=[('waiting', '')])
        answers = iter([1, -1])
        sheets = Sheets(wait_for_close=False)
        sheets.__class__ = type('S', (Sheets,), {'__call__': lambda self, spec: (self.specs.append(spec) or next(answers)) if spec.get('signin') else -1})
        flow.run(sheets, sheets.close, lambda *a: None, profile='p', sleep=lambda s: None, api=api, open_link=opened.append)
        self.assertEqual(opened, ['https://simkl.com/pin/8F3KQX2M'])

    def test_the_real_api_with_no_client_id_never_crashes(self):
        old = simkl_api.SIMKL_CLIENT_ID
        simkl_api.SIMKL_CLIENT_ID = ''
        try:
            import os
            env = os.environ.pop('SIMKL_CLIENT_ID', None)
            sheets = Sheets()
            self.assertEqual(flow.run(sheets, sheets.close, lambda *a: None), 'not-set-up')
            if env is not None:
                os.environ['SIMKL_CLIENT_ID'] = env
        finally:
            simkl_api.SIMKL_CLIENT_ID = old


class OneAtATime(unittest.TestCase):
    def test_the_first_signed_in_service_is_in_use_by_itself(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(wc.active(folder, False, False), '')
            self.assertEqual(wc.active(folder, False, True), 'simkl')      # Simkl first: it stays in use when Trakt signs in later
            self.assertEqual(wc.read(folder), 'simkl')
            self.assertEqual(wc.active(folder, True, True), 'simkl')
            self.assertEqual(wc.active(folder, True, False), 'trakt')      # Simkl signed out: Trakt takes over
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(wc.active(folder, True, True), 'trakt')      # a tie goes to Trakt

    def test_turning_one_on_turns_the_other_off(self):
        with tempfile.TemporaryDirectory() as folder:
            wc.resolve(folder, True, True)
            self.assertEqual(wc.tap(folder, 'simkl', True, True), 'simkl')
            self.assertEqual(wc.active(folder, True, True), 'simkl')
            self.assertEqual(wc.tap(folder, 'simkl', True, True), '')      # the one in use turned off: both paused
            self.assertEqual(wc.read(folder), 'off')
            self.assertEqual(wc.active(folder, True, True), '')
            self.assertEqual(wc.tap(folder, 'trakt', True, True), 'trakt')
            self.assertEqual(wc.tap(folder, 'simkl', True, False), 'trakt')      # not signed in: does nothing
            self.assertTrue(wc.set_active(folder, 'trakt') and not wc.set_active(folder, 'nope'))

    def test_rows_say_in_use_and_paused(self):
        self.assertEqual(wc.rows({'trakt': True, 'simkl': True}, 'trakt'),
                         {'trakt': {'pill': 'on', 'sub': 'In use'}, 'simkl': {'pill': 'off', 'sub': 'Paused \u00b7 Trakt is in use'}})
        self.assertEqual(wc.rows({'simkl': True}, 'off')['simkl'], {'pill': 'off', 'sub': 'Paused'})
        self.assertEqual(wc.rows({'trakt': False, 'simkl': False}, ''), {})

    def test_accounts_properties_carry_the_switch(self):
        states = [{'signed': s['key'] in ('trakt', 'simkl'), 'text': {'trakt': 'kappa', 'simkl': 'user_a \u00b7 syncing'}.get(s['key'], ''), 'button': '', 'action': ''} for s in accounts.SERVICES]
        props = accounts.properties(states, 'Kodi', use='trakt')
        n, m = [i for i, s in enumerate(accounts.SERVICES, 1) if s['key'] in ('trakt', 'simkl')]
        self.assertEqual((props['acct.%d.pill' % n], props['acct.%d.text' % n]), ('on', 'kappa \u00b7 In use'))
        self.assertEqual((props['acct.%d.pill' % m], props['acct.%d.text' % m]), ('off', 'Paused \u00b7 Trakt is in use'))
        self.assertEqual(accounts.properties(states, 'Kodi')['acct.%d.pill' % m], '')      # no choice given: no switch
        for text in (settings_page.accounts_page(portrait), win_accounts.page()):
            self.assertIn('acct.%d.pill' % m, text)
            self.assertIn(str(settings_page.PILL_BASE + m), text)
            self.assertIn('toggle_on.png', text)

    def test_the_menu_says_which_is_in_use(self):
        rows = wh.spec({'trakt': True, 'simkl': True}, {'simkl': 'user_a'}, 'simkl')['rows']
        self.assertEqual([r['detail'] for r in rows], ['Signed in \u00b7 Paused', 'user_a \u00b7 In use'])


class SimklPage(unittest.TestCase):
    def test_props_with_defaults_when_simkl_settings_is_missing(self):
        original, ui.settings = ui.settings, lambda: None      # simkl_settings (the sync code's module) is not there
        try:
            out = ui.props('p', now=1000, name='user_a', use='simkl')
            self.assertEqual((ui.get('p', 'mark'), ui.flip('p', 'mark')), (True, True))      # nothing to save to: the switch stays as it is
        finally:
            ui.settings = original
        self.assertEqual(out['card.name'], 'user_a')
        self.assertEqual(out['card.line'], 'Signed in \u00b7 Nothing yet')      # an empty history shows cleanly
        self.assertEqual([out['row.%d.on' % n] for n in range(1, 6)], ['on', 'on', 'on', 'on', 'off'])
        self.assertEqual((out['row.6.name'], out['row.7.name'], out['row.7.kind']), ('Sync now', 'Sign out', 'danger'))
        self.assertEqual([out['row.%d.name' % n] for n in range(1, 6)], ['Use Simkl', 'Mark what I watch', 'Resume points', 'Import watched history', 'Simkl lists on Home'])
        self.assertEqual([out['row.%d.dim' % n] for n in range(1, 8)], [''] * 7)

    def test_paused_while_trakt_is_in_use(self):
        out = ui.props('p', now=1000, module=FakeSettings(), name='user_a', use='trakt')
        self.assertEqual(out['card.line'], 'Paused \u00b7 Trakt is in use')
        self.assertEqual((out['row.1.name'], out['row.1.on'], out['row.1.dim']), ('Use Simkl', 'off', ''))
        self.assertEqual([out['row.%d.dim' % n] for n in range(2, 7)], ['true'] * 5)      # the switches wait until Simkl is in use
        self.assertEqual(out['row.7.dim'], '')

    def test_use_simkl_switch_turns_trakt_off(self):
        with tempfile.TemporaryDirectory() as folder:
            wc.write(folder, 'trakt')
            self.assertEqual(ui.use_of(folder, trakt=True), 'trakt')
            ui.tap(ui.USE, folder, None, lambda *a: None, FakeSettings(), trakt=True)
            self.assertEqual(wc.read(folder), 'simkl')
            self.assertEqual(ui.props(folder, now=0, module=FakeSettings(), name='x', use=ui.use_of(folder, trakt=True))['row.1.on'], 'on')

    def test_last_sync_line(self):
        fake = FakeSettings()
        fake.when = 880
        self.assertEqual(ui.props('p', now=1000, module=fake, name='user_a', use='simkl')['card.line'], 'Signed in \u00b7 last sync 2 min ago')
        self.assertEqual((ui.ago(0), ui.ago(990, 1000), ui.ago(1, 3 * 3600 + 1), ui.ago(1, 86400 * 3 + 1)), ('Nothing yet', 'just now', '3 h ago', '3 days ago'))

    def test_a_switch_flips_and_is_saved(self):
        fake = FakeSettings()
        self.assertTrue(ui.flip('p', 'home_lists', fake))
        self.assertFalse(ui.flip('p', 'mark', fake))
        self.assertEqual(fake.values, {'home_lists': True, 'mark': False})
        self.assertEqual(ui.props('p', now=0, module=fake, name='x', use='simkl')['row.5.on'], 'on')

    def test_sync_now_asks_for_a_sync(self):
        fake, notes = FakeSettings(), []
        self.assertEqual(ui.tap(ui.SYNC_NOW, 'p', None, lambda *a: notes.append(a), fake), '')
        self.assertEqual(fake.synced, ['p'])
        self.assertEqual(notes[0][1], 'Syncing with Simkl')

    def test_sign_out_asks_first_and_removes_only_simkl(self):
        with tempfile.TemporaryDirectory() as folder:
            more_token.save('simkl', {'access': TOKEN, 'account': 'user_a'}, folder)
            more_token.save('premiumize', {'access': 'pm'}, folder)
            notes, asked = [], []
            cancel = lambda spec: (asked.append(spec), -1)[1]
            api = types.SimpleNamespace(sign_out=lambda profile: simkl_api.sign_out(folder))
            self.assertEqual(ui.tap(ui.SIGN_OUT, folder, cancel, lambda *a: notes.append(a), api=api), '')
            self.assertTrue(more_token.has('simkl', folder))           # Cancel: nothing happened
            self.assertEqual(asked[0]['heading'], 'Sign out of Simkl?')
            self.assertEqual(ui.tap(ui.SIGN_OUT, folder, lambda spec: 0, lambda *a: notes.append(a), api=api), 'close')
            self.assertFalse(more_token.has('simkl', folder))
            self.assertTrue(more_token.has('premiumize', folder))
            self.assertNotIn(TOKEN, repr(notes))

    def test_layouts_carry_the_window_contract(self):
        props = ['card.name', 'card.line'] + ['row.%d.%s' % (n, k) for n in range(1, 8) for k in ('name', 'sub', 'kind', 'on', 'dim', 'tint', 'icon')]
        for name, text in (('phone', settings_page.simkl_page(portrait)), ('windows', win_simkl.page())):
            root = parse(text)
            found = ids(root)
            self.assertEqual(len(found), len(set(found)), name)
            for ident in ('9001', '9611', '9612', '9613', '9614', '9615', '9616', '9617'):
                self.assertIn(ident, found, name)
            self.assertEqual(root.findtext('defaultcontrol'), '9611')
            for prop in props:
                self.assertIn('Window().Property(%s)' % prop, text, '%s lacks %s' % (name, prop))
            for word in ('toggle_on.png', 'toggle_off.png', 'FFFF453A', 'brand_simkl.png'):
                self.assertIn(word, text, name)
        self.assertIn('portrait/IOSSimkl.xml', settings_page.files(portrait, lambda n: '<window />'.encode() if False else '<window><controls /></window>'))

    def test_the_page_is_registered_and_the_windows_script_installs_it(self):
        default = load('default_q', 'migration/bundled-bootstrap/default.py')
        for page in ('simkl_page', 'simkl_signin_page', 'watch_history_page'):
            self.assertIn(page, default.PAGES)
            self.assertTrue((BOOT / (page + '.py')).is_file())
        self.assertIn('simklpage.py', (ROOT / 'scripts/windows_apply_ui.py').read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as skin:
            (Path(skin) / '1080i').mkdir()
            self.assertEqual(win_simkl.install(skin), ['IOSSimkl.xml'])
            self.assertEqual(win_simkl.install(skin), [])


class WatchHistoryStep(unittest.TestCase):
    def test_row_reads_watch_history_and_opens_the_menu(self):
        row = {i[0]: i for i in setup_items.ITEMS}['trakt']
        self.assertEqual((row[1], row[2], row[3]), ('Watch history', 'Trakt or Simkl', False))      # never required
        self.assertIn('watch_history_page', row[-1])
        self.assertEqual({i[0]: i for i in setup_items.items(True)}['trakt'][1], 'Watch history')

    def test_done_when_either_is_signed_in(self):
        def state(**kw):
            return setup_items.states_from(True, 'signed', kw.pop('trakt', False), 2, **kw)['trakt']
        self.assertEqual(state(trakt=True), setup_items.DONE)
        self.assertEqual(state(simkl_signed=True, installed_trakt=False), setup_items.DONE)
        self.assertEqual(state(), setup_items.TODO)
        self.assertEqual(state(installed_trakt=False, simkl_ready=True), setup_items.TODO)
        self.assertEqual(state(installed_trakt=False), setup_items.UNKNOWN)

    def test_it_never_blocks_continue(self):
        import onboarding_page as page
        import firstrun
        for keys, windows in ((page.KEYS, False), (page.KEYS_WINDOWS, True)):
            self.assertIn('trakt', keys)
            self.assertEqual(firstrun.primary({'drive': 'done'}, windows), 'Continue')      # first-run-signin board: any one step done lets the white button say Continue
        card = setup_items.Tracker(windows=False).update({'trakt': setup_items.TODO, 'drive': setup_items.DONE, 'alldebrid': setup_items.DONE, 'notify': setup_items.DONE}, 0)
        self.assertEqual(card['KodiIOS.Setup.1.tag'], 'OPTIONAL')

    def test_first_run_pages_say_watch_history(self):
        import onboarding_page as page
        for text in (page.page(portrait), win_onboarding.page()):
            self.assertIn('WATCH HISTORY', text)                  # the group (first-run-signin board, 2026-12-22); its row is "Trakt or Simkl"
            self.assertIn('[B]Trakt or Simkl[/B]', text)
            self.assertIn('Marks what you watch', text)
            self.assertIn('Choose ›', text)
            self.assertNotIn('History and picks', text)
        parse(win_onboarding.navigate(win_onboarding.page()))

    def test_menu_offers_both_and_opens_each_sign_in(self):
        spec = wh.spec({'trakt': False, 'simkl': False})
        self.assertEqual([r['label'] for r in spec['rows']], ['Trakt', 'Simkl'])
        self.assertEqual((spec['heading'], spec['button']), ('Watch history', 'Done'))
        self.assertEqual([r['status'] for r in spec['rows']], ['add', 'add'])
        went, answers = [], iter([1, 0, -1])
        signed = {'trakt': False, 'simkl': False}
        wh.run(lambda s: next(answers), went.append, lambda: signed)
        self.assertEqual(went, [wh.SIMKL_SIGN_IN, wh.TRAKT_SIGN_IN])

    def test_a_signed_in_service_opens_its_page_and_done_always_leaves(self):
        went = []
        answers = iter([1, -1])
        opened = wh.run(lambda s: next(answers), went.append, lambda: {'trakt': False, 'simkl': True}, {'simkl': 'user_a'})
        self.assertEqual((opened, went), (['simkl'], [wh.SIMKL_MANAGE]))
        self.assertEqual(wh.spec({'simkl': True}, {'simkl': 'user_a'})['rows'][1]['detail'], 'user_a')
        self.assertTrue(wh.done({'simkl': True}) and wh.done({'trakt': True}) and not wh.done({}))


class Search(unittest.TestCase):
    def test_simkl_and_watch_history_are_found(self):
        import settings_find
        entries = settings_search.page_entries(settings_page)
        for query, label in (('simkl', 'Simkl'), ('watch history', 'Watch history'), ('trakt', 'Trakt')):
            self.assertIn(label, [r[0] for r in settings_find.search(entries, query)], query)
        found = dict((r[0], r) for r in settings_find.search(entries, 'simkl'))
        self.assertIn('simkl_page', found['Simkl'][2])
        self.assertIn('Mark what I watch', [r[0] for r in settings_find.search(entries, 'mark what')])


if __name__ == '__main__':
    unittest.main()
