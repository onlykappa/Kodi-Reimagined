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

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / 'migration/bundled-bootstrap/resources/lib'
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
        source = ROOT/relative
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
                if name.endswith('/ui/utils.py'):
                    body += 'class Helpers:\n    # Default sign-in configuration\n    obsolete = 1\n    @staticmethod\n    def get_cache_expiration_time(): pass\n'
                elif name.endswith('/settings.xml'):
                    body = '<settings>\n<setting label="32033" id="obsolete_endpoint" default="https://example.invalid"/>\n</settings>\n'
                elif name.endswith('/ui/signin.py'):
                    body += '        self._progress_dialog.update(25, self._text(32064))\n        return account\n'
                p.write_text(body); pins[name] = hashlib.sha256(p.read_bytes()).hexdigest()
            with patch.dict(drive_direct_patch.PINNED, pins):
                changed = drive_direct_patch.replacements(folder)
            for name, original, replacement in changed:
                if name.endswith('.py'):
                    self.assertTrue(replacement.startswith(b'# Fixture license header'))
                    compile(replacement, name, 'exec')
                if '/remote/' in name:
                    env = {}; direct = types.SimpleNamespace(create_pin=Mock(return_value={'url': 'https://example.invalid'}), refresh=Mock(), fetch=Mock())
                    with patch.dict(sys.modules, {'clouddrive.common.remote': types.SimpleNamespace(google_direct=direct)}):
                        exec(replacement, env)
                        instance = env['Signin']()
                        instance.create_pin('googledrive'); instance.refresh_tokens('googledrive', 'owned')
                        self.assertEqual(instance.register_networks({}), ['this phone'])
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
        instance = env['AccountSignin'](provider, None, common, '', progress, progress, monitor)
        with patch.dict(sys.modules, {'xbmcgui': types.SimpleNamespace(Dialog=Dialog)}), patch.object(google_direct, 'config', return_value=None), patch.object(google_direct, '_post') as post:
            self.assertIsNone(instance.run())
            post.assert_not_called()
        self.assertEqual(Dialog.messages, [('Google Drive', 'Google Drive sign-in is not configured in this build.')])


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
            self.assertEqual(retired_in(name, data), [], name + ': retired auth reference')

    def test_no_python_module_imports_the_retired_auth_module(self):
        retired = 'signin' + '_server'
        for p in list((ROOT/'migration').rglob('*.py')) + list((ROOT/'scripts').rglob('*.py')):
            tree = ast.parse(p.read_text())
            for n in ast.walk(tree):
                names = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ''] if isinstance(n, ast.ImportFrom) else []
                self.assertFalse(any(retired in name.split('.') for name in names), str(p.relative_to(ROOT)))


if __name__ == '__main__': unittest.main()
