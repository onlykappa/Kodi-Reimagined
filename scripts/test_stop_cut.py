"""ISSUE-766: leaving a Drive movie froze the screen 2.3-3.1 s (log 57fb08b4): Kodi's close waited for the Drive block being read. Back now cuts the reads first."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys, unittest, xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock
import shared_files
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
BOOT = shared_files.BOOT
sys.path.insert(0, str(BOOT / 'resources/lib'))
sys.path.insert(0, str(BOOT))
import player_osd as osd  # noqa: E402


class StopCut(unittest.TestCase):
    def test_the_back_button_cuts_the_reads_and_then_stops(self):
        xml = osd.window()
        root = ET.fromstring(xml.split('\n', 2)[2] if xml.startswith('<?xml') else xml)
        back = next(c for c in root.iter('control') if c.get('id') == '7101')
        acts = [o.text for o in back.findall('onclick')]
        self.assertLess(acts.index('RunScript(service.kodi.ios.bootstrap,stop_cut)'), acts.index('PlayerControl(Stop)'))

    def test_the_script_cuts_waits_for_the_close_and_lets_the_proxy_answer_again(self):
        import types
        fake = types.SimpleNamespace(LOGINFO=1, log=lambda *a: None)
        calls = []
        ne = types.SimpleNamespace(cut_drive_reads=lambda x, h: calls.append('cut') or True, _wait_stopped=lambda x, l, s: calls.append('wait') or True,
                                   release_drive_reads=lambda x, h: calls.append('release'))
        gui = types.SimpleNamespace(Window=lambda i: object())
        with mock.patch.dict(sys.modules, {'xbmc': fake, 'xbmcgui': gui, 'next_episode': ne}):
            import stop_cut
            stop_cut.main()
        self.assertEqual(calls, ['cut', 'wait', 'release'])
        calls.clear()
        ne.cut_drive_reads = lambda x, h: calls.append('cut') or False      # not a Drive copy: nothing else happens
        with mock.patch.dict(sys.modules, {'xbmc': fake, 'xbmcgui': gui, 'next_episode': ne}):
            stop_cut.main()
        self.assertEqual(calls, ['cut'])


if __name__ == '__main__':
    unittest.main()
