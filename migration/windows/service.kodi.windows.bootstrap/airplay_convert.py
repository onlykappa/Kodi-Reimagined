"""Streamed shows and movies for an AirPlay TV (owner, 2026-12-14: "airplay a stream still doesn't work, that's a major bug").

Cause, measured on build 148 with Black Clover S2E10 from the debrid cache sent to Bedroom (2): the link is a Matroska file (HEVC Main 10 + AAC, served as
application/octet-stream). The relay passed the bytes through untouched, the TV asked for the head, then the whole file and the tail, closed the connections after
16 MB and sat in "loading" for 240 s without ever playing. The same picture remuxed into an MP4 (hvc1 tag, index at the front) played on the same TV 2 s after it was sent.

An AirPlay TV plays MP4 / MOV / HLS, not Matroska, AVI or MPEG-TS. This module sniffs the container and, when it is not an MP4, remuxes with the packaged ffmpeg into
HLS with fragmented MP4 segments, written while the TV watches: picture is copied (HEVC gets the hvc1 tag the TV needs, H.264 is copied; anything else is encoded to H.264),
sound is copied when it is AAC and made into stereo AAC otherwise. A first try with HLS segments failed on the same TV: it fetched the playlist and the init segment over and over and never asked for a media segment.
The remux waits for the link to warm up (about 40 s on a debrid link, then it runs at the line speed), so the TV is sent the file when it is whole.
Subtitles (owner, 2026-12-14: "subtitles are missing"): the first version dropped them (-sn). The TV shows an MP4's text tracks (tx3g / mov_text) in its own subtitle menu (the TV remote),
so every text track of the source (ASS/SSA, SubRip, WebVTT) is converted to mov_text and kept, with its language tag; the styling of ASS is lost, the words and timing stay. Picture-based tracks
(PGS, DVD) cannot become text: when ffmpeg refuses them the remux is run again with the text tracks only, found with `ffmpeg -i`. The log says how many tracks the file ended with and their languages.
Nothing is kept: the folder is removed when the play ends. Addresses and names never go to the log."""
import os
import re
import shutil
import subprocess
import tempfile
import threading

import cast_space
import time

MP4_BOXES = (b'ftyp', b'moov', b'mdat', b'free', b'wide', b'skip')   # the first box of an MP4 / MOV
TEXT_SUBS = ('ass', 'ssa', 'subrip', 'srt', 'webvtt', 'mov_text', 'text')   # codecs that become mov_text
ENGLISH_DEFAULT = ['-disposition:s', '0', '-disposition:s:m:language:eng', 'default']   # only the English track is marked default (the TV lists every track; this one is the one it offers first)
LIMIT = 900               # seconds the remux may take before it is given up (a very large file on a slow link)
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def is_mp4(head):
    """True when the first bytes are an MP4 / MOV box header (an ISO base media file: the TV reads it as it is)."""
    return len(head) >= 8 and bytes(head[4:8]) in MP4_BOXES


