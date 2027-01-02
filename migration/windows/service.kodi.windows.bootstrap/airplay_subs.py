"""Subtitles drawn into the picture for Play on TV (boards airplay-02 and 02b): which text tracks a film has, and its lines, collected while the film is read. Python 3.8.

ffmpeg's filter wants all lines when it starts, but a film from the web gives them only as it is read. So a second reader runs ahead and collects them (Lines), and the picture is made in
stretches, each only as far as the lines are known (airplay_stream.StreamConverter with `lines`). Only text is possible this way: a Blu-ray's or DVD's subtitles are pictures and are never listed.
"""
import os
import re
import subprocess
import threading
import time

NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0) | getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0)
LEAD = 10          # seconds read before the wanted place: a line that began before it may still be on the screen
MARGIN = 4         # a line can stand this many seconds later in the file than its picture
FAR = 120          # a place further ahead of the reader than this gets a reader of its own
WAIT = 25          # seconds the lines of a place are waited for; then it is made with what is there
COMES = 28         # seconds: a stream with the film's own lines begins this far past the TV's place, and the TV goes over to it when it is there
STORE = 60         # seconds waited at most until the TV has enough in hand for its stream to rest
STILL = 2.5        # seconds without a new place: the TV is paused
OVER = 3           # seconds the going over takes: the old stream is ended, the new one sent
FIRST, SECOND, LEAST = 12, 16, 40      # seconds of the first stretch of a send, of the next (the TV has only the first one by then), and of every later one
STREAM = re.compile(r'^\s*Stream #0:(\d+)(?:\[[^\]]*\])?(?:\((\w+)\))?: Subtitle: (\w+)(.*)$')
CUE = re.compile(r'(\d+):(\d\d):(\d\d)[,.](\d{3})\s*-->\s*(\d+):(\d\d):(\d\d)[,.](\d{3})')
SAME = {'deu': 'ger', 'fra': 'fre', 'nld': 'dut', 'ces': 'cze', 'ell': 'gre', 'ron': 'rum', 'zho': 'chi', 'en': 'eng', 'de': 'ger', 'fr': 'fre', 'es': 'spa', 'it': 'ita', 'pt': 'por'}


def tracks(said, text_codecs):
    """[(stream index, language)] of the text tracks in what `ffmpeg -i` printed: one per language, English first. A track with only the foreign lines (forced) counts when there is no other."""
    found = {}
    for line in str(said or '').splitlines():
        match = STREAM.match(line)
        if match and match[3].lower() in text_codecs:
            language = (match[2] or 'und').lower()
            language = SAME.get(language, language)
            rank = ('(forced)' in match[4], 'hearing impaired' in match[4], int(match[1]))
            if language not in found or rank < found[language]:
                found[language] = rank
    return sorted(((rank[2], language) for language, rank in found.items()), key=lambda row: (row[1] != 'eng', row[0]))


def probe(source, ffmpeg, timeout=60):
    try:
        done = subprocess.run([ffmpeg, '-hide_banner', '-i', source], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=timeout, creationflags=NO_WINDOW, stdin=subprocess.DEVNULL)
        return done.stderr or ''
    except (OSError, subprocess.SubprocessError):
        return ''


def parse(text):
    """[(start, end, words)] of an .srt file, also of one that is still being written (its last line may be cut and is left out)."""
    out = []
    blocks = re.split(r'\n\s*\n', str(text or '').replace('\r\n', '\n'))
    for block in blocks[:-1]:
        found = CUE.search(block)
        words = block[found.end():].strip('\n') if found else ''
        if words.strip():
            n = [int(x) for x in found.groups()]
            out.append((n[0] * 3600 + n[1] * 60 + n[2] + n[3] / 1000.0, n[4] * 3600 + n[5] * 60 + n[6] + n[7] / 1000.0, words))
    return out


def clock(seconds):
    ms = int(round(max(0.0, seconds) * 1000))
    return '%02d:%02d:%02d,%03d' % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


