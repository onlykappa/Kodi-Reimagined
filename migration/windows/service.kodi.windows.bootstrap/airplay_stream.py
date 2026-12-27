"""Play on TV that starts in seconds: the movie is remuxed into HLS segments while the TV watches (owner, 2026-12-15: "25 minutes, how can we shorten it").

The whole-file route reads all of a source (5.2 GB at 4 to 5 MB/s is 17 to 25 minutes) before the TV can start. A movie plays at 0.8 MB/s, so a link that gives 4 MB/s is five times
faster than the TV needs: ffmpeg copies the picture into fragmented-MP4 HLS segments as it reads, the TV is handed the playlist once three segments exist, and the rest is made while it plays.
The playlist is an EVENT playlist (it only grows, ENDLIST comes when ffmpeg is done), so the TV can seek only inside what is made. Subtitle tracks are not carried (the phone's route has the same limit
until its text-track support is ported). Off unless the file `cast_live_remux.on` is in the add-on's profile folder: an earlier try with HLS segments on this owner's Apple TV fetched the playlist
and the init segment over and over and never asked for a media segment (2026-12-14), so the first run on a TV is a test. Never logs an address or a name.
Compatible with Kodi's embedded Python 3.8."""
import os
import shutil
import subprocess
import threading
import time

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


def command(ffmpeg, source, args, folder, kind='fmp4', segment=SEGMENT, start=0, skip=0):
    """The ffmpeg command line: the source, the picture/sound options of airplay_convert.plan, and the HLS output into `folder`."""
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
    return ([ffmpeg, '-y', '-hide_banner', '-loglevel', 'error'] + airplay_convert.input_args(args) + seek + ['-i', source] + args + shift +
            ['-sn', '-dn', '-f', 'hls', '-hls_time', str(segment), '-hls_playlist_type', 'event'] + tail)


SETTLE = 0.4     # several skips in a row on the remote become one jump: the last one, this long after it came
TURN = 3.0       # an older request the TV still holds open gets its turn when nothing newer was asked for this long
AHEAD = 5        # pieces past the run's newest one that are waited for; a request further ahead (or behind the run's first piece) starts a run there


def starting(playlist_text, at):
    """The playlist with the second the player begins at (EXT-X-START, what the phone's route gives the same TV)."""
    if not at or at < 1:
        return playlist_text
    return playlist_text.replace('#EXTM3U\n', '#EXTM3U\n#EXT-X-START:TIME-OFFSET=%.3f,PRECISE=YES\n' % at, 1)


def exact_playlist(duration, segment, suffix):
    """The whole film as pieces of exactly `segment` seconds (an encoded picture has a keyframe every `segment` s, so every piece is that long), VOD and ENDLIST: the TV shows the
    real length and can jump anywhere (owner 2026-12-18: 'it needs to say the full film and if I seek it it needs to just load to that point')."""
    import math
    duration = float(duration)
    count = max(1, int(math.ceil(duration / segment - 1e-6)))
    out = ['#EXTM3U', '#EXT-X-VERSION:6', '#EXT-X-TARGETDURATION:%d' % segment, '#EXT-X-MEDIA-SEQUENCE:0', '#EXT-X-PLAYLIST-TYPE:VOD', '#EXT-X-INDEPENDENT-SEGMENTS']
    for n in range(count):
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
            self.head(path, os.path.getsize(path))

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


