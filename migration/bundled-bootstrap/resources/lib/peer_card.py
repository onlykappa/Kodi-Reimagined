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
from reimagined_words import t

OWNER = 'IOSTorrent.Owner'            # set while this card drives the properties; the service's torrent_card.Watcher stands down
BUFFER_MB = 24                         # the engine's buffer when its settings cannot be read: its own defaults, 20 MB at the start and 4 MB at the end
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
    return t(WORDS.get(code, WORDS['other'])) % {'a': int(a or 0)}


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
    return ' · '.join(parts) or t('A version')


def sharing(candidate):
    try:
        n = int(candidate.get('seeders') or 0)
    except (TypeError, ValueError):
        n = 0
    return t('%d sharing') % n if n > 0 else ''


def engine_buffer_mb(get_setting):
    """How much the engine collects before the picture, in MB: its start and end buffer together (the percentage it reports counts both). 0 when the settings do not say."""
    try:
        start, end = int(float(get_setting('buffer_size'))), int(float(get_setting('end_buffer_size') or 0))
    except (TypeError, ValueError):
        return 0
    return start + max(0, end) if start > 0 else 0


def time_left(pct, speed_kbs, mb=BUFFER_MB):
    """'About 12 s left' / 'About 1 min left' from the start buffer and the current speed; '' while the speed is not known."""
    if pct <= 0 or speed_kbs <= 0:
        return ''
    remaining_kb = max(0.0, (100 - pct) / 100.0 * mb * 1024)
    seconds = int(round(remaining_kb / speed_kbs))
    if seconds < 1:
        return t('Almost there')
    if seconds < 90:
        return t('About %d s left') % seconds
    return t('About %d min left') % int(round(seconds / 60.0))


def joined(*parts):
    return ' · '.join(str(x) for x in parts if x)


