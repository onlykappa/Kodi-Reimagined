"""A film on an iPad stays as the iPad is held, and an iPhone never gets there (migration/ios-portrait/ipad_turn.py, r44). Reads text only: no Kodi source, no Mac."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import hashlib, json, re, sys, unittest
from pathlib import Path
sys.dont_write_bytecode = True
IOS = Path(__file__).resolve().parents[1] / 'migration/ios-portrait'
sys.path.insert(0, str(IOS))
import ipad_turn

PATCH = (IOS / 'kodi-21.3-portrait.patch').read_text(encoding='utf-8')
SECTION = re.search(r'diff --git a/%s .*?(?=\ndiff --git |\Z)' % re.escape(ipad_turn.CONTROLLER), PATCH, re.S)[0]
PHONE = '\n'.join(line[1:] for line in SECTION.split('\n') if line == '' or line[0] == ' ' or line[0] == '+' and not line.startswith('+++')) + '\n'
TABLET = ipad_turn.turned(ipad_turn.CONTROLLER, PHONE)


class Film(unittest.TestCase):
    def test_an_iphone_never_gets_in(self):
        self.assertEqual(re.findall(r's_tabletFilm = .*', TABLET), ['s_tabletFilm = video;'])                   # one place sets it
        self.assertNotRegex(TABLET, r's_tabletFilm\.(store|exchange)')
        self.assertLess(TABLET.index('- (BOOL)turnTablet:'), TABLET.index('s_tabletFilm = video;'))
        self.assertLess(TABLET.index('s_tabletFilm = video;'), TABLET.index('- (void)applyVideoOrientation\n{'))
        self.assertEqual(re.findall(r'.*\[self turnTablet:.*', TABLET), ['  if (OnTablet() && [self turnTablet:scene forVideo:want])'])      # one way in
        self.assertIn('= UIDevice.currentDevice.userInterfaceIdiom == UIUserInterfaceIdiomPad;', TABLET)
        self.assertIn('  if (OnTablet() && ![[IOSScreenManager sharedInstance] isExternalScreen] && (s_tabletTurns || s_videoLandscape))\n    return UIInterfaceOrientationMaskAll;', TABLET)
        rest = iter(TABLET.split('\n'))                                                                        # the phone's own code: every line, in its order
        self.assertTrue(all(line in rest for line in PHONE.split('\n')))

    def test_every_other_file_asks_first(self):
        for name, old, new in ipad_turn.FILM:
            if name != ipad_turn.CONTROLLER and '#include' not in old and 'const bool tablet' not in old:
                self.assertIn('KODI_IOS::TabletFilm()', new)
                self.assertIn(old.strip(), new)

    def test_no_film_asks_for_a_turn(self):
        turn = TABLET[TABLET.index('- (BOOL)turnTablet:'):TABLET.index('- (void)applyVideoOrientation\n{')]
        film = turn[turn.index('  if (video)\n'):turn.index('  if (!s_tabletTurns)')]
        self.assertNotIn('requestGeometryUpdate', film)
        self.assertIn('return YES;', film)
        for left, right in ('{}', '()', '[]'):
            self.assertEqual(turn.count(left), turn.count(right))

    def test_the_lock_knows_this_text(self):
        lock = json.loads((IOS / 'source-lock.json').read_text(encoding='utf-8'))
        self.assertEqual(lock['ipad_turn_sha256'], hashlib.sha256((IOS / 'ipad_turn.py').read_bytes()).hexdigest())
        self.assertNotIn('TabletFilm', PATCH)                   # Android's library is built from the patch


if __name__ == '__main__':
    unittest.main()