class StreamConverter(airplay_convert.Converter):
    """Same surface as Converter (the page calls start(), stop(), reads says / copied_hevc / subtitle_count), but start() returns the playlist address after a few seconds."""

    live = True
    kind = 'fmp4'
    begin = 0.0          # the second of the film Kodi was at when Play on TV was pressed: made from there, so the TV need not wait for what comes before
    copy_only = False    # True once this PC proved too slow to make the picture anew
    place = None         # () -> the second Kodi is at now (it plays on while the TVs are searched)
    offset = 0.0         # the second of the film this stream's own time begins at (a copied picture only)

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

    def early(self):
        """True when the picture made does not depend on the TV, so it can start at the press, while TVs are searched (TS pieces: HEVC is made H.264 for every TV)."""
        return self.kind == 'ts' and not self.adopt

    def method(self):
        """('fast', '') while pieces feed the TV as they are made; ('slow', why) for the whole-file route: 'prepared' (a background run already made it), 'too_slow' (this PC
        makes the picture slower than it plays). The Preparing card's bolt (approved board v4, 2026-12-19) follows this; it can turn slow while the card is up."""
        if self.adopt:
            return 'slow', 'prepared'
        if getattr(self, 'too_slow', False):
            return 'slow', 'too_slow'
        return 'fast', ''

    def start(self):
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
            args, self.says, playable = airplay_convert.plan(info, subs='none', h264=want)
            self.encoded, self.copied_hevc = bool(want and hevc), bool(hevc and not want)
            card = None
            if self.kind == 'ts' and not want and not self.copy_only and float((info or {}).get('duration') or 0) > 0 and args[args.index('-c:v') + 1:][:1] == ['copy']:
                # Sir, 2026-12-23: "ensure seeking works properly". A copied picture is cut only where its maker put whole frames, so the TV could go no further than what was made already and
                # not back past the start. The graphics card makes it anew instead, cut every 4 s, and every place can be jumped to. Without such a card it is copied as before.
                card = airplay_convert.encoder(self.ffmpeg)
                card = card if card != 'libx264' else None
                if card:
                    at = args.index('-c:v')
                    args = args[:at] + airplay_convert.video_args(card) + args[at + 2:]
                    self.says = self.says.replace('copied picture', 'made anew (%s) picture' % card)
                    want = card
            args = lighter(args)
            segment = SEGMENT
            if want:
                segment = ENCODED_SEGMENT
                args += ['-force_key_frames', 'expr:gte(t,n_forced*%d)' % ENCODED_SEGMENT]
                if want in ('h264_qsv', 'h264_nvenc'):
                    args += ['-forced_idr', '1']      # PC 2026-12-18: h264_qsv on decoded-on-chip frames kept its own 256-frame spacing (10.7 s pieces) until forced
            self.log('stream: %s (HLS, the TV starts after %d segments)' % (self.says, CUSHION))
            if not playable:
                return None
            self.args, self.segment, self.run_from, self.done, self.lock = args, segment, 0, set(), threading.Lock()
            self.offset = 0.0
            known = float((info or {}).get('duration') or 0) > 0
            if self.begin > 0 and self.kind == 'ts' and known:
                if want:
                    self.run_from = int(self.begin // segment)
                else:
                    self.offset = float(self.begin)
                self.log('stream: made from %d s, where this PC is' % self.begin)
            self.process = subprocess.Popen(command(self.ffmpeg, getattr(self, 'local', None) or self.source, args, self.folder, self.kind, segment, self.run_from, self.offset), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                            stderr=subprocess.PIPE, creationflags=BEHIND, cwd=self.folder)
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
                    self.log('stream: ffmpeg stopped (code %s): %s' % (process.returncode, self._error()))
                    return None
                if time.monotonic() > deadline:
                    self.log('stream: no segments after %d s' % WAIT)
                    return None
                time.sleep(0.25)
            self.log('stream: %d segments made at %.2fx the speed of playing' % (made, speed))
            if speed < MIN_SPEED and not ended and encoding:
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
                if card:      # the picture could have been copied: that is never too slow
                    self.log('stream: copied after all')
                    self.copy_only = True
                    for name in os.listdir(self.folder):
                        if name.startswith('seg') or name == 'index.m3u8':
                            try:
                                os.remove(os.path.join(self.folder, name))
                            except OSError:
                                pass
                    return self.start()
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
                exact = lambda: starting(exact_playlist(self.duration, ENCODED_SEGMENT, suffix), self.start_at())
                self.log('stream: every piece is %d s, a jump is made from where the TV jumps to' % ENCODED_SEGMENT)
            self.seekable = exact is not None and self.kind == 'ts'      # fMP4 pieces share one init file and a run's own timeline: jumps are made only for TS pieces
            self.server, port = serve_folder(self.folder, log=self.log, activity=self.activity, duration=self.duration or None, ready=self.piece_ready,
                                             playlist=exact if self.seekable else None)
            if self.cancelled.is_set():      # stopped while the server was being opened
                self.stop()
                return None
            threading.Thread(target=self._watch, name='kodi-windows-hls-watch', daemon=True).start()
            import airplay_spike
            return 'http://%s:%d/index.m3u8' % (airplay_spike.local_address(), port)
        finally:
            unmark()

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
            self.done.update(listed(read_playlist(self.folder)))
            try:
                os.remove(os.path.join(self.folder, 'index.m3u8'))      # the old run's list says nothing about the new one
            except OSError:
                pass
            self.run_from = number
            self.log('stream: the TV jumped to %d s (piece %d), making from there' % (number * self.segment, number))
            self.process = subprocess.Popen(command(self.ffmpeg, getattr(self, 'local', None) or self.source, self.args, self.folder, self.kind, self.segment, number),
                                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=BEHIND, cwd=self.folder)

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
                failed = process is not None and process.poll() is not None and process.returncode
            if failed and not self.made(name):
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
                return os.path.isfile(os.path.join(self.folder, name))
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
                cast_space.tell()
                return
            if not alive:
                if self.process is not process and self.process is not None:      # a jump started a new run
                    process = self.process
                    continue
                if process.returncode:
                    self.log('stream: ffmpeg said: %s' % self._error())
                return
            if self.cancelled.wait(10):
                return

    def stop(self):
        self.cancelled.set()
        process, self.process = self.process, None
        if process is not None and process.poll() is None:
            try:
                process.kill()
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

