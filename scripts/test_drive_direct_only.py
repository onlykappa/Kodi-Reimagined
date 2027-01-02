"""Direct-only Google grants, callers, packaging guards and retired-auth hygiene."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import hashlib
import json
import re
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError
import shared_files

ROOT = Path(__file__).resolve().parents[1]
LIB = shared_files.LIB
sys.path.insert(0, str(LIB))
sys.path.insert(0, str(ROOT / 'scripts'))
import accounts
import driveupload
import google_direct
import drive_direct_patch


class Home:
    def __init__(self): self.values = {}
    def setProperty(self, name, value): self.values[name] = value
    def clearProperty(self, name): self.values.pop(name, None)
    def getProperty(self, name): return self.values.get(name, '')


class Refresh(unittest.TestCase):
    def setUp(self):
        self.home = Home()
        self.gui = types.SimpleNamespace(Window=lambda _: self.home)
        self.mark = 'KodiIOS.DriveSignedOut'

    def test_unknown_token_never_reaches_network_and_marks_the_existing_signout_path(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, {'xbmcgui': self.gui}), patch.object(google_direct, '_post') as post:
            with self.assertRaises(HTTPError) as raised:
                google_direct.refresh('old-grant', cfg=('example-id', 'example-secret'), path=str(Path(tmp)/'state.json'))
            self.assertEqual(raised.exception.code, 401)
            self.assertEqual(self.home.getProperty(self.mark), accounts.token_mark('old-grant'))
            post.assert_not_called()
        source = ROOT/'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_watch_dialog.py'
        tree = ast.parse(source.read_text())
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'drive_note')
        env = {'_w': lambda english: english}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])), str(source), 'exec'), env)
        with patch.dict(sys.modules, {'xbmcgui': self.gui}):
            self.assertIn('Google Drive needs you to sign in again', env['drive_note']())

    def caller(self, relative, direct):
        source = shared_files.path(relative)
        tree = ast.parse(source.read_text())
        fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == 'refresh')
        imports = [a.asname or a.name.split('.')[0] for n in ast.walk(fn) if isinstance(n, ast.Import) for a in n.names]
        self.assertNotIn('urllib', imports)  # ISSUE-562: dotted imports bind the root name locally.
        send = Mock(side_effect=AssertionError('unexpected network sender'))
        env = {'json': json, 'xbmcgui': self.gui, 'driveupload': driveupload, 'send': send,
               'xbmc': types.SimpleNamespace(log=lambda *a: None, LOGINFO=1)}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[fn], type_ignores=[])), str(source), 'exec'), env)
        with patch.dict(sys.modules, {'clouddrive.common.remote': types.SimpleNamespace(google_direct=direct), 'xbmcgui': self.gui}):
            try: result = env['refresh']('old-grant')
            finally: send.assert_not_called()
        return result

    def test_background_and_library_reject_unknown_grants_without_network(self):
        for path in ['migration/bundled-bootstrap/service.py', 'migration/bundled-bootstrap/resources/lib/drivelibrary.py']:
            with self.subTest(path=path):
                direct = types.SimpleNamespace(owns=lambda _: False, refresh=Mock(side_effect=AssertionError('unknown grant sent')))
                with self.assertRaises(driveupload.SignedOut): self.caller(path, direct)
                direct.refresh.assert_not_called()
                self.assertEqual(self.home.getProperty(self.mark), accounts.token_mark('old-grant'))

    def test_both_callers_keep_success_refusal_and_transient_failure_semantics(self):
        for path in ['migration/bundled-bootstrap/service.py', 'migration/bundled-bootstrap/resources/lib/drivelibrary.py']:
            with self.subTest(path=path):
                self.home.setProperty(self.mark, 'old')
                direct = types.SimpleNamespace(owns=lambda _: True, refresh=lambda _: {'access_token': 'new', 'expires_in': 3000})
                self.assertEqual(self.caller(path, direct)['access_token'], 'new')
                self.assertFalse(self.home.getProperty(self.mark))
                for code in [400, 401, 503]:
                    direct.refresh = Mock(side_effect=HTTPError('https://example.invalid', code, 'failure', {}, None))
                    error = driveupload.SignedOut if code < 500 else driveupload.RefreshBusy
                    with self.assertRaises(error): self.caller(path, direct)


class Packaging(unittest.TestCase):
    def test_pinned_auth_files_fail_closed_if_changed_or_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/'script.module.clouddrive.common'
            for name in drive_direct_patch.PINNED:
                p = folder/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_text('changed upstream\n')
            with self.assertRaisesRegex(AssertionError, 'Unexpected Drive source'):
                drive_direct_patch.replacements(folder)

    def test_direct_replacements_remove_alternative_code_and_keep_save_tail(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)/'script.module.clouddrive.common'; pins = {}
            for name in drive_direct_patch.PINNED:
                p = folder/name; p.parent.mkdir(parents=True, exist_ok=True)
                body = '# Fixture license header\nimport time\n'
                if '/remote/' in name:
                    body += 'class Signin(object):\n    def create_pin(self, name, request_params=None, own_client=False): return name, own_client\n'
                elif name.endswith('/settings.xml'):
                    body = '<settings>\n<setting label="32033" id="obsolete_endpoint" default="https://example.invalid"/>\n</settings>\n'
                elif name.endswith('/ui/signin.py'):
                    body += 'class AccountSignin(object):\n    def _run(self):\n        self._progress_dialog.update(25, self._text(32064))\n        return account\n'
                p.write_bytes(body.encode()); pins[name] = hashlib.sha256(p.read_bytes()).hexdigest()
            for name, start, old, _ in drive_direct_patch.LINES:
                p = folder/name; p.parent.mkdir(parents=True, exist_ok=True)
                with open(p, 'a', newline='\n') as f: f.write(start + ('' if old in start else old).rstrip('\n') + '\n')
            with patch.dict(drive_direct_patch.PINNED, pins):
                changed = drive_direct_patch.replacements(folder)
            for name, original, replacement in changed:
                if name in drive_direct_patch.PINNED and name.endswith('.py'):
                    self.assertTrue(replacement.startswith(b'# Fixture license header'))
                    compile(replacement, name, 'exec')
                if name.endswith('/remote/signin.py'):
                    env = {}; direct = types.SimpleNamespace(TOKEN='https://example.invalid/token', create_pin=Mock(return_value={'url': 'https://example.invalid'}), refresh=Mock(), fetch=Mock())
                    with patch.dict(sys.modules, {'clouddrive.common.remote': types.SimpleNamespace(google_direct=direct), 'clouddrive.common.exception': types.SimpleNamespace(RequestException=RuntimeError)}):
                        exec(replacement, env)
                        instance = env['Signin']()
                        instance.create_pin('googledrive', None, own_client=True); instance.refresh_tokens('googledrive', 'owned')
                        self.assertEqual(instance.register_networks({'provider': 'googledrive'}), ['this phone'])
                        self.assertEqual(instance.create_pin('onedrive', None, own_client=False), ('onedrive', False))      # not Google's page
                    direct.refresh.assert_called_once_with('owned')

    def test_missing_build_client_shows_one_short_message_and_does_not_start_network(self):
        class Dialog:
            messages = []
            def ok(self, *args): self.messages.append(args)
        # Test the actual UI class prefix without importing third-party/Kodi modules.
        tree = ast.parse(drive_direct_patch.UI)
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef))
        env = {'google_direct': google_direct}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[])), 'direct-ui', 'exec'), env)
        progress = types.SimpleNamespace(close=Mock(), update=Mock(), iscanceled=lambda: False)
        provider = types.SimpleNamespace(create_pin=lambda params: google_direct.create_pin())
        common = types.SimpleNamespace(getLocalizedString=lambda ident: 'Signing in')
        monitor = types.SimpleNamespace(abortRequested=lambda: False, waitForAbort=lambda _: False)
        instance = env['GoogleAccountSignin'](provider, None, common, '', progress, progress, monitor)
        with patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Dialog=Dialog)}), patch.object(google_direct, 'config', return_value=None), patch.object(google_direct, '_post') as post:
            self.assertIsNone(instance.run())
            post.assert_not_called()
        self.assertEqual(Dialog.messages, [('Google Drive', 'Google Drive sign-in is not configured in this build.')])

    def refused(self, answer, when='code'):
        """Google's page said yes, the app trades the code and gets this answer. -> what happened, in its order"""
        tree = ast.parse(drive_direct_patch.UI)
        cls = next(n for n in tree.body if isinstance(n, ast.ClassDef))
        order, pin = [], {'pin': 'P', 'url': 'https://accounts.google.com/x'}
        session = {'code': 'c', 'error': '', 'redirect': 'http://127.0.0.1:1', 'verifier': 'v', 'server': Mock(), 'state': 's', 'began': 0}
        session.update({'code': '', 'error': 'access_denied'} if when == 'no' else {})
        sheet = types.SimpleNamespace(close=lambda: order.append('sheet closed'), show=Mock(), setProperty=Mock(), update=Mock(), iscanceled=lambda: False)
        env = {'google_direct': google_direct, 'time': types.SimpleNamespace(time=lambda: 0), 'QRDialogProgress': types.SimpleNamespace(create=lambda *a: sheet)}
        exec(compile(ast.fix_missing_locations(ast.Module(body=[cls], type_ignores=[])), 'direct-ui', 'exec'), env)
        progress = types.SimpleNamespace(close=Mock(), update=Mock(), iscanceled=lambda: False)
        provider = types.SimpleNamespace(create_pin=lambda params: pin, register_networks=Mock(), fetch_tokens_info=lambda info, request_params: google_direct.fetch(info, cfg=('id', 'secret')))
        common = types.SimpleNamespace(getLocalizedString=lambda ident: '%s %s' if ident == 32010 else '%s')
        monitor = types.SimpleNamespace(abortRequested=lambda: False, waitForAbort=lambda _: False)
        instance = env['GoogleAccountSignin'](provider, None, common, '', progress, progress, monitor)
        gui = types.SimpleNamespace(Dialog=lambda: types.SimpleNamespace(ok=lambda *words: order.append(words)), getCurrentWindowDialogId=lambda: 9999)
        with patch.dict(sys.modules, {'xbmcgui': gui}), patch.dict(google_direct.SESSIONS, {'P': session}), patch.object(google_direct, '_post', return_value=answer), \
                patch.object(google_direct, 'log') as log:
            self.assertIsNone(instance.run())
        self.assertIsNone(instance.ip_before_pin)      # the add-on's own error handler reads it
        return order, str(log.call_args_list)

    def test_a_refused_sign_in_says_one_plain_sentence_in_front_of_the_sheet(self):
        for answer in ((401, {'error': 'invalid_client'}), (400, {'error': 'invalid_grant'}), (200, {'access_token': 'only'})):
            order, log = self.refused(answer)
            self.assertEqual(order[:2], ['sheet closed', ('Google Drive', 'Google did not accept the sign-in. Try again. If it happens again, the app needs an update.')])
            self.assertEqual(sum(isinstance(o, tuple) for o in order), 1)
            self.assertIn('HTTP %d' % answer[0], log)

    def test_a_person_who_says_no_at_google_reads_that_it_stopped(self):
        order, _ = self.refused(None, when='no')
        self.assertEqual(order[:2], ['sheet closed', ('Google Drive', 'Sign-in stopped')])


