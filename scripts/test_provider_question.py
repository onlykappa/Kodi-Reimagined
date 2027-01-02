"""TMDb Helper's question about a sync provider must not stop the first setup ("Setup could not finish", Android round 2, 2026-12-28)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import sys
import unittest
from pathlib import Path
import shared_files

sys.dont_write_bytecode = True
BOOT = shared_files.BOOT
sys.path.insert(0, str(BOOT / 'resources/lib'))
import provider_question as pq  # noqa: E402

SERVICE = (BOOT / 'service.py').read_text(encoding='utf-8')
FUSE = 'skin.arctic.fuse.3'
QUESTION = 'TMDbHelper Sync Provider'


class Kodi:
    """Stands for xbmc, xbmcgui, xbmcaddon and the monitor; time passes only while it waits."""
    LOGINFO = 1

    def __init__(self, box='', skin=FUSE, covered=False, helper=True, asked=''):
        self.box, self.skin, self.covered, self.helper, self.asked = box, skin, covered, helper, asked
        self.now, self.built, self.lines = 0.0, [], []

    def clock(self): return self.now
    def waitForAbort(self, seconds): self.now += seconds; return False
    def getSkinDir(self): return self.skin
    def getCondVisibility(self, text): return text == pq.YESNO and bool(self.box)
    def getInfoLabel(self, text): return self.asked if text == pq.ASKED else '' if self.covered else self.box
    def log(self, text, level=None): self.lines.append(text)

    def executebuiltin(self, text):
        self.built.append(text)
        if text.startswith('Dialog.Close(yesnodialog'): self.box = ''

    def Addon(self, name):
        if not self.helper: raise RuntimeError('Unknown addon id')
        return self

    def getLocalizedString(self, number): return QUESTION if number == 32550 else ''


def wait(kodi):
    pq._answered[0] = ''
    return pq.skin_loaded(kodi, kodi, kodi, FUSE, clock=kodi.clock)


class Setup(unittest.TestCase):
    def test_a_question_that_is_already_open_is_put_off_and_the_setup_goes_on(self):
        for kodi in (Kodi(QUESTION), Kodi(QUESTION, asked='1'), Kodi(QUESTION, covered=True, asked='1')):
            self.assertTrue(wait(kodi))
            self.assertEqual(kodi.built, ['Dialog.Close(yesnodialog,true)'])
            self.assertLess(kodi.now, 5)

    def test_every_other_question_is_left_for_the_person(self):
        for kodi in (Kodi('Would you like to keep this change?'), Kodi('Would you like to keep this change?', asked='1'), Kodi(QUESTION, helper=False), Kodi('Other', covered=True)):
            self.assertFalse(wait(kodi))
            self.assertEqual(kodi.built, [])

    def test_a_later_box_without_a_heading_is_not_taken_for_the_answered_question(self):
        kodi = Kodi(QUESTION, covered=True, asked='1'); pq._answered[0] = ''
        self.assertTrue(pq.close(kodi, kodi))
        kodi.box = 'Would you like to keep this change?'
        self.assertFalse(pq.close(kodi, kodi)); self.assertTrue(kodi.box)
        kodi.box, kodi.asked = QUESTION, '2'      # TMDb Helper asked once more
        self.assertTrue(pq.close(kodi, kodi))

    def test_the_box_is_never_read_through_a_window_object(self):
        code = (BOOT / 'resources/lib/provider_question.py').read_text(encoding='utf-8').split('"""')
        self.assertNotIn('getControl', ''.join(code[::2]))      # it closed Kodi while the box was opening

    def test_without_a_question_nothing_is_closed_and_a_wrong_skin_still_fails(self):
        kodi = Kodi()
        self.assertTrue(wait(kodi)); self.assertEqual(kodi.built, [])
        self.assertFalse(wait(Kodi(skin='skin.estuary')))


class Order(unittest.TestCase):
    def test_ask_me_later_is_set_before_the_big_imports_and_so_before_the_setup(self):
        guard = SERVICE.index('provider_question.later(')
        self.assertLess(guard, SERVICE.index('import native_ui'))
        self.assertLess(guard, SERVICE.index('from bootstrap import'))
        self.assertLess(guard, SERVICE.index('result=initialize('))

    def test_the_setup_waits_with_the_part_that_closes_the_question(self):
        body = SERVICE[SERVICE.index('def verify_skin():\n   stage('):]
        self.assertIn('provider_question.skin_loaded(', body[:body.index('def refresh(')])

    def test_both_files_use_the_same_word(self):
        text = (BOOT / 'resources/lib/bootstrap.py').read_text(encoding='utf-8')
        self.assertEqual(re.search(r"TRAKT_LATER='([^']+)'", text).group(1), pq.LATER)


if __name__ == '__main__':
    unittest.main()
