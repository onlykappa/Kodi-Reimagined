"""Kodi's own player leaves the film's server alone while the film goes to a TV: Kodi's change (migration/ios-portrait/read_hold.py). Reads text only: no Kodi source, no Mac."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib, json, re, sys, tempfile, types, unittest
from pathlib import Path
from unittest import mock
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
IOS = ROOT / 'migration/ios-portrait'
sys.path[:0] = [str(Path(__file__).parent), str(IOS)]
import shared_files
sys.path.insert(1, str(shared_files.LIB))
import airplay
import ipad_turn
import read_hold

PATCH = (IOS / 'kodi-21.3-portrait.patch').read_text(encoding='utf-8')
# Kodi 21.3's own lines at the places that are changed (FileCache.cpp is in no patch of ours).
CACHE = '''#include <algorithm>
#include <cassert>
using namespace XFILE;

class CWriteRate
  CWriteRate limiter;
  CWriteRate average;
    const int64_t maxWrite = m_pCache->GetMaxWriteSize(m_chunkSize);
'''


def builtins():
    section = re.search(r'diff --git a/%s .*?(?=\ndiff --git |\Z)' % re.escape(read_hold.BUILTINS), PATCH, re.S)[0]
    patched = '\n'.join(line[1:] for line in section.split('\n') if line == '' or line[0] == ' ' or line[0] == '+' and not line.startswith('+++')) + '\n'
    return ipad_turn.turned(ipad_turn.BUILTINS, patched)


class Kodi(unittest.TestCase):
    def test_the_places_are_there_once_after_the_other_changes(self):
        for name, before in ((read_hold.CACHE, CACHE), (read_hold.BUILTINS, builtins())):
            after = read_hold.turned(name, before)
            for left, right in ('{}', '()'):
                self.assertEqual(after.count(left) - after.count(right), before.count(left) - before.count(right), (name, left))
            rest = iter(after.split('\n')); self.assertTrue(all(line in rest for line in before.split('\n')))     # nothing of Kodi's is taken out
            with self.assertRaises(ValueError): read_hold.turned(name, after)                                     # never twice

    def test_it_ends_by_itself_and_never_starves_the_player(self):
        cache, commands = read_hold.turned(read_hold.CACHE, CACHE), read_hold.turned(read_hold.BUILTINS, builtins())
        self.assertIn('std::min(60, std::max(0, std::atoi(params[0].c_str())))', commands); self.assertIn('{"reimaginedreadhold", ', commands)
        self.assertIn('if (KODI_IOS::ReadHoldClock() < KODI_IOS::g_readHoldUntil.load(', cache)
        self.assertIn('if (enough > 0 && ahead >= enough)', cache); self.assertIn('4 * 1024 * 1024', cache)
        self.assertLess(cache.index('m_seekEvent.Set(); // a jump'), cache.index('GetMaxWriteSize'))
        self.assertEqual(cache.count('Kodi iOS read hold: reading ahead rests'), 1); self.assertEqual(cache.count('Kodi iOS read hold: over after'), 1)

    def test_the_iphone_s_build_takes_it_last_and_android_s_patch_does_not_have_it(self):
        script = (IOS / 'build-kodi-ios.sh').read_text(encoding='utf-8')
        self.assertLess(script.index('python3 -B "$HERE/ipad_turn.py" "$SRC"'), script.index('python3 -B "$HERE/read_hold.py" "$SRC"'))
        self.assertLess(script.index('python3 -B "$HERE/read_hold.py" "$SRC"'), script.index('xcodebuild'))
        self.assertNotIn('ReadHold', PATCH)
        self.assertNotIn('for-r46', script)                  # the letters and the locks are 1.6's
        lock = json.loads((IOS / 'source-lock.json').read_text(encoding='utf-8'))
        self.assertEqual(lock['read_hold_sha256'], hashlib.sha256((IOS / 'read_hold.py').read_bytes()).hexdigest())

    def test_nothing_is_written_when_one_place_moved(self):
        with tempfile.TemporaryDirectory() as folder:
            files = {Path(folder) / read_hold.CACHE: CACHE, Path(folder) / read_hold.BUILTINS: 'moved\n'}
            for path, text in files.items(): path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text, encoding='utf-8')
            with self.assertRaises(ValueError): read_hold.apply(folder)
            self.assertEqual([path.read_text(encoding='utf-8') for path in files], list(files.values()))



class Package(unittest.TestCase):
    def test_a_kodi_that_cannot_rest_is_not_packed(self):
        import plistlib
        import build_customized_ipa as ipa
        self.assertIn(ipa.RESTS.decode(), ''.join(new for _, _, new in read_hold.EDITS) if hasattr(read_hold, 'EDITS') else Path(read_hold.__file__).read_text(encoding='utf-8'))
        with tempfile.TemporaryDirectory() as folder:
            app = Path(folder); (app / 'Info.plist').write_bytes(plistlib.dumps({'CFBundleExecutable': 'Kodi'})); (app / 'Kodi').write_bytes(b'r45')
            with self.assertRaisesRegex(ValueError, 'r47'): ipa.check_read_hold(app, shared_files.BOOT)
            (app / 'Kodi').write_bytes(b'..' + ipa.RESTS + b'..'); ipa.check_read_hold(app, shared_files.BOOT)


class OurSide(unittest.TestCase):
    """Who asks for it, how often, and that every end lets go."""
    def setUp(self):
        self.said, self.true, self.now = [], {'System.Platform.IOS + Player.Paused', 'System.Platform.IOS'}, 100.0
        kodi = types.SimpleNamespace(getCondVisibility=lambda text: text in self.true, executebuiltin=self.said.append)
        for patch in (mock.patch.dict(sys.modules, xbmc=kodi), mock.patch.object(airplay, '_HELD', [None])): patch.start(); self.addCleanup(patch.stop)

    def hold(self, now): airplay.hold(lambda: now)

    def test_it_is_renewed_in_time_but_not_at_every_look(self):
        for second in range(0, 12): self.hold(100.0 + second)
        self.assertEqual(self.said, ['ReimaginedReadHold(%d)' % airplay.HOLD_FOR] * 3); self.assertLess(airplay.HOLD_AGAIN + 5, airplay.HOLD_FOR)     # relay looks every 5 s

    def test_a_person_who_plays_on_the_phone_and_other_devices_have_none(self):
        self.true.discard('System.Platform.IOS + Player.Paused'); self.hold(1.0); self.assertEqual(self.said, [])
        self.true.add('System.Platform.IOS + Player.Paused'); self.hold(2.0); self.assertEqual(len(self.said), 1)      # the pause came a moment later: asked at the next look
        self.said.clear(); self.true.clear(); airplay.hold_over(); self.assertEqual(self.said, [])

    def test_the_service_keeps_it_while_apple_s_player_has_the_film_and_only_then(self):
        for active, asked in ((1, 1), (0, 0)):
            self.said.clear(); airplay._HELD[0] = None
            with mock.patch.object(airplay, 'log_lines', lambda lib: []): airplay.relay(types.SimpleNamespace(kodi_airplay_log=None, kodi_airplay_active=lambda: active), lambda line: None, lambda seconds: True)
            self.assertEqual(len(self.said), asked)

    def test_every_end_of_a_cast_lets_go(self):
        window = mock.MagicMock()
        for end in (airplay.cast_ended, lambda: airplay.settle(window), lambda: airplay.let_go(mock.MagicMock(), window)):
            self.said.clear(); end(); self.assertEqual(self.said[0], 'ReimaginedReadHold(0)')

    def test_a_send_that_never_gets_to_the_tv_lets_go(self):
        source = (shared_files.BOOT / 'cast.py').read_text(encoding='utf-8')
        body = source[source.index('def _send_airplay(xbmc'):source.index('def _send_airplay_now(')]
        for answer, over in ((True, 0), (False, 1), (None, 1), (RuntimeError('x'), 1)):
            self.said.clear()
            around = {'_AIR': [None], '_air': lambda *a: None, 'airplay': airplay, 'cast': mock.MagicMock(), '_send_airplay_now': mock.Mock(side_effect=[answer])}
            exec(body, around)
            try: self.assertEqual(around['_send_airplay'](*[mock.MagicMock()] * 7), answer)
            except RuntimeError: self.assertIsInstance(answer, RuntimeError)
            self.assertEqual(self.said, ['ReimaginedReadHold(0)'] * over, answer)
        start = source[source.index('def _send_airplay_now('):]
        self.assertLess(start.index('airplay.hold()'), start.index('source_lease.lead('))      # before the film's server is asked for the TV
        self.assertEqual(start.count('airplay.hold()'), 3)


if __name__ == '__main__': unittest.main()
