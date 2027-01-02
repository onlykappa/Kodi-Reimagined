"""The Kodi side of the source checker (sports_source_check.py): real HTTP, and how each kind of source gives up its stream address.

 - Scrapers (JetExtractors), independent and FawaNews sources: their stream address is asked for without playing anything.
 - Crew and Loop sources: only Kodi's player can open them. They are test-played windowed, one at a time; the moment the player has the real stream the address is read:
   an ordinary address: the player is stopped at once and the checker measures it; a local-proxy address: the stream is watched for a few seconds with the same clock check
   a real play uses (sports_stream_health.Watch), which also gives the measured picture size and bitrate. While this runs the Home property KodiIOS.SourceCheck holds the time.
Nothing here is imported unless a game page asks for checks. Never raises into the page: a failure is a result.
"""
import json
import re
import time
import urllib.request
from urllib.parse import parse_qsl

import sports_source_check as sc

FLAG = 'KodiIOS.SourceCheck'
PLAY_WAIT = 9.0        # seconds for Kodi's player to hand over the real stream address
WATCH_LIMIT = 9.0      # seconds a local-proxy stream is watched
ROUTER_TIMEOUT = 22    # seconds the app's own opening code may take for one source (a dead one is given up on sooner by its own checks)
UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)'


def fetch(url, headers, timeout, max_bytes):
    """(status, body, seconds): at most max_bytes of the answer, timed."""
    request = urllib.request.Request(url, headers=dict({'User-Agent': UA}, **(headers or {})))
    began = time.monotonic()
    try:
        import own_tls
        with urllib.request.urlopen(request, timeout=timeout, context=own_tls.context()) as answer:
            body = answer.read(max_bytes)
            return answer.status, body, time.monotonic() - began
    except urllib.error.HTTPError as error:
        return error.code, b'', time.monotonic() - began


def split_address(address):
    """'https://h/x.m3u8|User-Agent=..' -> (address, headers)."""
    address, sep, tail = str(address or '').partition('|')
    return address, (dict(parse_qsl(tail, keep_blank_values=True)) if sep else {})


def is_loopback(address):
    return bool(re.match(r'https?://(127\.0\.0\.1|localhost|\[::1\])[:/]', address or ''))


ROUTE_KINDS = ('TheCrewRoute', 'TheLoopRoute')


def checkable(source):
    """True when a source can be looked at without playing it (a plain stream address); Crew and Loop sources cannot, so the page does not count or test them."""
    try:
        return json.loads(source.get('play') or '{}').get('e') not in ROUTE_KINDS
    except (ValueError, AttributeError):
        return False


