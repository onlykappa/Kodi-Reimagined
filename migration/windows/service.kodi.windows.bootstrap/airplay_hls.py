"""Play on TV for a live game whose HLS link carries web headers ("address|Referer=...&User-Agent=...", the form Kodi takes).

A TV cannot send those headers, so it was handed the link as it was and sat in "loading" until stopped. The app's own HLS proxy (sports_hls_proxy) adds the
headers and rewrites the playlist; here it listens on the home network so the TV can read it. Never logs the address or the headers."""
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


class Bridge(object):
    """One bridge per play: start() returns the address for the TV (or None), stop() ends it."""

    def __init__(self, path, log=None, address=None, session=None, since=None):
        self.path, self.log, self.address, self.session = path, log or (lambda text: None), address, session
        self.since = since or time.monotonic
        self.proxy = None

    def start(self):
        import hls_bridge
        import sports_hls_proxy
        if self.address is None:
            from airplay_spike import local_address
            self.address = local_address()
        address, headers = split(self.path)
        try:
            self.proxy = sports_hls_proxy.Proxy(address, headers, session=self.session or hls_bridge.Session(), lan=self.address)
        except Exception as error:
            self.log('live bridge: the stream was not readable (%s)' % type(error).__name__)
            return None
        self.log('timeline +%.1f s: live bridge up, %d header(s) added for the TV' % (self.since(), len(headers)))
        return self.proxy.url

    def stop(self):
        proxy, self.proxy = self.proxy, None
        if proxy is not None:
            try:
                proxy.close()
            except Exception:
                pass
