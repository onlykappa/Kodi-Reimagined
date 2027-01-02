"""The emulator round's last step: does Stop freeze Kodi on Android while a film's server is slow, as it did on Windows (Laptop tester, 2026-12-30: more than 6 minutes)?

Kodi 21.3, CurlFile.cpp (CReadState::Seek): after a jump to a place less than 32 KB beyond what the open connection has given, Kodi waits for those bytes and never asks whether the
film was stopped. The server here gives them at 50 bytes a second. Server and order of the steps: Windows coder 1, 2026-12-31. If that place is missed, a second server says nothing
at all after a jump. Without proof that Kodi waits at the slow place the answer is "not shown", never "no freeze". What is found is a result and no fault of the round."""
import http.server
import re
import select
import socket
import struct
import threading
import time

LIMIT = 60            # seconds a freeze may cost; then Kodi is ended
BEFORE = 12000        # bytes before the picture where the server gets slow: less than the 32 KB Kodi waits for
FROM = 15             # the jump goes to the first full picture after this second
WAITS = {'drips': 8, 'silent': 3, 'dying': 3}      # between the jump and Stop. Kodi first waits up to 5 s for its own buffer, then goes to the server; from a silent one the app's Kodi parts after 8 s (curllowspeedtime)
HOST = '10.0.2.2'     # this computer as the emulator sees it. Not 127.0.0.1: the app passes over films from the device itself
WAYS = (('the Back button', "the app's way, and Kodi's own Stop"), ('a stop by our script', 'the 45-second rule'))


def boxes(data, start=0, end=None):
    end = len(data) if end is None else end
    while start + 8 <= end:
        size, kind = struct.unpack('>I4s', data[start:start + 8])
        head = 8
        if size == 1:
            size, head = struct.unpack('>Q', data[start + 8:start + 16])[0], 16
        size = size or end - start
        if size < head:
            return
        yield kind.decode('latin-1'), start + head, start + size
        start += size