def start_text(numbers):
    """'3.4 of 9 MB': loaded and needed to start, of the version in front. '' while either is not known. Needed is rounded up, loaded down, so it never says all is there before it is."""
    need, loaded = numbers.get('need'), numbers.get('loaded')
    if not need or loaded is None:
        return ''
    whole, there = int(-(-need // 1000000)), min(loaded, need) / 1e6
    if loaded >= need:      # all of it: the same number twice, never '4.1 of 5' for 4.2 of 4.2 (Sir, 2026-12-26)
        return t('%.0f of %d MB') % (whole, whole)
    return t('%.0f of %d MB') % (int(there), whole) if there >= 10 else t('%.1f of %d MB') % (int(there * 10) / 10.0, whole)


def start_pct(numbers):
    need, loaded = numbers.get('need'), numbers.get('loaded')
    return int(100 * min(loaded, need) / need) if need and loaded is not None else None


def start_left(numbers):
    """Seconds until the opening is there, from what is missing and the speed; None while one of them is not known, or nothing comes in."""
    need, loaded, speed = numbers.get('need'), numbers.get('loaded'), numbers.get('speed')
    return max(0.0, need - loaded) / speed if need and loaded is not None and speed else None


def left_text(seconds):
    if seconds is None:
        return ''
    seconds = int(round(seconds))
    return t('Almost there') if seconds < 1 else t('About %d s left') % seconds if seconds < 90 else t('About %d min left') % int(round(seconds / 60.0))


def people_text(numbers):
    """'18 of 192': connected of known; '18' when the engine does not know of more; '' when it has not said."""
    have, known = numbers.get('connected'), numbers.get('known')
    return '' if have is None else t('%d of %d') % (have, known) if known and known > have else str(have)


def speed_text(numbers):
    speed = numbers.get('speed')
    return '' if speed is None else '%.1f MB/s' % (speed / 1e6) if speed >= 1e6 else '%d kB/s' % int(speed / 1000)


def _line(state, text, sub='', count=''):
    return {'State': state, 'Text': text, 'Sub': sub, 'Count': count}


def compose(s):
    """The IOSTorrent.* values for session `s` (a dict, see Card.state). Pure."""
    history = s['history']
    engine = s.get('engine') or {}
    pct, speed = int(engine.get('pct') or 0), float(engine.get('speed') or 0)
    peers, seeds = engine.get('peers'), engine.get('seeds')
    mb = s.get('mb') or (0 if s.get('real') else BUFFER_MB)      # real (Windows): only what was measured, never a setting or a default
    out = {k: '' for k in KEYS}
    out.update({'Active': '1', 'Owner': '1', 'Kicker': s.get('kicker', ''), 'Mode': s.get('mode', 'wait')})
    lines = []
    if s.get('mode') == 'failed':
        for i, h in enumerate(history[-MAX_LINES:]):
            lines.append(_line('er', h['label'], why_words(h['code'], h['a']), t('try %d') % h['number']))
        out.update({'Title': t('None of the versions started'), 'Hint': t(FAILED_HINT)})
        out['Bar.Mode'] = 'none'
    elif not s.get('number'):      # still looking, before the first version is tried: the card is up so that Stop can be pressed
        connected = False
        out.update({'Title': t('Finding peers'), 'Bar.Mode': 'none'})
    else:
        connected = bool(seeds and seeds[0] > 0) or speed > 0 or pct > 0 or int(engine.get('connected') or 0) > 0     # leechers connected count too (owner log 9d43f6bd)
        known = t('%d of %d known') % (seeds[0], seeds[1]) if seeds else ''
        amount = t('%.1f of %d MB') % (pct * mb / 100.0, mb) if mb else ''
        if history:
            shown = history[-MAX_HISTORY:]
            if len(history) > len(shown):
                lines.append(_line('er', t('%d earlier versions did not start') % (len(history) - len(shown))))
            for h in shown:
                lines.append(_line('er', h['label'], why_words(h['code'], h['a']), t('try %d') % h['number']))
            if connected:
                stage = t('Connected to ') + known if known else t('Connected to peers')
                if pct > 0:
                    stage += (t(' · %.1f of %d MB') % (pct * mb / 100.0, mb) if mb else '') + ((' · ' + _speed(speed)) if speed > 0 else '')
            else:
                stage = t('Finding peers')
            lines.append(_line('wait', s['label'], stage, t('try %d of %d') % (s['number'], s['total'])))
            more = s['total'] - s['number']
            if more > 0:
                lines.append(_line('none', t('%d more version to try' if more == 1 else '%d more versions to try') % more))
        else:
            lines.append(_line('ok', t('Found %d version' if s['found'] == 1 else 'Found %d versions') % s['found']))
            lines.append(_line('ok', t('Picked a version'), ' · '.join(x for x in (s['label'], s.get('sharing', '')) if x), t('try %d of %d') % (s['number'], s['total'])))
            if connected:
                lines.append(_line('ok', t('Connected to peers'), known))
            else:
                lines.append(_line('wait', t('Finding peers'), (t('Connected to 0 of %d known') % seeds[1]) if seeds and seeds[1] and not seeds[0] else ''))
            if pct > 0:
                lines.append(_line('wait', t('Getting the start of the film'), ' · '.join(x for x in (amount, _speed(speed) if speed > 0 else '') if x)))
            else:
                lines.append(_line('none', t('Getting the start of the film'), t('%d MB needed') % mb if mb else ''))
        out['Title'] = t('Getting the start') if connected else (t('Trying the next version') if history else t('Finding peers'))
        if pct > 0:
            out.update({'Bar.Mode': 'bar', 'Pct': str(min(100, pct)), 'Bar.Left': '%d%%' % min(100, pct), 'Bar.Right': left_text(start_left(s['numbers'])) if s.get('real') else time_left(pct, speed, mb)})
        else:
            left = s.get('left')
            out.update({'Bar.Mode': 'seg', 'Pct': '0', 'Bar.Left': (t('Next version in %d s if nothing arrives') % left) if left is not None else ''})
    lines = lines[-MAX_LINES:]
    out['Rows'] = str(len(lines))
    for n, line in enumerate(lines, 1):
        for key, value in line.items():
            out['Line.%d.%s' % (n, key)] = value
    out['DetailRows'] = json.dumps(details(s))
    out['Connected'] = '1' if (s.get('mode') != 'failed' and (bool(seeds and seeds[0] > 0) or speed > 0 or pct > 0)) else ''   # what Patience reads: peers really answered
    out.update(window_words(s, out, pct, speed, seeds))
    chip = {'Looks active': (t('VPN looks active'), 'ok'), 'Not active': (t('VPN not active'), 'warn')}.get(s.get('vpn_text'), ('', ''))
    out['Chip'], out['Chip.Kind'] = chip
    return out


def window_words(s, out, pct, speed, seeds):
    """The words of the earlier Windows card (board p2p-dialogs.png); with measured numbers p2p_start.view() writes over them. Which of the three steps it is at, the three tiles and the line about the version just dropped.
    Step 1 Finding peers, 2 Connecting (peers answered), 3 Buffering (the start of the picture is arriving); 0 once no version started."""
    history = s['history']
    failed = s.get('mode') == 'failed'
    connected = out.get('Connected') == '1'
    step = 0 if failed else 3 if pct > 0 else 2 if connected else 1
    words = {'Step': str(step), 'Head': t('No version started') if failed else t('Starting the picture') if step == 3 else t('Streaming from peers')}
    mb = s.get('mb') or BUFFER_MB
    words['Sub'] = (' \u00b7 '.join(x for x in (s.get('kicker'), t('%d versions tried') % len(history)) if x) if failed else
                    ' \u00b7 '.join(x for x in (s.get('kicker'), s.get('label'), t('version %d of %d') % (s['number'], s['total']) if s.get('total') and s.get('number') else '') if x))
    known = (t('%d of %d') % (seeds[0], seeds[1])) if seeds and seeds[1] else '0'
    if not s.get('number') and s.get('people') is not None:      # versions racing: the people connected to all of them together
        known = str(s['people'])
    if step == 3:
        tiles = [(t('Peers'), known), (t('Speed'), _speed(speed) if speed > 0 or os.name == 'nt' else t('Working it out')), (t('Buffer'), t('%.0f of %d MB') % (pct * mb / 100.0, mb))]
    else:
        left = s.get('left')
        tiles = [(t('Peers found'), known), (t('Waiting'), '%d s' % s.get('waited', 0)), (t('Moves on in'), ('%d s' % left) if left is not None else '\u2014')]
    for n, (label, value) in enumerate(tiles, 1):
        words['Tile.%d.Label' % n], words['Tile.%d.Value' % n] = label, value
    words['Drop'] = ''
    if history and not failed:
        last = history[-1]
        words['Drop'] = t('Version %d dropped: %s') % (last['number'], why_words(last['code'], last['a']).lower() if last['code'] != 'other' else t('did not start'))
    return words


def _speed(kbs):
    return ('%.1f MB/s' % (kbs / 1024.0)) if kbs >= 1000 else ('%d kB/s' % int(kbs))


def details(s):
    """[(label, value)] for the Details sheet: everything the card knows, in words."""
    e = s.get('engine') or {}
    mb = s.get('mb') or (0 if s.get('real') else BUFFER_MB)
    peers, seeds = e.get('peers'), e.get('seeds')
    rows = [(t('Name'), s.get('name') or t('Not known yet')), (t('Size'), s.get('size_text') or t('Not known')), (t('People sharing it'), (t('%s (as listed by the site)') % s['sharing_n']) if s.get('sharing_n') else t('Not listed')),
            (t('Try'), t('%d of %d') % (s['number'], s['total'])),
            (t('Connected peers'), t('%d of %d known') % peers if peers else t('Not known yet')), (t('Connected seeds'), t('%d of %d known') % seeds if seeds else t('Not known yet')),
            (t('Speed'), _speed(float(e.get('speed') or 0))), (t('Start buffer'), t('%.1f of %d MB') % (int(e.get('pct') or 0) * mb / 100.0, mb) if mb else t('Not known yet')),
            (t('Waited'), (t('%d s of %d s') % (s['waited'], s['limit'])) if s.get('limit') else '%d s' % s.get('waited', 0)),
            ('VPN', t(s.get('vpn_text') or 'Not known')), (t('Network'), t(s.get('network_text') or 'Not known'))]
    return [list(r) for r in rows]


class Card:
    """Publishes the card from the plugin script that runs stream_best. `set_prop(key, value)` and `clear_prop(key)` write Window(home) properties; `read_box()` returns (heading, text) of
    Elementum's buffering box or None; `facts()` returns {'vpn': 'tunnel'|'direct'|'unknown', 'network': 'wifi'|'cellular'|'other'}."""

    def __init__(self, set_prop, clear_prop, read_box=lambda: None, facts=lambda: {}, kicker='', now=time.monotonic, engine_read=None, buffer_mb=0, need_of=None, tag=''):
        self.set, self.clear, self.read_box, self.facts, self.now = set_prop, clear_prop, read_box, facts, now
        self.engine_read = engine_read       # engine_progress.Reader: the engine's own buffer line, for when the box says nothing
        self.shown = {}
        # need_of (Windows): candidate -> the bytes the engine's own way loads before it starts (front and end pieces), None while that is not known. With it the card shows only what
        # was measured (s['real']); without it (the phone) it counts with buffer_mb as before.
        self.need_of, self.candidate = need_of, None
        self.s = {'history': [], 'found': 0, 'total': 0, 'number': 0, 'label': '', 'kicker': kicker, 'mode': 'wait', 'engine': {}, 'waited': 0, 'limit': 0, 'mb': buffer_mb, 'real': need_of is not None, 'numbers': {},
                  'tag': tag, 'phase': '', 'ended': {}}
        self.try_began = None
        self.numbers = None      # given() has them: Elementum's box and log are not read

    def vpn(self):
        """Windows: up while the VPN is checked, before anybody is looked for."""
        self.s['phase'] = 'vpn'
        self._publish()

    def open(self, found, total):
        self.s['phase'] = ''
        self.s.update(found=found, total=total)
        self._publish()

    def counted(self, candidates):
        """After a look at who can send: how many versions have someone (senders), and how many people there are together (reachable). Not known while nobody answered for any."""
        said = [c for c in candidates if c.get('live') or c.get('dht')]
        if said:
            people = [sum(int(n) for n in c.get('live') or ()) or int(c.get('dht') or 0) for c in said]
            self.s.update(senders=sum(1 for n in people if n), reachable=sum(people))
            self._publish()

    def racing(self, now):
        """p2p_race's state(): the versions loading side by side and the one in front. Everything about that one changes together."""
        lead, was = now.get('lead'), self.s.get('lead')
        self._loading()
        self._moved(lead, bool(lead and was and lead['row'] is was['row']), was)
        self.s.update(racing=now.get('racing'), people=now.get('people'), race_speed=now.get('speed'), lead=lead)
        if lead:
            self.s['label'] = version_label(dict(lead['row'], size=lead.get('size') or lead['row'].get('size')))
        self._publish()

    def lost(self, row, code):
        """A version that ended in the race."""
        self.s['ended'][str(row.get('torrent_hash') or '').lower()] = code

    def _loading(self):
        if self.s.get('load_at') is None:
            self.s['load_at'] = self.now()

    def _moved(self, numbers, same, was):
        """When data last came in for the version in front."""
        if not same or self.s.get('moved_at') is None or ((numbers or {}).get('speed') or 0) > 0 or ((numbers or {}).get('loaded') or 0) > ((was or {}).get('loaded') or 0):
            self.s['moved_at'] = self.now()

    def race(self, people, waited):
        """While versions race: who is really connected, and how long it has been."""
        self.s.update(people=people, waited=waited)
        self._publish()

    def given(self, numbers):
        """p2p_direct's own numbers for the version it opens: {'need', 'loaded' (bytes), 'speed' (bytes a second), 'connected', 'known', 'seeds', 'seeds_known'}, each None while it is
        not known. None: the engine opens it, so its box and log are read again."""
        self.numbers = numbers
        self._moved(numbers, True, self.s['numbers'])
        self.s['numbers'] = dict(numbers or {})
        if numbers is None:
            self.s['engine'] = {}
            self.s['mb'] = 0
            return
        need, loaded = numbers.get('need'), numbers.get('loaded') or 0
        people = numbers.get('connected') or 0
        self.s['engine'] = {'pct': int(100 * loaded / need) if need else 0, 'speed': (numbers.get('speed') or 0) / 1024.0, 'connected': people,
                            'peers': (people, numbers.get('known') or people), 'seeds': (numbers.get('seeds') or 0, numbers.get('seeds_known') or numbers.get('seeds') or 0)}
        if need:
            self.s['mb'] = int(-(-need // 1000000))

    def start_try(self, number, candidate):
        self.numbers, self.candidate = None, candidate
        lead = self.s.pop('lead', None)
        self._loading()
        self.s.update(racing=None, hash=str(candidate.get('torrent_hash') or '').lower())
        if not lead or lead['row'] is not candidate:
            self.s['moved_at'] = self.now()
        if self.s['real']:      # the race's winner goes on with the numbers it had; any other version starts with none
            self.s['numbers'] = dict(lead) if lead and lead['row'] is candidate else {}
            self.s['mb'] = int(-(-self.s['numbers'].get('need', 0) // 1000000))
            if lead and lead['row'] is candidate and lead.get('size'):
                candidate = dict(candidate, size=lead['size'])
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
            said = 0
            if self.numbers is None and box and str(box[0] or '').strip().lower() == torrent_card.HEADING:
                info = torrent_card.parse(box[1])
                said = int(info['pct'] or 0)
                self.s['engine'] = {'pct': said, 'peers': info['peers'], 'seeds': info['seeds'], 'speed': info['speed']}
            if self.numbers is None and self.engine_read is not None and not said:      # every tick: on the PC the box is hidden, and a card that stopped reading at 1 % had a working swarm dropped
                own = self.engine_read.read()
                if own:
                    self.s['engine'] = own
            if self.numbers is None and self.s['real']:
                self._engines_way()
            if int(elapsed) // 3 != getattr(self, 'seen', -1) or took > 300:      # every 3 s, and whenever reading the box was slow
                self.seen = int(elapsed) // 3
                import flow_trace as trace
                trace.mark('p2p', 'tick', try_no=self.s.get('number'), elapsed_s=int(elapsed), limit_s=int(limit), box=repr(box)[:150] if box else 'none', read_ms=took, engine=self.s.get('engine') or '-')
            self.s.update(waited=int(elapsed), limit=int(limit), left=max(0, int(limit - elapsed)))
            self._publish()
        except Exception as error:
            __import__('quiet').note('peer card tick', error)

    def _engines_way(self):
        """The engine opens it itself (/play): its percentage is of the front and end pieces of this very file."""
        was = self.s['numbers']
        engine, need = self.s.get('engine') or {}, self.s['numbers'].get('need') if self.s['numbers'].get('own') else None
        if need is None and self.candidate is not None:
            need = self.need_of(self.candidate)
        if not engine:
            self.s['numbers'] = {'need': need, 'own': need is not None}
        else:
            seeds, everyone = (engine.get('seeds') or (0, 0))[1], (engine.get('peers') or (0, 0))[1]
            if 'connected' in engine:      # engine_progress adds the two; the second already has the seeds in it when a tracker counted them, so they are not added here
                everyone -= seeds
            self.s['numbers'] = {'need': need, 'own': need is not None, 'loaded': need * engine.get('pct', 0) / 100.0 if need else None, 'speed': engine.get('speed', 0) * 1024.0,
                                 'connected': engine['connected'] if engine.get('connected') is not None else None, 'known': max(seeds, everyone) or None}
        self.s['mb'] = int(-(-(need or 0) // 1000000))
        self._moved(self.s['numbers'], True, was)

    def end_try(self, code, a=0):
        if code == 'nopeers' and int((self.s.get('engine') or {}).get('connected') or 0) > 0:
            code = 'silent'      # people did answer, none of them sent anything
        self.s['history'].append({'label': self.s['label'], 'code': code, 'a': int(a or 0), 'number': self.s['number']})
        self.s['engine'] = {}
        self.s['ended'][self.s.get('hash') or 'try %d' % self.s['number']] = code
        if self.s['real']:
            self.s.update(numbers={}, mb=0)
        self._publish()

    def fail(self):
        self.s['mode'] = 'failed'
        self._publish()

    def close(self):
        try:
            for key in set(KEYS) | set(self.shown):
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
            if self.s['real']:      # Windows: its own card (board p2p-loader-01)
                import p2p_start
                values.update(p2p_start.view(self.s, self.now()))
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
