"""Publishing must never expose a private installer or publish failed evidence."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

import windows_private_release as release


class PrivateRelease(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.setup = self.root / release.INSTALLER
        self.setup.write_bytes(b'test installer')
        self.evidence = self.root / 'result.json'
        self.result = {'passed': True, 'setup': release.INSTALLER,
                       'setup_bytes': self.setup.stat().st_size,
                       'setup_sha256': hashlib.sha256(self.setup.read_bytes()).hexdigest()}
        self.evidence.write_text(json.dumps(self.result), encoding='utf-8')
        self.github = Mock(return_value=json.dumps({'private': True}))

    def publish(self, **options):
        return release.publish(self.evidence, self.setup, self.root / 'staging',
                               options.get('repo', release.REPOSITORY), 'a' * 40, 13, 42, self.github)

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
        self.github.side_effect = lambda args: (json.dumps([{'ref': 'refs/tags/windows-13'}])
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
        self.assertTrue(self.publish().endswith('/releases/tag/windows-13'))
        commands = [call.args[0] for call in self.github.call_args_list]
        self.assertEqual([command[0] for command in commands], ['api', 'api', 'release', 'release', 'release'])
        self.assertEqual([command[1] for command in commands[2:]], ['create', 'view', 'edit'])
        self.assertIn('--draft', commands[2])
        self.assertIn('--prerelease', commands[2])
        self.assertEqual((self.root / 'staging/Kodi-Reimagined-Setup-x64.exe').read_bytes(), self.setup.read_bytes())


if __name__ == '__main__':
    unittest.main()
