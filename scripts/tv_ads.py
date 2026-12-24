"""Does a live channel go on through an advert? Test channels made here (no one else's video), played in a running Kodi: the show is 10 s, then an advert comes
whose tracks have other numbers, as in free live channels (docs/TV-ROADMAP.md, Risks).

  tv_ads.py clips FOLDER                 make the test channels (needs ffmpeg)
  tv_ads.py watch FOLDER [name ...]      play them in the Kodi of tv_walk.py's desktop rig; the emulator run does the same (tv_rig.py)

A channel passes when both its clock and its picture move 4, 9 and 14 s into the advert.
"""
import functools
import http.server
from pathlib import Path
import subprocess
import sys
import threading
import time
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tv_walk as walk

PORT = 8099
SHOW = 10
# playlist: (the show's pieces, the advert's pieces). channel: picture and sound together; two: apart, as most free channels; notes: the advert also has a data track.
LISTS = {'channel': ('show', 'ad'), 'picture': ('picture', 'ad'), 'sound': ('sound', 'ad'), 'picture2': ('picture', 'notes'), 'sound2': ('sound', 'tone')}
APART = {'two': '', 'notes': '2'}
CHANNELS = ('channel', 'two', 'notes')


def part(folder, name, seconds, look, tone, offset, first, table, tracks=()):
    """One run of 2-second pieces whose tracks are numbered from `first`."""
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'testsrc2=size=1280x720:rate=30:duration=%d,%s' % (seconds, look),
                    '-f', 'lavfi', '-i', 'sine=frequency=%d:duration=%d' % (tone, seconds), *tracks, '-c:v', 'libx264', '-preset', 'veryfast', '-pix_fmt', 'yuv420p',
                    '-g', '60', '-keyint_min', '60', '-sc_threshold', '0', '-c:a', 'aac', '-ar', '48000', '-ac', '2', '-output_ts_offset', str(offset),
                    '-f', 'segment', '-segment_time', '2', '-segment_format', 'mpegts',
                    '-segment_format_options', 'mpegts_start_pid=%d:mpegts_pmt_start_pid=%d' % (first, table), name + '%02d.ts'], cwd=folder, check=True)


def clips(folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'note.bin').write_bytes(b'x' * 60)
    show, advert = ('null', 440, 100, 256, 4096), ('negate', 880, 5000, 512, 4200)
    part(folder, 'show', SHOW, *show)
    part(folder, 'ad', 40, *advert)
    part(folder, 'picture', SHOW, *show, tracks=('-map', '0:v'))
    part(folder, 'sound', SHOW, *show, tracks=('-map', '1:a'))
    part(folder, 'notes', 40, *advert, tracks=('-f', 'data', '-i', 'note.bin', '-map', '0:v', '-map', '2', '-c:d', 'copy'))
    part(folder, 'tone', 40, 'null', 880, 5000, 256, 4096, tracks=('-map', '1:a'))
    for name, runs in LISTS.items():
        lines = ['#EXTM3U', '#EXT-X-VERSION:3', '#EXT-X-TARGETDURATION:3', '#EXT-X-MEDIA-SEQUENCE:0']
        for number, run in enumerate(runs):
            if number:
                lines.append('#EXT-X-DISCONTINUITY')
            for path in sorted(folder.glob(run + '[0-9]*.ts')):
                lines += ['#EXTINF:2.0,', path.name]
        (folder / (name + '.m3u8')).write_text('\n'.join(lines + ['#EXT-X-ENDLIST', '']))
    for name, end in APART.items():
        (folder / (name + '.m3u8')).write_text('#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="sound",NAME="Sound",DEFAULT=YES,URI="sound%s.m3u8"\n'
                                               '#EXT-X-STREAM-INF:BANDWIDTH=4000000,AUDIO="sound"\npicture%s.m3u8\n' % (end, end))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except ConnectionError:         # Kodi was stopped half way through a piece
            pass


