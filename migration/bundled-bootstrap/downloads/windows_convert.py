"""The Windows converter: the same interface as prepare_downloads.Native (the iPhone's native library), built on ffmpeg.

PC #119 (tester, log): a Drive title opened in 32-40 s whenever it was an MKV, or an MP4 written by the iPhone converter (fragmented, index at the end): Kodi's demuxer then read
the file at 50+ places over Google Drive to find its index. A plain MP4 with the index at the front (`moov` first, no fragments) opens in about 5 s with one read. This writes that
layout: `ffmpeg -c copy -movflags +faststart`, the audio changed only where an MP4 cannot hold it, text subtitles as mov_text, picture subtitles left out.

It is used by the preparation queue and the copy-while-downloading path unchanged: `probe`, `convert_to(source, sink, ...)` (the finished file is handed to the sink, in order, on track 0, so
the existing Drive staging, checksum, verification and replace-in-place all run as they do for the phone), `verify`, `convert`. ffmpeg is the executable packed by
scripts/windows_ffmpeg.py. Compatible with Kodi's embedded Python 3.8.
"""
import json
import os
import re
import subprocess
import tempfile
import threading
import time

COPY_VIDEO = ('h264', 'hevc', 'av1', 'vp9')                    # what an MP4 holds without a re-encode
MP4_AUDIO = ('aac', 'ac3', 'eac3', 'mp3', 'opus', 'flac', 'alac')   # copied as they are; anything else (DTS, TrueHD, Vorbis ...) becomes AAC
TEXT_SUBTITLES = ('subrip', 'srt', 'ass', 'ssa', 'mov_text', 'webvtt', 'text')
PICTURE_SUBTITLES = ('hdmv_pgs_subtitle', 'dvd_subtitle', 'dvb_subtitle', 'pgssub')
HDR_TRANSFERS = ('smpte2084', 'arib-std-b67')
CHUNK = 8 * 1024 * 1024
PROBE_SECONDS = 120
NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)


def find(translate=None):
    """The ffmpeg executable of this install, or ''. translate turns a special:// path into a real one."""
    names = []
    if os.environ.get('KODI_WINDOWS_FFMPEG'):
        names.append(os.environ['KODI_WINDOWS_FFMPEG'])
    for base in ('special://home/addons/service.kodi.windows.bootstrap', 'special://xbmc/addons/service.kodi.windows.bootstrap'):
        if translate:
            try:
                names.append(os.path.join(translate(base), 'bin', 'ffmpeg.exe'))
            except Exception:
                pass
    here = os.path.dirname(os.path.abspath(__file__))
    names.append(os.path.join(here, 'bin', 'ffmpeg.exe'))
    return next((n for n in names if n and os.path.isfile(n)), '')


STREAM = re.compile(r'^\s+Stream #\d+:(\d+)(?:\[[^\]]*\])?(?:\(([^)]*)\))?: (Video|Audio|Subtitle): ([^\s,(]+)(.*)$')


def parse_info(text):
    """The facts `ffmpeg -i` prints: duration (s), and the streams with their kind, codec, language and picture size / bit depth / HDR."""
    out = {'duration': 0.0, 'streams': []}
    found = re.search(r'Duration: (\d+):(\d+):(\d+(?:\.\d+)?)', text)
    if found:
        out['duration'] = int(found.group(1)) * 3600 + int(found.group(2)) * 60 + float(found.group(3))
    for line in text.splitlines():
        match = STREAM.match(line)
        if not match:
            continue
        index, language, kind, codec, rest = match.groups()
        stream = {'index': int(index), 'kind': kind.lower(), 'codec': codec.lower(), 'language': (language or '').lower()}
        if kind == 'Video':
            size = re.search(r'\b(\d{2,5})x(\d{2,5})\b', rest)
            if size:
                stream['width'], stream['height'] = int(size.group(1)), int(size.group(2))
            pix = re.search(r'\b(yuv|rgb|gray|nv)[a-z0-9]*', rest)
            depth = re.search(r'(\d+)(?:le|be)\b', pix.group(0)) if pix else None
            stream['bit_depth'] = int(depth.group(1)) if depth and pix.group(0).startswith(('yuv', 'gray')) else 8
            stream['hdr'] = any(t in rest for t in HDR_TRANSFERS)
        out['streams'].append(stream)
    return out


