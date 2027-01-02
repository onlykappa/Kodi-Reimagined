"""Play on TV that starts in seconds: the movie is remuxed into HLS segments while the TV watches (owner, 2026-12-15: "25 minutes, how can we shorten it").

The whole-file route reads all of a source (5.2 GB at 4 to 5 MB/s is 17 to 25 minutes) before the TV can start. A movie plays at 0.8 MB/s, so a link that gives 4 MB/s is five times
faster than the TV needs: ffmpeg copies the picture into fragmented-MP4 HLS segments as it reads, the TV is handed the playlist once three segments exist, and the rest is made while it plays.
The playlist is an EVENT playlist (it only grows, ENDLIST comes when ffmpeg is done), so the TV can seek only inside what is made. Subtitle tracks are not carried (the phone's route has the same limit
until its text-track support is ported). Off unless the file `cast_live_remux.on` is in the add-on's profile folder: an earlier try with HLS segments on this owner's Apple TV fetched the playlist
and the init segment over and over and never asked for a media segment (2026-12-14), so the first run on a TV is a test. Never logs an address or a name.
Compatible with Kodi's embedded Python 3.8."""
import os
import re
import shutil
import subprocess
import threading
import time
import weakref

import airplay_convert
import cast_space

FLAG = 'cast_live_remux.on'
SEGMENT = 6              # seconds per segment
CUSHION = 3              # segments made before the TV is told
WAIT = 90                # seconds ffmpeg has to make the cushion (a slow link)
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
BEHIND = NO_WINDOW | getattr(subprocess, 'BELOW_NORMAL_PRIORITY_CLASS', 0)      # the film is made well ahead of the TV: Kodi's pages and the person's own programs go first (7 of 10 cores, PC 2026-12-23)
TYPES = {'.m3u8': 'application/vnd.apple.mpegurl', '.m4s': 'video/iso.segment', '.mp4': 'video/mp4', '.ts': 'video/mp2t'}


OFF = 'cast_live_remux.off'


def enabled(profile):
    """On unless the profile has `cast_live_remux.off`. Owner 2026-12-18 on the PC (Apple TV 4K, a 1.5 GB HDR10 MKV episode): the whole-file route took 4+ min and the
    TV showed nothing; this route played in 22 s with the whole length and seeks ('it worked nice'), and the owner asked for a build with it."""
    try:
        return not os.path.isfile(os.path.join(profile, OFF))
    except (OSError, TypeError):
        return True


def mode(profile):
    """'ts' (MPEG-TS pieces, the form that played on the owner's Apple TV) unless the switch file `cast_live_remux.on` says fmp4."""
    try:
        with open(os.path.join(profile, FLAG), encoding='utf-8') as handle:
            return 'fmp4' if 'fmp4' in handle.read().lower() else 'ts'
    except (OSError, TypeError):
        return 'ts'


ENCODED_SEGMENT = 4      # seconds per piece when the picture is encoded: ffmpeg places the keyframes, so the TV is told after 3 x 4 s, not after 3 pieces of the source's
                         # own keyframe spacing (PC 2026-12-18: 10.7 s pieces, 32 s made before the TV was told)

# "make a forced frame a whole one" has another name in each encoder, and ffmpeg takes a wrong one without a word. 2026-12-31, NVIDIA with Intel's name: pieces of 10.4 s in a list that says 4 s,
# so the TV's time and every jump were wrong
FORCED_IDR = {'h264_qsv': '-forced_idr', 'h264_nvenc': '-forced-idr', 'h264_amf': '-forced_idr'}


# A film from the web whose connection breaks or falls silent once: ffmpeg opens it again from the same byte. Without this it ended there with code 0, and the TV stopped after the pieces that
# were made (tried 2026-12-31: 8 of 60 pieces; with it all 60). Waits of 0, 1, 3 and 7 s, then it gives up. Fewer tries
# (-reconnect_max_retries) are worse: a server that always breaks at the same byte was asked 82 times in 33 s then, not 42 in 94 s. A refusal (403, 429) is not asked again.
AGAIN = ['-reconnect', '1', '-reconnect_streamed', '1', '-reconnect_on_network_error', '1', '-reconnect_delay_max', '10', '-rw_timeout', '20000000']


def web_args(source):
    """Options before -i for a film that comes over http(s)."""
    return list(AGAIN) if re.match(r'https?://', str(source), re.I) else []


def refused(text):
    """True when ffmpeg's words say that the server refused: it is left alone then."""
    return bool(re.search(r'HTTP error 4\d\d|Server returned 4', str(text or '')))


def command(ffmpeg, source, args, folder, kind='fmp4', segment=SEGMENT, start=0, skip=0, span=0):
    """The ffmpeg command line: the source, the picture/sound options of airplay_convert.plan, and the HLS output into `folder`. span: only so many seconds are made (0: to the end)."""
    if kind == 'ts':
        args = [x for n, x in enumerate(args) if x != '-tag:v' and not (n and args[n - 1] == '-tag:v')]
        tail = ['-hls_segment_type', 'mpegts', '-hls_flags', 'independent_segments', '-hls_segment_filename', 'seg%05d.ts', 'index.m3u8']
    else:
        tail = ['-hls_segment_type', 'fmp4', '-hls_fmp4_init_filename', 'init.mp4', '-hls_flags', 'independent_segments', '-hls_segment_filename', 'seg%05d.m4s', 'index.m3u8']      # relative: ffmpeg puts the init file beside where it runs, so it runs in `folder`
    seek, shift = [], []
    if start:      # a run that begins at piece `start` (the TV jumped there): the source is read from that second, the pieces keep their place in the film's time and numbering
        seek, shift = ['-ss', str(start * segment)], ['-output_ts_offset', str(start * segment), '-start_number', str(start)]
    elif skip:     # a copied picture cannot be cut every few seconds: its stream begins at this second of the film and counts from 0 (StreamConverter.offset)
        seek = ['-noaccurate_seek', '-ss', '%.3f' % skip]      # sound and picture both from the picture's last whole frame, so neither runs ahead
    return ([ffmpeg, '-y', '-hide_banner', '-loglevel', 'warning'] + airplay_convert.input_args(args) + seek + web_args(source) + ['-i', source] + (['-t', str(span)] if span else []) + args + shift +
            ['-sn', '-dn', '-f', 'hls', '-hls_time', str(segment), '-hls_playlist_type', 'event'] + tail)


SAME = 4         # ffmpeg asks again this often for the same place of a film before its run is ended; once only where the run before ended too
NEAR = 1 << 20   # bytes: closer than this it is the same place
BROKE = re.compile(r'(?i)ends? prematurely|will reconnect|i/o error|connection|timed out|error number -\d+|http error|server returned')      # a source that was not read to its end


