"""Subtitles that run away from the sound are not called fitting (Sir, 2026-12-30: "subtitles gotta match up properly"). The words heard at several places must agree
on one shift; a shift that was measured is not left alone because it is under eight seconds."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys
import unittest
from pathlib import Path
import shared_files

sys.dont_write_bytecode = True
sys.path[:0] = [str(Path(__file__).resolve().parent), str(shared_files.LIB)]
import speech_check as sc  # noqa: E402
import subtitle_match as sm  # noqa: E402

CUES = [(i, i + 2) for i in range(10, 7100, 30)]


def film(moved=lambda at: at):
    """The words said at two places, and a subtitle file whose times are `moved`."""
    said = [(place + n * 2.0, 'word%s%d' % ('ab'[k], n)) for k, place in enumerate((600, 4000)) for n in range(14)]
    others = [(moved(at), moved(at) + 2, ['other%d' % at]) for at in range(30, 7000, 40)]
    return said, sorted([(moved(at) - .5, moved(at) + .8, [word]) for at, word in said] + others)


class Heard(unittest.TestCase):
    def verdict(self, moved=lambda at: at):
        return sc.verdict(sc.compare(*film(moved)))

    def test_one_shift_everywhere_is_taken_out(self):
        self.assertEqual(self.verdict()[0], 'fits')
        how, seconds = self.verdict(lambda at: at + 12)
        self.assertEqual((how, round(seconds)), ('shift', -12))

    def test_a_subtitle_that_drifts_does_not_fit(self):
        self.assertEqual(self.verdict(lambda at: at * 25 / 23.976)[0], 'mismatch')      # another speed
        self.assertEqual(self.verdict(lambda at: at if at < 2000 else at + 25)[0], 'mismatch')      # a scene more
        self.assertEqual(self.verdict(lambda at: at + (.3 if at > 2000 else 0))[0], 'fits')

    def test_right_at_one_place_and_unknown_at_the_other_is_no_drift(self):
        said, cues = film()
        self.assertNotEqual(sc.verdict(sc.compare(said, [c for c in cues if c[0] < 2000 or c[0] > 4500]))[0], 'mismatch')


class Measured(unittest.TestCase):
    def test_a_sure_shift_of_some_seconds_is_out_of_sync(self):
        track = {'filename': 'Film.en.srt', 'language': 'en', 'cues': CUES, 'offset_confidence': 1.0}
        for offset, why in ((7.9, 'sync'), (-3, 'sync'), (.5, '')):
            self.assertEqual(sm.assess(dict(track, offset_s=offset), {'duration': 7200, 'language': 'en'})['why'], why)

    def test_the_end_of_a_long_file_is_looked_at_too(self):
        cues = [(i, i + 2) for i in range(10, 3990, 10)]      # 398 lines: the look used to end at line 200
        looked = sm._spread(cues, 200)
        self.assertEqual((len(looked), looked[0], looked[-1]), (200, cues[0], cues[-1]))
        self.assertEqual(sm._spread(cues[:50], 200), cues[:50])


if __name__ == '__main__':
    unittest.main()
