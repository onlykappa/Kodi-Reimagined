"""Opening Live removes only its own old channel stills, never Kodi's whole picture cache (PC 2026-12-18: the filter sat outside params, Kodi listed every picture)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import unittest
from pathlib import Path
from unittest import mock
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap'))
import live


class Kodi:
    """Answers Textures.GetTextures like Kodi: a filter outside params is ignored and every picture is listed."""
    def __init__(self, textures):
        self.textures, self.removed = textures, []

    def executeJSONRPC(self, text):
        q = json.loads(text)
        if q['method'] == 'Textures.GetTextures':
            f = (q.get('params') or {}).get('filter')
            found = [t for t in self.textures if not f or f['value'] in t['url']]
            return json.dumps({'result': {'textures': found}})
        self.removed.append(q['params']['textureid'])
        return '{"result":"OK"}'


class Stills(unittest.TestCase):
    def test_only_live_stills_are_removed(self):
        kodi = Kodi([{'textureid': 1, 'url': 'https://image.tmdb.org/t/p/w780/a.jpg'},
                     {'textureid': 2, 'url': 'image://video@C:/x/live_stills/abc.ts/'},
                     {'textureid': 3, 'url': 'special://skin/extras/portrait/white.png'}])
        with mock.patch.object(live.lv, 'get_setting', return_value=0), mock.patch.object(live.lv, 'set_setting'):
            self.assertEqual(live.drop_old_stills('profile', kodi, now=10 ** 9), 1)
        self.assertEqual(kodi.removed, [2])

    def test_the_filter_is_inside_params(self):
        sent = []
        kodi = Kodi([])
        kodi.executeJSONRPC = lambda text, real=kodi.executeJSONRPC: (sent.append(json.loads(text)), real(text))[1]
        with mock.patch.object(live.lv, 'get_setting', return_value=0), mock.patch.object(live.lv, 'set_setting'):
            live.drop_old_stills('profile', kodi, now=10 ** 9)
        self.assertNotIn('filter', sent[0])
        self.assertEqual(sent[0]['params']['filter']['value'], 'live_stills')


if __name__ == '__main__':
    unittest.main()