class Words(object):
    """Reads what a run of ffmpeg says while it runs: its last lines, and how often its server broke off at the same place. By itself ffmpeg asks for such a place again and again: a server that
    always broke at the same byte was asked 99 times in four minutes (2026-12-31)."""

    def __init__(self, process, before=None):
        import collections
        self.process, self.before = process, before      # before: the place where the run before this one was stuck
        self.lines, self.place, self.count, self.stuck = collections.deque(maxlen=12), None, 0, None
        self.cut = False      # the source broke off at least once
        self.reader = threading.Thread(target=self._read, name='kodi-windows-ffmpeg-words', daemon=True)
        self.reader.start()

    def _read(self):
        try:
            for line in iter(self.process.stderr.readline, b''):
                text = line.decode('utf-8', 'replace').strip()
                self.lines.append(re.sub(r'https?://\S+', '<link>', text))
                self.cut = self.cut or bool(BROKE.search(text))
                again = re.search(r'Will reconnect at (\d+)', text)
                if again:
                    self.broke(int(again.group(1)))
        except Exception:   # noqa: BLE001 - the pipe closed with the run
            pass

    def broke(self, place):
        same = self.place is not None and abs(place - self.place) < NEAR
        self.place, self.count = place, self.count + 1 if same else 1
        known = self.before is not None and abs(place - self.before) < NEAR
        if self.stuck is None and self.count > (1 if known else SAME):
            self.stuck = place
            self.process.kill()

    def text(self):
        self.reader.join(2)
        return ' '.join(list(self.lines))[-600:]


TRIES = 2        # new runs in a row for a source that breaks off, after ffmpeg's own tries
PAUSE = 15       # seconds before the second of them: a server in trouble is left alone a moment
SETTLE = 0.4     # several skips in a row on the remote become one jump: the last one, this long after it came
TURN = 3.0       # an older request the TV still holds open gets its turn when nothing newer was asked for this long
AHEAD = 5        # pieces past the run's newest one that are waited for; a request further ahead (or behind the run's first piece) starts a run there


def starting(playlist_text, at):
    """The playlist with the second the player begins at (EXT-X-START, what the phone's route gives the same TV)."""
    if not at or at < 1:
        return playlist_text
    return playlist_text.replace('#EXTM3U\n', '#EXTM3U\n#EXT-X-START:TIME-OFFSET=%.3f,PRECISE=YES\n' % at, 1)


def exact_playlist(duration, segment, suffix, first=0):
    """The whole film as pieces of exactly `segment` seconds (an encoded picture has a keyframe every `segment` s, so every piece is that long), VOD and ENDLIST: the TV shows the
    real length and can jump anywhere (owner 2026-12-18: 'it needs to say the full film and if I seek it it needs to just load to that point').
    first: the list begins with this piece, for a TV that starts every list at its front (StreamConverter.begin_there)."""
    import math
    duration = float(duration)
    count = max(1, int(math.ceil(duration / segment - 1e-6)))
    out = ['#EXTM3U', '#EXT-X-VERSION:6', '#EXT-X-TARGETDURATION:%d' % segment, '#EXT-X-MEDIA-SEQUENCE:%d' % first, '#EXT-X-PLAYLIST-TYPE:VOD', '#EXT-X-INDEPENDENT-SEGMENTS']
    for n in range(first, count):
        length = segment if n < count - 1 else duration - segment * (count - 1)
        out += ['#EXTINF:%.3f,' % max(length, 0.1), 'seg%05d%s' % (n, suffix)]
    out.append('#EXT-X-ENDLIST')
    return '\n'.join(out) + '\n'


def piece_number(name):
    import re
    match = re.match(r'^seg(\d+)\.\w+$', str(name or ''))
    return int(match.group(1)) if match else None


def listed(playlist_text):
    return [line.strip() for line in str(playlist_text or '').splitlines() if line.strip() and not line.startswith('#')]


def segments_in(playlist_text):
    """(how many media segments the playlist lists, whether it has ended)."""
    text = str(playlist_text or '')
    return sum(1 for line in text.splitlines() if line.strip() and not line.startswith('#')), '#EXT-X-ENDLIST' in text


STEADY, STEADY_WAIT = 8, 20      # pieces, and seconds after the first one, a picture that looks too slow gets before it is called so
MIN_SPEED = 1.15       # a re-encoded picture must be made at least this many times faster than it plays


def made_seconds(playlist_text):
    """The seconds of video the playlist lists (the EXTINF lines)."""
    total = 0.0
    for line in str(playlist_text or '').splitlines():
        if line.startswith('#EXTINF:'):
            try:
                total += float(line[8:].split(',')[0])
            except ValueError:
                pass
    return total


def lighter(args):
    """A picture that has to be encoded is made at no more than 1080 lines with the fastest x264 preset (4K veryfast ran at 0.5x on this PC, 1080p ultrafast at 1.4x). A copied picture is left alone."""
    args = list(args)
    if '-c:v' in args and args[args.index('-c:v') + 1] == 'libx264':
        if '-vf' in args:      # the HDR colour mapping (airplay_convert.hdr_video): one filter chain, scaled at its end
            at = args.index('-vf') + 1
            if args[at] != airplay_convert.SMALL_TONEMAP:      # that one is made small first
                args[at] = args[at] + ",scale=-2:'min(1080,ih)'"
        else:
            at = args.index('-c:v')
            args[at:at] = ['-vf', "scale=-2:'min(1080,ih)'"]
        if 'veryfast' in args:
            args[args.index('veryfast')] = 'ultrafast'
    return args


TARGET = 20            # the target duration the TV is told (ffmpeg raises its own as longer segments come, and a live playlist's target duration must not change)


def steady(playlist_text):
    """The playlist with one fixed EXT-X-TARGETDURATION (never below the longest segment so far). Owner 2026-12-16: the TV took 66 s of segments, asked for no more playlists and stopped after 30 s;
    ffmpeg's target duration grows with the longest segment, which Apple's players do not accept in a live playlist."""
    longest = 0.0
    for line in str(playlist_text or '').splitlines():
        if line.startswith('#EXTINF:'):
            try:
                longest = max(longest, float(line[8:].split(',')[0]))
            except ValueError:
                pass
    target = max(TARGET, int(longest) + 1)
    out = []
    for line in str(playlist_text or '').splitlines():
        out.append('#EXT-X-TARGETDURATION:%d' % target if line.startswith('#EXT-X-TARGETDURATION') else line)
    return '\n'.join(out) + '\n'


def full_length(playlist_text, duration):
    """The playlist as a COMPLETE video list of the film's real length (PC 2026-12-16: the TV was handed the pieces made so far, took them for the whole video and showed or played only 28 s).
    The pieces ffmpeg has made stay as they are; the rest are listed ahead at the average length so far, the last one shorter, then PLAYLIST-TYPE:VOD and ENDLIST. The server holds a request for
    a piece that is not made yet until it is. A playlist that has already ended, or a video of unknown length, is returned as `steady` makes it."""
    import math
    import re
    text = steady(playlist_text)
    if not duration or float(duration) <= 0 or '#EXT-X-ENDLIST' in text:
        return text
    lines = text.splitlines()
    spans = []
    for n, line in enumerate(lines):
        if line.startswith('#EXTINF:'):
            try:
                spans.append(float(line[8:].split(',')[0]))
            except ValueError:
                return text
    names = [line.strip() for line in lines if line.strip() and not line.startswith('#')]
    if not spans or len(spans) != len(names):
        return text
    made = sum(spans)
    remaining = float(duration) - made
    if remaining < 1.0:
        return text
    average = made / len(spans)
    count = int(math.ceil(remaining / average))
    match = re.match(r'^(.*?)(\d+)(\.\w+)$', names[-1])
    if not match:
        return text
    prefix, number, suffix = match.group(1), int(match.group(2)), match.group(3)
    width = len(match.group(2))
    out = [line for line in lines if not line.startswith('#EXT-X-PLAYLIST-TYPE') and line.strip() != '#EXT-X-ENDLIST']
    at = max([i for i, line in enumerate(out) if line.startswith(('#EXT-X-MEDIA-SEQUENCE', '#EXT-X-TARGETDURATION'))] or [0]) + 1
    out.insert(at, '#EXT-X-PLAYLIST-TYPE:VOD')
    for k in range(count):
        length = average if k < count - 1 else remaining - average * (count - 1)
        out.append('#EXTINF:%.3f,' % max(length, 0.1))
        out.append('%s%0*d%s' % (prefix, width, number + 1 + k, suffix))
    out.append('#EXT-X-ENDLIST')
    return '\n'.join(out) + '\n'