class Resolver:
    """resolve(source) for the Checker. `window` is xbmcgui.Window(10000); `player` xbmc.Player()."""
    def __init__(self, xbmc, xbmcgui, log=lambda text: None, clock=time.monotonic, sleep=time.sleep, router=None, play=False):
        self.xbmc, self.xbmcgui, self.log, self.clock, self.sleep, self.router, self.play = xbmc, xbmcgui, log, clock, sleep, router, play
        self.addon = ''
        self.home = xbmcgui.Window(10000)

    def __call__(self, source):
        value = json.loads(source.get('play') or '{}')
        kind = value.get('e')
        self.addon = source.get('addon') or ''
        if kind in ROUTE_KINDS:
            # Crew and Loop sources only open in Kodi's player. The page's own check never plays them (owner, 2026-11-29: it opened pickers and made the app lag); only a tap on
            # Check again, on that source's own sheet, test-plays it (play=True).
            return self.test_play(value, kind) if self.play else None
        import sports_fawa
        import sports_independent
        if kind == sports_fawa.NAME:
            return sports_fawa.resolve(value['l']['address']), {}
        if kind == 'OwnSources':   # own_sources.py (off by default): a plain playlist address with its headers after a pipe
            link = value['l']
            if link.get('embed'):      # the edge grant behind it is single-use and its segments are wrapped: through our own local proxy (own_proxy.py), started on first use
                import own_proxy
                return own_proxy.shared().open(link['embed'], link.get('embed_referer') or ''), {}
            return split_address(link['address'])
        if kind == sports_independent.NAME:
            return sports_independent.resolve(value['l']['address'], note=self.log)
        return self.scraper(value)

    def scraper(self, value):
        import sports_jet
        module, reason = sports_jet.import_jet()
        if module is None:
            return None
        from jetextractors.models import JetLink
        extractor = module.get_extractor(value['e'])
        if extractor is None:
            return None
        link = JetLink.from_dict(value['l'])
        for final in sports_jet.candidates(module, extractor, link):
            if getattr(final, 'resolveurl', False):
                return None   # needs ResolveURL, which only plays
            address, headers = split_address(final.address)
            headers.update(final.headers or {})
            if address.startswith('http'):
                return address, headers
        return None

    def busy(self):
        return bool(self.xbmc.Player().isPlaying())

    def test_play(self, value, kind):
        """Open the source the way a Play tap does (sports_loop_router.play: it prepares Crew's link, answers Crew's quality picker, closes Kodi's "playback failed"
        box, keeps Crew's own progress box silent and judges the picture with the same clock check). One source in the queue; when it plays, its picture size, frame rate
        and bitrate are read and the player is stopped. Returns a finished result dict. A person's own Play tap (a newer request) raises InterruptedError and ends the run."""
        route = value['l']['address']
        import sports_native_routes
        if sports_native_routes.route_kind(route) != kind:
            return None
        if self.busy():
            raise sc.Busy('something is playing')
        source = {'play': json.dumps(value, separators=(',', ':')), 'addon': self.addon or 'Sports'}
        router = self.router
        if router is None:
            import sports_loop_router
            router = sports_loop_router.play
        import sports_stream_health as sh
        player = self.xbmc.Player()
        replaced = False
        self.home.setProperty(FLAG, str(int(time.time())))
        try:
            try:
                router([source], self.log, timeout=ROUTER_TIMEOUT, auto_pick=True, pinned=True)
            except InterruptedError as error:
                if 'newer play request' in str(error):
                    replaced = True   # the person tapped Play: their stream is on now, not ours to stop
                    raise
                return {'state': sc.DEAD, 'why': 'no picture in time', 'tries': 1}
            except Exception:
                return {'state': sc.DEAD, 'why': 'would not play', 'tries': 1}
            stats = sh.read_stats(self.xbmc.getInfoLabel)
            return {'state': sc.WORKING, 'height': stats.get('height', 0), 'fps': stats.get('fps', 0), 'kbps': stats.get('kbps', 0), 'ratio': 1.0, 'tries': 1, 'played': True}
        finally:
            try:   # only stop what a check started: a person's own Play tap must not be cut off
                if not replaced:
                    __import__('p2p_leave').stop(self.xbmc, player)
            except Exception:
                pass
            self.home.clearProperty(FLAG)

    def watch(self, player):
        """A local-proxy stream cannot be read from outside: watch it play for a few seconds and judge the clock, like a real play."""
        import sports_stream_health as sh
        watch, began = sh.Watch(), self.clock()
        verdict = 'wait'
        while self.clock() - began < WATCH_LIMIT and verdict == 'wait':
            try:
                position = player.getTime() if player.isPlaying() else None
            except Exception:
                position = None
            verdict = watch.feed(self.clock(), position, sh.read_stats(self.xbmc.getInfoLabel))
            self.sleep(.5)
        stats = watch.stats or {}
        if verdict == 'good':
            return {'state': sc.WORKING, 'height': stats.get('height', 0), 'fps': stats.get('fps', 0), 'kbps': stats.get('kbps', 0), 'ratio': 1.0, 'tries': 1, 'played': True}
        return {'state': sc.DEAD, 'why': watch.reason or 'no picture', 'tries': 1}
