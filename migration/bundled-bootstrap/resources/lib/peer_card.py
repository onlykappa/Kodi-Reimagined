"""The fuller card for streaming from peers (ISSUE-699; owner-approved mockup docs/design/torrent-peers-mockups.html, 2026-12-07).

While the app tries swarms (p2p_rules.stream_best) this publishes Window(home) properties IOSTorrent.* that pages.torrent_card draws: the versions already
dropped and why, the one being tried (peers found, start buffer, speed), a bar and the seconds left before the app moves on. Details (always shown) opens a sheet with the numbers
(peer_details.py). When no version starts the card says so, keeps the history and offers one action, Try another stream.

compose() is pure and tested. Card() is the thin part that reads Elementum's box and sets the properties; it never raises into playback.
Owner decisions: Details always visible; dropped versions stay on the card; no separate no-VPN page (P2P needs the VPN, the torrent prompt already asks); no "Try again".
"""
import json
import os
import re
import time

import torrent_card

OWNER = 'IOSTorrent.Owner'            # set while this card drives the properties; the service's torrent_card.Watcher stands down
START_MB = 12                          # the Elementum start buffer (bootstrap.STREAM_BUFFER_MB)
MAX_LINES = 6
MAX_HISTORY = 3                        # older dropped versions fold into one line so the card keeps its size
KEYS = (['Active', 'Owner', 'Mode', 'Rows', 'Kicker', 'Title', 'Hint', 'Pct', 'Bar.Mode', 'Bar.Left', 'Bar.Right', 'DetailRows', 'Chip', 'Chip.Kind', 'Connected']
        + ['Step', 'Head', 'Sub', 'Drop'] + ['Tile.%d.%s' % (n, k) for n in (1, 2, 3) for k in ('Label', 'Value')] + ['Line.%d.%s' % (n, k) for n in range(1, MAX_LINES + 1) for k in ('Text', 'Sub', 'Count', 'State')])

WORDS = {'nopeers': 'No peers answered in %(a)d s', 'silent': 'Peers answered but sent nothing in %(a)d s',
         'stalled': 'Stopped at %(a)d %% and went quiet', 'late': 'Ran out of time at %(a)d %%', 'other': 'Did not start',
         'pack': 'Was a season pack, not one video'}
SUMMARY = {'nopeers': 'had no peers answering', 'silent': 'sent nothing after connecting', 'stalled': 'stalled part-way', 'late': 'ran out of time', 'other': 'did not start', 'pack': 'was a season pack'}
FAILED_HINT = 'Peers can be slow to find through a VPN. Another version or another service may start faster.'


def why_words(code, a=0):
    return WORDS.get(code, WORDS['other']) % {'a': int(a or 0)}


def version_label(candidate):
    """'1080p · 5.1 GB' (the quality and size of a candidate; whatever is missing is left out)."""
    parts = []
    quality = str(candidate.get('quality') or '').strip()
    if quality:
        parts.append(quality)
    try:
        size = float(candidate.get('size') or 0)
    except (TypeError, ValueError):
        size = 0.0
    if size > 0:
        parts.append('%.1f GB' % (size / 1e9))
    return ' · '.join(parts) or 'A version'


def sharing(candidate):
    try:
        n = int(candidate.get('seeders') or 0)
    except (TypeError, ValueError):
        n = 0
    return '%d sharing' % n if n > 0 else ''


def time_left(pct, speed_kbs):
    """'About 12 s left' / 'About 1 min left' from the start buffer and the current speed; '' while the speed is not known."""
    if pct <= 0 or speed_kbs <= 0:
        return ''
    remaining_kb = max(0.0, (100 - pct) / 100.0 * START_MB * 1024)
    seconds = int(round(remaining_kb / speed_kbs))
    if seconds < 1:
        return 'Almost there'
    if seconds < 90:
        return 'About %d s left' % seconds
    return 'About %d min left' % int(round(seconds / 60.0))


def _line(state, text, sub='', count=''):
    return {'State': state, 'Text': text, 'Sub': sub, 'Count': count}


