import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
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


class OutsideRings(unittest.TestCase):
    def test_each_button_holds_only_its_own_ring(self):
        import xml.etree.ElementTree as ET
        sys.path.insert(0, str(BOOT.parent / 'ui'))
        import title
        for group in ET.fromstring(title.outside_actions()).findall('control'):
            button = next(c.get('id') for c in group.iter('control') if c.get('type') == 'button')
            rings = [v.text for v in group.iter('visible') if 'HasFocus' in (v.text or '')]
            self.assertEqual(rings, ['Control.HasFocus(%s)' % button])


class RepositoryPage(unittest.TestCase):
    def setUp(self):
        import xml.etree.ElementTree as ET
        sys.path.insert(0, str(BOOT.parent / 'ui'))
        import addondetail
        self.detail = addondetail
        self.root = ET.fromstring(addondetail.page())

    def test_a_page_without_buttons_hands_the_keys_to_the_first_row(self):
        stop = next(c for c in self.root.iter('control') if c.get('id') == str(self.detail.NO_BUTTON))
        self.assertEqual(stop.findtext('onfocus'), 'SetFocus(%d)' % self.detail.LEFT)
        row = next(c for c in self.root.iter('control') if c.get('id') == str(self.detail.BUTTONS))
        self.assertIn(stop, list(row))

    def test_every_late_alarm_is_cancelled(self):
        self.assertFalse([o.text for o in self.root.findall('onload') if o.text.startswith('AlarmClock(ad.none')])
        late = [o.text for o in self.root.findall('onload') if ',00:01,' in o.text]
        self.assertEqual(len(late), 1)
        self.assertIn('CancelAlarm(ad.late,true)', [o.text for o in self.root.findall('onunload')])


if __name__ == '__main__':
    unittest.main()
