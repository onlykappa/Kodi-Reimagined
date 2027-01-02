"""One section of the log for a whole AirPlay: every second from pressing TV (owner, 2026-12-13: "track each second of airplay in one section so its not split up, every
moment from pressing tv / preparing should be logged").

While a Play on TV is in progress (the picker open, preparing, the TV connecting, playing) one line a second says where it stands: stage and card words, the framework's phase,
the TV player (position, rate, waiting, buffered), segments made and served, what the source gave this second (MB/s, errors), whether uploads and conversion are paused, and every
event of that second (link check, start, restart, each framework line that matters). The lines are numbered from the press, so they read as one story; a summary ends it.
step() runs once a second on its own thread. Free of Kodi: the facts come from callables; nothing here logs a link or a name."""
import collections
import re
import time

IDLE_END = 8.0        # seconds with nothing going on before the session is over
MAX_EVENTS = 6        # events shown on one second's line (the rest are counted)
KEEP = re.compile(r'^(startup:|player:|network:|seek:|error:|copy: video segment \d+ detail|audio: copy segment=\d+ .*(read_ms=\d{4,})|request: (video|audio|converted video) segment \d+ waited|'
                  r'subs: .*(far ahead|ahead of the TV|worker result=-)|stalled|prepare:|source:|master:|server:)')
SKIP = re.compile(r'(player: (5|15|\d+)s: |request: trace)')   # the framework's own heartbeat repeats what the line already says
_events = collections.deque(maxlen=400)


def event(text):
    """Python side: something happened (the add-on's own moments: card shown, link check, start, restart)."""
    _events.append(str(text)[:160])


def native(lines):
    """Framework lines (as relayed): the ones that matter join the second they arrive in."""
    for line in lines or ():
        text = str(line).strip()
        if KEEP.match(text) and not SKIP.match(text):
            _events.append(text[:150])


def _take():
    out = []
    while _events:
        out.append(_events.popleft())
    return out


def _mb(value):
    return '%.1f' % (value / 1048576.0)


class Timeline:
    def __init__(self, facts, log, clock=time.monotonic, ended=None):
        """facts() -> dict with any of: active (bool), pressed (float seconds since the press, or None), stage, card, phase, player{}, network{}, source{}, paused{}."""
        self.facts, self.log, self.clock, self.on_end = facts, log, clock, ended
        self.begin = None
        self.last_source = None
        self.quiet_since = None
        self.milestones = {}
        self.stalls = 0
        self.restarts = 0
        self.peak = 0.0
        self.moved = None

    def _start(self, now, pressed):
        self.begin = now - max(0.0, pressed or 0.0)
        self.last_source, self.quiet_since = None, None
        self.milestones, self.stalls, self.restarts, self.peak, self.moved = {}, 0, 0, 0.0, None
        self.log('Kodi iOS AirPlay timeline: begins (one line a second from pressing TV until it ends)')

    def _mark(self, name, second):
        self.milestones.setdefault(name, second)

    def step(self):
        try:
            facts = self.facts() or {}
            now = self.clock()
            if self.begin is None:
                if not facts.get('active'):
                    _events.clear()
                    return
                self._start(now, facts.get('pressed'))
            if not facts.get('active'):
                self.quiet_since = self.quiet_since if self.quiet_since is not None else now
                if now - self.quiet_since >= IDLE_END:
                    self._end(now)
                    return
            else:
                self.quiet_since = None
            second = int(now - self.begin)
            events = _take()
            parts = []
            stage = facts.get('stage') or ''
            if stage:
                parts.append('stage %s' % stage)
            if facts.get('card'):
                parts.append('card "%s"' % facts['card'])
            net = facts.get('network') or {}
            if net.get('phase'):
                parts.append('native %s' % net['phase'])
            player = facts.get('player') or {}
            if player.get('generation'):
                bits = ['TV at %.1f s' % float(player.get('position') or 0), 'rate %s' % player.get('rate', '?')]
                if player.get('buffer_empty'):
                    bits.append('buffer empty')
                if player.get('time_control') == 2:
                    bits.append('waiting')
                if player.get('error_code'):
                    bits.append('error %s' % player['error_code'])
                parts.append(', '.join(bits))
                if self.moved is None:
                    self.moved = float(player.get('position') or 0)   # where it begins is not movement (a send that began at 257 s read as "TV moving")
                elif player.get('external') and float(player.get('position') or 0) > self.moved + 0.25 and player.get('rate'):
                    self.moved = float(player.get('position') or 0)
                    self._mark('TV moving', second)
            if net.get('tv_requests'):
                self._mark('first TV request', second)
            if net.get('tv_video'):
                self._mark('TV video', second)
            source = facts.get('source') or {}
            if source:
                got = int(source.get('read_bytes') or 0)
                if self.last_source is not None:
                    rate = max(0, got - self.last_source)
                    self.peak = max(self.peak, rate)
                    line = 'source %s MB/s' % _mb(rate)
                    if source.get('http_errors'):
                        line += ', %s errors' % source['http_errors']
                    if source.get('read_error'):
                        line += ' (%s)' % str(source['read_error'])[:60]
                    parts.append(line)
                self.last_source = got
            paused = facts.get('paused') or {}
            if paused:
                parts.append('uploads %s, conversion %s' % ('paused' if paused.get('up') else 'running', 'paused' if paused.get('conv') else 'running'))
            for text in events:
                low = text.lower()
                if 'stalled' in low or 'waited' in low:
                    self.stalls += 1
                if 'starting the stream again' in low or 'start:' in low and 'again' in low:
                    self.restarts += 1
                if 'card shown' in low:
                    self._mark('card shown', second)
                if 'link check' in low:
                    self._mark('link check', second)
                if 'stream ready' in low:
                    self._mark('stream ready', second)
                if 'external playback on' in low:
                    self._mark('TV playing', second)
            shown = events[:MAX_EVENTS]
            if len(events) > MAX_EVENTS:
                shown.append('+%d more' % (len(events) - MAX_EVENTS))
            line = 'Kodi iOS AirPlay second %d: %s' % (second, '; '.join(parts) or 'waiting')
            if shown:
                line += ' | ' + ' | '.join(shown)
            self.log(line)
        except Exception:
            self.begin = None

    def _end(self, now):
        second = int(now - self.begin)
        marks = ', '.join('%s at %d s' % (name, at) for name, at in sorted(self.milestones.items(), key=lambda item: item[1])) or 'no milestones'
        self.log('Kodi iOS AirPlay timeline: ended after %d s; %s; %d slow requests, %d restarts, source peak %s MB/s' % (second, marks, self.stalls, self.restarts, _mb(self.peak)))
        self.begin = None
        if self.on_end:
            try:
                self.on_end()
            except Exception:
                pass
