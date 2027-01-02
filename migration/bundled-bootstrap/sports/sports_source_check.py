"""Checking a game's sources before anyone taps Play (owner, 2026-11-29; mockup docs/design/source-check-mockups.html).

For each source (best known first) the checker gets the real stream address, reads its playlist (picture size, frame rate, bitrate), downloads the first few seconds of video and times
them. Working means those seconds arrived at least as fast as they play; Slow means just under; Not working means nothing usable came. It stops as soon as `target` sources are
Working (default 3), so a game needs a handful of checks, not all of them. Two streams are measured at a time; the address is asked for one at a time (Crew only gives it up to
Kodi's player). Every result is saved the moment it exists, so leaving the page halfway loses nothing: the next visit starts where this one stopped.

Free of Kodi: `resolve(source) -> (address, headers) | None` and `fetch(url, headers, timeout, max_bytes) -> (status, body bytes, seconds)` are passed in, so all of it is tested here.
"""
import json
import os
import re
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor

WORKING, SLOW, DEAD, UNTESTED = 'working', 'slow', 'dead', 'untested'
FRESH = 600            # seconds a Working or Slow result is trusted (a live stream changes)
DEAD_FRESH = 300       # a Not working result is tried once more after this
DEAD_TRIES = 2         # after this many dead results a source rests for LONG_REST
LONG_REST = 1800
UNTESTED_FRESH = 1800  # a source that cannot be checked without playing it is not asked again for this long
KEEP_GAMES = 12
TARGET = 3
WORKERS = 2
REQUEST_TIMEOUT = 6.0
SEGMENT_SECONDS = 4.0   # seconds of video downloaded to time
MAX_BYTES = 900000
RATIO_WORKING = 1.0
RATIO_SLOW = 0.5


# -- playlists -----------------------------------------------------------------------------------------------------------
def _attrs(line):
    return {k.upper(): v.strip('"') for k, v in re.findall(r'([A-Za-z0-9-]+)=("[^"]*"|[^,]*)', line.split(':', 1)[1] if ':' in line else '')}


def join(base, ref):
    from urllib.parse import urljoin
    return urljoin(base, ref)


def parse_master(text, base=''):
    """[{'bandwidth','height','fps','uri'}] for a master playlist (best first); [] when it is a media playlist."""
    out, lines = [], [l.strip() for l in text.splitlines() if l.strip()]
    for n, line in enumerate(lines):
        if line.startswith('#EXT-X-STREAM-INF'):
            attrs = _attrs(line)
            uri = next((l for l in lines[n + 1:] if not l.startswith('#')), '')
            size = attrs.get('RESOLUTION', '')
            height = int(size.split('x')[1]) if re.fullmatch(r'\d+x\d+', size) else 0
            try:
                fps = float(attrs.get('FRAME-RATE') or 0)
            except ValueError:
                fps = 0.0
            try:
                bandwidth = int(attrs.get('AVERAGE-BANDWIDTH') or attrs.get('BANDWIDTH') or 0)
            except ValueError:
                bandwidth = 0
            if uri:
                out.append({'bandwidth': bandwidth, 'height': height, 'fps': fps, 'uri': join(base, uri)})
    return sorted(out, key=lambda v: (-v['height'], -v['bandwidth']))


def parse_media(text, base=''):
    """[(seconds, address)] of the first segments of a media playlist."""
    out, seconds = [], 0.0
    for line in (l.strip() for l in text.splitlines()):
        if line.startswith('#EXTINF:'):
            try:
                seconds = float(line.split(':', 1)[1].split(',')[0])
            except ValueError:
                seconds = 0.0
        elif line and not line.startswith('#'):
            out.append((seconds, join(base, line)))
            seconds = 0.0
    return out