def compose(s):
    """The IOSTorrent.* values for session `s` (a dict, see Card.state). Pure."""
    history = s['history']
    engine = s.get('engine') or {}
    pct, speed = int(engine.get('pct') or 0), float(engine.get('speed') or 0)
    peers, seeds = engine.get('peers'), engine.get('seeds')
    out = {k: '' for k in KEYS}
    out.update({'Active': '1', 'Owner': '1', 'Kicker': s.get('kicker', ''), 'Mode': s.get('mode', 'wait')})
    lines = []
    if s.get('mode') == 'failed':
        for i, h in enumerate(history[-MAX_LINES:]):
            lines.append(_line('er', h['label'], why_words(h['code'], h['a']), 'try %d' % h['number']))
        out.update({'Title': 'None of the versions started', 'Hint': FAILED_HINT})
        out['Bar.Mode'] = 'none'
    else:
        connected = bool(seeds and seeds[0] > 0) or speed > 0 or pct > 0 or int(engine.get('connected') or 0) > 0     # leechers connected count too (owner log 9d43f6bd)
        known = '%d of %d known' % (peers[0], peers[1]) if peers else ''
        if history:
            shown = history[-MAX_HISTORY:]
            if len(history) > len(shown):
                lines.append(_line('er', '%d earlier versions did not start' % (len(history) - len(shown))))
            for h in shown:
                lines.append(_line('er', h['label'], why_words(h['code'], h['a']), 'try %d' % h['number']))
            if connected:
                stage = 'Connected to ' + known if known else 'Connected to peers'
                if pct > 0:
                    stage += ' · %.1f of %d MB' % (pct * START_MB / 100.0, START_MB) + ((' · ' + _speed(speed)) if speed > 0 else '')
            else:
                stage = 'Finding peers'
            lines.append(_line('wait', s['label'], stage, 'try %d of %d' % (s['number'], s['total'])))
            more = s['total'] - s['number']
            if more > 0:
                lines.append(_line('none', '%d more version%s to try' % (more, '' if more == 1 else 's')))
        else:
            lines.append(_line('ok', 'Found %d version%s' % (s['found'], '' if s['found'] == 1 else 's')))
            lines.append(_line('ok', 'Picked a version', ' · '.join(x for x in (s['label'], s.get('sharing', '')) if x), 'try %d of %d' % (s['number'], s['total'])))
            if connected:
                lines.append(_line('ok', 'Connected to peers', known))
            else:
                lines.append(_line('wait', 'Finding peers', ('Connected to 0 of %d known' % peers[1]) if peers and peers[1] else ''))
            if pct > 0:
                lines.append(_line('wait', 'Getting the start of the film', '%.1f of %d MB%s' % (pct * START_MB / 100.0, START_MB, (' · ' + _speed(speed)) if speed > 0 else '')))
            else:
                lines.append(_line('none', 'Getting the start of the film', '%d MB needed' % START_MB))
        out['Title'] = 'Getting the start' if connected else ('Trying the next version' if history else 'Finding peers')
        if pct > 0:
            out.update({'Bar.Mode': 'bar', 'Pct': str(min(100, pct)), 'Bar.Left': '%d%%' % min(100, pct), 'Bar.Right': time_left(pct, speed)})
        else:
            left = s.get('left')
            out.update({'Bar.Mode': 'seg', 'Pct': '0', 'Bar.Left': ('Next version in %d s if nothing arrives' % left) if left is not None else ''})
    lines = lines[-MAX_LINES:]
    out['Rows'] = str(len(lines))
    for n, line in enumerate(lines, 1):
        for key, value in line.items():
            out['Line.%d.%s' % (n, key)] = value
    out['DetailRows'] = json.dumps(details(s))
    out['Connected'] = '1' if (s.get('mode') != 'failed' and (bool(seeds and seeds[0] > 0) or speed > 0 or pct > 0)) else ''   # what Patience reads: peers really answered
    out.update(window_words(s, out, pct, speed, peers))
    chip = {'Looks active': ('VPN looks active', 'ok'), 'Not active': ('VPN not active', 'warn')}.get(s.get('vpn_text'), ('', ''))
    out['Chip'], out['Chip.Kind'] = chip
    return out