class Lines(object):
    """The lines of one text track. index: the stream in `source`; None: `source` is a subtitle file and all of it is known at once."""

    def __init__(self, source, ffmpeg, folder, index=None, log=None, popen=subprocess.Popen):
        self.source, self.ffmpeg, self.folder, self.index, self.log, self.popen = source, ffmpeg, folder, index, log or (lambda text: None), popen
        self.lock, self.process, self.began, self.number = threading.RLock(), None, None, 0
        self.kept = []      # lines of readers before this one
        self.stop_at = None      # this reader is ended once the lines are known to this second; None: it reads to the film's end
        self.ended = False       # ... and it was
        self.cancelled = threading.Event()

    def _file(self, kind):
        return os.path.join(self.folder, 'lines%d.%s' % (self.number, kind))

    def _read(self, name):
        try:
            with open(name, encoding='utf-8', errors='replace') as handle:
                return handle.read()
        except OSError:
            return ''

    def _run(self, at, stop=None):
        with self.lock:
            if self.process is not None:
                self.kept = self.all()
                self._end()
                self.number += 1
            self.began = 0.0 if self.index is None else max(0.0, at - LEAD)
            self.stop_at, self.ended = stop if self.index is not None else None, False      # not ffmpeg's own -t: the picture ended there, the lines were read to the film's end
            seek = ['-ss', '%.3f' % self.began] if self.began else []
            # the picture is read along without being decoded: how far that is says how far the lines are known, also where nobody speaks
            # -copyts: a line keeps its time in the film. Without it all lines moved by up to a whole picture group, and by the film's own beginning
            # framecrc writes the time of every picture in the film's own clock (ffmpeg's -progress counts from somewhere near the reader's beginning)
            along = ['-map', '0:v:0', '-c', 'copy', '-flush_packets', '1', '-f', 'framecrc', os.path.basename(self._file('txt'))] if self.index is not None else []
            self.process = self.popen([self.ffmpeg, '-y', '-hide_banner', '-loglevel', 'error'] + seek + ['-copyts', '-i', self.source,
                                       '-map', '0:%d' % (self.index or 0), '-c:s', 'srt', '-flush_packets', '1', '-f', 'srt', os.path.basename(self._file('srt'))] + along,
                                      stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW, cwd=self.folder)

    def known(self):
        """(from, to): the seconds of the film whose lines are all here."""
        if self.process is None:
            return 0.0, 0.0
        if self.ended:
            return self.began, float(self.stop_at)
        if self.process.poll() is not None:
            return (self.began, float('inf')) if self.process.returncode == 0 else (self.began, self._progress())
        return self.began, self._progress()

    def _progress(self):
        try:
            with open(self._file('txt'), 'rb') as handle:
                unit = re.search(rb'#tb 0: (\d+)/(\d+)', handle.read(600))
                handle.seek(0, 2)
                handle.seek(max(0, handle.tell() - 4000))
                rows = handle.read().split(b'\n')[1:-1]      # whole rows only: "0, dts, pts, length, size, sum"
        except OSError:
            return self.began
        times = [int(row.split(b',')[1]) for row in rows if row.startswith(b'0,') and row.count(b',') >= 5 and row.split(b',')[1].strip().lstrip(b'-').isdigit()]
        return max(self.began, max(times) * int(unit[1]) / float(unit[2]) - MARGIN) if times and unit else self.began

    def all(self):
        done = self.process is not None and self.process.poll() is not None and not self.ended
        return self.kept + parse(self._read(self._file('srt')) + ('\n\n' if done else ''))

    def until(self, at, wanted, stop=None):
        """The second up to which the lines from `at` on are known, once that is `wanted` or later (or nothing more comes in time).
        stop: a reader started for it ends at that second. A debrid film is given to two at a time (remote_media.SERIAL_PIECES): one that reads on keeps the picture waiting."""
        end = time.monotonic() + WAIT
        with self.lock:
            first, last = self.known()
            if self.process is None or at < first or at > last + FAR or (self.ended and last < wanted):
                self._run(at, stop)
        while not self.cancelled.is_set():
            last = self.known()[1]
            if last >= wanted:
                with self.lock:
                    if self.stop_at is not None and not self.ended and last >= self.stop_at and last != float('inf'):
                        self._end()
                        self.ended = True
                return last
            if self.process.poll() is not None or time.monotonic() > end:
                self.log('subtitles: the lines are known to %d s, wanted to %d s%s' % (last, wanted, '' if self.process.poll() is None else ', the reader stopped (code %s)' % self.process.returncode))
                return wanted
            time.sleep(0.1)
        return wanted

    def write(self, start, stop, name):
        """The lines between two seconds of the film as an .srt file whose clock begins at `start`. Returns how many."""
        rows = sorted({row for row in self.all() if row[1] > start and row[0] < stop})
        with open(os.path.join(self.folder, name), 'w', encoding='utf-8') as handle:
            for n, (a, b, words) in enumerate(rows, 1):
                handle.write('%d\n%s --> %s\n%s\n\n' % (n, clock(a - start), clock(b - start), words))
            if not rows:      # the filter refuses an empty file
                handle.write('1\n99:00:00,000 --> 99:00:01,000\n-\n\n')
        return len(rows)

    def _end(self):
        if self.process is not None and self.process.poll() is None:
            try:
                self.process.kill()
                self.process.wait(5)
            except Exception:   # noqa: BLE001
                pass

    def stop(self):
        self.cancelled.set()
        with self.lock:
            self._end()