def probe_dict(info):
    """What the preparation queue reads from the converter's probe."""
    video = next((s for s in info['streams'] if s['kind'] == 'video' and s['codec'] not in ('mjpeg', 'png', 'bmp')), None)
    if not video:
        return {'ready': False, 'copy_video': False, 'codec': '', 'width': 0, 'height': 0, 'hdr': False, 'bit_depth': 8, 'duration': info['duration'],
                'audio_work_bytes': 0, 'pgs_subtitles': 0}
    audio_work = any(s['kind'] == 'audio' and s['codec'] not in MP4_AUDIO for s in info['streams'])
    return {'ready': True, 'copy_video': video['codec'] in COPY_VIDEO, 'codec': video['codec'], 'width': video.get('width', 0), 'height': video.get('height', 0),
            'hdr': bool(video.get('hdr')), 'bit_depth': video.get('bit_depth', 8), 'duration': info['duration'],
            'audio_work_bytes': 1 if audio_work else 0,
            'pgs_subtitles': sum(1 for s in info['streams'] if s['kind'] == 'subtitle' and s['codec'] in PICTURE_SUBTITLES)}


def build_command(exe, source, output, info, audio_languages='', subtitle_languages=''):
    """The ffmpeg arguments that write `output`: one video (copied), the audio and text subtitles that fit an MP4."""
    video = next((s for s in info['streams'] if s['kind'] == 'video' and s['codec'] not in ('mjpeg', 'png', 'bmp')), None)
    if not video:
        raise RuntimeError('No video stream; original retained')
    command = [exe, '-hide_banner', '-nostdin', '-v', 'error', '-y', '-i', source, '-map', '0:%d' % video['index'], '-c:v', 'copy']
    if video['codec'] == 'hevc':
        command += ['-tag:v', 'hvc1']
    wanted_audio = [t for t in audio_languages.replace(';', ',').split(',') if t.strip()]
    audio = [s for s in info['streams'] if s['kind'] == 'audio']
    if wanted_audio and audio:
        keep = [audio[0]] + [s for s in audio[1:] if s['language'] in [w.strip().lower() for w in wanted_audio] or not s['language']]
    else:
        keep = audio
    for number, stream in enumerate(keep):
        command += ['-map', '0:%d' % stream['index']]
        if stream['codec'] in MP4_AUDIO:
            command += ['-c:a:%d' % number, 'copy']
        else:
            command += ['-c:a:%d' % number, 'aac', '-b:a:%d' % number, '640k']
    wanted_subs = [t.strip().lower() for t in subtitle_languages.replace(';', ',').split(',') if t.strip()]
    count = 0
    for stream in info['streams']:
        if stream['kind'] != 'subtitle' or stream['codec'] not in TEXT_SUBTITLES:
            continue
        if wanted_subs and stream['language'] and stream['language'] not in wanted_subs:
            continue
        command += ['-map', '0:%d' % stream['index'], '-c:s:%d' % count, 'mov_text']
        count += 1
    return command + ['-map_metadata', '0', '-movflags', '+faststart', '-f', 'mp4', '-progress', 'pipe:1', '-stats_period', '1', output]