def window_words(s, out, pct, speed, peers):
    """The words of the Windows card (windows/ui/peercard.py, board p2p-dialogs.png): which of the three steps it is at, the three tiles and the line about the version just dropped.
    Step 1 Finding peers, 2 Connecting (peers answered), 3 Buffering (the start of the picture is arriving); 0 once no version started."""
    history = s['history']
    failed = s.get('mode') == 'failed'
    connected = out.get('Connected') == '1'
    step = 0 if failed else 3 if pct > 0 else 2 if connected else 1
    words = {'Step': str(step), 'Head': 'No version started' if failed else 'Starting the picture' if step == 3 else 'Streaming from peers'}
    words['Sub'] = (' \u00b7 '.join(x for x in (s.get('kicker'), '%d versions tried' % len(history)) if x) if failed else
                    ' \u00b7 '.join(x for x in (s.get('kicker'), s.get('label'), 'version %d of %d' % (s['number'], s['total']) if s.get('total') else '') if x))
    known = ('%d of %d' % (peers[0], peers[1])) if peers else '0'
    if step == 3:
        tiles = [('Peers', known), ('Speed', _speed(speed) if speed > 0 or os.name == 'nt' else 'Working it out'), ('Buffer', '%.0f of %d MB' % (pct * START_MB / 100.0, START_MB))]
    else:
        left = s.get('left')
        tiles = [('Peers found', known), ('Waiting', '%d s' % s.get('waited', 0)), ('Moves on in', ('%d s' % left) if left is not None else '\u2014')]
    for n, (label, value) in enumerate(tiles, 1):
        words['Tile.%d.Label' % n], words['Tile.%d.Value' % n] = label, value
    words['Drop'] = ''
    if history and not failed:
        last = history[-1]
        words['Drop'] = 'Version %d dropped: %s' % (last['number'], why_words(last['code'], last['a']).lower() if last['code'] != 'other' else 'did not start')
    return words


def _speed(kbs):
    return ('%.1f MB/s' % (kbs / 1024.0)) if kbs >= 1000 else ('%d kB/s' % int(kbs))


def details(s):
    """[(label, value)] for the Details sheet: everything the card knows, in words."""
    e = s.get('engine') or {}
    peers, seeds = e.get('peers'), e.get('seeds')
    rows = [('Name', s.get('name') or 'Not known yet'), ('Size', s.get('size_text') or 'Not known'), ('People sharing it', ('%s (as listed by the site)' % s['sharing_n']) if s.get('sharing_n') else 'Not listed'),
            ('Try', '%d of %d' % (s['number'], s['total'])),
            ('Connected peers', '%d of %d known' % peers if peers else 'Not known yet'), ('Connected seeds', '%d of %d known' % seeds if seeds else 'Not known yet'),
            ('Speed', _speed(float(e.get('speed') or 0))), ('Start buffer', '%.1f of %d MB' % (int(e.get('pct') or 0) * START_MB / 100.0, START_MB)),
            ('Waited', ('%d s of %d s' % (s['waited'], s['limit'])) if s.get('limit') else '%d s' % s.get('waited', 0)),
            ('VPN', s.get('vpn_text') or 'Not known'), ('Network', s.get('network_text') or 'Not known')]
    return [list(r) for r in rows]


