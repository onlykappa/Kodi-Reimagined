"""Continue's remembered link on Windows: one that does not open is followed by the normal way, once, from the same place; a Back during the start ends it (continue_watch.py)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches a running engine
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

sys.dont_write_bytecode = True
import shared_files  # noqa: E402
sys.path.insert(0, str(shared_files.LIB))
sys.path.insert(0, str(shared_files.ROOT / 'migration/windows/service.kodi.windows.bootstrap'))
import continue_guard  # noqa: E402
import continue_watch  # noqa: E402
import held_back  # noqa: E402

NOTE = {'tmdb_type': 'movie', 'tmdb_id': '1'}


class Home(dict):
    def getProperty(self, name): return self.get(name, '')
    def setProperty(self, name, value): self[name] = value
    def clearProperty(self, name): self.pop(name, None)


class Kodi(object):
    """A start: `at` seconds old; box / heading: Kodi's message; media / video: what the player has."""
    def __init__(self, box=False, heading='Playback failed', media=True, video=False, clock=0.0):
        self.box, self.heading, self.media, self.video, self.clock, self.ran, self.stopped = box, heading, media, video, clock, [], 0

        kodi = self

        class Player(object):
            def __init__(self): kodi.ears.append(self)
            def isPlayingVideo(self): return kodi.video
            def getTime(self): return kodi.clock
            def stop(self): kodi.stopped += 1
        self.Player, self.ears = Player, []

    def tell(self, name):
        for ear in self.ears:
            getattr(ear, name, lambda: None)()
    def getLocalizedString(self, number): return 'Playback failed' if number == 16026 else ''
    def getInfoLabel(self, _): return self.heading if self.box else ''
    def executebuiltin(self, text): self.ran.append(text)

    def getCondVisibility(self, text):
        return self.box if 'okdialog' in text else self.media if 'HasMedia' in text else self.video if 'HasVideo' in text else False


def look(kodi, age, looks=1, home=None, then=lambda left: None):
    home = home if home is not None else Home({continue_guard.MARK: continue_guard.note(NOTE, lambda: time.time() - age, '', 'movie:1'), continue_guard.OPENING: '1'})
    left, kept = [looks], []
    store = NS(files=lambda xbmcvfs: (None, None), forget_choice=lambda read, write, key: kept.append(('forget', key)), resume_of=lambda read, key: (1098, 7000), keep_resume=lambda read, write, key, at, total: kept.append(('resume', at)))
    monitor = NS(waitForAbort=lambda seconds: (left.__setitem__(0, left[0] - 1), then(left[0]), left[0] < 0)[2])
    with tempfile.TemporaryDirectory() as folder, mock.patch('p2p_leave.first', lambda xbmc: False):
        continue_watch.run(kodi, NS(Window=lambda number: home), NS(translatePath=lambda path: str(Path(folder) / 'kodi.log')), monitor, store, lambda text: None)
    return home, kept


