import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

BOOT = Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'
sys.path.insert(0, str(BOOT))


def service():
    spec = importlib.util.spec_from_file_location('windows_service_entry', BOOT / 'service.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Entry(unittest.TestCase):
    def call(self, argv):
        module = service()
        xbmc = types.SimpleNamespace(log=mock.Mock(), LOGWARNING=2)
        with mock.patch.object(module, 'run') as run, mock.patch.dict(sys.modules, {'xbmc': xbmc}):
            module.main(argv)
        return run, xbmc.log

    def test_the_service_starts_without_words(self):
        run, _ = self.call(['service.py'])
        run.assert_called_once_with()

    def test_an_unknown_page_name_starts_nothing(self):
        for argv in (['service.py', 'addon_info', 'plugin.video.vstream'], ['service.py', 'setpage'], ['service.py', 'custom']):
            run, log = self.call(argv)
            run.assert_not_called()
            self.assertEqual(log.call_count, 1)


if __name__ == '__main__':
    unittest.main()