FIXTURES = _os.environ.get('PROVIDER_FIXTURES', '')
CHILD = r'''
import json, sys, time, types
sys.dont_write_bytecode = True
library, plugin, shared = sys.argv[1:4]
sys.path[:0] = [library, plugin, shared]
props, saved = {}, []
class Any:
    def __init__(self, *a, **k): pass
    def __getattr__(self, name): return lambda *a, **k: ''
class Window(Any):
    def setProperty(self, k, v): props[k] = v
    def getProperty(self, k): return props.get(k, '')
    def clearProperty(self, k): props.pop(k, None)
class Addon(Any):
    def __init__(self, ident='plugin.googledrive'): self.ident = ident
    def getAddonInfo(self, k): return self.ident if k == 'id' else 'x'
    def getSetting(self, k): return ''
    def getLocalizedString(self, n): return '#%d %%s %%s' % n
for name, body in {'xbmc': dict(LOGDEBUG=0, LOGINFO=1, LOGWARNING=2, LOGERROR=3, log=lambda *a: None, getInfoLabel=lambda k: '21.3', Monitor=Any, Player=Any, getCondVisibility=lambda c: False, getSupportedMedia=lambda k: '.mkv|.mp4'),
                   'xbmcgui': dict(Window=Window, WindowXMLDialog=Any, Dialog=Any, DialogProgress=Any, DialogProgressBG=Any, ListItem=Any, ACTION_PREVIOUS_MENU=10, ACTION_NAV_BACK=92),
                   'xbmcaddon': dict(Addon=Addon), 'xbmcplugin': {}, 'xbmcvfs': dict(translatePath=lambda p: sys.argv[4])}.items():
    m = types.ModuleType(name); m.__dict__.update(body); sys.modules[name] = m
for name in ('pyqrcode', 'dateutil', 'dateutil.parser', 'dateutil.tz'):
    try: __import__(name)
    except ImportError: sys.modules[name] = types.ModuleType(name)
from clouddrive.common.remote import google_direct
from clouddrive.common.remote.provider import Provider
from clouddrive.common.remote import signin
from clouddrive.common.exception import RequestException, ExceptionUtils
from clouddrive.common.ui.errors import ErrorMessages
from clouddrive.common.ui import signin as ui, addon as page
from urllib.error import HTTPError
out = {}
tokens = {'access_token': 'a', 'refresh_token': 'made-up', 'expires_in': 1, 'date': 0}
class Accounts:
    def get_by_driveid(self, kind, drive, *a): return {'id': 'A', 'access_tokens': tokens}
    def save_account(self, account): saved.append(json.loads(json.dumps(account)))
class Drive(Provider):
    own_client_token_url = google_direct.TOKEN
    def _get_api_url(self): return 'https://example.invalid'
    def _get_request_headers(self): return None
drive = Drive('googledrive'); drive.configure(Accounts(), 'D')
google_direct.owns = lambda token, path=None: True
google_direct.config = lambda path=None: ('id', 'made-up')
asked = []
answer = [(200, {'access_token': 'new', 'expires_in': 3600})]
google_direct._post = lambda url, fields, **k: (asked.append(url), answer[0])[1]
out['renewed'] = drive.prepare_request('get', '/x').headers['authorization']
out['kept'] = saved[-1]['access_tokens']['refresh_token']
answer[0] = (400, {'error': 'invalid_grant'}); tokens.update(date=0, expires_in=1)
def attempt():
    try: drive.prepare_request('get', '/x')
    except Exception as e:
        m = ErrorMessages(Addon(), google_direct.TOKEN, google_direct.TOKEN).describe(e, True)
        return type(e).__name__, m.ask
    return 'worked'
out['first'] = attempt(); n = len(asked); props.clear()
out['again'] = attempt(); out['asked again'] = len(asked) - n; out['marked'] = bool(props.get('KodiIOS.DriveSignedOut'))
gone = RequestException('x', HTTPError('https://example.invalid', 404, 'gone', {}, None), 'Request URL: https://example.invalid/files', '{}')
out['a missing file'] = ErrorMessages(Addon(), google_direct.TOKEN, google_direct.TOKEN).describe(gone, True).ask
out['pin'] = drive.create_pin()['url'].split('?')[0]
other = Provider('onedrive'); calls = []
signin.Request = lambda url, body, headers, **k: types.SimpleNamespace(request_json=lambda: calls.append((url, body)) or {'pin': '1', 'password': '2'})
out['onedrive'] = other.create_pin(); out['onedrive asked'] = calls[0][1]
out['classes'] = [type(ui.AccountSignin(types.SimpleNamespace(name=n), None, None, '', None, None, None)).__name__ for n in ('googledrive', 'onedrive')]
# The add-on's own error handler with our sign-in: it reads attributes of it, and one was missing (build 1406: every refused sign-in ended in silence).
class Says(Any):
    def ok(self, *a): told.append(a)
told, failed = [], []
handler = page.CloudDriveAddon.__new__(page.CloudDriveAddon)
handler.__dict__.update(_signin=ui.AccountSignin(drive, None, None, '', None, None, None), _addon_params={}, _common_addon=Addon(), _addon_name='Google Drive', _addonid='plugin.googledrive', _addon_version='1',
                        _common_addon_version='1', _addon_url='plugin://x', _content_type='video', _dialog=Says(), _provider=drive)
handler.get_provider = lambda: drive
handler._handle_exception(OSError('no network'))
out['handler said'] = len(told)
print('RESULT' + json.dumps(out))
'''


