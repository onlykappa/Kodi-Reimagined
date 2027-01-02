"""Play on TV for a live game whose HLS link carries web headers ("address|Referer=...&User-Agent=...", the form Kodi takes).

A TV cannot send those headers, so it was handed the link as it was and sat in "loading" until stopped. The app's own HLS proxy (sports_hls_proxy) adds the
headers and rewrites the playlist; here it listens on the home network so the TV can read it. Never logs the address or the headers."""
import threading
import time
from urllib.parse import unquote

FILES = ('.mp4', '.mkv', '.avi', '.mov', '.m4v', '.webm', '.ts')


def split(path):
    """-> (address, headers) from Kodi's 'address|Key=Value&Key2=Value2' form (values are URL-encoded); headers is {} without a pipe."""
    path = str(path or '')
    address, bar, rest = path.partition('|')
    headers = {}
    if bar:
        for part in rest.split('&'):
            key, eq, value = part.partition('=')
            if eq and key.strip():
                headers[unquote(key.strip())] = unquote(value)
    return address, headers


def guarded(path):
    """True for a web address with headers: what the TV cannot read as it is."""
    address, headers = split(path)
    return bool(headers) and not address.partition('?')[0].lower().endswith(FILES)    # a live game's playlist often has no .m3u8 in its address; the bridge checks the answer is HLS


def describe(text):
    """What a playlist says about itself, in words that carry no address (PC 2026-12-16: a live channel reached the TV as 52 s of video; was the playlist live at all?).
    -> 'master, 3 variants' or 'media, live, 6 pieces of about 6 s' / 'media, ENDS (not live), type VOD, 9 pieces of about 6 s'."""
    text = str(text or '')
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if not lines or not lines[0].startswith('#EXTM3U'):
        return 'not a playlist'
    if any(line.startswith('#EXT-X-STREAM-INF') for line in lines):
        return 'master, %d variants' % sum(1 for line in lines if line.startswith('#EXT-X-STREAM-INF'))
    spans = []
    for line in lines:
        if line.startswith('#EXTINF:'):
            try:
                spans.append(float(line[8:].split(',')[0]))
            except ValueError:
                pass
    ends = '#EXT-X-ENDLIST' in text
    kind = ''
    for line in lines:
        if line.startswith('#EXT-X-PLAYLIST-TYPE:'):
            kind = line.split(':', 1)[1].strip()
    average = (sum(spans) / len(spans)) if spans else 0
    return 'media, %s%s, %d pieces of about %.0f s (%.0f s in all)' % ('ENDS (not live)' if ends else 'live', (', type ' + kind) if kind else '', len(spans), average, sum(spans))


def newest(text):
    """The number of the newest piece a media playlist lists, or None: a live playlist whose number stands still has stopped growing."""
    first, pieces = 0, 0
    for line in str(text or '').splitlines():
        if line.startswith('#EXT-X-STREAM-INF'):
            return None
        if line.startswith('#EXT-X-MEDIA-SEQUENCE:'):
            try:
                first = int(line.split(':', 1)[1])
            except ValueError:
                return None
        pieces += line.startswith('#EXTINF')
    return first + pieces - 1 if pieces else None


class Watch(object):
    """What the TV asked of the bridge and what the game's source answered, so the log of a send that ends by itself says which side stopped (sports game on the TV, ended after about a minute).
    Counts, codes and seconds only: never an address. One line when a playlist changes its kind or the source refuses, one every EVERY s, one at the end."""
    EVERY = 30

    def __init__(self, log, clock=time.monotonic):
        self.log, self.clock, self.lock = log, clock, threading.Lock()
        self.count = {'playlist': 0, 'piece': 0}
        self.last = {'playlist': None, 'piece': None}
        self.refused, self.codes, self.tops, self.grew, self.kind, self.said = 0, set(), {}, None, '', clock()

    def __call__(self, kind, code, text='', path=''):
        lines = []
        with self.lock:
            now = self.clock()
            self.count[kind] += 1
            self.last[kind] = now
            if code not in (200, 206):
                self.refused += 1
                if (kind, code) not in self.codes:      # said once; the count goes on
                    self.codes.add((kind, code))
                    lines.append('live bridge: the source %s for a %s' % ('answered %d' % code if code else 'did not answer', kind))
            if text:
                top = newest(text)
                if top is not None and top != self.tops.get(path):      # sound and picture have a playlist each
                    self.tops[path], self.grew = top, now
                said = describe(text)
                kinds = said.split(',')[:2] if said.startswith('media') else [said]
                if kinds != self.kind:
                    self.kind = kinds
                    lines.append("live bridge: the source's playlist: " + said)
            if now - self.said >= self.EVERY:
                self.said = now
                lines.append(self._line(now))
        for line in lines:
            self.log(line)

    def _line(self, now):
        ago = lambda t: 'never' if t is None else '%.0f s ago' % (now - t)
        return 'live bridge: asked for %d playlists (last %s) and %d pieces (last %s), %d not answered well by the source, newest piece in the playlist came %s' % (
            self.count['playlist'], ago(self.last['playlist']), self.count['piece'], ago(self.last['piece']), self.refused, ago(self.grew))

    def end(self):
        with self.lock:
            line = self._line(self.clock())
        self.log(line)


class Bridge(object):
    """One bridge per play: start() returns the address for the TV (or None), stop() ends it."""

    def __init__(self, path, log=None, address=None, session=None, since=None):
        self.path, self.log, self.address, self.session = path, log or (lambda text: None), address, session
        self.since = since or time.monotonic
        self.proxy, self.watch = None, Watch(self.log)

    def start(self):
        import hls_bridge
        import sports_hls_proxy
        if self.address is None:
            from airplay_spike import local_address
            self.address = local_address()
        address, headers = split(self.path)
        try:
            self.proxy = sports_hls_proxy.Proxy(address, headers, session=self.session or hls_bridge.Session(), lan=self.address, seen=self.watch)
        except Exception as error:
            self.log('live bridge: the stream was not readable (%s)' % type(error).__name__)
            return None
        self.log('timeline +%.1f s: live bridge up, %d header(s) added for the TV' % (self.since(), len(headers)))
        return self.proxy.url

    def stop(self):
        proxy, self.proxy = self.proxy, None
        if proxy is not None:
            self.watch.end()
            try:
                proxy.close()
            except Exception:
                pass
