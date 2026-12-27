import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration' / 'windows' / 'service.kodi.windows.bootstrap'))
import addons_zip


class Kodi:
    """Kodi puts its own yes / no box over the setting; the person answers it on the third look."""

    def __init__(self, answer):
        self.answer, self.on, self.looks = answer, False, 0

    def executeJSONRPC(self, request):
        method = json.loads(request)['method']
        return json.dumps({'result': {'value': self.on} if method == 'Settings.GetSettingValue' else True})

    def getCondVisibility(self, condition):
        self.looks += 1
        if self.looks < 3:
            return True
        self.on = self.answer
        return False

    def sleep(self, ms):
        pass


class Gate(unittest.TestCase):
    def test_no_leaves_installing_off(self):
        self.assertFalse(addons_zip.turn_on_unknown_sources(Kodi(False)))

    def test_yes_turns_it_on(self):
        self.assertTrue(addons_zip.turn_on_unknown_sources(Kodi(True)))


if __name__ == '__main__':
    unittest.main()
