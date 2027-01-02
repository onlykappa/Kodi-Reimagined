"""Play on TV: subtitles drawn into the picture (boards airplay-02 and 02b). Made-up lines and a made-up ffmpeg; nothing is sent anywhere."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT = Path(__file__).resolve().parents[1]
for folder in ('migration/bundled-bootstrap/resources/lib', 'migration/windows/service.kodi.windows.bootstrap'):
    sys.path.insert(0, str(shared_files.path(folder)))
import airplay_convert
import airplay_stream as st
import airplay_subs as subs
import playontv_ui as pt

SAID = """Input #0, matroska,webm, from 'x':
  Stream #0:0(eng): Video: h264 (High), yuv420p, 1920x1080, 24 fps
  Stream #0:1(eng): Audio: aac, 48000 Hz, stereo
  Stream #0:2(ger): Subtitle: subrip (default)
  Stream #0:3(eng): Subtitle: subrip (forced)
  Stream #0:4(eng): Subtitle: ass (hearing impaired)
  Stream #0:5(eng): Subtitle: subrip
  Stream #0:6(fre): Subtitle: hdmv_pgs_subtitle
  Stream #0:7(deu): Subtitle: subrip
  Stream #0:8[0x9](spa): Subtitle: mov_text (tx3g / 0x67337874), 0 kb/s