def drawn(args, name):
    """ffmpeg's picture options with the lines of file `name` (in ffmpeg's own folder) drawn in, last of all filters."""
    args, draw = list(args), 'subtitles=%s' % name
    if '-vf' in args:
        at = args.index('-vf') + 1
        if args[at].startswith('vpp_qsv'):      # the picture lies on the Intel chip: it is fetched first
            args[at] += ',hwdownload,format=nv12'
        elif args[at].startswith('zscale'):      # HDR colours mapped on the processor: 4K ran at 0.5x here, made 1080 lines first at 1.6x (2026-12-31)
            args[at] = "scale=-2:'min(1080,ih)'," + args[at]
        args[at] += ',' + draw
    else:
        at = args.index('-c:v')
        args[at:at] = ['-vf', draw]
    return args


class Choice(object):
    """The subtitles one film can have on the TV, and the streams made with them. A choice is None (off), the number of a text track, or 'found' (the one from the subtitle source).
    make: () -> a new StreamConverter of the film; find: () -> (file name, bytes), 'no key' or None."""

    def __init__(self, source, ffmpeg, make, find, codecs, log=None, looks=probe):
        self.source, self.ffmpeg, self.make, self.find, self.codecs, self.log, self.looks = source, ffmpeg, make, find, codecs, log or (lambda text: None), looks
        self.tracks, self.known, self.found, self.worker = [], False, None, None
        self.maker, self.fresh, self.over = None, None, False      # the stream the TV has now, and the one being made for it

    def look(self):
        """Reads the film's tracks behind the page. Asked again after a failure."""
        if self.known or (self.worker is not None and self.worker.is_alive()):
            return
        self.worker = threading.Thread(target=self._look, name='kodi-windows-play-on-tv-tracks', daemon=True)
        self.worker.start()

    def _look(self):
        said = self.looks(self.source, self.ffmpeg)
        self.known = 'Stream #0:' in said
        self.tracks = tracks(said, self.codecs)
        self.log('subtitles: %s' % ('%d text tracks in the film' % len(self.tracks) if self.known else 'the film did not answer'))

    def ready(self, wait=20):
        self.look()
        if self.worker is not None:
            self.worker.join(wait)
        return self.known

    def search(self):
        """True when the subtitle source had English ones, else 'no key' or None."""
        try:
            got = self.find()
        except Exception as error:   # noqa: BLE001
            self.log('subtitles: the search failed (%s)' % type(error).__name__)
            got = None
        if not got or got == 'no key':
            self.log('subtitles: %s' % (got or 'none found'))
            return got or None
        self.found = got
        return True

    def stream(self, pick, place):
        """A stream of the film from place() on with these subtitles drawn in, its first pieces made (its address: .link). None when it did not come."""
        maker = self.make() if not self.over else None
        if maker is None:
            return None
        self.fresh = maker
        if self.over:      # the session ended in this very moment
            self.drop()
            return None
        self._wait_store()
        maker.begin, maker.place = max(0.0, float(place() or 0)), place
        length = float((getattr(maker, 'info', None) or {}).get('duration') or 0)
        later = pick is not None and pick != 'found' and maker.begin + 2 * COMES < length and self._plays(place)
        if later:      # the old picture plays on while this one is made: made from the place at the press, its first pieces were behind the TV, and the TV stood black for 30 to 45 s (2027-01-01)
            maker.begin = float(-(-(maker.begin + COMES) // 4) * 4)      # where a piece begins
            maker.place = lambda: (lambda now: maker.begin if maker.begin - OVER - 1 <= now < maker.begin else now)(float(place() or 0))      # gone over a moment early: not a place before the first piece
        if pick == 'found':
            name = 'found.' + (self.found[0].rsplit('.', 1)[-1].lower() if self.found[0].lower().endswith(('.srt', '.vtt', '.ass', '.ssa')) else 'srt')
            with open(os.path.join(maker.folder, name), 'w', encoding='utf-8', newline='\n') as handle:
                handle.write(words_of(self.found[1]))
            maker.lines = Lines(os.path.join(maker.folder, name), self.ffmpeg, maker.folder, None, self.log)
        elif pick is not None:
            maker.lines = Lines(self.source, self.ffmpeg, maker.folder, pick, self.log)
        try:
            maker.link = maker.start()
        except Exception as error:   # noqa: BLE001
            self.log('subtitles: no stream (%s)' % type(error).__name__)
            maker.link = None
        if maker.link and later:
            self._wait_there(maker, place)
        if maker.link and not self.over:
            return maker
        self.drop()
        return None

    def _wait_store(self):
        """Until the TV has enough in hand for its stream to rest (airplay_stream.REST): right after a send it has not, and the new one got no film beside it."""
        import airplay_stream
        began = time.monotonic()
        while not self.over and time.monotonic() - began < STORE and any(maker.short() for maker in list(airplay_stream.RUNNING)):
            time.sleep(0.25)
        if time.monotonic() - began > 1:
            self.log('subtitles: waited %.0f s until the TV had enough in hand' % (time.monotonic() - began))

    def _plays(self, place):
        """Whether the TV's place moves; known after a second while it plays."""
        at, end = place(), time.monotonic() + STILL
        while not self.over and time.monotonic() < end:
            time.sleep(0.1)
            if place() != at:
                return True
        return False

    def _wait_there(self, maker, place):
        """Until the TV's old picture has come to where the new one begins; not for a TV that stands still or was moved."""
        at, moved = float(place() or 0), time.monotonic()
        while not self.over and maker.begin - COMES - 5 <= at < maker.begin - OVER and time.monotonic() - moved < 4:
            time.sleep(0.1)
            now = float(place() or 0)
            if now != at:
                at, moved = now, time.monotonic()

    def drop(self):
        """The stream made last is not used."""
        maker, self.fresh = self.fresh, None
        if maker is not None:
            maker.stop()

    def keep(self, maker):
        """The TV plays `maker` now (None: the film as it was sent first): the one before it ends."""
        old, self.maker = self.maker, maker
        if self.fresh is maker:
            self.fresh = None
        if old is not None and old is not maker:
            old.stop()

    def stop(self):
        self.over = True
        self.drop()
        self.keep(None)


def words_of(data):
    """The text of a subtitle file: UTF-8, UTF-16 or the old Windows letters (ffmpeg drops every line that is not UTF-8)."""
    for code in (('utf-16',) if data[:2] in (b'\xff\xfe', b'\xfe\xff') else ()) + ('utf-8-sig', 'cp1252'):
        try:
            return data.decode(code).replace('\r\n', '\n')
        except UnicodeDecodeError:
            pass
    return data.decode('latin-1').replace('\r\n', '\n')
