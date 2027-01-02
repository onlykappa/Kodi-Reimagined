"""Windows backend lifetime wiring; no Kodi, phone or Google network calls."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import catalogue_drive_sync as sync
import catalogue_service


class Lifetime(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.profile = self.temp.name

    def test_metadata_jobs_register_and_run_without_any_drive_client(self):
        direct, discovery = mock.Mock(), mock.Mock()
        class Ticker:
            def __init__(self, *args, **kwargs):
                self.tasks = []
            def add(self, name, every, step, first=None):
                self.tasks.append(step)
            def run(self):
                for step in self.tasks:
                    step()
        with mock.patch.object(catalogue_service.catalogue_refresh, 'Worker', return_value=direct), \
                mock.patch.object(catalogue_service.provider_discovery, 'Worker', return_value=discovery), \
                mock.patch('ticker.Ticker', Ticker):
            service = catalogue_service.Service(self.profile)
            self.assertEqual(service.account(), '')
            service.run(lambda seconds: True)
        direct.step.assert_called_once()
        discovery.step.assert_called_once()

    def test_transfer_retry_updates_factory_without_replacing_active_sync_worker(self):
        service = catalogue_service.Service(self.profile)
        original = service.sync
        one, two = mock.Mock(return_value='one-client'), mock.Mock(return_value='two-client')
        service.attach_drive(one, lambda: 'one')
        self.assertEqual(service.drive(service.account()), 'one-client')
        service.attach_drive(two, lambda: 'two')
        self.assertIs(service.sync, original)
        self.assertEqual(service.drive(service.account()), 'two-client')
        one.assert_called_once_with('one')
        two.assert_called_once_with('two')

    def test_disabled_idle_jobs_do_not_keep_rewriting_settings_or_start_network(self):
        sync.settings(self.profile)
        service = catalogue_service.Service(self.profile)
        with mock.patch.object(sync, 'save') as save, mock.patch('urllib.request.urlopen') as network:
            for _ in range(3):
                service.direct.step()
                service.discovery.step()
                service.sync.step()
        save.assert_not_called()
        network.assert_not_called()

    def test_shared_transfer_no_longer_references_an_out_of_scope_ticker(self):
        source = (shared_files.BOOT / 'service.py').read_text(encoding='utf-8')
        tree = ast.parse(source)
        transfer = next(node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == 'drive_uploads')
        self.assertFalse(any(isinstance(node, ast.Name) and node.id == 'housekeeping' for node in ast.walk(transfer)))
        self.assertTrue(any(isinstance(node, ast.Attribute) and node.attr == 'attach_drive' for node in ast.walk(transfer)))
        runtime = (ROOT / 'migration/windows/service.kodi.windows.bootstrap/runtime.py').read_text(encoding='utf-8')
        self.assertIn('transfers.CATALOGUE_SERVICE=catalogues', runtime)
        self.assertIn("('saved_links',", runtime)


if __name__ == '__main__':
    unittest.main()