"""


def srt(rows):
    return ''.join('%d\n%s --> %s\n%s\n\n' % (n, subs.clock(a), subs.clock(b), words) for n, (a, b, words) in enumerate(rows, 1))


class Popen(object):
    """A made-up ffmpeg: it runs until the test ends it."""
    made = []

    def __init__(self, command, **more):
        self.command, self.cwd, self.returncode = command, more.get('cwd'), None
        Popen.made.append(self)

    def poll(self):
        return self.returncode

    def kill(self):
        self.returncode = 1

    def wait(self, seconds=None):
        return self.returncode


class TheLines(unittest.TestCase):
    def setUp(self):
        del Popen.made[:]
        self.folder = tempfile.mkdtemp()

    def lines(self, index=2):
        lines = subs.Lines('film.mkv', 'ffmpeg', self.folder, index, popen=Popen)
        self.addCleanup(lines.stop)
        return lines

    def reads(self, number, rows, to):
        """What reader `number` has written so far: its lines, and the pictures up to second `to`."""
        Path(self.folder, 'lines%d.srt' % number).write_text(srt(rows), encoding='utf-8')
        Path(self.folder, 'lines%d.txt' % number).write_text('#software: x\n#tb 0: 1/1000\n#media_type 0: video\n0,  1000,  1000, 41, 9, 0x1\n0, %d, %d, 41, 9, 0x1\n0, 99' % (to * 1000, to * 1000 + 80))

    def test_only_text_tracks_one_per_language_english_first(self):
        self.assertEqual(subs.tracks(SAID, airplay_convert.TEXT_SUBS), [(5, 'eng'), (2, 'ger'), (8, 'spa')])      # never pictures, never the forced one when there is a whole one
        self.assertEqual(subs.tracks('  Stream #0:3(eng): Subtitle: subrip (forced)', airplay_convert.TEXT_SUBS), [(3, 'eng')])
        self.assertEqual(subs.tracks('  Stream #0:2: Subtitle: dvd_subtitle', airplay_convert.TEXT_SUBS), [])

    def test_a_line_that_is_still_being_written_is_left_out(self):
        text = srt([(1, 3, 'One'), (4, 6.5, 'Two\nin two rows')])
        self.assertEqual(subs.parse(text), [(1.0, 3.0, 'One'), (4.0, 6.5, 'Two\nin two rows')])
        self.assertEqual(subs.parse(text[:-4]), [(1.0, 3.0, 'One')])
        self.assertEqual(subs.parse(''), [])

    def test_how_far_the_lines_are_known(self):
        lines = self.lines()
        lines._run(300)
        command = Popen.made[0].command
        self.assertEqual(command[command.index('-ss') + 1], '%.3f' % (300 - subs.LEAD))
        self.assertIn('-copyts', command)
        self.assertEqual(lines.known(), (290.0, 290.0))
        self.reads(0, [(310, 312, 'x')], 340)
        self.assertEqual(lines.known(), (290.0, 340.0 - subs.MARGIN))      # the half row at the end does not count
        Popen.made[0].returncode = 0
        self.assertEqual(lines.known()[1], float('inf'))

    def test_a_place_the_reader_does_not_reach_soon_gets_its_own_reader(self):
        lines = self.lines()
        with mock.patch.object(subs, 'WAIT', 0):
            lines.until(300, 312)
            self.reads(0, [(310, 312, 'late')], 340)
            self.assertEqual(lines.until(330, 335), 336.0)
            self.assertEqual(len(Popen.made), 1)
            lines.until(100, 112)                                          # back: the film is read from there, the lines so far are kept
            self.assertEqual((len(Popen.made), Popen.made[0].returncode), (2, 1))
            self.reads(1, [(101, 103, 'early')], 130)
            self.assertEqual([row[2] for row in lines.all()], ['late', 'early'])
            lines.until(5000, 5012)
            self.assertEqual(len(Popen.made), 3)

    def test_the_first_reader_ends_with_the_first_stretch(self):
        """A debrid film is given to two readers at a time. The reader of the lines went on to the film's end and the old stream to its own: the new one got nothing for 90 s
        (made-up server, 2027-01-01, six of six, and Sir's send that evening)."""
        lines = self.lines()
        with mock.patch.object(subs, 'WAIT', 0):
            lines.until(300, 312, 312)
            self.assertIsNone(Popen.made[0].returncode)                  # not there yet
            self.reads(0, [(301, 303, 'a')], 317)
            self.assertEqual(lines.until(300, 312), 313.0)
            self.assertEqual(Popen.made[0].returncode, 1)                # its place is free
            self.assertEqual(lines.known(), (290.0, 312.0))
            self.assertEqual(lines.until(300, 312), 312.0)
            self.assertEqual(len(Popen.made), 1)
            lines.until(312, 352)                                        # the next stretch: a reader to the film's end
            self.assertEqual((len(Popen.made), Popen.made[1].command[Popen.made[1].command.index('-ss') + 1]), (2, '302.000'))
            self.reads(1, [], 360)
            self.assertEqual(lines.until(312, 352), 356.0)
            self.assertIsNone(Popen.made[1].returncode)
            self.assertEqual([row[2] for row in lines.all()], ['a'])
            Popen.made[1].returncode = 0
            self.assertEqual(lines.known()[1], float('inf'))

    def test_a_film_that_ends_in_the_first_stretch_is_known_to_its_end(self):
        lines = self.lines()
        with mock.patch.object(subs, 'WAIT', 0):
            lines.until(300, 312, 312)
            self.reads(0, [], 305)
            Popen.made[0].returncode = 0
            self.assertEqual(lines.known()[1], float('inf'))
            self.assertEqual(lines.until(300, 312), float('inf'))

    def test_the_lines_of_a_stretch_are_counted_from_its_beginning(self):
        lines = self.lines()
        lines._run(0)
        self.reads(0, [(1, 3, 'gone'), (98, 104, 'over the seam'), (110, 112, 'inside'), (110, 112, 'inside'), (140, 142, 'later')], 200)
        self.assertEqual(lines.write(100, 140, 'part.srt'), 2)
        self.assertEqual(subs.parse(Path(self.folder, 'part.srt').read_text(encoding='utf-8')), [(0.0, 4.0, 'over the seam'), (10.0, 12.0, 'inside')])
        self.assertEqual(lines.write(20, 60, 'part.srt'), 0)
        self.assertTrue(Path(self.folder, 'part.srt').read_text())         # the filter refuses an empty file

    def test_the_lines_come_last_of_all_filters(self):
        self.assertEqual(subs.drawn(['-map', '0:v:0', '-c:v', 'h264_nvenc'], 'a.srt'), ['-map', '0:v:0', '-vf', 'subtitles=a.srt', '-c:v', 'h264_nvenc'])
        self.assertEqual(subs.drawn(['-vf', airplay_convert.CPU_TONEMAP, '-c:v', 'x'], 'a.srt')[1], "scale=-2:'min(1080,ih)'," + airplay_convert.CPU_TONEMAP + ',subtitles=a.srt')      # 4K HDR: smaller first, else too slow
        self.assertEqual(subs.drawn(['-vf', airplay_convert.QSV_TONEMAP, '-c:v', 'h264_qsv'], 'a.srt')[1], airplay_convert.QSV_TONEMAP + ',hwdownload,format=nv12,subtitles=a.srt')


class Known(object):
    """Lines that are known to a second the test sets."""
    def __init__(self, to):
        self.to, self.asked, self.stopped = to, [], 0

    def until(self, at, wanted, stop=None):
        self.asked.append((at, wanted))
        return max(self.to, wanted)

    def write(self, start, stop, name):
        return 1

    def stop(self):
        self.stopped += 1


class Stretches(unittest.TestCase):
    def setUp(self):
        del Popen.made[:]

    def maker(self, codec='h264', known=30.0, card='h264_nvenc', duration=600.0):
        maker = st.StreamConverter('film.mkv', 'ffmpeg', log=self.lines.append, info={'streams': [{'kind': 'video', 'codec': codec}, {'kind': 'audio', 'codec': 'aac'}], 'duration': duration})
        maker.kind, maker.begin, maker.lines = 'ts', 300.0, Known(known)
        self.addCleanup(maker.stop)
        for thing in (mock.patch.object(st.subprocess, 'Popen', Popen), mock.patch.object(airplay_convert, 'encoder', lambda exe: card), mock.patch('airplay_spike.local_address', return_value='127.0.0.1'),
                      mock.patch('airplay_prewarm.tap_mark', lambda source: lambda: None)):
            thing.start()
            self.addCleanup(thing.stop)
        return maker

    lines = []

    def pieces(self, maker, first, count, code=None):
        """ffmpeg made these pieces; with `code` it has ended."""
        for n in range(first, first + count):
            Path(maker.folder, 'seg%05d.ts' % n).write_bytes(b'x')
        Path(maker.folder, 'index.m3u8').write_text('#EXTM3U\n' + ''.join('#EXTINF:4.0,\nseg%05d.ts\n' % n for n in range(first, first + count)) + ('#EXT-X-ENDLIST\n' if code == 0 else ''))
        Popen.made[-1].returncode = code

    def started(self, maker, code=0):
        got, before = [], len(Popen.made)
        worker = threading.Thread(target=lambda: got.append(maker.start()))
        worker.start()
        self.until(lambda: len(Popen.made) > before)
        self.pieces(maker, 75, 3, code)
        worker.join(20)
        return got[0]

    def until(self, true, seconds=20):
        end = time.monotonic() + seconds
        while not true() and time.monotonic() < end:
            time.sleep(0.02)
        self.assertTrue(true())

    def option(self, n, name):
        command = Popen.made[n].command
        return command[command.index(name) + 1] if name in command else None

    def test_the_picture_is_made_as_far_as_the_lines_are_known(self):
        maker = self.maker()
        self.assertTrue(self.started(maker))
        self.assertEqual([self.option(0, x) for x in ('-ss', '-t', '-start_number', '-vf', '-c:v')], ['300', '12', '75', 'subtitles=part00075.srt', 'h264_nvenc'])
        self.until(lambda: len(Popen.made) == 2)                          # the first stretch is made: the next begins where it ended
        self.assertEqual([self.option(1, x) for x in ('-ss', '-t', '-start_number', '-vf')], ['312', '16', '78', 'subtitles=part00078.srt'])
        self.assertTrue(maker.made('seg00076.ts'))                        # the pieces of the first stretch stay
        maker.lines.to = float('inf')                                     # all lines are known: the rest in one run, and nothing after it
        self.pieces(maker, 78, 4, 0)
        self.until(lambda: len(Popen.made) == 3)
        self.assertEqual((self.option(2, '-ss'), self.option(2, '-t'), maker.run_to), ('328', None, None))
        self.pieces(maker, 82, 68, 0)
        time.sleep(0.4)
        self.assertEqual(len(Popen.made), 3)

    def test_a_jump_makes_a_stretch_there(self):
        maker = self.maker()
        self.started(maker)
        self.until(lambda: len(Popen.made) == 2)
        maker.jump(25)
        self.assertEqual((self.option(2, '-ss'), self.option(2, '-t'), maker.lines.asked[-1]), ('100', '40', (100, 140)))
        maker.stop()
        self.assertEqual(maker.lines.stopped, 1)

    def test_a_failed_stretch_is_not_made_again_and_again(self):
        maker = self.maker()
        self.started(maker)
        self.until(lambda: len(Popen.made) == 2)
        Popen.made[1].returncode = 1
        time.sleep(0.4)
        self.assertEqual(len(Popen.made), 2)

    def broken(self, maker):
        """The second stretch (pieces 78 to 87) broke off after three pieces."""
        self.started(maker)
        self.until(lambda: len(Popen.made) == 2)
        self.pieces(maker, 78, 3, 1)

    def test_a_stretch_that_broke_off_goes_on_when_the_tv_asks_for_more(self):
        """live15, 2027-01-01: the disk was short for a moment in a stretch of 20 minutes. The film was never made further, and the TV would have stopped at the last piece."""
        maker = self.maker()
        self.broken(maker)
        got = []
        asking = threading.Thread(target=lambda: got.append(maker.piece_ready('seg00081.ts', timeout=15)))
        asking.start()
        self.until(lambda: len(Popen.made) == 3, 5)
        self.assertEqual([self.option(2, x) for x in ('-ss', '-start_number', '-vf')], ['324', '81', 'subtitles=part00081.srt'])
        self.pieces(maker, 81, 2)
        asking.join(10)
        self.assertEqual((got, maker.made('seg00079.ts')), ([True], True))

    def test_while_the_disk_is_still_full_nothing_is_made(self):
        maker = self.maker()
        self.broken(maker)
        with mock.patch.object(st.cast_space, 'full', return_value=True):
            self.assertFalse(maker.piece_ready('seg00081.ts', timeout=3))
        self.assertEqual(len(Popen.made), 2)

    def test_the_disk_is_watched_again_after_it_was_full(self):
        maker, full = self.maker(), [True]
        told = []
        with mock.patch.object(st.cast_space, 'full', lambda folder: full[0]), mock.patch.object(st.cast_space, 'tell', lambda: told.append(1)):
            maker.lock, maker.run_to, maker.args, maker.segment, maker.total, maker.done, maker.run_from = threading.Lock(), None, ['-c:v', 'x'], 4, 150, set(), 75
            maker._spawn(75)
            watch = threading.Thread(target=maker._watch, daemon=True)
            watch.start()
            self.until(lambda: told == [1], 5)
            full[0] = False
            with maker.lock:
                maker._next(81)
            full[0] = True
            self.until(lambda: told == [1, 1], 5)
            maker.cancelled.set()
            watch.join(5)
        self.assertEqual(len(Popen.made), 2)

    def resting(self, ahead):
        """A stream the TV plays at piece 100 with `ahead` pieces more made, and another one that begins. -> (the old one, the new one, what was told to the old one's ffmpeg)"""
        old, new, told = self.maker(known=float('inf')), self.maker(known=float('inf')), []
        patch = mock.patch.object(st, 'freeze', lambda process, on: told.append((process, on)) or True)
        patch.start()
        self.addCleanup(patch.stop)
        self.assertTrue(self.started(old, None))
        self.pieces(old, 75, 26 + ahead)
        old.activity.asked('seg00100.ts')
        self.assertEqual(told, [])
        return old, new, told

    def test_the_old_stream_rests_while_the_new_one_is_made(self):
        """Both ran side by side: 13 to 15 s for three pieces, 3 to 5 s alone."""
        old, new, told = self.resting(20)
        self.assertTrue(self.started(new, None))
        self.assertEqual(told, [(old.process, True)])
        self.assertTrue(old.piece_ready('seg00101.ts'))                   # what is made the TV gets all the same
        time.sleep(1.3)
        self.assertEqual(len(told), 1)
        old.activity.asked('index.m3u8')
        old.activity.asked('seg00119.ts')                                 # it holds 4 s and one more is there: it goes on before the TV has to wait
        self.until(lambda: len(told) > 1, 3)
        self.assertEqual(told[1:], [(old.process, False)])

    def test_the_old_stream_sleeps_on_once_the_tv_has_left_it(self):
        """It woke because its own picture ran out at a TV that played the new one already, and took the film from that one (made-up server, 2027-01-01)."""
        old, new, told = self.resting(20)
        self.assertTrue(self.started(new, None))
        later = time.monotonic() + 300
        old.activity.clock = lambda: later
        with mock.patch.object(old, 'in_hand', lambda: 0):
            time.sleep(1.2)
            self.assertEqual(told, [(old.process, True)])
            old.activity.asked('index.m3u8')                              # the new one was refused: the TV is sent back to this one
            self.until(lambda: len(told) > 1, 3)
        self.assertEqual(told[1:], [(old.process, False)])

    def test_a_stream_is_short_only_while_it_is_made(self):
        old, new, told = self.resting(2)
        self.assertTrue(old.short())
        self.pieces(old, 75, 60)
        self.assertFalse(old.short())
        self.pieces(old, 75, 28)
        old.process.returncode = 0                                        # all is made: nothing to rest, and nothing to wait for
        self.assertFalse(old.short())
        self.assertFalse(new.short())

    def test_what_the_tv_holds_itself_counts(self):
        """A TV takes every piece as soon as it is made: nothing lies ready past its last wish, and it has most of a minute all the same."""
        now = [100.0]
        taken = st.Activity(clock=lambda: now[0])
        self.assertEqual(taken.holds(4), 0)
        for n in range(75, 87):
            taken.asked('seg%05d.ts' % n)
        self.assertEqual(taken.holds(4), 48)
        now[0] += 20
        self.assertEqual(taken.holds(4), 28)
        taken.asked('seg00300.ts')                                        # a jump: what it held is worth nothing there
        self.assertEqual(taken.holds(4), 4)
        now[0] += 60
        self.assertEqual(taken.holds(4), 0)

    def test_an_old_stream_with_little_ahead_does_not_rest(self):
        old, new, told = self.resting(5)
        self.assertTrue(self.started(new, None))
        self.assertEqual(told, [])

    def test_the_old_stream_goes_on_when_the_new_one_does_not_come(self):
        old, new, told = self.resting(20)
        Popen.made.pop()
        worker = threading.Thread(target=new.start)
        worker.start()
        self.until(lambda: Popen.made)
        Popen.made[-1].returncode = 1
        worker.join(10)
        self.assertEqual(told, [(old.process, True), (old.process, False)])

    def test_the_picture_is_made_anew_also_without_a_graphics_card(self):
        maker = self.maker(card='libx264')
        self.assertTrue(self.started(maker))
        self.assertEqual(self.option(0, '-c:v'), 'libx264')
        self.assertTrue(self.option(0, '-vf').endswith(',subtitles=part00075.srt'))

    def test_an_older_picture_is_cut_every_4_s_too(self):
        maker = self.maker(codec='av1')
        self.assertTrue(self.started(maker))
        self.assertEqual(self.option(0, '-force_key_frames'), 'expr:gte(t,n_forced*4)')

    def test_without_a_length_there_is_no_stream(self):
        maker = self.maker(duration=0.0)
        self.assertIsNone(maker.start())
        self.assertEqual(Popen.made, [])

    def test_without_subtitles_nothing_changes(self):
        maker = self.maker()
        maker.lines = None
        self.assertTrue(self.started(maker))
        self.assertEqual((self.option(0, '-t'), self.option(0, '-vf'), maker.run_to), (None, None, None))


class TheMaker(unittest.TestCase):
    """What Kodi knows of the film is read when it is sent: later something else may play on this PC."""
    def test_a_maker_for_any_film_with_the_facts_of_that_moment(self):
        said = {'VideoPlayer.VideoCodec': 'hevc', 'VideoPlayer.AudioCodec': 'aac', 'VideoPlayer.HdrType': 'hdr10', 'VideoPlayer.Title': 'Fall', 'VideoPlayer.Year': '2022'}
        length = [5400.0]
        xbmc = types.SimpleNamespace(log=lambda *a: None, LOGINFO=1, LOGWARNING=2, getInfoLabel=lambda name: said.get(name, ''), Player=lambda: types.SimpleNamespace(getTotalTime=lambda: length[0]))
        asked = []
        with mock.patch.dict(sys.modules, {'xbmc': xbmc, 'xbmcvfs': types.SimpleNamespace(translatePath=lambda path: tempfile.gettempdir()),
                                           'windows_convert': types.SimpleNamespace(find=lambda translate: 'ffmpeg.exe')}), mock.patch.object(pt, '_shared_paths', lambda: None), \
                mock.patch.object(pt, '_english_subtitle', lambda xbmc, xbmcvfs, label: asked.append((label('VideoPlayer.Title'), label('VideoPlayer.Year')))):
            choice = pt._subtitles('film.mp4', 'film.mp4', 0.0)      # an MP4 the TV reads by itself, HDR: both can have subtitles
            said.clear()
            length[0] = 90.0
            makers = [choice.make(), choice.make()]
            choice.search()
        for maker in makers:
            self.addCleanup(maker.stop)
            self.assertIsInstance(maker, st.StreamConverter)
            self.assertEqual((maker.kind, maker.quick_only, maker.info['duration'], maker.info['hdr'], maker.info['streams'][0]['codec']), ('ts', True, 5400.0, True, 'hevc'))
        self.assertNotEqual(makers[0].folder, makers[1].folder)
        self.assertEqual(asked, [('Fall', '2022')])


def kodi_says(now, *tracks):
    """Kodi's answer about the sound tracks: (codec, is it the usual one)."""
    return {'currentaudiostream': {'index': now}, 'audiostreams': [{'index': n, 'codec': codec, 'isdefault': usual} for n, (codec, usual) in enumerate(tracks)]}


class TheChange(unittest.TestCase):
    """The old picture plays on while the one with the subtitles is made: where that one begins, and when the TV goes over."""
    def choice(self, place, pick=2, duration=3000):
        made = []

        class Maker(object):
            def __init__(self):
                self.link, self.folder, self.lines, self.info, self.stopped = None, 'folder', None, {'duration': duration}, 0
                made.append(self)

            def start(self):
                return 'http://pc/1'

            def stop(self):
                self.stopped += 1
        choice = subs.Choice('film.mkv', 'ffmpeg', Maker, None, airplay_convert.TEXT_SUBS, log=lambda text: None)
        began = time.monotonic()
        with mock.patch.object(subs, 'COMES', 2), mock.patch.object(subs, 'OVER', 1):
            self.assertIs(choice.stream(pick, place), made[0])
        return made[0], time.monotonic() - began

    def test_it_begins_ahead_and_the_tv_goes_over_there(self):
        began = time.monotonic()
        place = lambda: 300.5 + time.monotonic() - began
        maker, took = self.choice(place)
        self.assertEqual(maker.begin, 304.0)
        self.assertGreaterEqual(place(), 303.0)
        self.assertLess(took, 4)
        self.assertEqual(maker.place(), 304.0)                            # a moment early: the first piece, nothing before it
        began -= 30
        self.assertGreater(maker.place(), 330)

    def test_pressed_right_after_the_send_it_waits_until_the_tv_has_enough(self):
        """A film at 20 Mbit/s, subtitles picked 8 s after the picture came: the TV had nothing in hand, so the old stream could not rest and the new one got no film for 90 s (made-up server, 2027-01-01)."""
        began = time.monotonic()
        place = lambda: 300.5 + time.monotonic() - began
        old = mock.Mock(**{'short.side_effect': lambda: time.monotonic() - began < 1.5})
        with mock.patch.object(st, 'RUNNING', {old}):
            maker, took = self.choice(place)
            self.assertEqual(maker.begin, 304.0)                          # counted from where the TV is by then
            began = time.monotonic() - 1.0
            old.short.side_effect = lambda: True
            with mock.patch.object(subs, 'STORE', 1):
                maker, took = self.choice(place)                          # it never gets enough: tried all the same
        self.assertGreaterEqual(took, 1)

    def test_a_tv_that_stands_still_gets_it_from_its_own_place(self):
        """Paused on the TV, subtitles picked: its place never comes to a later beginning, and there is no piece for where it is."""
        maker, took = self.choice(lambda: 300.5)
        self.assertEqual((maker.begin, maker.place()), (300.5, 300.5))
        self.assertLess(took, 4)

    def test_another_sound_and_the_end_of_the_film_begin_at_the_place(self):
        began = time.monotonic()
        place = lambda: 300 + time.monotonic() - began
        for pick, duration in ((None, 3000), (2, 303)):
            maker, took = self.choice(place, pick, duration)
            self.assertLess(maker.begin, 302)
            self.assertLess(took, 1)


class SoundTrack(unittest.TestCase):
    """Sir, 2026-12-31: English picked on this PC, Portuguese on the TV, because the film's first sound track was sent always."""
    TWO = (('eac3', True), ('aac', False))

    def test_the_track_this_pc_plays_is_the_one(self):
        sound = airplay_convert.Sound(lambda: kodi_says(1, *self.TWO))
        self.assertEqual((sound.want, sound.sent, sound.plain()), (1, 1, False))
        self.assertTrue(airplay_convert.Sound(lambda: kodi_says(0, *self.TWO)).plain())
        self.assertFalse(airplay_convert.Sound(lambda: kodi_says(0, ('aac', False), ('aac', True))).plain())      # the TV would take the one marked as the usual one
        self.assertTrue(airplay_convert.Sound(lambda: kodi_says(0, ('aac', False))).plain())

        def broken():
            raise ValueError
        for ask in (lambda: None, lambda: {'currentaudiostream': {}, 'audiostreams': []}, lambda: kodi_says(7, *self.TWO), broken):
            sound = airplay_convert.Sound(ask)
            self.assertEqual((sound.want, sound.plain(), sound.changed()), (0, True, None))

    def test_a_change_counts_once_and_only_in_the_same_film(self):
        now, same = [0], [True]
        sound = airplay_convert.Sound(lambda: kodi_says(now[0], *self.TWO), lambda: same[0])
        self.assertIsNone(sound.changed())
        now[0] = 1
        self.assertIsNone(sound.changed())      # it may only be on its way past it
        self.assertEqual(sound.changed(), 1)
        sound.handled = 1
        self.assertIsNone(sound.changed())
        same[0], now[0] = False, 0
        self.assertEqual([sound.changed(), sound.changed()], [None, None])

    def test_ffmpeg_takes_that_track_and_copies_what_the_tv_plays(self):
        info = {'streams': [{'kind': 'video', 'codec': 'h264'}, {'kind': 'audio', 'codec': 'eac3'}, {'kind': 'audio', 'codec': 'aac'}]}
        args, says, playable = airplay_convert.plan(info, subs='none', sound=1)
        self.assertEqual(args[args.index('0:a:1') + 1:][:2], ['-c:a', 'copy'])
        self.assertIn('sound aac (track 2 of 2)', says)
        args = airplay_convert.plan(info, subs='none')[0]
        self.assertEqual(args[args.index('0:a:0') + 1:][:2], ['-c:a', 'aac'])
        self.assertIn('0:a:0', airplay_convert.plan(info, subs='none', sound=5)[0])      # no such track: the first, never none

    def test_a_film_the_tv_reads_itself_is_made_for_it_only_for_another_track(self):
        said = {'VideoPlayer.VideoCodec': 'h264', 'VideoPlayer.AudioCodec': 'aac'}
        now = [1]
        import json
        xbmc = types.SimpleNamespace(log=lambda *a: None, LOGINFO=1, LOGWARNING=2, getInfoLabel=lambda name: said.get(name, ''), executeJSONRPC=lambda text: json.dumps({'result': kodi_says(now[0], *self.TWO)}),
                                     Player=lambda: types.SimpleNamespace(getTotalTime=lambda: 5400.0, isPlayingVideo=lambda: True, getPlayingFile=lambda: 'film.mp4'))
        with mock.patch.dict(sys.modules, {'xbmc': xbmc, 'xbmcvfs': types.SimpleNamespace(translatePath=lambda path: tempfile.gettempdir()),
                                           'windows_convert': types.SimpleNamespace(find=lambda translate: 'ffmpeg.exe')}), mock.patch.object(pt, '_shared_paths', lambda: None):
            maker = pt._converter('film.mp4', 'film.mp4', 0.0)
            self.addCleanup(maker.stop)
            self.assertEqual((maker.sound, [x['codec'] for x in maker.info['streams']]), (1, ['h264', 'eac3', 'aac']))
            now[0] = 0
            self.assertIsNone(pt._converter('film.mp4', 'film.mp4', 0.0))      # the TV begins with that one too: sent as it is
            with mock.patch.object(airplay_convert, 'needs_convert', lambda source: True):
                maker = pt._converter('film.mkv', 'film.mp4', 0.0)
            self.addCleanup(maker.stop)
            self.assertEqual(maker.sound, 0)

    def test_a_file_made_ahead_with_another_track_is_not_used(self):
        import airplay_prewarm
        with tempfile.TemporaryDirectory() as root:
            folder = airplay_prewarm.folder_for('https://h/f.mkv', root)
            airplay_prewarm.write_state(folder, status='running', sound=1)
            self.assertEqual(airplay_prewarm.existing('https://h/f.mkv', root, sound=1), folder)
            self.assertIsNone(airplay_prewarm.existing('https://h/f.mkv', root, sound=0))


class Page(unittest.TestCase):
    """The Subtitles button on the playing page: the film is sent again while the old stream plays on (boards airplay-02 and 02b)."""
    def session(self, act, whole=True, tracks=((5, 'eng'), (2, 'ger')), found=None, refuse=0, streams=True, slow=0.0, at=0, can_begin=None, moves=None, asks_front=None, errors=0, remade=None, sound=None):
        """Opens the page, runs act(page), then presses Stop. Returns what happened."""
        seen = types.SimpleNamespace(told=[], sent=[], shown=[], log=[], streams=[], ended=0, focus=[], kept=[])
        told, state = seen.told, {'position': 1200.0, 'stream': 0}
        seen.tv = state

        class Box(object):
            def __init__(self):
                self.items, self.at = [], 0

            def reset(self):
                self.items = []

            def addItem(self, item):
                self.items.append(item)

            def selectItem(self, n):
                self.at = n

            def getSelectedPosition(self):
                return self.at

            def setWidth(self, value):
                pass

        class Dialog(object):
            def __init__(self, *args):
                self.props, self.gone, self.box = {}, threading.Event(), Box()

            def setProperty(self, key, value):
                self.props[key] = value
                seen.shown.append((key, value))

            def getControl(self, ident):
                return self.box

            def setFocusId(self, ident):
                seen.focus.append(ident)

            def doModal(self):
                time.sleep(0.2)
                try:
                    act(self, seen)
                finally:
                    self.onClick(pt.END)
                    self.gone.wait(8)

            def close(self):
                self.gone.set()

        class Item(object):
            def __init__(self, label):
                self.label, self.on = label, ''

            def setProperty(self, key, value):
                self.on = value

        class Helper(object):
            def call(self, request, wait=60):
                if request['cmd'] != 'state':
                    told.append(request['cmd'])
                    if request['cmd'] == 'seek':
                        return moves(state) if moves else {'ok': False, 'error': 'SeekRefused'}
                    return {'ok': True}
                if state.get('error'):
                    return {'ok': True, 'position': None, 'total': None, 'device_state': 'failed'}
                return {'ok': True, 'position': state['position'], 'total': 6000.0, 'device_state': 'playing'}
        player = types.SimpleNamespace(stop=lambda: None, isPlayingVideo=lambda: True, pause=lambda: None, seekTime=seen.kept.append, getTime=lambda: 0.0, getPlayingFile=lambda: '/film.mkv')
        n = {'n': 0}

        def cond(text):
            n['n'] += 1
            return text == 'Player.Paused' and n['n'] > 1
        xbmc = types.SimpleNamespace(Player=lambda: player, getCondVisibility=cond, getInfoLabel=lambda text: '', executebuiltin=lambda *a: None, log=lambda *a: None, LOGINFO=1)
        home = types.SimpleNamespace(setProperty=lambda k, v: None, getProperty=lambda k: '', clearProperty=lambda k: None)
        gui = types.SimpleNamespace(WindowXMLDialog=Dialog, Window=lambda ident: home, ListItem=Item)

        class Maker(object):
            def __init__(self):
                self.folder, self.lines, self.stopped = tempfile.mkdtemp(), None, 0
                seen.streams.append(self)

            def start(self):
                time.sleep(slow)
                return 'http://pc/%d' % len(seen.streams) if streams else None

            def stop(self):
                self.stopped += 1
        said = ''.join('  Stream #0:%d(%s): Subtitle: subrip\n' % row for row in tracks) or '  Stream #0:0: Video: h264\n'
        choice = subs.Choice('film.mkv', 'ffmpeg', Maker, lambda: found, airplay_convert.TEXT_SUBS, log=seen.log.append, looks=lambda source, exe: said)
        seen.choice, choice.sound = choice, sound
        bad, wrong = [refuse], [errors]

        def error():
            state['error'] = wrong[0] > 0      # the TV takes it, and then says it cannot play it
            wrong[0] -= 1

        def resend(maker, spot):
            seen.sent.append((None if maker is None else maker.lines and (maker.lines.index, maker.lines.source), spot()))
            if bad[0]:
                bad[0] -= 1
                return {'ok': False, 'error': 'TvRefused'}, 0, 0
            state['position'] = 4.0 if maker is not None else 1200.0
            error()
            return {'ok': True}, 1200.0 if maker is not None else 0, 0

        def begins_there(maker, spot):
            seen.sent.append((maker, spot()))
            state['position'] = 5.0
            error()
            return {'ok': True}, spot(), 0      # the list begins there (StreamConverter.begin_there), so the TV counts from 0

        def settled():
            seen.ended += 1
        with mock.patch.dict(sys.modules, {'xbmc': xbmc, 'xbmcgui': gui}), mock.patch.object(pt, '_shared_paths', lambda: None), mock.patch.object(subs.Lines, 'stop', lambda self: None):
            pt.now_page(Helper(), {'name': 'Bedroom'}, 'Fall', '', '2022', '', '', seen.log.append, '/film.mkv', kind='file', subs=choice, whole_again=lambda spot: whole, resend=resend if not at else begins_there, settled=settled, at=at, can_begin=can_begin, asks_front=asks_front, remade=remade)
        choice.stop()
        return seen

    def until(self, true, seconds=6):
        end = time.monotonic() + seconds
        while not true() and time.monotonic() < end:
            time.sleep(0.02)
        self.assertTrue(true())

    def choose(self, page, row):
        """Opens the list and picks this row. Returns the rows it showed."""
        page.onClick(pt.SUBS)
        self.until(lambda: page.props.get('pt.sublist'))
        self.until(lambda: page.focused())
        rows = [(item.label, item.on) for item in page.box.items]
        page.box.at = row
        page.onClick(pt.SUB_LIST)
        return rows

    def settle(self, page):
        self.until(lambda: page.props['pt.subs'] != 'busy' and not page.props['pt.sublist'])

    def both(self, seen, page):
        page.focused = lambda: seen.focus[-1:] == [pt.SUB_LIST]

    def test_on_and_off_again(self):
        got = []

        def act(page, seen):
            self.both(seen, page)
            self.until(lambda: page.props.get('pt.at') == '20:00')
            got.append((page.props['pt.subs'], page.props['pt.subword']))
            got.append(self.choose(page, 1))
            self.until(lambda: page.props['pt.subs'] == 'on')
            got.append((page.props['pt.subword'], page.props['pt.subhead'], seen.focus[-1]))
            self.until(lambda: page.props.get('pt.at') == '20:04')      # counted from where the new stream begins
            got.append(self.choose(page, 0))
            self.until(lambda: page.props['pt.subs'] == 'off')
        seen = self.session(act)
        self.assertEqual(got[0], ('off', 'Subtitles off'))
        self.assertEqual(got[1], [('Off', '1'), ('English', ''), ('German', '')])
        self.assertEqual(got[2], ('Subtitles: English', '', pt.SUBS))
        self.assertEqual(got[3], [('Off', ''), ('English', '1'), ('German', '')])
        self.assertEqual(seen.told, ['end', 'end', 'end'])                  # the old stream ends only when the new one is there; the last is Stop
        self.assertEqual(seen.sent, [((5, 'film.mkv'), 1200.0), (None, 1204.0)])
        self.assertEqual((len(seen.streams), seen.streams[0].stopped), (1, 1))      # off: the film as it was sent first
        heads = [value for key, value in seen.shown if key == 'pt.subhead' and value]
        self.assertEqual(heads, ['Starting again with subtitles', 'Starting again without subtitles'])
        self.assertIn(('pt.subline', 'A few seconds, then it goes on from 20:00'), seen.shown)

    def test_another_sound_track_goes_to_the_tv_from_the_same_second_with_the_subtitles_it_has(self):
        now = [0]
        sound = airplay_convert.Sound(lambda: kodi_says(now[0], ('eac3', True), ('aac', False)))

        def act(page, seen):
            self.both(seen, page)
            self.until(lambda: page.props.get('pt.at') == '20:00')
            now[0] = 1
            self.until(lambda: len(seen.sent) == 1, 8)
            self.until(lambda: page.props.get('pt.at') == '20:04')
            self.settle(page)
            self.assertEqual((page.props['pt.subs'], page.props['pt.subword']), ('off', 'Subtitles off'))
            self.choose(page, 1)
            self.until(lambda: page.props['pt.subs'] == 'on')
            self.until(lambda: page.props.get('pt.at') == '20:04')
            now[0] = 0
            self.until(lambda: len(seen.sent) == 3, 8)
            self.settle(page)
            self.assertEqual(page.props['pt.subword'], 'Subtitles: English')      # they stay
            self.choose(page, 0)
            self.until(lambda: page.props['pt.subs'] == 'off')
        seen = self.session(act, sound=sound)
        self.assertEqual(seen.sent, [(None, 1200.0), ((5, 'film.mkv'), 1204.0), ((5, 'film.mkv'), 1204.0), (None, 1204.0)])
        self.assertEqual(len(seen.streams), 3)      # the last one, with the first track again, is the film as it was sent first
        self.assertEqual([value for key, value in seen.shown if key == 'pt.subhead' and value], ['Starting again with subtitles', 'Starting again without subtitles'])

    def test_a_sound_track_the_tv_does_not_take_leaves_it_as_it_was_and_is_not_tried_again(self):
        now = [0]
        sound = airplay_convert.Sound(lambda: kodi_says(now[0], ('eac3', True), ('aac', False)))

        def act(page, seen):
            self.until(lambda: page.props.get('pt.at') == '20:00')
            now[0] = 1
            self.until(lambda: seen.streams and page.props['pt.subs'] == 'off', 8)
            time.sleep(3)
        seen = self.session(act, sound=sound, streams=False)
        self.assertEqual((seen.sent, len(seen.streams), sound.want), ([], 1, 0))
        self.assertNotIn(('pt.subhead', 'The film keeps playing without them'), seen.shown)      # that is said of subtitles

    def test_a_tv_that_begins_at_the_front_gets_the_stream_again_from_the_right_second(self):
        """Tester, 2026-12-31: sent at 2:34, the TV asked for piece 0 and showed the film's beginning, and after Stop this PC kept 1:06."""
        def act(page, seen):
            seen.tv['position'] = 4.0
            self.until(lambda: seen.sent, 12)
            self.until(lambda: page.props.get('pt.at') == '15:05')
        seen = self.session(act, at=900, can_begin=lambda: True)
        self.assertEqual((seen.told, seen.sent), (['seek', 'end', 'end'], [(None, 900)]))
        self.assertEqual(seen.kept[-1:], [905.0])

    def test_the_first_send_of_a_film_as_it_is_gets_to_the_place_in_the_same_session(self):
        """Tester, 2026-12-31: a new TV got Oppenheimer as it is from 5:33 and showed the beginning for as long as it played; only the next send was right."""
        made = types.SimpleNamespace(stop=lambda: None)

        def act(page, seen):
            seen.tv['position'] = 4.0
            self.until(lambda: seen.sent, 12)
            self.until(lambda: page.props.get('pt.at') == '15:05')
        seen = self.session(act, at=900, can_begin=lambda: False, remade=lambda: made)
        self.assertEqual((seen.told, seen.sent, seen.kept[-1:]), (['seek', 'end', 'end'], [(made, 900)], [905.0]))

        def failing(page, seen):
            seen.tv['position'] = 4.0
            self.until(lambda: len(seen.sent) == 3, 14)
            self.until(lambda: page.props.get('pt.at') == '15:05')
        seen = self.session(failing, at=900, can_begin=lambda: False, remade=lambda: made, errors=2)
        self.assertEqual([what for what, _ in seen.sent], [made, made, None])      # twice, then the film as it was

    def test_a_tv_that_loads_the_front_gets_the_right_list_at_once(self):
        """No wait for the picture and no try to move it: the pieces it asks for say it."""
        began, asked = [], []

        def front(second):
            asked.append(second)
            return len(asked) > 3

        def act(page, seen):
            began.append(time.monotonic())
            seen.tv['position'] = 0.0
            self.until(lambda: seen.sent)
            began.append(time.monotonic())
            self.until(lambda: page.props.get('pt.at') == '15:05')
        self.addCleanup(pt.BEGAN_AT_FRONT.clear)
        del pt.BEGAN_AT_FRONT[:]
        seen = self.session(act, at=900, can_begin=lambda: True, asks_front=front)
        self.assertEqual((seen.told, seen.sent, seen.kept[-1:]), (['end', 'end'], [(None, 900)], [905.0]))
        self.assertLess(began[1] - began[0], 2.5)
        self.assertEqual((pt.BEGAN_AT_FRONT, len(asked)), ([True], 4))      # remembered for the next send, and not asked again

    def test_a_tv_that_never_was_at_the_place_does_not_take_it_from_the_person(self):
        def act(page, seen):
            seen.tv['position'] = 4.0
            self.until(lambda: 'seek' in seen.told, 12)
            seen.tv['position'] = 66.0
            self.until(lambda: page.props.get('pt.at') == '1:06')
        seen = self.session(act, at=154, can_begin=lambda: False)      # the film itself was sent: nothing to send again from there
        self.assertEqual((seen.sent, seen.kept[-1:]), ([], [154.0]))
        nothing = self.session(act, at=154, can_begin=lambda: False, remade=lambda: None)      # and no stream can be made of it (HDR)
        self.assertEqual((nothing.sent, nothing.told, nothing.kept[-1:]), ([], ['seek', 'seek', 'end'], [154.0]))      # quick first, then every way there is

        def at_once(page, seen):      # Stop before the TV was even looked at
            seen.tv['position'] = 2.0
            self.until(lambda: page.props.get('pt.at') == '0:02')
        early = self.session(at_once, at=154)
        self.assertEqual(early.kept[-1:], [154.0])

    def test_a_place_a_person_chose_on_the_tv_is_kept_also_when_it_is_earlier(self):
        def act(page, seen):
            seen.tv['position'] = 905.0
            self.until(lambda: page.props.get('pt.at') == '15:05')
            time.sleep(5)
            seen.tv['position'] = 60.0
            self.until(lambda: page.props.get('pt.at') == '1:00')
        seen = self.session(act, at=900, can_begin=lambda: True)
        self.assertEqual((seen.told, seen.kept[-1:]), (['end'], [60.0]))

    def test_a_tv_that_is_moved_keeps_its_own_time(self):
        def moves(state):
            state['position'] = 901.0
            return {'ok': True}

        def act(page, seen):
            seen.tv['position'] = 4.0
            self.until(lambda: page.props.get('pt.at') == '15:01', 12)
        seen = self.session(act, at=900, can_begin=lambda: True, moves=moves)
        self.assertEqual((seen.told, seen.sent, seen.kept[-1:]), (['seek', 'end'], [], [901.0]))

    def test_off_on_a_tv_that_starts_films_at_their_front_is_a_stream_from_here_without_them(self):
        def act(page, seen):
            self.both(seen, page)
            self.choose(page, 2)
            self.until(lambda: page.props['pt.subs'] == 'on')
            self.choose(page, 0)
            self.until(lambda: page.props['pt.subs'] == 'off')
        seen = self.session(act, whole=False)
        self.assertEqual([what for what, _ in seen.sent], [(2, 'film.mkv'), None])
        self.assertEqual(len(seen.streams), 2)
        self.assertIsNone(seen.streams[1].lines)

    def test_the_old_picture_plays_on_until_the_new_one_is_made_and_when_it_does_not_come(self):
        def act(page, seen):
            self.both(seen, page)
            self.choose(page, 1)
            self.until(lambda: page.props['pt.subs'] == 'busy')
            page.onClick(pt.PAUSE)                                          # Pause and the button wait
            page.onClick(pt.SUBS)
            self.assertEqual(seen.told, [])
            self.settle(page)
            self.assertEqual((page.props['pt.subs'], page.props['pt.subhead']), ('off', 'The film keeps playing without them'))
        seen = self.session(act, streams=False, slow=0.5)
        self.assertEqual((seen.sent, seen.told), ([], ['end']))            # only Stop at the end

    def test_a_tv_that_refuses_gets_the_film_as_before(self):
        def act(page, seen):
            self.both(seen, page)
            self.choose(page, 1)
            self.until(lambda: len(seen.sent) == 3)
            self.settle(page)
            self.assertEqual((page.props['pt.subs'], page.props['pt.status'], page.props['pt.subhead']), ('off', '', 'The film keeps playing without them'))
        for how in ({'refuse': 2}, {'errors': 2}):      # it says no at once, or takes it and says a second later that it cannot play it
            seen = self.session(act, **how)
            self.assertEqual([what for what, _ in seen.sent], [(5, 'film.mkv'), (5, 'film.mkv'), None])
            self.assertTrue(seen.streams[0].stopped)
            self.assertNotIn(('pt.subword', 'Subtitles: English'), seen.shown)      # never said over a TV that shows nothing
            self.assertFalse([value for key, value in seen.shown if key == 'pt.status' and 'could not' in value])

    def test_a_tv_that_takes_them_at_the_second_try(self):
        """Roku TV, 2026-12-31, 1 of 3: error -12927 after a second, not one piece fetched; the same stream played at the next try."""
        def act(page, seen):
            self.both(seen, page)
            self.choose(page, 1)
            self.until(lambda: page.props['pt.subs'] == 'on')
            self.assertEqual((len(seen.sent), page.props['pt.status'], page.props['pt.subhead']), (2, '', ''))
        seen = self.session(act, errors=1)
        self.assertEqual((len(seen.streams), seen.streams[0].stopped), (1, 1))      # the same stream, ended by Stop
        self.assertIn('an error before the picture): once more', ' '.join(seen.log))

    def test_a_tv_that_refuses_both_says_so(self):
        def act(page, seen):
            self.both(seen, page)
            self.choose(page, 1)
            self.until(lambda: page.props['pt.status'])
            self.assertEqual(page.props['pt.status'], 'This TV could not play the video. Press Stop to go back.')
        self.session(act, refuse=3)
        self.session(act, errors=3)

    def test_stop_while_it_starts_again(self):
        def act(page, seen):
            self.both(seen, page)
            self.choose(page, 1)
            self.until(lambda: seen.streams)
        seen = self.session(act, slow=0.6)
        self.assertEqual((seen.sent, seen.told), ([], ['end']))
        self.until(lambda: seen.streams[0].stopped)

    def test_a_film_without_any_looks_for_english_ones(self):
        def act(page, seen):
            self.both(seen, page)
            self.assertEqual(self.choose(page, 1), [('Off', '1'), ('Find English subtitles', '')])
            self.assertIn(('pt.subnone', '1'), seen.shown)
            self.until(lambda: page.props['pt.subs'] == 'on')
            self.assertEqual(page.props['pt.subword'], 'Subtitles: English')
            self.assertEqual(self.choose(page, 1), [('Off', ''), ('English', '1')])      # chosen already: nothing is sent
            self.settle(page)
        seen = self.session(act, tracks=(), found=('x.srt', 'Caf\u00e9'.encode('cp1252')))
        self.assertEqual(len(seen.sent), 1)
        (index, source), _ = seen.sent[0]
        self.assertEqual((index, Path(source).name, Path(source).read_text(encoding='utf-8')), (None, 'found.srt', 'Caf\u00e9'))

    def test_a_film_with_other_languages_only_offers_english_too(self):
        def act(page, seen):
            self.both(seen, page)
            self.assertEqual([label for label, _ in self.choose(page, 2)], ['Off', 'German', 'Find English subtitles'])
            self.assertNotIn(('pt.subnone', '1'), seen.shown)
            self.until(lambda: page.props['pt.subs'] == 'on')
            self.assertEqual(page.props['pt.subword'], 'Subtitles: English')
            self.assertEqual([label for label, _ in self.choose(page, 2)], ['Off', 'German', 'English'])
            self.settle(page)
        self.assertEqual(len(self.session(act, tracks=((2, 'ger'),), found=('x.srt', b'words')).sent), 1)

    def test_none_found_and_no_key(self):
        for found, head, line in ((None, 'No English subtitles found', 'The film keeps playing without them'), ('no key', 'Add a free subtitle key in Settings to find subtitles', '')):
            def act(page, seen):
                self.both(seen, page)
                self.choose(page, 1)
                self.until(lambda: page.props['pt.subhead'] == head)
                self.settle(page)
                self.assertEqual((page.props['pt.subline'], page.props['pt.subs']), (line, 'off'))
                self.until(lambda: not page.props['pt.subhead'])            # it goes by itself
            with mock.patch.object(pt, 'NOTE_FOR', 1):
                seen = self.session(act, tracks=(), found=found)
            self.assertEqual((seen.sent, seen.streams), ([], []))

    def test_esc_closes_only_the_list(self):
        def act(page, seen):
            self.both(seen, page)
            page.onClick(pt.SUBS)
            self.until(page.focused)
            page.onAction(types.SimpleNamespace(getId=lambda: 92))
            self.assertEqual((page.props['pt.sublist'], seen.focus[-1], page.gone.is_set()), ('', pt.SUBS, False))
        self.assertEqual(self.session(act).sent, [])


if __name__ == '__main__':
    unittest.main()