def read_playlist(folder):
    try:
        with open(os.path.join(folder, 'index.m3u8'), encoding='utf-8') as handle:
            return handle.read()
    except OSError:
        return ''


class Activity(object):
    """What the TV asks of the HLS server, so a log says who stopped first (PC 2026-12-16: films stop after about 40 s and live after 50 to 54 s; the log kept only the first 14 requests).
    Counts and seconds only, never an address or a file name."""

    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.began = clock()
        self.playlists, self.segments, self.last_playlist, self.last_segment, self.top = 0, 0, None, None, -1
        self.pieces = set()      # the numbers of the pieces it asked for
        self.since, self.top_now = None, -1      # (the piece, the time) it began to take one after the other; the newest of them

    def asked(self, name):
        now = self.clock()
        if name.endswith('.m3u8'):
            self.playlists += 1
            self.last_playlist = now
        elif name.startswith('seg'):
            self.segments += 1
            self.last_segment = now
            digits = ''.join(c for c in name.split('.')[0] if c.isdigit())
            if digits:
                self.top = max(self.top, int(digits))
                self.pieces.add(int(digits))
                n = int(digits)
                if self.since is None or not self.since[0] <= n <= self.top_now + 1:      # the first one, or a jump
                    self.since, self.top_now = (n, now), n
                self.top_now = max(self.top_now, n)

    def holds(self, segment):
        """Seconds of picture the TV has taken and not shown yet, at least: as if it had shown every second since it began to take them one after the other."""
        return max(0.0, (self.top_now - self.since[0] + 1) * segment - (self.clock() - self.since[1])) if self.since else 0

    def say(self):
        now = self.clock()
        ago = lambda t: 'never' if t is None else '%.0f s ago' % (now - t)
        return 'TV asked the playlist %d times (last %s), %d segments (last %s, highest number %d)' % (self.playlists, ago(self.last_playlist), self.segments, ago(self.last_segment), self.top)