def probe(fetch, address, headers=None, clock=time.monotonic):
    """Measure one stream. Returns {'ok','why','height','fps','kbps','ratio','secs'}; never raises."""
    result = {'ok': False, 'why': '', 'height': 0, 'fps': 0, 'kbps': 0, 'mbps': 0.0, 'ratio': 0.0, 'secs': 0.0}
    began = clock()
    try:
        status, body, took = fetch(address, headers or {}, REQUEST_TIMEOUT, 200000)
        if status != 200 or not body:
            result['why'] = 'no answer (%s)' % status
            return result
        text = body[:200000].decode('utf-8', 'replace')
        if not text.lstrip().startswith('#EXTM3U'):   # a plain stream (not a playlist): time what comes
            kbps = len(body) * 8 / max(took, .05) / 1000
            result.update(ok=len(body) >= 100000, kbps=int(kbps), mbps=round(kbps / 1000, 1), ratio=2.0 if len(body) >= 100000 else 0.0, secs=clock() - began)
            result['why'] = '' if result['ok'] else 'almost no video came'
            return result
        variants = parse_master(text, address)
        playlist, base, text2 = None, address, text
        if variants:
            best = variants[0]
            result.update(height=best['height'], fps=int(round(best['fps'])) if best['fps'] else 0, kbps=int(best['bandwidth'] / 1000))
            status, body, _ = fetch(best['uri'], headers or {}, REQUEST_TIMEOUT, 200000)
            if status != 200 or not body:
                result['why'] = 'the picture list did not load'
                return result
            base, text2 = best['uri'], body.decode('utf-8', 'replace')
        segments = parse_media(text2, base)
        if not segments:
            result['why'] = 'the playlist has no video'
            return result
        got_seconds, got_bytes, spent = 0.0, 0, 0.0
        for seconds, uri in segments[:3]:
            status, data, took = fetch(uri, headers or {}, REQUEST_TIMEOUT, MAX_BYTES)
            if status != 200 or not data:
                break
            got_seconds += seconds or 2.0
            got_bytes += len(data)
            spent += took
            if got_seconds >= SEGMENT_SECONDS or got_bytes >= MAX_BYTES:
                break
        if not got_bytes:
            result['why'] = 'no video came'
            return result
        result['ratio'] = round(got_seconds / max(spent, .05), 2)
        result['mbps'] = round(got_bytes * 8 / max(spent, .05) / 1e6, 1)   # what this stream really downloaded at on this phone's line, just now
        if not result['kbps'] and got_seconds:
            result['kbps'] = int(got_bytes * 8 / got_seconds / 1000)
        result['ok'] = True
        result['secs'] = round(clock() - began, 1)
        return result
    except Exception as error:   # a dead host, a reset, a timeout
        result['why'] = type(error).__name__
        return result


def classify(measure):
    if not measure.get('ok'):
        return DEAD
    ratio = float(measure.get('ratio') or 0)
    return WORKING if ratio >= RATIO_WORKING else SLOW if ratio >= RATIO_SLOW else DEAD


def rank(result):
    """Sort key, best first: working over slow, then picture size, bitrate, speed."""
    return (0 if result.get('state') == WORKING else 1, -int(result.get('height') or 0), -int(result.get('kbps') or 0), -float(result.get('ratio') or 0))


# -- saved progress -------------------------------------------------------------------------------------------------------
class Store:
    """{game id: {source key: result}} in one small JSON file, written after every result."""
    def __init__(self, path=None, clock=time.time):
        self.path, self.clock, self.lock = path, clock, threading.Lock()
        self.data = {}
        try:
            if path and os.path.exists(path):
                with open(path, encoding='utf-8') as handle:
                    loaded = json.load(handle)
                if isinstance(loaded, dict):
                    self.data = {str(g): v for g, v in loaded.items() if isinstance(v, dict)}
        except (OSError, ValueError):
            self.data = {}

    def get(self, game):
        return dict(self.data.get(game) or {})

    def put(self, game, key, result):
        with self.lock:
            self.data.setdefault(game, {})[key] = dict(result, at=self.clock())
            if len(self.data) > KEEP_GAMES:
                newest = sorted(self.data, key=lambda g: -max((r.get('at', 0) for r in self.data[g].values()), default=0))
                self.data = {g: self.data[g] for g in newest[:KEEP_GAMES]}
            self._save()

    def forget(self, game, key):
        with self.lock:
            (self.data.get(game) or {}).pop(key, None)
            self._save()

    def _save(self):
        if not self.path:
            return
        try:
            folder = os.path.dirname(self.path) or '.'
            os.makedirs(folder, exist_ok=True)
            handle, temp = tempfile.mkstemp(dir=folder)
            with os.fdopen(handle, 'w', encoding='utf-8') as out:
                json.dump(self.data, out, separators=(',', ':'))
            os.replace(temp, self.path)
        except OSError:
            pass


def source_key(source):
    return str(source.get('id') or '%s|%s|%s' % (source.get('addon'), source.get('quality'), source.get('language')))


