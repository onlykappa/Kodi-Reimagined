"""Kodi's own version check is off on the PC, and the two Embuary helpers are not packed (Sir, 2026-12-26)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
import service  # noqa: E402
import windows_initialize  # noqa: E402


class VersionCheck(unittest.TestCase):
    def test_switched_off_once_so_turning_it_on_again_stays(self):
        with tempfile.TemporaryDirectory() as profile:
            asked, answers = [], ['nothing', 'OK', 'OK']
            kodi = types.SimpleNamespace(executeJSONRPC=lambda text: asked.append(json.loads(text)) or json.dumps({'result': answers[len(asked) - 1]}))
            log = lambda text: None
            self.assertFalse(service.no_version_check(kodi, profile, log))      # Kodi said no: tried again at the next start
            self.assertTrue(service.no_version_check(kodi, profile, log))
            self.assertFalse(service.no_version_check(kodi, profile, log))
            self.assertEqual([a['params'] for a in asked], [{'addonid': 'service.xbmc.versioncheck', 'enabled': False}] * 2)

    def test_its_own_switch_starts_off_and_nothing_else_changes(self):
        with tempfile.TemporaryDirectory() as addons:
            windows_initialize.no_version_check(Path(addons))      # not there: nothing to do
            path = Path(addons) / 'service.xbmc.versioncheck/resources/settings.xml'
            path.parent.mkdir(parents=True)
            path.write_text('<settings><setting id="versioncheck_enable"><default>true</default></setting><setting id="other"><default>true</default></setting></settings>', encoding='utf-8')
            windows_initialize.no_version_check(Path(addons))
            self.assertEqual({n.get('id'): n.findtext('default') for n in ET.parse(path).getroot()}, {'versioncheck_enable': 'false', 'other': 'true'})


class Embuary(unittest.TestCase):
    def test_not_packed_and_only_the_skin_we_do_not_bring_asks_for_them(self):
        source = (ROOT / 'scripts/windows_payload.py').read_text(encoding='utf-8')
        skip = source.split('    skip={')[1].split('}')[0]
        plan = json.loads((ROOT / 'migration/ios/addon-plan.json').read_text(encoding='utf-8'))['addons']
        for name in ('script.embuary.helper', 'script.embuary.info'):
            self.assertIn("'%s'" % name, skip)
            for addon in plan:
                if any(need.get('id') == name for need in addon.get('requires') or []):
                    self.assertIn("'%s'" % addon['id'], skip)


if __name__ == '__main__':
    unittest.main()