class Continue(unittest.TestCase):
    def test_a_link_that_failed_is_followed_by_the_normal_way_once_from_the_same_place(self):
        kodi = Kodi(box=True, media=False)
        home, kept = look(kodi, 3, looks=4)
        plays = [text for text in kodi.ran if text.startswith('PlayMedia(')]
        self.assertEqual(len(plays), 1); self.assertIn('ios_fast=0', plays[0])
        self.assertEqual(kept, [('forget', 'movie:1'), ('resume', 1098)])
        self.assertEqual((kodi.stopped, home.getProperty(continue_guard.MARK)), (1, ''))

    def test_a_link_without_a_picture_is_given_up_a_good_one_is_left_alone(self):
        for kodi, age, plays in ((Kodi(), 21, 1), (Kodi(), 5, 0), (Kodi(media=False), 11, 1), (Kodi(video=True, clock=3.0), 30, 0)):
            look(kodi, age)
            self.assertEqual(sum(text.startswith('PlayMedia(') for text in kodi.ran), plays, (age, kodi.media, kodi.video))

    def test_another_message_on_screen_is_not_a_failure(self):
        kodi = Kodi(box=True, heading='A new version is ready')
        look(kodi, 3)
        self.assertEqual(kodi.ran, [])

    def test_the_mark_of_a_start_goes_when_the_picture_is_there(self):
        self.assertEqual(look(Kodi(video=True, clock=3.0), 4)[0], {})

    def test_stop_during_the_start_ends_it_and_keeps_the_link(self):
        """Laptop, 2026-12-31: Stop after 32 s of opening. "did not open", the saved version forgotten, and the title was played again."""
        for late in (False, True):      # Kodi tells about it at once, or a moment after its player is empty
            kodi = Kodi()

            def then(left):
                if left == 4:
                    kodi.media = False
                if left == (3 if late else 4):
                    kodi.tell('onPlayBackStopped')
            home, kept = look(kodi, 12, looks=6, then=then)
            self.assertEqual((kodi.ran, kept, kodi.stopped, dict(home)), ([], [], 0, {}))

    def test_a_stop_so_soon_that_no_look_saw_the_opening(self):
        """HOME PC, 2026-12-31: opened and stopped within 0.95 s. Kodi said so; the title was played again 10 s later."""
        for media_later in (False, True):      # also when a look right after the stop still finds the player at work
            kodi = Kodi(media=False)

            def then(left):
                if left == 4:
                    kodi.tell('onPlayBackStarted'); kodi.tell('onPlayBackStopped')
                    kodi.media = media_later
                if left == 3:
                    kodi.media = False
            home, kept = look(kodi, 2, looks=6, then=then)
            self.assertEqual((kodi.ran, kept, kodi.stopped, dict(home)), ([], [], 0, {}))

    def replay(self, emptied, box, phase):
        """Seconds after the hand-over. Kodi draws nothing from the Stop until the player is empty: its answer stays "nothing plays", and started and stopped are told together then."""
        home, now, told, seen = Home({continue_guard.MARK: 'this start'}), [-phase], [], []
        kodi = Kodi(media=False)

        def pause(seconds):
            now[0] += seconds
            if now[0] >= emptied and not told:
                told.append(1)
                kodi.box = box
                kodi.tell('onPlayBackStarted'); kodi.tell('onPlayBackStopped')
            return False
        ended = continue_watch.Ended(kodi, home, NS(waitForAbort=pause), seen.append, lambda: kodi.box)
        while now[0] < emptied + 2:
            ended.wait(continue_guard.STEP)
        return home.getProperty(continue_guard.MARK), len(seen)

    def test_the_two_stops_of_the_home_pc(self):
        for emptied in (1.294, 3.736):      # 16:59:45.161 and 17:03:16.535
            for phase in range(0, 50, 7):
                self.assertEqual(self.replay(emptied, False, phase / 100.0), ('', 1), (emptied, phase))      # the link is kept
                self.assertEqual(self.replay(emptied, True, phase / 100.0), ('this start', 0), (emptied, phase))      # the file did not open by itself: the guard goes on

    def test_the_film_before_stops_as_this_one_starts(self):
        kodi = Kodi()

        def then(left):
            if left == 5:
                kodi.tell('onPlayBackStopped'); kodi.tell('onPlayBackStarted')
            if left == 3:
                kodi.media, kodi.box = False, True      # this one does not open
                kodi.tell('onPlayBackStopped')
        home, kept = look(kodi, 3, looks=7, then=then)
        self.assertEqual(sum(text.startswith('PlayMedia(') for text in kodi.ran), 1)

    def test_a_link_that_ends_with_an_error_is_followed_as_before(self):
        kodi = Kodi()

        def then(left):
            if left == 4:
                kodi.media, kodi.box = False, True
                kodi.tell('onPlayBackStopped')      # Kodi 21.3 says this after its box, never "error"
        home, kept = look(kodi, 12, looks=6, then=then)
        self.assertEqual(sum(text.startswith('PlayMedia(') for text in kodi.ran), 1)
        self.assertEqual(kept[0], ('forget', 'movie:1'))

    def test_the_end_of_the_film_before_does_not_end_this_start(self):
        kodi = Kodi(media=False)
        home, kept = look(kodi, 2, looks=3, then=lambda left: kodi.tell('onPlayBackStopped') if left == 2 else None)
        self.assertTrue(home.getProperty(continue_guard.MARK))
        self.assertEqual(kodi.ran, [])

    def test_back_during_the_start_ends_it(self):
        home = Home({continue_guard.MARK: 'x', continue_guard.OPENING: '1', held_back.CANCELLED: '1'})
        turns = [0]
        def wait(_):
            turns[0] += 1
            return turns[0] > 1
        kodi = NS(getCondVisibility=lambda text: False, getInfoLabel=lambda text: '', executebuiltin=lambda text: None)
        with mock.patch.object(held_back.give_way, 'scrolling', lambda: False):
            held_back.run(kodi, NS(Window=lambda number: home), NS(waitForAbort=wait), lambda text: None)
        self.assertEqual(dict(home), {})


if __name__ == '__main__':
    unittest.main()
