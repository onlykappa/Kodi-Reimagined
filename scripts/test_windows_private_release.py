"""Publishing must never expose a private installer or publish failed evidence."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import windows_private_release as release


class PrivateRelease(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.setup = self.root / release.INSTALLER
        self.setup.write_bytes(b'test installer')
        self.evidence = self.root / 'result.json'
        self.result = {**release.NEEDS, 'version': '1.5', 'build': 241, 'setup': release.INSTALLER,
                       'setup_bytes': self.setup.stat().st_size,
                       'setup_sha256': hashlib.sha256(self.setup.read_bytes()).hexdigest()}
        self.evidence.write_text(json.dumps(self.result), encoding='utf-8')
        self.github = Mock(return_value=json.dumps({'private': True}))

    def publish(self, **options):
        return release.publish(self.evidence, self.setup, self.root / 'staging',
                               options.get('repo', release.REPOSITORY), 'a' * 40, 42, self.github)

    def test_public_or_wrong_repository_never_receives_a_release(self):
        with self.assertRaises(ValueError):
            self.publish(repo='onlykappa/Kodi-Reimagined')
        self.github.assert_not_called()
        self.github.return_value = json.dumps({'private': False})
        with self.assertRaises(ValueError):
            self.publish()
        self.assertEqual(self.github.call_count, 1)

    def test_failed_probe_and_changed_installer_never_receive_a_release(self):
        self.result['passed'] = False
        self.evidence.write_text(json.dumps(self.result), encoding='utf-8')
        with self.assertRaises(ValueError):
            self.publish()
        self.result['passed'] = True
        self.evidence.write_text(json.dumps(self.result), encoding='utf-8')
        self.setup.write_bytes(b'changed binary')
        with self.assertRaises(ValueError):
            self.publish()
        self.assertTrue(all(call.args[0][0] == 'api' for call in self.github.call_args_list))

    def test_evidence_that_lacks_one_thing_a_release_needs_is_refused(self):
        for name, value in release.NEEDS.items():
            for other in (None, False, 'left out, this is a test package'):
                with self.subTest(name=name, other=other):
                    self.evidence.write_text(json.dumps(dict(self.result, **{name: other})), encoding='utf-8')
                    with self.assertRaises(ValueError) as caught:
                        self.publish()
                    self.assertIn(name, str(caught.exception))
        self.assertTrue(all(call.args[0][0] == 'api' for call in self.github.call_args_list))

    def test_the_first_step_is_red_before_anything_is_built(self):
        whole = {'GITHUB_REPOSITORY': release.REPOSITORY, 'PACKAGE_KIND': release.pack.RELEASE, 'GITHUB_RUN_NUMBER': '24',
                 'GOOGLE_DESKTOP_CLIENT_ID': 'made-up-id', 'GOOGLE_DESKTOP_CLIENT_SECRET': 'made-up'}
        with patch.object(release.pack, 'BUILD', 9999):
            self.github.side_effect = self.answer
            self.assertIn('build 9999', release.check(whole, self.github))
            for name in whole:
                if name != 'GITHUB_RUN_NUMBER':
                    with self.subTest(name=name):
                        self.assertRaises((ValueError, RuntimeError), release.check, dict(whole, **{name: ''}), self.github)
            self.github.side_effect = lambda args: json.dumps([{'ref': 'refs/tags/windows-9999'}]) if 'matching-refs' in args[1] else self.answer(args)
            self.assertRaises(ValueError, release.check, whole, self.github)      # that number is taken
        with patch.object(release.pack, 'BUILD', None):
            self.assertRaises(RuntimeError, release.check, whole, self.answer)

    def test_the_workflow_calls_it_a_release_and_looks_first(self):
        text = (Path(__file__).resolve().parents[1] / '.github/workflows/windows-package.yml').read_text(encoding='utf-8')
        words = "        env:\n          PACKAGE_KIND: ${{ inputs.private_release && '%s' || '' }}\n        run: python -B scripts/" % release.pack.RELEASE
        for step in ('windows_private_release.py check\n', 'windows_package_probe.py\n', 'windows_private_release.py\n'):
            self.assertIn(words + step, text)
        self.assertEqual(text.count('PACKAGE_KIND:'), 3)      # not for the whole job: the tests in it are about test packages
        self.assertLess(text.index('windows_private_release.py check'), text.index('run_provider_check_tests.py'))

    def answer(self, args, missing=False):
        if args[0] == 'api':
            if '/git/matching-refs/' in args[1]:
                return '[]'
            return json.dumps({'private': True})
        if args[:2] == ['release', 'view']:
            staging = self.root / 'staging'
            assets = [{'name': p.name, 'size': p.stat().st_size} for p in staging.iterdir() if p.name != 'notes.md']
            return json.dumps({'assets': [] if missing else assets, 'isDraft': True,
                               'isPrerelease': True, 'targetCommitish': 'a' * 40})
        return ''

    def test_existing_tag_is_never_reused_or_moved(self):
        self.github.side_effect = lambda args: (json.dumps([{'ref': 'refs/tags/windows-241'}])
                                                if '/git/matching-refs/' in args[1] else self.answer(args))
        with self.assertRaises(ValueError):
            self.publish()
        self.assertTrue(all(call.args[0][0] == 'api' for call in self.github.call_args_list))

    def test_draft_with_missing_upload_stays_unpublished(self):
        self.github.side_effect = lambda args: self.answer(args, missing=True)
        with self.assertRaises(ValueError):
            self.publish()
        self.assertFalse(any(call.args[0][:2] == ['release', 'edit'] for call in self.github.call_args_list))

    def test_verified_installer_and_evidence_are_uploaded_before_publication(self):
        self.github.side_effect = self.answer
        self.assertTrue(self.publish().endswith('/releases/tag/windows-241'))
        commands = [call.args[0] for call in self.github.call_args_list]
        self.assertEqual([command[0] for command in commands], ['api', 'api', 'release', 'release', 'release'])
        self.assertEqual([command[1] for command in commands[2:]], ['create', 'view', 'edit'])
        self.assertIn('--draft', commands[2])
        self.assertIn('--prerelease', commands[2])
        self.assertEqual((self.root / 'staging/Kodi-Reimagined-Setup-x64.exe').read_bytes(), self.setup.read_bytes())


if __name__ == '__main__':
    unittest.main()