class FfmpegNative:
    """Drop-in for prepare_downloads.Native on Windows."""
    outputs = True            # the queue hands finished output to a sink (the Drive staging file)
    resumes = False           # an ffmpeg run starts again after Kodi closes
    streams = True            # reads an http://127.0.0.1 source (a Drive file is never downloaded first)
    hdr = True
    tells_background = False
    filters_subtitles = filters_audio = True
    keeps_image_subs = keeps_dvd_subs = False
    upscales = False
    reads_device = False

    def __init__(self, exe, temp=None, run=subprocess.Popen, clock=time.monotonic):
        if not exe or not os.path.isfile(exe):
            raise RuntimeError('The converter (ffmpeg) is missing from this install')
        self.exe, self.run, self.clock = exe, run, clock
        self.temp = temp or os.path.join(tempfile.gettempdir(), 'kodi-reimagined-prepare')
        self.keep_going = lambda: True
        self.audio_languages = self.subtitle_languages = ''

    # --- settings the queue sets ---
    def set_subtitle_languages(self, codes):
        self.subtitle_languages = str(codes or '')

    def set_audio_languages(self, codes):
        self.audio_languages = str(codes or '')

    def upscale_support(self, width, height, label, engine=0):
        return {'engine': 'none', 'model': 'none', 'why': 'No AI upscaler on Windows'}

    def upscale_model(self, *args, **kwargs):
        return -1

    def device_state(self):
        return {'battery': -1, 'charging': -1, 'thermal': 'unknown', 'thermal_id': -1, 'low_power': 0}

    # --- reading ---
    def _capture(self, args, seconds):
        process = self.run([self.exe, '-hide_banner', '-nostdin'] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, creationflags=NO_WINDOW)
        timer = threading.Timer(seconds, process.kill)
        timer.start()
        try:
            data = process.communicate()[0]
        finally:
            timer.cancel()
        return process.returncode, data.decode('utf-8', 'replace'), seconds

    def _info(self, path):
        code, text, _ = self._capture(['-i', str(path)], PROBE_SECONDS)
        info = parse_info(text)
        if not info['streams']:
            raise RuntimeError('Drive video could not be inspected; will retry')
        return info

    def probe(self, path):
        from_queue = getattr(self, 'keep_going', None)
        if from_queue is not None and not from_queue():
            raise _stop('Inspection cancelled')
        return probe_dict(self._info(path))

    # --- writing ---
    def convert_to(self, source, sink, keep_going, progress, paused=None, waiting=None, resume=None, upscale=None):
        if resume:
            raise _resume_failed('This converter cannot carry on a conversion')
        if upscale:
            raise RuntimeError('This build has no AI upscaler')
        os.makedirs(self.temp, exist_ok=True)
        handle, output = tempfile.mkstemp(suffix='.mp4', dir=self.temp)
        os.close(handle)
        try:
            self._make(source, output, keep_going, progress)
            self._hand_over(output, sink, keep_going, progress)
        finally:
            try:
                os.remove(output)
            except OSError:
                pass

    def convert(self, source, output, keep_going, progress):
        self._make(source, str(output), keep_going, lambda stage, n, t: progress(stage, n, t))

    def _make(self, source, output, keep_going, progress):
        info = self._info(source)
        total = info['duration'] or 0
        command = build_command(self.exe, str(source), output, info, self.audio_languages, self.subtitle_languages)
        process = self.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NO_WINDOW)
        errors = []
        reader = threading.Thread(target=lambda: errors.append(process.stderr.read().decode('utf-8', 'replace')), daemon=True)
        reader.start()
        try:
            for raw in iter(process.stdout.readline, b''):
                line = raw.decode('utf-8', 'replace').strip()
                if not keep_going():
                    process.kill()
                    process.wait()
                    raise _stop('Preparation paused')
                if line.startswith('out_time_us=') and total:
                    try:
                        progress(0, min(total, int(line.split('=')[1]) / 1e6), total)
                    except ValueError:
                        pass
            process.wait()
        except BaseException:
            if process.poll() is None:
                process.kill()
            raise
        finally:
            for pipe in (process.stdout, process.stderr):
                try:
                    pipe.close()
                except Exception:
                    pass
        if not keep_going():
            raise _stop('Preparation paused')
        if process.returncode:
            reader.join(2)
            text = ' '.join(errors).strip()[-200:] if errors else ''
            raise RuntimeError('Preparation failed; original retained' + (' (%s)' % text if text else ''))
        progress(2, 1, 1)

    def _hand_over(self, output, sink, keep_going, progress):
        size = os.path.getsize(output)
        with open(output, 'rb') as f:
            sent = 0
            while True:
                data = f.read(CHUNK)
                if not data:
                    break
                if not keep_going():
                    raise _stop('Preparation paused')
                sink.write(0, '', data)
                sent += len(data)
                progress(2, sent, size)
        progress(3, 1, 1)

    # --- checking the result ---
    def verify(self, source, output):
        """The finished file: same length as the source, and a seek to the middle and to near the end reads cleanly (over HTTP for a Drive file)."""
        before, after = self._info(source), self._info(output)
        if abs(before['duration'] - after['duration']) > 2:
            raise RuntimeError('Prepared Drive file validation failed: the length differs')
        length = after['duration']
        for at in (length / 2, max(0.0, length - 30)):
            code, text, _ = self._capture(['-v', 'error', '-ss', '%.1f' % at, '-i', str(output), '-t', '2', '-map', '0:v:0', '-f', 'null', '-'], 300)
            if code or text.strip():
                raise RuntimeError('Prepared Drive file validation failed: reading at %d s: %s' % (at, text.strip()[:120]))


def _stop(text):
    import driveupload
    return driveupload.Stop(text)


def _resume_failed(text):
    import prepare_downloads
    return prepare_downloads.ResumeFailed(text)


class Absent:
    """Stands in while ffmpeg.exe is not there: Drive can be listed for the Library, nothing can be converted."""
    missing = True
    streams = hdr = outputs = keeps_image_subs = keeps_dvd_subs = False

    def set_audio_languages(self, codes):
        pass

    def set_subtitle_languages(self, codes):
        pass


def load(translate=None, temp=None, listing=False):
    """The converter for this install, or raises RuntimeError when ffmpeg is not packed; with listing, an Absent one instead."""
    exe = find(translate)
    if not exe and listing:
        return Absent()
    return FfmpegNative(exe, temp=temp)