def fresh(result, now):
    """True when this saved result still stands (no new check needed)."""
    if not result:
        return False
    age = now - float(result.get('at') or 0)
    state = result.get('state')
    if state in (WORKING, SLOW):
        return age < FRESH
    if state == UNTESTED:
        return age < UNTESTED_FRESH
    if state == DEAD:
        return age < (LONG_REST if int(result.get('tries') or 1) >= DEAD_TRIES else DEAD_FRESH)
    return False


class Busy(Exception):
    """Raised by a resolver when something else is playing: the run stops, and nothing is recorded for the source (it was not its fault)."""


class Checker:
    def __init__(self, store, resolve, fetch, clock=time.time, log=lambda text: None, target=TARGET, workers=WORKERS, history=None):
        self.store, self.resolve, self.fetch, self.clock, self.log = store, resolve, fetch, clock, log
        self.target, self.workers, self.history = target, workers, history or (lambda source: 0)

    def order(self, sources):
        """History first (what worked and how sharp), keeping the given order for equal scores."""
        return sorted(sources, key=lambda s: -self.history(s))

    def snapshot(self, game, sources):
        saved = self.store.get(game)
        keys = [source_key(s) for s in sources]
        done = [saved[k] for k in keys if fresh(saved.get(k), self.clock())]
        good = [r for r in done if r.get('state') == WORKING]
        best = min(good, key=rank) if good else None
        return {'checked': len(done), 'total': len(sources), 'found': len(good), 'target': self.target,
                'best': next((k for k in keys if saved.get(k) is best), None) if best else None, 'finished': len(good) >= self.target or len(done) >= len(sources)}

    def run(self, game, sources, stop, on_update=lambda snap: None):
        """Check what is not already saved, in order, until `target` sources work, `stop` is set, or none are left. Returns the final snapshot."""
        ordered = self.order(sources)
        seen = {}   # stream address -> result (two sources behind one address are measured once)
        pending_futures = []
        executor = ThreadPoolExecutor(max_workers=self.workers)

        def record(source, key, result):
            self.store.put(game, key, result)
            on_update(self.snapshot(game, sources))

        def measure(source, key, address, headers):
            if address in seen:
                record(source, key, dict(seen[address]))
                return
            took = self.clock()
            result = probe_result(self.fetch, address, headers, self.clock)
            result['tries'] = 1
            seen[address] = result
            self.log('source check: %s %s (%s)' % (source.get('addon'), result['state'], result.get('why') or '%sp %s kbps x%s' % (result.get('height'), result.get('kbps'), result.get('ratio'))))
            record(source, key, result)

        try:
            for source in ordered:
                if stop.is_set() or self.snapshot(game, sources)['found'] >= self.target:
                    break
                key = source_key(source)
                saved = self.store.get(game).get(key)
                if fresh(saved, self.clock()):
                    continue
                while len([f for f in pending_futures if not f.done()]) >= self.workers and not stop.is_set():
                    time.sleep(.05)
                try:
                    resolved = self.resolve(source)
                except Busy:
                    self.log('source check: stopped, something else is playing')
                    break
                except InterruptedError:
                    self.log('source check: stopped, a Play was tapped')
                    break
                except Exception as error:
                    self.log('source check: %s could not be opened (%s)' % (source.get('addon'), type(error).__name__))
                    record(source, key, {'state': DEAD, 'why': 'could not open', 'tries': int((saved or {}).get('tries') or 0) + 1})
                    continue
                if resolved is None:   # cannot be checked without playing it
                    record(source, key, {'state': UNTESTED, 'why': 'checked when played'})
                    continue
                if isinstance(resolved, dict):   # judged while it played (a local-proxy stream)
                    self.log('source check: %s %s (%s)' % (source.get('addon'), resolved.get('state'), resolved.get('why') or 'played'))
                    record(source, key, dict(resolved, tries=int(resolved.get('tries') or 1)))
                    continue
                address, headers = resolved
                pending_futures.append(executor.submit(measure, source, key, address, headers))
            for future in pending_futures:
                future.result()
        finally:
            executor.shutdown(wait=True)
        return self.snapshot(game, sources)


def probe_result(fetch, address, headers, clock):
    measure = probe(fetch, address, headers, clock)
    state = classify(measure)
    return {'state': state, 'height': measure['height'], 'fps': measure['fps'], 'kbps': measure['kbps'], 'mbps': measure.get('mbps', 0.0), 'ratio': measure['ratio'],
            'why': '' if state != DEAD else (measure['why'] or 'too slow')}