def serve_folder(folder, log=lambda text: None, activity=None, duration=None, ready=None, playlist=None):
    """Serve the HLS folder over HTTP with byte ranges on a free port: (server, base address). server.shutdown() stops it."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    import airplay_spike

    class Handler(BaseHTTPRequestHandler):
        seen = [0]

        def log_message(self, *args):
            pass

        def target(self):
            name = os.path.basename(self.path.split('?')[0])
            path = os.path.join(folder, name)
            if duration and ready is not None and name.startswith('seg') and not ready(name, gone=self.gone):      # a piece listed ahead of ffmpeg: wait for it (or for the end of the run)
                return None
            if playlist and name == 'index.m3u8':      # known here without ffmpeg's own file, which is away for a moment while a new run starts: a Roku TV that asked just then got "not found"
                return path                            # and refused the film (-12927, twice on 2026-12-31 as the next stretch with subtitles began)
            return path if name and os.path.isfile(path) else None

        def gone(self):
            """True when the TV closed this request: after a skip it no longer wants what it asked for before."""
            try:
                import select
                import socket
                return bool(select.select([self.connection], [], [], 0)[0]) and self.connection.recv(1, socket.MSG_PEEK) == b''
            except (OSError, ValueError):
                return True

        def head(self, path, size, start=0, end=None, ranged=False):
            self.send_response(206 if ranged else 200)
            self.send_header('Content-Type', TYPES.get(os.path.splitext(path)[1].lower(), 'application/octet-stream'))
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Cache-Control', 'no-cache')
            self.send_header('Content-Length', str((end if end is not None else size - 1) - start + 1))
            if ranged:
                self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, size))
            self.end_headers()

        def note(self):
            if activity is not None:
                activity.asked(os.path.basename(self.path.split('?')[0]))
            if self.seen[0] < 14:
                self.seen[0] += 1
                log('hls server: %s %s' % (self.command, os.path.basename(self.path.split('?')[0])[:16] or '/'))

        def do_HEAD(self):
            self.note()
            path = self.target()
            if path is None:
                self.send_error(404)
                return
            self.head(path, len(playlist().encode('utf-8')) if playlist and path.endswith('.m3u8') else os.path.getsize(path))

        def do_GET(self):
            self.note()
            path = self.target()
            if path is None:
                self.send_error(404)
                return
            if path.endswith('.m3u8'):
                body = (playlist() if playlist else full_length(read_playlist(folder), duration) if duration else steady(read_playlist(folder))).encode('utf-8')
                try:
                    self.send_response(200)
                    self.send_header('Content-Type', TYPES['.m3u8'])
                    self.send_header('Cache-Control', 'no-cache')
                    self.send_header('Content-Length', str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                except (OSError, ConnectionError):
                    pass
                return
            size = os.path.getsize(path)
            span = airplay_spike.parse_range(self.headers.get('Range'), size)
            start, end = span if span else (0, size - 1)
            try:
                self.head(path, size, start, end, bool(span))
                with open(path, 'rb') as handle:
                    handle.seek(start)
                    left = end - start + 1
                    while left > 0:
                        block = handle.read(min(1 << 20, left))
                        if not block:
                            break
                        self.wfile.write(block)
                        left -= len(block)
            except (OSError, ConnectionError):
                pass

    server = ThreadingHTTPServer(('0.0.0.0', 0), Handler)
    threading.Thread(target=server.serve_forever, name='kodi-windows-hls-server', daemon=True).start()
    return server, server.server_address[1]


def freeze(process, on):
    """Holds a program still (on) or lets it go on, with all it has open. True when Windows did it."""
    try:
        import ctypes
        call = ctypes.windll.ntdll.NtSuspendProcess if on else ctypes.windll.ntdll.NtResumeProcess
        call.argtypes = [ctypes.c_void_p]
        return call(int(process._handle)) == 0
    except Exception:   # noqa: BLE001
        return False


RUNNING = weakref.WeakSet()      # the streams that were handed to a TV and not stopped yet
REST, WAKE = 36, 8      # seconds of picture the TV must have before it, or its stream does not rest while another one is made; with fewer it goes on


class StreamConverter(airplay_convert.Converter):
    """Same surface as Converter (the page calls start(), stop(), reads says / copied_hevc / subtitle_count), but start() returns the playlist address after a few seconds."""

    live = True
    kind = 'fmp4'
    begin = 0.0          # the second of the film Kodi was at when Play on TV was pressed: made from there, so the TV need not wait for what comes before
    copy_only = False    # True once this PC proved too slow to make the picture anew
    colours = True       # False once this PC proved too slow to map the HDR colours of an AV1 or VP9 picture
    place = None         # () -> the second Kodi is at now (it plays on while the TVs are searched)
    offset = 0.0         # the second of the film this stream's own time begins at (a copied picture, or a list that begins later: begin_there)
    first = 0            # the piece the TV's list begins with
    lines = None         # airplay_subs.Lines: subtitles drawn into the picture; it is then made in stretches, each as far as the lines are known
    run_to = None        # the piece the next stretch begins with; None when this run goes to the end
    told, words, broke, tries = None, '', 0.0, 0      # the run whose last words were read, the words, when that was, and how often in a row the source broke off
    quick_only = False   # True for a film the TV could also read as it is: never the slow whole-file route, the page sends the film itself then

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.waits, self.waiting, self.tickets, self.last_asked = threading.Lock(), {}, 0, 0.0      # the pieces the TV waits for, in the order it asked

    def start_at(self):
        """Where in this stream the TV begins."""
        try:
            now = float(self.place() if self.place else self.begin)
        except Exception:   # noqa: BLE001
            now = self.begin
        return max(0.0, now - self.offset)

    def begin_there(self):
        """For a TV that starts every list at its front (a Roku TV, 2026-12-31: asked for 3:23, began at 0:00): the list begins with the piece this PC is at. Nothing is made again."""
        if not getattr(self, 'seekable', False):
            return
        self.offset = 0.0
        want = min(int(self.start_at() // self.segment), max(0, int(self.duration // self.segment) - 1))
        ready = [n for n in range(self.run_from, want + 1) if all(self.made('seg%05d.ts' % k) for k in range(n, n + CUSHION))]
        self.first = ready[-1] if ready else want
        self.offset = float(self.first * self.segment)
        self.log('stream: this TV starts every list at its front, so the list begins at %d s' % self.offset)

    def list_head(self):
        """How the TV's list begins, for the log when a TV refuses it (piece numbers and times only)."""
        exact = getattr(self, 'exact', None)
        return ' '.join(exact().splitlines()[:9]) if exact else 'not a whole one'

    def asks_front(self, at):
        """True once the TV, asked to start at second `at`, loads the list from its front: its first two pieces and none near that second. Known before the first picture
        (Roku TV, 2026-12-31, every send: piece 0 at once, piece 1 half a second to a second before the picture)."""
        pieces, want = set(getattr(getattr(self, 'activity', None), 'pieces', ())), int(at // (getattr(self, 'segment', 0) or SEGMENT))
        return bool(getattr(self, 'seekable', False)) and self.first == 0 and want >= 5 and {0, 1} <= pieces and max(pieces) < want - 1

    def early(self):
        """True when the picture made does not depend on the TV, so it can start at the press, while TVs are searched (TS pieces: HEVC is made H.264 for every TV)."""
        if self.kind != 'ts' or self.adopt:
            return False
        if not web_args(self.source):      # a file on this PC costs no line
            return True
        import airplay_relay
        if airplay_relay.line_free():
            return True
        self.log('stream: a metered line (or Windows does not say): the film is made once a TV is picked')
        return False

    def method(self):
        """('fast', '') while pieces feed the TV as they are made; ('slow', why) for the whole-file route: 'prepared' (a background run already made it), 'too_slow' (this PC
        makes the picture slower than it plays). The Preparing card's bolt (approved board v4, 2026-12-19) follows this; it can turn slow while the card is up."""
        if self.adopt:
            return 'slow', 'prepared'
        if getattr(self, 'too_slow', False):
            return 'slow', 'too_slow'
        return 'fast', ''

    resting = None       # the run of ffmpeg that is held still
    left = None          # when the new stream was there for the TV
    rival = None         # the new stream it rests for
    crowd = False        # True while another stream goes on beside this one
    follows = False      # True when the next stretch is the second of this send

    def in_hand(self):
        """Seconds of picture the TV has before it, at least: what it took and has not shown yet, and what is ready for it here."""
        names, n = self.done.union(listed(read_playlist(self.folder))), max(self.activity.top + 1, self.first)
        begin = n
        while 'seg%05d.ts' % n in names:
            n += 1
        return self.activity.holds(self.segment) + (n - begin) * self.segment

    def short(self):
        """Whether it is still made and the TV has too little in hand for it to rest."""
        process = self.process
        return not self.cancelled.is_set() and self.kind == 'ts' and getattr(self, 'activity', None) is not None and process is not None and process.poll() is None and self.in_hand() < REST

    def rest(self, rival=None):
        """Another stream of the film is made for the TV: this one stands still meanwhile, when the TV has enough. Sir's send of 2027-01-01: beside it the new one with the subtitles made 6 pieces in
        58 s and was given up. It goes on by itself before the TV runs short."""
        if self.cancelled.is_set() or self.kind != 'ts' or getattr(self, 'activity', None) is None:
            return False
        with self.lock:
            process = self.process
            if process is None or process.poll() is not None or self.resting is process or self.in_hand() < REST or not freeze(process, True):
                return False
            self.resting, self.left, self.rival = process, None, rival
        self.log('stream: the one the TV plays rests while the new one is made')
        threading.Thread(target=self._rests, name='kodi-windows-hls-rest', daemon=True).start()
        return True

    def _rests(self):
        while self.resting is not None and not self.cancelled.wait(0.5):
            if self.left is not None and (self.activity.last_playlist or 0) < self.left:
                continue      # the TV has the new one: this one is needed only if it is sent back here
            if self.in_hand() < WAKE:
                rival = self.rival
                if self.left is None and rival is not None:      # the TV comes first: a film on a slow line is not read for both
                    self.log('stream: the new one did not come in time, the TV keeps this one')
                    rival.stop()
                self.wake()

    def wake(self):
        process, self.resting = self.resting, None
        if process is not None and process is self.process and process.poll() is None:
            freeze(process, False)
            self.log('stream: goes on after its rest')

    def start(self):
        others = [maker for maker in list(RUNNING) if maker is not self]
        rested = [maker for maker in others if maker.rest(self)]
        self.crowd = len(rested) < len(others)
        link = None
        try:
            link = self._start()
            if link and not self.cancelled.is_set():
                RUNNING.add(self)
            return link
        finally:
            for maker in rested:
                if link:
                    maker.left = maker.activity.clock()
                else:
                    maker.wake()

    def _start(self):
        if self.adopt:
            return super().start()      # the service already made (or is making) the whole file: wait for that, as before
        if cast_space.full(self.folder):
            self.log('stream: not started, under 5 GB are free')
            cast_space.tell()
            return None
        import airplay_prewarm
        unmark = airplay_prewarm.tap_mark(self.source)      # the background run keeps off this source while this one reads it
        try:
            info = self.info or self.facts()
            hevc = any((x.get('codec') or '').lower() == 'hevc' for x in info.get('streams') or [] if x.get('kind') == 'video')
            # TS pieces take no HEVC on an Apple TV: an HEVC picture is made H.264 for every TV, not only one remembered after a failure (the first send to a new TV played nothing)
            want = airplay_convert.encoder(self.ffmpeg) if (self.h264 or (self.kind == 'ts' and hevc)) else None
            args, self.says, playable = airplay_convert.plan(info, subs='none', h264=want, sound=self.sound, colours=self.colours)
            self.encoded, self.copied_hevc = bool(want and hevc), bool(hevc and not want)
            card = None
            if self.lines is not None:
                if self.kind != 'ts' or not float((info or {}).get('duration') or 0) > 0 or not playable:
                    self.log('stream: subtitles need TS pieces and a known length')
                    return None
                if not want and args[args.index('-c:v') + 1] != 'copy':
                    want = 'libx264'      # an AV1 or older picture is made anew anyway: cut every 4 s, as the stretches need it
            if self.kind == 'ts' and not want and not self.copy_only and float((info or {}).get('duration') or 0) > 0 and args[args.index('-c:v') + 1:][:1] == ['copy']:
                # Sir, 2026-12-23: "ensure seeking works properly". A copied picture is cut only where its maker put whole frames, so the TV could go no further than what was made already and
                # not back past the start. The graphics card makes it anew instead, cut every 4 s, and every place can be jumped to. Without such a card it is copied as before.
                card = airplay_convert.encoder(self.ffmpeg)
                card = card if card != 'libx264' or self.lines is not None else None
                if card:
                    at = args.index('-c:v')
                    args = args[:at] + airplay_convert.video_args(card) + args[at + 2:]
                    self.says = self.says.replace('copied picture', 'made anew (%s) picture' % card)
                    want = card
            args = lighter(args)
            if airplay_convert.SMALL_TONEMAP in args and any((x.get('codec') or '').lower() == 'av1' for x in info.get('streams') or []):
                source = getattr(self, 'local', None) or self.source
                if airplay_convert.card_reads(self.ffmpeg, source, web_args(source)):
                    args[args.index('-vf') + 1] = airplay_convert.CARD_TONEMAP
                    self.log('stream: the graphics card reads the picture')
            segment = SEGMENT
            if want:
                segment = ENCODED_SEGMENT
                args += ['-force_key_frames', 'expr:gte(t,n_forced*%d)' % ENCODED_SEGMENT]
                if want in FORCED_IDR:
                    args += [FORCED_IDR[want], '1']      # PC 2026-12-18: h264_qsv on decoded-on-chip frames kept its own 256-frame spacing (10.7 s pieces) until forced
            self.log('stream: %s (HLS, the TV starts after %d segments)' % (self.says, CUSHION))
            if not playable:
                return None
            self.args, self.segment, self.run_from, self.done, self.lock = args, segment, 0, set(), threading.Lock()
            self.offset, self.first = 0.0, 0
            known = float((info or {}).get('duration') or 0) > 0
            if self.begin > 0 and self.kind == 'ts' and known:
                if want:
                    self.run_from = int(self.begin // segment)
                else:
                    self.offset = float(self.begin)
                self.log('stream: made from %d s, where this PC is' % self.begin)
            self.total = int(-(-float((info or {}).get('duration') or 0) // segment))
            self._spawn(self.run_from, self.offset)
            began = time.monotonic()
            deadline = began + WAIT
            encoding = not self.copied_hevc and 'copied' not in self.says
            first, speed = None, 0.0
            while True:
                text, now = read_playlist(self.folder), time.monotonic()
                (made, ended), seconds = segments_in(text), made_seconds(text)
                if made and first is None:
                    first = (now, seconds)
                # Opening the link and going to the place in the film is not the pace of the picture. PC 2026-12-23: begun at 4:44, the first 12 s took 12.3 s, "0.98x, too slow", and the whole
                # file (5 GB) was fetched first; the same film ran at 2.5x an hour before. The pace counts from the first piece on, and a slow start gets a few pieces more.
                speed = max(seconds / max(1.0, now - began), (seconds - first[1]) / (now - first[0]) if first and now - first[0] >= 1 else 0.0)
                if ended or (made >= CUSHION and (not encoding or speed >= MIN_SPEED or made >= STEADY or now - first[0] > STEADY_WAIT)):
                    break
                process = self.process
                if self.cancelled.is_set() or process is None:      # stop() may run on another thread now that this starts at the press (Back while TVs are searched)
                    self.log('stream: cancelled before the first segments')
                    return None
                if process.poll() is not None and not made:
                    said = self._error()
                    self.broke_off = bool(web_args(self.source) and BROKE.search(said))
                    self.log('stream: ffmpeg stopped (code %s): %s' % (process.returncode, said))
                    return None
                if time.monotonic() > deadline:
                    self.log('stream: no segments after %d s' % WAIT)
                    return None
                time.sleep(0.25)
            self.log('stream: %d segments made at %.2fx the speed of playing' % (made, speed))
            if speed < MIN_SPEED and encoding and (not ended or (self.lines is not None and first and time.monotonic() - first[0] > 6)):
                # Owner 2026-12-15 (a 4K AV1 film, 9.8 GB, re-encoded): 3 segments took 77 s, the TV played 12 s, ran out of picture and stopped. A source that has to be re-encoded
                # more slowly than it plays can never be fed to the TV without gaps: say so instead of starting it.
                self.log('stream: this video is re-encoded at %.2fx, slower than it plays: the whole file is made first instead' % speed)
                process, self.process = self.process, None
                if process is not None:
                    try:
                        process.kill()
                    except Exception:   # noqa: BLE001
                        pass
                if self.cancelled.is_set():
                    return None
                mapped = airplay_convert.SMALL_TONEMAP in self.args or airplay_convert.CARD_TONEMAP in self.args
                if mapped or (card and self.lines is None):      # the picture could have been copied: that is never too slow
                    self.log('stream: once more with the colours left as they are' if mapped else 'stream: copied after all')
                    if mapped:
                        self.colours, self.run_to = False, None
                        try:
                            process.wait(5)      # its list must not be written again after it is removed
                        except Exception:   # noqa: BLE001
                            pass
                    else:
                        self.copy_only = True
                    for name in os.listdir(self.folder):
                        if name.startswith('seg') or name == 'index.m3u8':
                            try:
                                os.remove(os.path.join(self.folder, name))
                            except OSError:
                                pass
                    return self.start()
                if self.quick_only or self.lines is not None:
                    return None
                self.offset = 0.0
                self.too_slow = True        # the card's bolt turns to the outline one with its reason
                # Now that this route is the default (2026-12-18), a picture this PC cannot make in time still plays: the whole-file route (it starts later, without gaps)
                return airplay_convert.Converter.start(self)
            self.log('timeline +%.1f s: stream: %d segments made, handing the playlist to the TV' % (self.since(), made))
            self.activity = Activity()
            self.duration = 0.0
            try:
                self.duration = max(0.0, float((info or {}).get('duration') or 0) - self.offset)
            except (TypeError, ValueError):
                pass
            if self.duration > 0:
                self.log('stream: the TV is told the whole length (%d min), the pieces not made yet are listed ahead' % int(self.duration // 60))
            exact = None
            if self.duration > 0 and segment == ENCODED_SEGMENT:
                suffix = '.ts' if self.kind == 'ts' else '.m4s'
                exact = lambda: starting(exact_playlist(self.duration, ENCODED_SEGMENT, suffix, self.first), self.start_at())
                self.log('stream: every piece is %d s, a jump is made from where the TV jumps to' % ENCODED_SEGMENT)
            self.exact = exact
            self.seekable = exact is not None and self.kind == 'ts'      # fMP4 pieces share one init file and a run's own timeline: jumps are made only for TS pieces
            self.server, port = serve_folder(self.folder, log=self.log, activity=self.activity, duration=self.duration or None, ready=self.piece_ready,
                                             playlist=exact if self.seekable else None)
            if self.cancelled.is_set():      # stopped while the server was being opened
                self.stop()
                return None
            threading.Thread(target=self._watch, name='kodi-windows-hls-watch', daemon=True).start()
            if self.lines is not None:
                threading.Thread(target=self._stretches, name='kodi-windows-hls-stretches', daemon=True).start()
            import airplay_spike
            return 'http://%s:%d/index.m3u8' % (airplay_spike.local_address(), port)
        finally:
            unmark()

    def _spawn(self, start, skip=0.0):
        """A run of ffmpeg from piece `start`; with subtitles only as far as their lines are known."""
        args, span = self.args, 0
        if self.lines is not None:
            import airplay_subs
            at = start * self.segment
            first = not self.done and self.run_to is None
            length = airplay_subs.FIRST if first else airplay_subs.SECOND if self.follows else airplay_subs.LEAST
            self.follows = first
            wanted = min(at + length, self.total * self.segment)
            known = self.lines.until(at, wanted, wanted if first and self.crowd and wanted < self.total * self.segment else None)
            stop = min(self.total, max(start + CUSHION, int(min(known, 1e6) // self.segment)))
            self.run_to = stop if stop < self.total else None
            span = (stop - start) * self.segment if self.run_to else 0
            name = 'part%05d.srt' % start
            count = self.lines.write(at, stop * self.segment, name)
            args = airplay_subs.drawn(args, name)
            self.log('stream: subtitles drawn from %d s to %d s, %d lines' % (at, stop * self.segment, count))
        if self.cancelled.is_set():
            return
        self.broke_off = False
        self.process = subprocess.Popen(command(self.ffmpeg, getattr(self, 'local', None) or self.source, args, self.folder, self.kind, self.segment, start, skip, span),
                                        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=BEHIND, cwd=self.folder)
        last = getattr(self, 'heard', None)
        self.heard = Words(self.process, None if last is None else last.stuck if last.stuck is not None else last.before)

    def _error(self):
        heard = getattr(self, 'heard', None)
        return heard.text() if heard is not None else airplay_convert.Converter._error(self)

    def _stretches(self):
        """With subtitles: the next stretch begins where the last one ended."""
        while not self.cancelled.wait(0.1):
            with self.lock:
                process = self.process
                if self.run_to is None or process is None or process.poll() is None or process.returncode or cast_space.full(self.folder):
                    continue
                self._next(self.run_to)

    def _next(self, number):
        """A new run from piece `number`; what is made stays."""
        self.done.update(listed(read_playlist(self.folder)))
        try:
            os.remove(os.path.join(self.folder, 'index.m3u8'))      # the old run's list says nothing about the new one
        except OSError:
            pass
        self.run_from = number
        self._spawn(number)

    def made(self, name):
        return name in self.done or name in listed(read_playlist(self.folder))

    def far(self, number):
        """True when piece `number` is not near this run: before its first piece, or more than AHEAD past its newest."""
        names = listed(read_playlist(self.folder))
        top = max([n for n in (piece_number(x) for x in names) if n is not None and n >= self.run_from] or [self.run_from - 1])   # this run's pieces only: the old run's list stays until the new one writes
        return number < self.run_from or number > top + AHEAD

    def jump(self, number):
        """A new run from piece `number` (the TV jumped there). The pieces made so far are kept for a jump back."""
        with self.lock:
            if self.cancelled.is_set() or self.made('seg%05d.ts' % number) or not self.far(number) or cast_space.full(self.folder):
                return
            old = self.process
            if old is not None and old.poll() is None:
                try:
                    old.kill()
                    old.wait(5)
                except Exception:   # noqa: BLE001
                    pass
            self.log('stream: the TV jumped to %d s (piece %d), making from there' % (number * self.segment, number))
            self._next(number)

    def go_on(self, number):
        """A new run from piece `number` when the last one ended before it (the source broke off): True when one was started or will be. Not after a refusal, and after TRIES runs in a row that brought
        less than a minute no more. A stretch with subtitles that ended well is not for here: _stretches() makes the next one."""
        with self.lock:
            process = self.process
            if self.cancelled.is_set() or process is None or process.poll() is None or (self.run_to is not None and not process.returncode) or number >= self.total or self.made('seg%05d.ts' % number) or cast_space.full(self.folder):
                return False
            if self.told is not process:
                self.told, self.words, self.broke = process, self._error(), time.monotonic()
            if len([n for n in (piece_number(x) for x in listed(read_playlist(self.folder))) if n is not None and n >= self.run_from]) * self.segment >= 60:
                self.tries = 0
            if self.tries >= TRIES or refused(self.words):
                self.broke_off = True      # the page then does not blame the TV
                return False
            if self.tries and time.monotonic() - self.broke < PAUSE:
                return True      # it goes on in a moment
            self.tries += 1
            self.log('stream: the source broke off (code %s), going on from %d s, try %d' % (process.returncode, number * self.segment, self.tries))
            self._next(number)
            return True

    def my_turn(self, ticket):
        """Only the newest piece the TV waits for says where the video is made from. PC 2026-12-23: after a skip the TV waited for six places at once, each of them started the run again
        (five times a second), and no piece was ever finished: the picture hung until Stop."""
        now = time.monotonic()
        with self.waits:
            newest = max(self.waiting) == ticket if self.waiting else False
            return newest and now - self.waiting[ticket] >= SETTLE and (ticket == self.tickets or now - self.last_asked >= TURN)

    def piece_ready(self, name, timeout=180, gone=None):
        if getattr(self, 'seekable', False) and piece_number(name) is not None:
            if self.made(name):
                with self.waits:
                    self.tickets += 1
                    self.last_asked = time.monotonic()
                return True
            with self.waits:
                self.tickets += 1
                ticket, self.last_asked = self.tickets, time.monotonic()
                self.waiting[ticket] = self.last_asked
            try:
                return self._wait_piece(name, ticket, timeout, gone)
            finally:
                with self.waits:
                    self.waiting.pop(ticket, None)
        return self._piece_ready(name, timeout)

    def _wait_piece(self, name, ticket, timeout, gone):
        number = piece_number(name)
        end = time.monotonic() + timeout
        while not self.cancelled.is_set():
            if self.made(name):
                return True
            if gone is not None and gone():
                return False
            if self.far(number) and self.my_turn(ticket):
                self.jump(number)
            with self.lock:      # not in the middle of a jump, whose old run was just ended on purpose
                process = self.process
                over = process is not None and process.poll() is not None and self.run_to is None
                failed = process is not None and process.poll() is not None and process.returncode
            if (over or failed) and not self.made(name) and not self.go_on(number):
                if not self.made(name) and self.process is process:
                    return False
            if time.monotonic() > end:
                return False
            time.sleep(0.2)
        return False

    def _piece_ready(self, name, timeout=180):
        """True when the piece `name` is whole: listed by ffmpeg's own playlist (it lists a piece when it is finished), or ffmpeg has ended and the file is there. Waits for a piece the TV asked for ahead of ffmpeg."""
        end = time.monotonic() + timeout
        while not self.cancelled.is_set():
            if any(line.strip() == name for line in read_playlist(self.folder).splitlines()):
                return True
            process = self.process
            if process is None or process.poll() is not None:
                there = os.path.isfile(os.path.join(self.folder, name))
                if not there and process is not None and web_args(self.source) and BROKE.search(self._error()):
                    self.broke_off = True
                return there
            if time.monotonic() > end:
                return False
            time.sleep(0.25)
        return False

    def _watch(self):
        """A line every 10 s about the run (counts and seconds only), and how ffmpeg ended: why a TV stops must be in the log."""
        process = self.process
        while process is not None and not self.cancelled.is_set():
            text = read_playlist(self.folder)
            made, ended = segments_in(text)
            alive = process.poll() is None
            self.log('stream: %d segments, %.0f s made, %s, ffmpeg %s; %s' % (made, made_seconds(text), 'ended' if ended else 'growing', 'running' if alive else 'stopped (code %s)' % process.returncode,
                                                                                getattr(self, 'activity', None) and self.activity.say() or 'TV not asked yet'))
            if alive and cast_space.full(self.folder):
                self.log('stream: stopped making, under 5 GB are free')
                process.kill()
                process.wait(5)
                cast_space.tell()
                continue      # with space again the TV's next wish starts a run (go_on), and that one is watched too
            if not alive:
                if self.process is not process and self.process is not None:      # a jump started a new run
                    process = self.process
                    continue
                if self.run_to is not None and not process.returncode:      # the next stretch begins in a moment
                    if self.cancelled.wait(2):
                        return
                    continue
                if process.returncode:
                    with self.lock:
                        if self.told is not process:
                            self.told, self.words, self.broke = process, self._error(), time.monotonic()
                    self.log('stream: ffmpeg said: %s' % self.words)
                while self.process is process:      # go_on() may start another run
                    if self.cancelled.wait(1):
                        return
                process = self.process
                continue
            if self.cancelled.wait(10):
                return

    def stop(self):
        self.cancelled.set()
        RUNNING.discard(self)
        if self.lines is not None:
            self.lines.stop()
        process, self.process = self.process, None
        if process is not None and process.poll() is None:
            try:
                process.kill()
                process.wait(5)      # its files cannot be removed before it has ended: a 4K film's folder stayed on the disk (2026-12-31)
            except Exception:
                pass
        server, self.server = self.server, None
        if server is not None:
            try:
                server.shutdown()
                server.server_close()
            except Exception:
                pass
        if not self.adopt:
            shutil.rmtree(self.folder, ignore_errors=True)



LIVE_LENGTH = 4 * 3600      # what the TV is told a live game lasts (Sir, 2026-12-31: "it should auto feed for like 4 hours then shut down or just feed it live so it ends when it ends")
LIVE_WAIT = 20              # seconds the first pieces get; after that the game is sent as before
LIVE_KEEP = 120             # pieces behind the newest one the TV asked for that stay on the disk (about 8 minutes); 3 when under 5 GB are free, so a full disk ends no game
LIVE_TRIES = 3              # ffmpeg is started again this often in a row without a new piece; then the game is over


def _language(code):
    """A language however it is written: 'en', 'eng' and 'en-US' are the same one."""
    code = str(code or '').strip().lower().split('-')[0].split('_')[0]
    try:
        import track_menu
        return track_menu.language_name(code).lower() if code else ''
    except Exception:   # noqa: BLE001
        return code[:2]


def live_sound(menu, tracks, want):
    """Which of a live stream's sounds ffmpeg has to take (0:a:N) for the one this PC plays: number `want` of `tracks`, as Kodi says them. menu: the stream's first playlist. ffmpeg counts the sounds
    that have a playlist of their own in the order in which the menu names them, and Kodi may count others, so they are found by language and name."""
    want = want if 0 <= want < len(tracks) else 0
    lines = [line.strip() for line in str(menu or '').splitlines()]
    said = lambda line: {key: a or b for key, a, b in re.findall(r'([A-Z0-9-]+)=(?:"([^"]*)"|([^,"]*))', line.split(':', 1)[1])}
    sounds = [said(line) for line in lines if line.startswith('#EXT-X-MEDIA:')]
    sounds = [sound for sound in sounds if sound.get('TYPE') == 'AUDIO' and sound.get('URI')]
    if not sounds or not tracks:
        return want      # the sounds lie in the picture's own pieces, in one order for everybody
    group = next((said(line).get('AUDIO') for line in lines if line.startswith('#EXT-X-STREAM-INF:')), None)      # of the first quality, whose picture is taken
    near = [n for n, sound in enumerate(sounds) if sound.get('GROUP-ID') == group] or list(range(len(sounds)))
    mine, name = _language(tracks[want].get('language')), str(tracks[want].get('name') or '').strip().lower()
    same = [n for n in near if mine and _language(sounds[n].get('LANGUAGE')) == mine]
    if same:
        place = sum(1 for track in tracks[:want] if _language(track.get('language')) == mine)
        return next((n for n in same if name and (sounds[n].get('NAME') or '').strip().lower() == name), same[place] if place < len(same) else same[0])
    return near[want] if want < len(near) else near[0]


def live_command(ffmpeg, source, start=0, at=0.0, sound=0):
    """ffmpeg reads the live playlist as it grows and copies picture and sound into numbered TS pieces; nothing is made anew. start, at: a later run goes on with this number at this second.
    sound: which of its sounds (live_sound). One that the game does not have ends ffmpeg at once, instead of a picture without sound: LiveFeed then takes the first."""
    shift = ['-start_number', str(start), '-output_ts_offset', '%.3f' % at] if start else []
    return ([ffmpeg, '-y', '-hide_banner', '-loglevel', 'error', '-rw_timeout', '20000000', '-allowed_extensions', 'ALL', '-extension_picky', '0', '-live_start_index', '-3' if start else '0', '-i', source,
             '-map', '0:v:0', '-map', '0:a:%d' % sound if sound else '0:a:0?', '-c', 'copy', '-sn', '-dn', '-f', 'hls', '-hls_time', '4', '-hls_playlist_type', 'event', '-hls_segment_type', 'mpegts'] + shift +
            ['-hls_segment_filename', 'seg%05d.ts', 'index.m3u8'])


def _read_list(url):
    import web_name
    with web_name.urlopen(url, timeout=8) as answer:
        return answer.read(400000).decode('utf-8', 'replace')


def has_end(address, read=None):
    """True for a playlist that names its end (a recording, not a live game): the TV plays that by itself, with its real length. A menu of qualities is asked through its first one."""
    from urllib.parse import urljoin
    read = read or _read_list
    try:
        text = read(address)
        if '#EXT-X-STREAM-INF' in text and listed(text):
            text = read(urljoin(address, listed(text)[0]))
        return '#EXT-X-ENDLIST' in text
    except Exception:   # noqa: BLE001
        return False


class LiveFeed(object):
    """A live game for a TV that plays only what the first playlist names. PC 2026-12-31, a Roku TV, three sends: 21 to 22 s of picture, then "stopped"; the channel's playlist named 25 s.
    The game goes through this PC: ffmpeg copies it into pieces, the TV gets ONE list of LIVE_LENGTH seconds, and a piece that is not there yet is held until it is (as the films do).
    source: the playlist's address, or what returns it (the bridge, started only when a TV was picked). start() returns the address for the TV; `before()` gives the address used until now when no pieces come. When the game ends, a piece that will never come is refused and the TV stops."""

    def __init__(self, source, ffmpeg, before, log=None, since=None, folder=None, popen=subprocess.Popen, has_end=has_end, sound=None, read=_read_list):
        import tempfile
        self.sound, self.read, self.number = sound, read, 0      # sound: airplay_convert.Sound, the track this PC plays; number: the same one as ffmpeg counts
        self.source, self.ffmpeg, self.before, self.log, self.popen = source, ffmpeg, before, log or (lambda text: None), popen
        self.since, self.has_end, self.cleared = since or (lambda: 0.0), has_end, 0
        self.folder = folder or tempfile.mkdtemp(prefix=cast_space.PREFIX)
        cast_space.claim(self.folder)
        self.process = self.server = None
        self.over, self.finished = threading.Event(), threading.Event()
        self.lock, self.names, self.spans = threading.RLock(), [], []
        self.activity = Activity()

    def _run(self):
        start = piece_number(self.names[-1]) + 1 if self.names else 0
        self.made = len(self.names)      # before this run
        self.process = self.popen(live_command(self.ffmpeg, self.source, start, sum(self.spans), self.number), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=BEHIND,
                                  cwd=self.folder)

    def _first_sound(self):
        """True when this run ended without one piece and asked for another sound than the first: the game may not have it, so the first is taken from now on."""
        if not self.number or self.process.poll() is None or self.made != self.collect():
            return False
        self.log('live feed: sound %d gives nothing (code %s), the TV gets the first one' % (self.number + 1, self.process.returncode))
        self.number = 0
        return True

    def collect(self):
        """Takes the finished pieces from ffmpeg's own list (a new run writes a new list; the pieces before it stay)."""
        with self.lock:
            span = None
            for line in read_playlist(self.folder).splitlines():
                line = line.strip()
                if line.startswith('#EXTINF:'):
                    try:
                        span = float(line[8:].split(',')[0])
                    except ValueError:
                        span = None
                elif line and not line.startswith('#') and span is not None:
                    if not self.names or (piece_number(line) or 0) > piece_number(self.names[-1]):
                        self.names.append(line)
                        self.spans.append(span)
                    span = None
            return len(self.names)

    def playlist(self):
        self.collect()
        with self.lock:
            rows = ''.join('#EXTINF:%.6f,\n%s\n' % row for row in zip(self.spans, self.names))
        return full_length('#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:%d\n#EXT-X-MEDIA-SEQUENCE:0\n%s' % (TARGET, rows), LIVE_LENGTH)

    def start(self):
        if cast_space.full(self.folder):
            self.log('live feed: not started, under 5 GB are free')
            return self.before()
        began = time.monotonic()
        self.source = self.source() if callable(self.source) else self.source
        if not self.source or self.has_end(self.source):
            self.log('live feed: %s: sent as before' % ('this one names its end, it is not live' if self.source else 'no playlist to read'))
            return self.before()
        if self.sound is not None and len(self.sound.tracks) > 1:
            try:
                self.number = live_sound(self.read(self.source), self.sound.tracks, self.sound.want)
            except Exception as error:   # noqa: BLE001
                self.number = self.sound.want
                self.log('live feed: the list of sounds was not read (%s)' % type(error).__name__)
            self.log('live feed: this PC plays sound track %d of %d, the TV gets sound %d of the game' % (self.sound.want + 1, len(self.sound.tracks), self.number + 1))
        self._run()
        while not self.over.is_set() and self.collect() < CUSHION:
            if self._first_sound():
                self._run()
            if self.process.poll() is not None or time.monotonic() - began > LIVE_WAIT:
                self.log('live feed: %d pieces after %.0f s, ffmpeg %s: the game is sent as before' % (len(self.names), time.monotonic() - began, 'stopped' if self.process.poll() is not None else 'runs'))
                self._end_run()
                return self.before()
            time.sleep(0.1)
        if self.over.is_set():
            return None
        self.log('timeline +%.1f s: live feed: %d pieces (%.0f s) after %.1f s, the TV gets a list of %d hours' % (self.since(), len(self.names), sum(self.spans), time.monotonic() - began, LIVE_LENGTH // 3600))
        self.server, port = serve_folder(self.folder, log=self.log, activity=self.activity, duration=LIVE_LENGTH, ready=self.piece_ready, playlist=self.playlist)
        threading.Thread(target=self._watch, name='kodi-windows-live-feed', daemon=True).start()
        import airplay_spike
        return 'http://%s:%d/index.m3u8' % (airplay_spike.local_address(), port)

    def piece_ready(self, name, timeout=60, gone=None):
        end = time.monotonic() + timeout
        while not self.over.is_set():
            self.collect()
            if name in self.names:
                return True
            if self.finished.is_set() or time.monotonic() > end or (gone is not None and gone()):
                return False
            time.sleep(0.2)
        return False

    def _watch(self):
        """Starts ffmpeg again when the source broke off, clears pieces long played, and says every 30 s who feeds and who asks."""
        said, tries, had = time.monotonic(), 0, 0
        while not self.over.wait(0.5):
            count = self.collect()
            if self.process.poll() is not None:
                ended = '#EXT-X-ENDLIST' in read_playlist(self.folder) and self.process.returncode == 0      # the game's own playlist said it is over (ffmpeg writes the end mark after an error as well)
                tries, had = (tries + 1 if count == had else 1), count
                if ended or tries > LIVE_TRIES:
                    self.log('live feed: %s after %.0f s' % ('the game ended' if ended else 'the source gives nothing any more', sum(self.spans)))
                    self.finished.set()
                    return
                self.log('live feed: the source broke off (code %s), going on at piece %d' % (self.process.returncode, count))
                if tries == LIVE_TRIES:      # not sooner: a short break of the line must not change the language
                    self._first_sound()
                with self.lock:
                    try:
                        os.remove(os.path.join(self.folder, 'index.m3u8'))
                    except OSError:
                        pass
                    if self.over.wait(1):
                        return
                    self._run()
            self.clear(3 if cast_space.full(self.folder) else LIVE_KEEP)
            if time.monotonic() - said >= 30:
                said = time.monotonic()
                self.log('live feed: %d pieces, %.0f s made; %s' % (count, sum(self.spans), self.activity.say()))

    def clear(self, keep):
        """Pieces the TV has long played go, so four hours take no more room than some minutes."""
        while self.cleared < min(len(self.names), self.activity.top - keep):
            try:
                os.remove(os.path.join(self.folder, self.names[self.cleared]))
            except OSError:
                pass
            self.cleared += 1

    def _end_run(self):
        process = self.process
        if process is not None and process.poll() is None:
            try:
                process.kill()
                process.wait(5)
            except Exception:   # noqa: BLE001
                pass

    def stop(self):
        self.over.set()
        with self.lock:
            self._end_run()
        server, self.server = self.server, None
        if server is not None:
            self.log('live feed: stopped, %d pieces, %.0f s made; %s' % (len(self.names), sum(self.spans), self.activity.say()))
            try:
                server.shutdown()
                server.server_close()
            except Exception:   # noqa: BLE001
                pass
        shutil.rmtree(self.folder, ignore_errors=True)