@unittest.skipUnless(FIXTURES and (Path(FIXTURES)/'script.module.clouddrive.common.zip').is_file(), 'the published library is not on this PC')
class RealLibrary(unittest.TestCase):
    """The published library with our changes in, run with a stand-in for Kodi. Nothing goes over the network."""
    def test_google_and_the_others(self):
        import build_customized_ipa as build
        import addon_fixes
        with tempfile.TemporaryDirectory() as tmp:
            for name in ('script.module.clouddrive.common', 'plugin.googledrive'):
                addon_fixes.unpack(Path(FIXTURES)/(name + '.zip'), tmp)
            build.patch_drive(Path(tmp)); build.add_drive_direct(Path(tmp))
            child = Path(tmp)/'child.py'; child.write_text(CHILD, encoding='utf-8'); home = Path(tmp)/'home'; home.mkdir()
            done = subprocess.run([sys.executable, '-X', 'utf8', '-B', str(child), str(Path(tmp)/'script.module.clouddrive.common'), str(Path(tmp)/'plugin.googledrive'), str(LIB), str(home)],
                                  capture_output=True, text=True, encoding='utf-8', timeout=60)
        self.assertIn('RESULT', done.stdout, done.stderr[-2500:])
        out = json.loads(done.stdout.split('RESULT')[1])
        self.assertEqual((out['renewed'], out['kept']), ('Bearer new', 'made-up'))
        self.assertEqual(out['first'], ['RequestException', 'sign_in_again'])
        self.assertEqual((out['again'], out['asked again'], out['marked']), (['RequestException', 'sign_in_again'], 0, True))   # a final "no" is not asked again, and still shown
        self.assertIsNone(out['a missing file'])
        self.assertEqual(out['pin'], google_direct.AUTH)
        self.assertEqual(out['onedrive'], {'pin': '1', 'password': '2'}); self.assertIn('provider=onedrive', out['onedrive asked'])
        self.assertEqual(out['handler said'], 1)
        self.assertEqual(out['classes'], ['GoogleAccountSignin', 'MakersAccountSignin'])