def serve(folder):
    server = http.server.ThreadingHTTPServer(('127.0.0.1', PORT), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def clock():
    players = [p['playerid'] for p in walk.rpc('Player.GetActivePlayers')]
    if not players:
        return None
    at = walk.rpc('Player.GetProperties', {'playerid': players[0], 'properties': ['time']})['time']
    return at['hours'] * 3600 + at['minutes'] * 60 + at['seconds'] + at['milliseconds'] / 1000


def stop():
    for player in walk.rpc('Player.GetActivePlayers'):
        walk.rpc('Player.Stop', {'playerid': player['playerid']})


def full(seconds=30):
    """The video has the whole screen to itself and its clock runs; how long that took, or None."""
    began = time.monotonic()
    while time.monotonic() - began < seconds:
        if (clock() or 0) > 0:
            if walk.true('Window.IsVisible(fullscreenvideo)'):
                return round(time.monotonic() - began, 1)
            walk.builtins('ActivateWindow(fullscreenvideo)')
        time.sleep(.5)
    return None


def moving(box):
    """(the clock moves, the picture moves), over about a second."""
    at, before = clock(), box.picture()
    time.sleep(1)
    after, now = box.picture(), clock()
    return bool(at and now and now > at), walk.changed(before, after) > 500


def watch(box, name, relay=True, save=None):
    """Play one test channel over its advert. relay=False: Kodi by itself, which is what stops."""
    address = 'http://127.0.0.1:%d/%s.m3u8' % (PORT, name)
    if relay:
        base = walk.labels('Window(home).Property(KodiTV.Steady)').popitem()[1]
        if not base:
            return {'passed': False, 'error': 'the relay is not running'}
        address = '%s/open.m3u8?n=%d&u=%s' % (base, time.time() * 1000, quote(address, safe=''))
    walk.builtins('Dialog.Close(all,true)')
    time.sleep(2)
    walk.rpc('Player.Open', {'item': {'file': address}})
    out = {'opened': full()}
    try:
        if out['opened'] is None:
            return dict(out, passed=False, error='it did not open')
        began = time.monotonic() - (clock() or 0)
        out['show'] = moving(box)
        out['advert'] = []
        for seconds in (4, 9, 14):
            time.sleep(max(0, began + SHOW + seconds - time.monotonic()))
            out['advert'].append(moving(box))
        if save:
            box.picture().save(save)
        out['passed'] = out['show'] == (True, True) and all(both == (True, True) for both in out['advert'])
        return out
    finally:
        stop()
        time.sleep(3)


def channel(box, save=None):
    """A real free channel by remote alone: Live, the third tab, its first channel, and Back. It must lead back to that channel in that tab."""
    walk.builtins('Dialog.Close(all,true)', 'RunScript(service.kodi.ios.bootstrap,live)')
    began = time.monotonic()
    while time.monotonic() - began < 90 and walk.place().window != 'IOSLive.xml':
        time.sleep(1)
    time.sleep(12)              # the first list also fetches the TV guide
    for _ in range(15):         # Live opens where it was left (run 51626697582): up to the tabs first
        if walk.place().control == '9210':
            break
        box.key('Up')
        time.sleep(.7)
    at = int(walk.place().position or 1)
    for key in ['Right' if at < 3 else 'Left'] * abs(3 - at) + ['OK']:
        box.key(key)
        time.sleep(1)
    time.sleep(2)
    box.key('Down')
    time.sleep(1.5)
    chosen = walk.place()
    out = {'chosen': list(chosen), 'passed': False}
    if save:
        box.picture().save(save % 'list')
    box.key('OK')
    out['opened'] = full(60)
    if out['opened'] is None:
        stop()
        return dict(out, error='it did not open')
    time.sleep(4)
    out['plays'] = moving(box)
    if save:
        box.picture().save(save % 'plays')
    box.key('Back')
    began = time.monotonic()
    while time.monotonic() - began < 30 and walk.place() != chosen:
        time.sleep(.5)
    out.update(back=list(walk.place()), back_seconds=round(time.monotonic() - began, 1), stopped=clock() is None)
    if save:
        time.sleep(1)
        box.picture().save(save % 'back')
    out['passed'] = walk.place() == chosen and out['stopped'] and out['plays'][0]
    walk.builtins('Dialog.Close(all,true)')
    return out


def main():
    command, folder, names = sys.argv[1], sys.argv[2], sys.argv[3:]
    if command == 'clips':
        clips(folder)
        return 0
    try:
        serve(folder)
    except OSError:
        print('port %d is taken: using what is served there' % PORT)
    box, passed = walk.Desk(), True
    if names == ['live']:
        print(channel(box))
        return 0
    for name in names or CHANNELS:
        name, direct = name.split('=')[0], name.endswith('=direct')
        said = watch(box, name, not direct)
        passed = passed and said['passed']
        print(name, 'direct' if direct else 'relay', said, flush=True)
    return 0 if passed else 1


if __name__ == '__main__':
    sys.exit(main())