def sniff(source, timeout=15):
    """The first 16 bytes of a web link (Range request) or a file; b'' when they cannot be read."""
    try:
        if os.path.isfile(source):
            with open(source, 'rb') as handle:
                return handle.read(16)
        import urllib.request
        request = urllib.request.Request(source, headers={'Range': 'bytes=0-15', 'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            return reply.read(16)
    except Exception:
        return b''


def needs_convert(source, read=sniff):
    """True when the TV cannot play this source as it is: the first bytes are known and are not an MP4 / MOV."""
    head = read(source)
    if bytes(head[:7]) == b'#EXTM3U':
        return False      # an HLS playlist is a stream, not a file: never remuxed (a live game has no end)
    return bool(head) and not is_mp4(head)


def refused_subtitles(said):
    """True when ffmpeg stopped because of a subtitle track it cannot turn into text (a picture-based one: PGS, DVD). The first build looked for the word 'Subtitle' in the last 200 characters of the error and missed
    'only possible from text to text or bitmap to bitmap' (PC log, 2026-12-14: Ted, 1976 MB Matroska: three casts failed on the PC, the TV was never sent anything)."""
    low = str(said or '').lower()
    return 'subtitle' in low or 'text to text' in low or 'bitmap to bitmap' in low or 'mov_text' in low or 'codec none' in low or 'tag mov_text' in low


def bad_duration(said):
    """True when the MP4 muxer stopped on a stream with an invalid duration ("Application provided duration ... in stream N is invalid": Severance, 2026-12-15). It is retried without subtitle tracks."""
    low = str(said or '').lower()
    return 'application provided duration' in low or ('duration' in low and 'invalid' in low)


APPLE = ('appletv', 'homepod', 'mac', 'iphone', 'ipad')


def third_party(model):
    """True when the receiver says what it is and it is not an Apple device (a TV's own AirPlay receiver). A blank or 'Unknown' model is not enough to say: those play the copied picture or are remembered after a failure (wants_h264)."""
    low = str(model or '').lower().replace(' ', '').replace('devicemodel.', '')
    return bool(low) and low != 'unknown' and not low.startswith(APPLE)


_ENCODERS = {}


def encoder(ffmpeg):
    """The H.264 encoder to use: this PC's graphics card when ffmpeg has one (NVIDIA, Intel, AMD), else libx264. Found once per run with `ffmpeg -encoders`."""
    if ffmpeg in _ENCODERS:
        return _ENCODERS[ffmpeg]
    found = 'libx264'
    try:
        text = subprocess.run([ffmpeg, '-hide_banner', '-encoders'], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=20, creationflags=NO_WINDOW).stdout or ''
        for name in ('h264_nvenc', 'h264_qsv', 'h264_amf'):
            # Listed is not usable: ffmpeg lists all three on every PC. PC 2026-12-18 (Intel Iris Xe, no NVIDIA card): nvenc was picked and failed at once ('Cannot load
            # nvcuda.dll'), so every H.264 Play on TV failed. Each is tried on a short test picture; the first that encodes is used.
            if name in text and works(ffmpeg, name):
                found = name
                break
    except Exception:
        pass
    _ENCODERS[ffmpeg] = found
    return found


def works(ffmpeg, name):
    """True when `name` encodes a quarter second of a test picture on this PC."""
    try:
        done = subprocess.run([ffmpeg, '-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i', 'testsrc2=size=640x360:rate=24', '-t', '0.25'] + video_args(name) + ['-f', 'null', '-'],
                   capture_output=True, timeout=20, creationflags=NO_WINDOW)
        return done.returncode == 0
    except Exception:
        return False


# The Intel chip's quality, lower is better. Sir, 2027-01-01, an Apple TV: "this gotta be 720" (23). Measured on a grainy 1080 clip: 23 keeps 84 % of the fine detail at 1.9 Mbit/s, 18 88 % at 4.1,
# 16 92 % at 7.0; the speed is the same. The whole film lies on this PC's disk while it plays: 18 is about 2 GB an hour, 16 over 3.
QSV_QUALITY = '18'


def video_args(name):
    if name == 'h264_nvenc':
        return ['-c:v', name, '-preset', 'p4', '-rc', 'vbr', '-cq', '23', '-b:v', '0', '-pix_fmt', 'yuv420p']
    if name == 'h264_qsv':
        return ['-c:v', name, '-global_quality', QSV_QUALITY, '-pix_fmt', 'nv12']
    if name == 'h264_amf':
        return ['-c:v', name, '-quality', 'balanced', '-rc', 'cqp', '-qp_i', '22', '-qp_p', '22', '-pix_fmt', 'yuv420p']
    return ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p']


QSV_TONEMAP = 'vpp_qsv=tonemap=1:format=nv12:out_color_matrix=bt709:out_color_primaries=bt709:out_color_transfer=bt709'
CPU_TONEMAP = 'zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p'
# The same colours for a picture the processor makes anyway (AV1, VP9): 1080 lines first and the light and the colours in one step. 4K on a Ryzen 7, 2026-12-31: 0.5x the other way round,
# 1.1x (AV1) and 1.6x (VP9) so; without the mapping 1.45x and 2.9x.
SMALL_TONEMAP = "scale=-2:'min(1080,ih)',zscale=t=linear:npl=100:p=bt709,format=gbrpf32le,tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p"
CARD_TONEMAP = 'hwdownload,format=p010le,' + SMALL_TONEMAP      # the graphics card reads the picture: 4K AV1 at 1.6x instead of 1.1x
CARD_READS = ['-hwaccel', 'd3d11va', '-hwaccel_output_format', 'd3d11']


def hdr_video(name):
    """Picture options for an HDR (HDR10, HLG, Dolby Vision) source that becomes H.264: the TV takes no HDR in H.264. PC 2026-12-18, an HDR10 episode to an Apple TV 4K: the H.264
    pieces kept the bt2020/PQ tags, the TV read four of them, said 'playing' with nothing loaded and showed no picture. The colours are mapped to normal (bt709) ones: on the Intel chip
    (decoded and mapped there, 2x the speed of playing from a debrid link), else on the processor (about 1.1x on that PC)."""
    if name == 'h264_qsv':
        return ['-vf', QSV_TONEMAP, '-c:v', 'h264_qsv', '-global_quality', QSV_QUALITY]
    return ['-vf', CPU_TONEMAP] + [x for x in video_args(name) if x not in ('-pix_fmt', 'yuv420p', 'nv12')]


def input_args(args):
    """Options that go before -i: the Intel chip decodes the picture when the colours are mapped there, any card an AV1 picture that card_reads() said yes to."""
    if any(x.startswith(CARD_TONEMAP) for x in args):      # subtitles may be drawn after it
        return list(CARD_READS)
    return ['-hwaccel', 'qsv', '-hwaccel_output_format', 'qsv'] if any(x.startswith(QSV_TONEMAP) for x in args) else []


def card_reads(ffmpeg, source, before=()):
    """True when this PC's graphics card reads the picture of this very film: one picture is tried (under a second). Without it ffmpeg would go through the whole film and make nothing."""
    try:
        return subprocess.run([ffmpeg, '-hide_banner', '-v', 'error', '-xerror'] + CARD_READS + list(before) + ['-i', source, '-map', '0:v:0', '-frames:v', '1', '-vf', 'hwdownload,format=p010le', '-f', 'null', '-'],
                              stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, creationflags=NO_WINDOW).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


class Sound(object):
    """The sound track the TV gets: the one this PC plays, which is the person's choice or Kodi's own (the language set there). Sir, 2026-12-31: English picked here, Portuguese on the TV,
    because the film's first track was sent always.
    ask: () -> Kodi's answer to Player.GetProperties (currentaudiostream, audiostreams); same: () -> True while this PC still has the film open that went to the TV."""

    def __init__(self, ask, same=lambda: True):
        self.ask, self.same = ask, same
        self.tracks = []          # one entry per track, as Kodi says them
        self.want = 0             # the track the next stream is made with, counted from 0
        self.want = self.handled = self.sent = self.now() or 0      # sent: what the film as it was sent first has; handled: the last choice here that was acted on
        self.before = self.want

    def now(self):
        """The number of the track this PC plays, None when Kodi does not say."""
        try:
            if not self.same():
                return None
            said = self.ask() or {}
            tracks, number = said.get('audiostreams') or [], (said.get('currentaudiostream') or {}).get('index')
        except Exception:   # noqa: BLE001
            return None
        if not isinstance(number, int) or isinstance(number, bool) or not 0 <= number < max(1, len(tracks)):
            return None
        self.tracks = tracks
        return number

    def plain(self):
        """True when a TV that reads the film itself begins with this track too: the only one, or the first and no other is marked as the usual one."""
        return len(self.tracks) < 2 or (self.want == 0 and not any(track.get('isdefault') for track in self.tracks[1:]))

    def changed(self):
        """The track picked here since the last look, once it stood for two looks; else None."""
        number, before = self.now(), self.before
        self.before = number if number is not None else before
        return number if number is not None and number == before and number != self.handled else None


def plan(info, subs='all', h264=None, sound=0, colours=True):
    """ffmpeg options for the picture and sound of a file whose `ffmpeg -i` facts (windows_convert.parse_info) are given: (arguments, says, playable). sound: which sound track, from 0.
    colours: False leaves an HDR picture that is neither HEVC nor H.264 in its own colours (a PC too slow for the mapping)."""
    streams = info.get('streams') or []
    video = next((s for s in streams if s.get('kind') == 'video' and s.get('codec') not in ('mjpeg', 'png', 'bmp')), None)
    audios = [s for s in streams if s.get('kind') == 'audio']
    sound = sound if 0 <= sound < len(audios) else 0
    audio = audios[sound] if audios else None
    if video is None:
        return [], 'no picture', False
    codec = (video.get('codec') or '').lower()
    args = ['-map', '0:v:0']
    if codec == 'hevc' and h264 and info.get('hdr'):
        args += hdr_video(h264)
    elif codec == 'hevc' and h264:
        args += video_args(h264)      # a third-party receiver (or one that did not play the copied picture): H.264, which every receiver plays
    elif codec == 'hevc':
        args += ['-c:v', 'copy', '-tag:v', 'hvc1']
    elif codec == 'h264':
        args += ['-c:v', 'copy']
    elif info.get('hdr') and colours:
        args += ['-vf', SMALL_TONEMAP, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20']
    else:
        args += ['-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-pix_fmt', 'yuv420p']
    if audio is not None:
        args += ['-map', '0:a:%d' % sound]
        if (audio.get('codec') or '').lower() == 'aac':
            args += ['-c:a', 'copy']
        else:
            args += ['-c:a', 'aac', '-b:a', '192k', '-ac', '2']
    if subs == 'all':
        args += ['-map', '0:s?', '-c:s', 'mov_text'] + ENGLISH_DEFAULT
    elif subs == 'text':
        kept = [x['index'] for x in streams if x.get('kind') == 'subtitle' and x.get('codec') in TEXT_SUBS]
        for index in kept:
            args += ['-map', '0:%d' % index]
        if kept:
            args += ['-c:s', 'mov_text'] + ENGLISH_DEFAULT
    copied = codec == 'h264' or (codec == 'hevc' and not h264)      # the log said 'copied picture hevc' while it was encoded to H.264 (PC 2026-12-18)
    return args, '%s picture %s%s, sound %s%s' % ('copied' if copied else 'encoded', codec or '?', ' to H.264 (%s)%s' % (h264, ', HDR colours mapped' if info.get('hdr') else '') if (h264 and codec == 'hevc') else ', HDR colours mapped' if SMALL_TONEMAP in args else '',
                                                 ((audio or {}).get('codec') or 'none'), ' (track %d of %d)' % (sound + 1, len(audios)) if len(audios) > 1 else ''), True


class Converter(object):
    """One per play: start() remuxes and returns the address for the TV (or None), stop() ends ffmpeg and removes the file."""

    def __init__(self, source, ffmpeg, log=None, address=None, since=None, info=None, english=None, folder=None, adopt=None):
        self.english = english      # () -> (file name, subtitle bytes) of an English subtitle from the app's subtitle source, or None
        self.source, self.ffmpeg, self.log = source, ffmpeg, log or (lambda text: None)
        self.began = time.monotonic()
        self.since = since or (lambda: time.monotonic() - self.began)
        self.address, self.info = address, info
        self.parallel = False      # set by the page for a video the app's own stream route made (a loopback broker link): several connections are fine there, never for the Drive proxy (quota)
        self.h264 = False          # set by the page: this receiver gets an H.264 picture (third-party model, or it did not play the copied one before)
        self.sound = 0             # which of the film's sound tracks the TV gets (Sound)
        self.adopt = adopt         # a folder the service already started the remux in (airplay_prewarm): start() waits for it instead of running ffmpeg again
        if folder:
            os.makedirs(folder, exist_ok=True)
        self.folder = adopt or folder or tempfile.mkdtemp(prefix='kodi-windows-cast-')
        cast_space.claim(self.folder)
        self.process = self.server = None
        self.says = ''
        self.cancelled = threading.Event()

    def facts(self, source=None):
        """`ffmpeg -i` of the source: the duration and the streams (windows_convert.parse_info). Only used when Kodi's own codec labels are missing."""
        import windows_convert
        done = subprocess.run([self.ffmpeg, '-hide_banner', '-i', source or self.source], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=60,
                              creationflags=NO_WINDOW)
        found = windows_convert.parse_info(done.stderr or '')
        found['hdr'] = any(x in (done.stderr or '') for x in ('smpte2084', 'arib-std-b67'))      # PQ (HDR10, Dolby Vision) or HLG
        return found

    def start(self):
        if not self.adopt:
            import airplay_prewarm
            running = airplay_prewarm.existing(self.source, sound=self.sound)      # the service's run began after the tap was pressed: wait for that one, do not fetch the file a second time
            if running:
                self.adopt = running
                self.log('convert: the background run began meanwhile, waiting for it')
        if self.adopt:
            out = self._wait_prepared()
        else:
            import airplay_prewarm
            unmark = airplay_prewarm.tap_mark(self.source)      # the service's background run keeps off this source while the tap makes the file
            try:
                out = self.prepare()
            finally:
                unmark()
        if not out:
            return None
        from airplay_spike import serve_file
        if self.server is not None:      # a second send of the same play (Try again): the first file server goes first
            try:
                self.server.shutdown()
                self.server.server_close()
            except Exception:
                pass
        self.server, url = serve_file(out)
        return url

    def _wait_prepared(self):
        """The file the service is already making (airplay_prewarm). Cancel works while waiting; a service that went quiet or a failed run falls back to making the file here."""
        import airplay_prewarm
        airplay_prewarm.claim(self.adopt)
        deadline = time.monotonic() + LIMIT
        while True:
            state = airplay_prewarm.read_state(self.adopt)
            if state.get('status') == 'done' and os.path.isfile(os.path.join(self.adopt, 'video.mp4')):
                self.says, self.subtitle_count, self.english_state = state.get('says', ''), state.get('subtitles', 0), state.get('english', self.english_state)
                self.log('timeline +%.1f s: convert: file was ready from the background run, %d MB' % (self.since(), os.path.getsize(os.path.join(self.adopt, 'video.mp4')) // (1024 * 1024)))
                return os.path.join(self.adopt, 'video.mp4')
            if state.get('status') != 'running' or airplay_prewarm.quiet(state) or time.monotonic() > deadline:
                self.log('convert: the background run is not usable (%s), making the file now' % (state.get('status') or 'gone'))
                airplay_prewarm.release(self.adopt)
                self.adopt = None
                self.folder = tempfile.mkdtemp(prefix='kodi-windows-cast-')
                return self.prepare()
            if self.cancelled.is_set():
                self.log('convert: cancelled while the background run was still going')
                return None
            time.sleep(0.25)

    def prepare(self):
        """Make the MP4 (picture and sound copied when the TV plays them, English subtitles added when the file has none) and return its path, or None. Used by start() and by the service's background run."""
        info = self.info or self.facts()
        want = encoder(self.ffmpeg) if self.h264 else None
        args, self.says, playable = plan(info, h264=want, sound=self.sound)
        hevc = any((x.get('codec') or '').lower() == 'hevc' for x in info.get('streams') or [] if x.get('kind') == 'video')
        self.encoded, self.copied_hevc = bool(want and hevc), bool(hevc and not want)
        self.log('convert: %s' % self.says)
        if not playable:
            return None
        out = os.path.join(self.folder, 'video.mp4')
        self._fetch_local()
        try:
            return self._finish(args, out, want)
        finally:
            self._drop_local()

    def _fetch_local(self):
        """A streamed link is read over several connections into the folder first (airplay_fetch); ffmpeg then remuxes the local copy. A link that cannot be read that way is remuxed from the link."""
        self.local = None
        try:
            import airplay_fetch
            dest = os.path.join(self.folder, 'source.dat')
            if airplay_fetch.fetch(self.source, dest, log=self.log, cancelled=self.cancelled, since=self.since, local_ok=self.parallel):
                self.local = dest
        except Exception as error:
            self.log('fetch: %s, the remux reads the link itself' % type(error).__name__)

    def _drop_local(self):
        if getattr(self, 'local', None):
            try:
                os.remove(self.local)
            except OSError:
                pass
            self.local = None

    def _finish(self, args, out, want):
        if not self._run(args, out):
            if self.cancelled.is_set() or not self.refused:
                return None
            args, says, playable = plan(self.facts(), subs='text', h264=want, sound=self.sound)      # a picture-based subtitle track (PGS, DVD) cannot become text: run again with the text tracks only
            self.log('convert: subtitle track refused, again with the text tracks only')
            if not self._run(args, out):
                if self.cancelled.is_set():
                    return None
                args, says, playable = plan(self.facts(), subs='none', h264=want, sound=self.sound)      # the text tracks failed as well: the picture and sound alone still play
                self.log('convert: subtitle tracks refused again, again with none (English is added from the subtitle source when a key is set)')
                if not self._run(args, out):
                    return None
        self.log('timeline +%.1f s: convert: file ready, %d MB' % (self.since(), os.path.getsize(out) // (1024 * 1024)))
        languages = self._report(out)
        if not any(x in ('eng', 'en') for x in languages):
            self._add_english(out)
        return out

    broke_off = False      # the last run failed because the source broke off: the page then does not blame the TV

    def _run(self, args, out):
        """One ffmpeg run to `out`; True when the file is whole. self.refused says a subtitle track was the reason it stopped."""
        import airplay_stream
        self.refused = self.broke_off = False
        source = getattr(self, 'local', None) or self.source
        web = airplay_stream.web_args(source)      # read from the web: a connection that breaks is opened again from the same byte
        command = [self.ffmpeg, '-y', '-hide_banner', '-loglevel', 'warning' if web else 'error'] + input_args(args) + web + ['-i', source] + args + ['-dn', '-movflags', '+faststart', out]
        self.process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=NO_WINDOW)
        self.heard = airplay_stream.Words(self.process) if web else None      # ends a run whose server always breaks at the same place
        deadline = time.monotonic() + LIMIT
        while self.process.poll() is None:
            if cast_space.full(self.folder):
                self.log('convert: stopped, under 5 GB are free')
                self.process.kill()
                cast_space.tell()
                return False
            if self.cancelled.is_set() or time.monotonic() > deadline:
                self.log('convert: %s' % ('cancelled' if self.cancelled.is_set() else 'gave up after %d s' % LIMIT))
                return False
            time.sleep(0.25)
        if self.process.returncode != 0 or not os.path.isfile(out) or os.path.getsize(out) < 1000:
            said = self._error()
            self.refused = (refused_subtitles(said) or bad_duration(said)) and any('-c:s' == x for x in args)
            self.broke_off = bool(web and not self.cancelled.is_set() and (self.heard.stuck is not None or airplay_stream.BROKE.search(said)))
            self.log('convert: ffmpeg stopped (code %s): %s' % (self.process.returncode, said))
            return False
        if web and self._cut_off(out):
            self.broke_off = True
            return False
        return True

    def _cut_off(self, out):
        """ffmpeg ends with code 0 also when its server broke off for good: a third of a film was sent to the TV as the whole one (made-up server, 2026-12-31). Only when it said so itself:
        a file whose header names a wrong length is no broken one."""
        self._error()      # reads what it said to the end
        if not self.heard.cut:
            return False
        try:
            want = float((self.info or self.facts()).get('duration') or 0)
            got = float(Converter.facts(self, out).get('duration') or 0)
        except Exception:   # noqa: BLE001 - a length nobody can read says nothing against the file
            return False
        if not want or got >= want - max(30, want / 50):
            return False
        self.log('convert: the source broke off, %d of %d s are there: not sent' % (got, want))
        return True

    def _error(self):
        if getattr(self, 'heard', None) is not None:
            return self.heard.text()
        try:
            return re.sub(r'https?://\S+', '<link>', (self.process.stderr.read() or b'').decode('utf-8', 'replace')[-600:])
        except Exception:
            return ''

    def _report(self, out):
        """The log says how many subtitle tracks the file has and their languages (never names or links)."""
        try:
            import windows_convert
            done = subprocess.run([self.ffmpeg, '-hide_banner', '-i', out], capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, creationflags=NO_WINDOW)
            subs = [x for x in windows_convert.parse_info(done.stderr or '')['streams'] if x['kind'] == 'subtitle']
            self.log('convert: %d subtitle track(s) in the file%s' % (len(subs), (' (%s)' % ', '.join(x['language'] or '?' for x in subs[:12])) if subs else ''))
            self.subtitle_count = len(subs)
            return [x['language'] for x in subs]
        except Exception:
            return []

    subtitle_count = 0
    english_state = 'in the file'      # 'in the file', 'added from the subtitle source', 'none found', 'no key'

    def _add_english(self, out):
        """The file has no English track: one is fetched from the app's subtitle source (SubDL / OpenSubtitles, a free key the owner pastes on the PC), converted and added as the default track."""
        if self.english is None:
            self.english_state = 'none found'
            return
        try:
            got = self.english()
        except Exception as error:
            self.log('convert: english subtitle lookup failed (%s)' % type(error).__name__)
            got = 'error'
        if got in (None, 'error') or got == 'no key':
            self.english_state = 'no key' if got == 'no key' else 'none found'
            self.log('convert: no English subtitles: %s' % self.english_state)
            return
        name, data = got
        extension = name.rsplit('.', 1)[-1].lower() if '.' in name else 'srt'
        sub = os.path.join(self.folder, 'english.' + ('vtt' if extension == 'vtt' else 'srt'))
        with open(sub, 'wb') as handle:
            handle.write(data)
        count = self.subtitle_count
        joined = os.path.join(self.folder, 'joined.mp4')
        command = [self.ffmpeg, '-y', '-hide_banner', '-loglevel', 'error', '-i', out, '-i', sub, '-map', '0', '-map', '1', '-c:v', 'copy', '-c:a', 'copy', '-c:s', 'mov_text',
                   '-metadata:s:s:%d' % count, 'language=eng', '-disposition:s', '0', '-disposition:s:%d' % count, 'default', '-movflags', '+faststart', joined]
        done = subprocess.run(command, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=600, creationflags=NO_WINDOW)
        if done.returncode == 0 and os.path.isfile(joined) and os.path.getsize(joined) > 1000:
            os.replace(joined, out)
            self.subtitle_count = count + 1
            self.english_state = 'added from the subtitle source'
            self.log('convert: English subtitles added from the subtitle source (%d bytes)' % len(data))
        else:
            self.english_state = 'none found'
            self.log('convert: could not add the English subtitles (code %s)' % done.returncode)

    stats = None
    encoded = False       # the picture was encoded to H.264 for this receiver
    copied_hevc = False

    def stop(self):
        self.cancelled.set()
        if self.adopt and self.server is None:       # backed out while the service was still making the file: it keeps it for the next tap
            import airplay_prewarm
            airplay_prewarm.release(self.adopt)
            return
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
        shutil.rmtree(self.folder, ignore_errors=True)
        self.log('convert: stopped')