# The retired Google sign-in server must not come back. Its own names are forbidden everywhere. Its host, a bare hosting domain, also carries real hosted films
# (hosted_sources.py reads such links), so that one is forbidden only where Drive sign-in lives or a package is put together.
RETIRED = ['signin' + '_server', 'sign-in' + '-server', 'signin' + '-server', 'patch_signin' + '_server']
RETIRED_HOST = 'workers' + '.dev'
SIGN_IN_PLACES = re.compile(r'migration/google-drive/|\.github/workflows/|migration/(?:.*/)?[^/]*(?:drive|google)[^/]*(?:/|$)|'
                            r'scripts/(?!test_)[^/]*(?:drive|google|build|patch|package)[^/]*$|scripts/windows_(?:payload|apply)[^/]*$', re.I)


def retired_in(name, data):
    """The retired words this file may not hold."""
    patterns = RETIRED + ([RETIRED_HOST] if SIGN_IN_PLACES.match(name) else [])
    data = data.lower()
    return [word for word in patterns if word.encode() in data]


class RepositoryHygiene(unittest.TestCase):
    def test_no_retired_auth_source_or_configuration_outside_historical_records(self):
        paths = subprocess.check_output(['git', 'ls-files', '--cached', '--others', '--exclude-standard', '-z'], cwd=ROOT).decode().split('\0')
        for name in paths:
            if not name or name in ('docs/ISSUES.md', 'docs/DECISIONS.md') or name.startswith('docs/archive/ISSUES-') or (Path(name).parent == Path('reports') and name.endswith('.json')): continue
            if name.startswith('migration/own-extractors/'): continue  # vendored upstream extractors (DEC-088): their own third-party hosts, not our retired sign-in server
            p = ROOT/name
            if not p.is_file(): continue
            data = p.read_bytes()
            if b'\0' in data[:8000]: continue  # Binary provider archives/images are not repository text source.
            self.assertEqual(retired_in(shared_files.name_of(p), data), [], name + ': retired auth reference')

    def test_the_check_still_catches_the_host_where_drive_signs_in(self):
        line = ('https://signin.someone.' + RETIRED_HOST).encode()
        for name in ('migration/bundled-bootstrap/resources/lib/google_direct.py', 'migration/google-drive/source-lock.json',
                     'migration/bundled-bootstrap/drive_accounts_page.py', 'scripts/drive_direct_patch.py', 'scripts/windows_payload.py',
                     'scripts/build_ios_config.py', '.github/workflows/windows-package.yml'):
            self.assertEqual(retired_in(name, line), [RETIRED_HOST], name)
        self.assertEqual(retired_in('migration/bundled-bootstrap/resources/lib/hosted_sources.py', line), [])
        self.assertEqual(retired_in('anything/at/all.txt', ('patch_signin' + '_server').encode())[-1], 'patch_signin' + '_server')

    def test_no_python_module_imports_the_retired_auth_module(self):
        retired = 'signin' + '_server'
        for p in [p for _, p in shared_files.walk()] + list((ROOT/'scripts').rglob('*.py')):
            text = p.read_text(encoding='utf-8', errors='replace')
            if retired not in text: continue      # an import has to spell it; parsing every file took five minutes
            tree = ast.parse(text)
            for n in ast.walk(tree):
                names = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ''] if isinstance(n, ast.ImportFrom) else []
                self.assertFalse(any(retired in name.split('.') for name in names), str(p.relative_to(ROOT)))

if __name__ == '__main__': unittest.main()