def key_picture(path, after=FROM):
    """(second, byte) of the first full picture of an mp4 after that second: a jump lands there."""
    with open(path, 'rb') as film:
        while True:
            head = film.read(8)
            if len(head) < 8:
                raise ValueError('no index in ' + str(path))
            size, kind = struct.unpack('>I4s', head)
            if size == 1:
                size = struct.unpack('>Q', film.read(8))[0] - 8
            if kind == b'moov':
                data = film.read(size - 8)
                break
            film.seek(size - 8, 1)

    def inside(names, start=0, end=None):
        for name in names:
            start, end = next((a, b) for kind, a, b in boxes(data, start, end) if kind == name)
        return start, end
    for kind, start, end in boxes(data):
        if kind != 'trak' or data[inside(['mdia', 'hdlr'], start, end)[0] + 8:][:4] != b'vide':
            continue
        numbers = lambda name, form='I', skip=8: struct.unpack('>%d%s' % ((table[name][1] - table[name][0] - skip) // struct.calcsize(form), form), data[table[name][0] + skip:table[name][1]])
        a, _ = inside(['mdia', 'mdhd'], start, end)
        scale = struct.unpack('>I', data[a + (20 if data[a] else 12):][:4])[0]
        table = {name: (x, y) for name, x, y in boxes(data, *inside(['mdia', 'minf', 'stbl'], start, end))}
        same = struct.unpack('>I', data[table['stsz'][0] + 4:][:4])[0]
        sizes = numbers('stsz', skip=12)
        runs = numbers('stts')
        times, at = [], 0
        for count, step in zip(runs[::2], runs[1::2]):
            for _ in range(count):
                times.append(at)
                at += step
        number = next(n for n in numbers('stss') if times[n - 1] >= after * scale) - 1
        chunks = numbers('stco') if 'stco' in table else numbers('co64', 'Q')
        parts, first = numbers('stsc'), 0
        for chunk, offset in enumerate(chunks, 1):
            held = next(parts[i + 1] for i in reversed(range(0, len(parts), 3)) if parts[i] <= chunk)
            if number < first + held:
                return times[number] / scale, offset + (same * (number - first) if same else sum(sizes[first:number]))
            first += held
    raise ValueError('no such picture in ' + str(path))


class Film(http.server.BaseHTTPRequestHandler):
    """/dying.mp4: as silent.mp4, but it goes on with 50 bytes a second, on that connection and on every one that begins there. /fast.mp4, /drips.mp4 (50 bytes a second from shortly before the picture on) and /silent.mp4 (nothing more from 45 % on, nor for a read that begins there)."""
    protocol_version = 'HTTP/1.1'
    path_on_disk, picture, notes, over = None, 0, [], False

    def log_message(self, *_):
        pass

    def gone(self):
        """The player has closed this connection."""
        try:
            return bool(select.select([self.connection], [], [], 0)[0]) and not self.connection.recv(1, socket.MSG_PEEK)
        except OSError:
            return True

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        kind, size, notes = re.sub(r'\W.*', '', self.path[1:]), self.path_on_disk.stat().st_size, self.notes
        wanted = re.match(r'bytes=(\d+)-(\d*)', self.headers.get('Range') or '')
        at, end = (int(wanted[1]), int(wanted[2]) + 1 if wanted[2] else size) if wanted else (0, size)
        edge = {'drips': self.picture - BEFORE, 'silent': int(size * .45), 'dying': int(size * .45)}.get(kind, size)
        if kind == 'drips' and at > edge:
            edge = size            # or the reads for the film's own index would drip too
        note = lambda what: notes.append({'at': time.monotonic(), 'what': what, 'link': link, 'byte': at})
        link = self.client_address[1]      # Kodi opens a film twice from byte 0 and closes one of them again
        self.close_connection = True
        if self.command == 'GET':
            note('asked')
        try:
            self.send_response(206 if wanted else 200)
            for name, value in (('Content-Type', 'video/mp4'), ('Accept-Ranges', 'bytes'), ('Content-Length', end - at), *([('Content-Range', 'bytes %d-%d/%d' % (at, end - 1, size))] if wanted else [])):
                self.send_header(name, str(value))
            self.end_headers()
            if self.command == 'HEAD':
                return
            with open(self.path_on_disk, 'rb') as film:
                film.seek(at)
                while at < min(edge, end):
                    part = film.read(min(1 << 16, edge - at, end - at))
                    self.wfile.write(part)
                    at += len(part)
                if at >= end:
                    return
                note('slow')
                while not Film.over and at < end:
                    if self.gone():
                        return note('gone')
                    if kind in ('drips', 'dying'):
                        part = film.read(25)
                        self.wfile.write(part)
                        at += len(part)
                    time.sleep(.5)
        except OSError:
            note('gone')


def server(path):
    second, Film.picture = key_picture(path)
    Film.path_on_disk, Film.over = path, False
    made = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Film)
    made.daemon_threads = True
    made.handle_error = lambda *_: None
    threading.Thread(target=made.serve_forever, daemon=True).start()
    return made, second


def missed(kind, notes, jumped):
    """Why this try shows nothing, from the server's own list; '' when Kodi waits at the slow place."""
    slow = [n for n in notes if n['what'] == 'slow']
    asked = [n['byte'] for n in notes if n['what'] == 'asked' and n['at'] >= jumped]
    gone = {n['link'] for n in notes if n['what'] == 'gone'}
    if kind == 'drips':
        held = [n for n in slow if n['at'] <= jumped]
        if not held:
            return 'the server was not slow yet at the jump'
        if asked:
            return 'after the jump Kodi asked anew, from byte %d' % asked[0]
        return '' if any(n['link'] not in gone for n in held) else 'Kodi had closed the slow connection before Stop'
    if not any(n['at'] >= jumped and n['link'] not in gone for n in slow):
        return 'after the jump Kodi did not wait for the %s server' % kind
    return ''


def longest_silence(text, now):
    """Seconds our Python said nothing after the stop was asked for. text: '<clock> beat' or '<clock> stop' lines."""
    rows = [line.split() for line in text.splitlines() if len(line.split()) == 2]
    stop = next((float(at) for at, what in rows if what == 'stop'), None)
    if stop is None:
        return None
    beats = [stop] + [float(at) for at, what in rows if what == 'beat' and float(at) >= stop] + [now]
    return round(max(b - a for a, b in zip(beats, beats[1:])), 1)


def script_times(text, pressed, now):
    """The script's own lines (probe.py, stopfilm) as seconds, on the clock of the device: what came before the stop is no part of a freeze.
    -> begins (asked for until it ran), imports, first (p2p_leave.first), stop (Player.stop() itself; None: not back yet), open (how long it had not come back)"""
    at = {}
    for line in text.splitlines():
        if len(line.split(' ', 1)) == 2:
            when, what = line.split(' ', 1)
            at.setdefault('way' if '(' in what else what, float(when))
    gap = lambda a, b: round(at[b] - at[a], 1) if a in at and b in at else None
    out = {'begins': round(at['stop'] - pressed, 1) if 'stop' in at else None, 'imports': gap('stop', 'imported'), 'first': gap('imported', 'way'), 'stop': gap('way', 'done')}
    if 'way' in at and 'done' not in at:
        out['open'] = round(now - at['way'], 1)
    return out


class Tries:
    """kodi: what differs between the emulator and a test here: rpc, builtins, seconds_in, video, alive, fresh(), press(way), beat(name), python(name) -> seconds, ran(way) -> what stopped the film, now() -> its clock, stop_said() -> the stop script's lines, keep(name)."""
    def __init__(self, kodi, address, second, limit=LIMIT, sleep=time.sleep, clock=time.monotonic):
        self.kodi, self.address, self.second, self.limit, self.sleep, self.clock = kodi, address, second, limit, sleep, clock

    def until(self, ready, seconds):
        end = self.clock() + seconds
        while self.clock() < end:
            try:
                if ready():
                    return True
            except (OSError, RuntimeError, KeyError, TypeError):
                pass
            self.sleep(.2)
        return False

    def answers(self):
        """Kodi's main thread: a label is read there, while its JSON-RPC alone would answer all the time."""
        try:
            self.kodi.rpc('XBMC.GetInfoLabels', {'labels': ['System.CurrentWindow']})
            return True
        except (OSError, RuntimeError):
            return False

    def stopped(self, way):
        """-> {'back_after': seconds or None, 'without_an_answer': the longest wait}"""
        began = good = self.clock()
        longest, back = 0, None
        self.kodi.press(way)
        while self.clock() - began < self.limit:
            if self.answers():
                longest, good = max(longest, self.clock() - good), self.clock()
                if self.kodi.video() is None:
                    back = round(self.clock() - began, 1)
                    break
            elif not self.kodi.alive():
                return {'back_after': None, 'died_after': round(self.clock() - began, 1)}
            self.sleep(.1)
        return {'back_after': back, 'without_an_answer': round(max(longest, self.clock() - good), 1)}

    def taken(self, most=10):
        """Waits until Kodi has read what the server sent: a jump before that asks the server anew (trial in Kodi for Windows, 2026-12-31). -> per cent of the film it holds"""
        percent = lambda: self.kodi.rpc('Player.GetProperties', {'playerid': self.kodi.video(), 'properties': ['cachepercentage']})['cachepercentage']
        end, last, same = self.clock() + most, percent(), 0
        while same < 4 and self.clock() < end:
            self.sleep(.4)
            now = percent()
            same, last = same + 1 if abs(now - last) < .1 else 0, now
        return round(last, 1)

    def one(self, way, kind):
        """One film, one stop. 'fast' is the comparison: how long a stop takes on this machine anyway."""
        name = '%s-%s' % (kind, re.sub(r'\W+', '-', way))
        notes = Film.notes = []
        out = {'server': {'fast': 'fast', 'drips': '50 bytes a second', 'silent': 'says nothing', 'dying': '50 bytes a second from 45 % on, on every connection'}[kind]}
        self.kodi.builtins('PlayMedia(%s/%s.mp4)' % (self.address, kind))
        if not self.until(lambda: self.kodi.seconds_in(self.kodi.video()) > 1, 60):
            return dict(out, says='not shown: the film did not start')
        self.kodi.builtins('Dialog.Close(all,true)', 'ActivateWindow(fullscreenvideo)')
        self.kodi.beat(name)
        if kind == 'fast':
            self.sleep(3)
        else:
            if not self.until(lambda: any(n['what'] == 'slow' for n in notes), 20):
                return self.leave(out, 'the server never came to its slow place')
            out['read'] = self.taken()
            at = self.kodi.seconds_in(self.kodi.video())
            to = self.second + .3 if kind == 'drips' else 60
            if at > to - 2:
                return self.leave(out, 'the film was at %d s before the jump' % at)
            jumped = self.clock()
            out['jump_from'] = round(at, 1)
            self.kodi.rpc('Player.Seek', {'playerid': self.kodi.video(), 'value': {'time': {'hours': 0, 'minutes': int(to // 60), 'seconds': int(to % 60), 'milliseconds': int(to % 1 * 1000)}}})
            self.sleep(WAITS[kind])
            if kind == 'dying':      # Kodi may first wait for its own buffer (run 53086982317: asked 2 s after the look)
                self.until(lambda: not missed(kind, notes, jumped), 20)
            why = missed(kind, notes, jumped)
            if not why:
                first = self.kodi.seconds_in(self.kodi.video())
                self.sleep(1)
                why = 'the film played on after the jump' if abs(self.kodi.seconds_in(self.kodi.video()) - first) > .5 else missed(kind, notes, jumped)
            if why:
                return self.leave(out, why)
        began, pressed = self.clock(), self.kodi.now()
        out.update(self.stopped(way))
        out['python_silent'], out['ran'] = self.kodi.python(name), self.kodi.ran(way)
        by_script, before = 'script' in way, ''
        if by_script:
            out['script'] = times = script_times(self.kodi.stop_said(), pressed, self.kodi.now())
            parts = [times[part] for part in ('begins', 'imports', 'first')]
            before = ', %.1f s of it before Player.stop() was called' % sum(parts) if None not in parts else ', the script never said that it called Player.stop()'
        self.kodi.keep(name)
        out['server_saw'] = self.saw(notes, began)
        if 'died_after' in out:
            out['says'] = 'Kodi died %s s after Stop' % out['died_after']
        elif out['back_after'] is None:
            frozen = out['without_an_answer'] > self.limit / 2
            if by_script and 'never' in before:
                return self.leave(out, 'the script did not reach its stop in %d s' % self.limit)
            out['says'] = 'froze longer than the limit, %d s' % self.limit + before if frozen else 'the film was still open after %d s, but Kodi answered' % self.limit
        else:
            out['says'] = 'closed after %.1f s, longest without an answer %.1f s' % (out['back_after'], out['without_an_answer']) + before
        return out

    def leave(self, out, why):
        return dict(out, says='not shown: ' + why, server_saw=self.saw(Film.notes, None))

    @staticmethod
    def saw(notes, began):
        """The server's own list, in seconds from the first request, with Stop in its place."""
        first = notes[0]['at'] if notes else 0
        rows = [(n['at'], '%s at byte %d (%d)' % (n['what'], n['byte'], n['link'])) for n in notes] + ([(began, 'Stop')] if began else [])
        return ['%.1f %s' % (at - first, what) for at, what in sorted(rows)]

    def ready(self):
        """Kodi as it is when the next film may begin; a new one after a freeze or a film that does not end."""
        if self.kodi.alive() and self.answers():
            if self.kodi.video() is None:
                return
            self.kodi.rpc('Player.Stop', {'playerid': self.kodi.video()})
            if self.until(lambda: self.answers() and self.kodi.video() is None, 12):
                return
        self.kodi.fresh()

    def all(self, result, kinds=('fast', 'drips', 'silent')):
        """Fills result as it goes: a try that fails leaves the others what they are."""
        for way, what in WAYS:
            told = result[way] = {'what': what}
            for kind in kinds:
                if kind == 'silent' and 'drips' in told and not told['drips']['says'].startswith('not shown'):
                    break            # the second server only where the first showed nothing
                try:
                    self.ready()
                    told[kind] = self.one(way, kind)
                except Exception as error:      # noqa: BLE001 - said, and on to the next
                    told[kind] = {'says': 'not shown: %s: %s' % (type(error).__name__, error)}
        return result