class Card:
    """Publishes the card from the plugin script that runs stream_best. `set_prop(key, value)` and `clear_prop(key)` write Window(home) properties; `read_box()` returns (heading, text) of
    Elementum's buffering box or None; `facts()` returns {'vpn': 'tunnel'|'direct'|'unknown', 'network': 'wifi'|'cellular'|'other'}."""

    def __init__(self, set_prop, clear_prop, read_box=lambda: None, facts=lambda: {}, kicker='', now=time.monotonic, engine_read=None):
        self.set, self.clear, self.read_box, self.facts, self.now = set_prop, clear_prop, read_box, facts, now
        self.engine_read = engine_read       # engine_progress.Reader: the engine's own buffer line, for when the box says nothing
        self.shown = {}
        self.s = {'history': [], 'found': 0, 'total': 0, 'number': 0, 'label': '', 'kicker': kicker, 'mode': 'wait', 'engine': {}, 'waited': 0, 'limit': 0}
        self.try_began = None

    def open(self, found, total):
        self.s.update(found=found, total=total)
        self._publish()

    def start_try(self, number, candidate):
        self.try_began = self.now()
        if self.engine_read is not None:
            self.engine_read.mark()
        e = self.s
        e.update(number=number, label=version_label(candidate), sharing=sharing(candidate), sharing_n=int(candidate.get('seeders') or 0), name=str(candidate.get('name') or ''),
                 size_text=('%.1f GB' % (float(candidate.get('size') or 0) / 1e9)) if candidate.get('size') else '', engine={}, left=None, waited=0, limit=0, mode='wait')
        self._publish()

    def tick(self, elapsed, limit):
        """Called on every poll of the running try (elapsed seconds, the seconds this try is allowed in all)."""
        try:
            self.set('KodiIOS.P2PBeat', '%.3f' % time.time())     # ui_probe.guard: the driver is still alive
            began = time.monotonic()
            box = self.read_box()
            took = int((time.monotonic() - began) * 1000)
            if box and str(box[0] or '').strip().lower() == torrent_card.HEADING:
                info = torrent_card.parse(box[1])
                self.s['engine'] = {'pct': int(info['pct'] or 0), 'peers': info['peers'], 'seeds': info['seeds'], 'speed': info['speed']}
            if self.engine_read is not None and not (self.s.get('engine') or {}).get('pct'):
                own = self.engine_read.read()
                if own:
                    self.s['engine'] = own
            if int(elapsed) // 3 != getattr(self, 'seen', -1) or took > 300:      # every 3 s, and whenever reading the box was slow
                self.seen = int(elapsed) // 3
                import flow_trace as trace
                trace.mark('p2p', 'tick', try_no=self.s.get('number'), elapsed_s=int(elapsed), limit_s=int(limit), box=repr(box)[:150] if box else 'none', read_ms=took, engine=self.s.get('engine') or '-')
            self.s.update(waited=int(elapsed), limit=int(limit), left=max(0, int(limit - elapsed)))
            self._publish()
        except Exception as error:
            __import__('quiet').note('peer card tick', error)

    def end_try(self, code, a=0):
        self.s['history'].append({'label': self.s['label'], 'code': code, 'a': int(a or 0), 'number': self.s['number']})
        self.s['engine'] = {}
        self._publish()

    def fail(self):
        self.s['mode'] = 'failed'
        self._publish()

    def close(self):
        try:
            for key in KEYS:
                self.clear('IOSTorrent.' + key)
        except Exception as error:
            __import__('quiet').note('peer card close', error)
        self.shown = {}

    def summary(self):
        """Counts of why the versions ended, for a log line: 'no peers 3, silent 1'."""
        counts = {}
        for h in self.s['history']:
            counts[h['code']] = counts.get(h['code'], 0) + 1
        return counts

    def _publish(self):
        try:
            facts = self.facts() or {}
            self.s['vpn_text'] = {'tunnel': 'Looks active', 'direct': 'Not active', 'unknown': 'Not known'}.get(facts.get('vpn'), 'Not known')
            self.s['network_text'] = {'wifi': 'Wi-Fi', 'cellular': 'Mobile data', 'other': 'Other'}.get(facts.get('network'), 'Not known')
            values = compose(self.s)
            for key, value in values.items():
                if self.shown.get(key) != value:
                    self.set('IOSTorrent.' + key, value)
            self.shown = values
        except Exception as error:
            __import__('quiet').note('peer card publish', error)


def classify(reason):
    """(code, number) from p2p_rules.Patience.why() text such as 'no peers or metadata after 31 s'."""
    text = str(reason or '')
    m = re.search(r'(\d+)', text)
    n = int(m.group(1)) if m else 0
    if text.startswith('no peers'):
        return 'nopeers', n
    if text.startswith('connected to peers'):
        later = re.findall(r'(\d+)', text)
        return 'silent', int(later[-1]) if later else n
    if text.startswith('buffer stalled'):
        return 'stalled', n
    if text.startswith('opened a file list'):
        return 'pack', 0
    if text.startswith('time ran out'):
        return 'late', n
    return 'other', n
