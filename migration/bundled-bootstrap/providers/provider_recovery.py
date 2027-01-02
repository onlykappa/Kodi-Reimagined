"""The history of what each source answered: small, bounded, and only from a fixed vocabulary (no address, title or message).

It never invents a host or asks anything itself. A search that answered is never reported as successful playback.
"""
import contextlib
import json
import math
import os
import tempfile
import threading
import time
from file_lock import replace as atomic_replace

import source_contract as contract
from stream_providers import NAMES
import sootio_http

FILE = 'provider-recovery.json'
MAX_EVENTS = 96
MAX_BYTES = 128 * 1024
KEEP = 7 * 86400
EXTRA_NAMES = {'jacktook': 'Jacktook',      # taken out in 1.4; records saved before still have a name
               'pov': 'POV', 'otaku': 'Otaku', 'prism': 'Prism',
               'local': 'Direct search', '111477': '111477', 'sootio': 'Sootio',
               '4khdhub': '4KHDHub', 'archive': 'Internet Archive'}
EXTRA_NAMES.update({sootio_http.hosted_key(key): label for key, label, _ in sootio_http.PROVIDERS})
ROUTES = ('direct', 'fallback', 'hosted')
EVENTS = ('waiting', 'account', 'parser', 'offline', 'expired', 'empty', 'ready',
          'recovered', 'alternative', 'retry', 'address-found')
_lock = threading.RLock()


def names():
    return dict(NAMES, **EXTRA_NAMES)


def route_for(source):
    if source in ('pov', 'otaku', 'prism'):
        return 'fallback'
    if source == 'sootio' or source in {sootio_http.hosted_key(key) for key, _, _ in sootio_http.PROVIDERS}:
        return 'hosted'
    return 'direct'


def profile_path(profile):
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap', FILE)


class Recovery:
    def __init__(self, path='', clock=time.time):
        self.path, self.clock = str(path), clock
        self.memory = {'events': [], 'sources': {}}

    def _load(self):
        if not self.path:
            return json.loads(json.dumps(self.memory))
        try:
            with open(self.path, 'rb') as f:
                raw = f.read(MAX_BYTES + 1)
            data = json.loads(raw) if len(raw) <= MAX_BYTES else {}
            if not isinstance(data, dict):
                return {'events': [], 'sources': {}}
            return {'events': data.get('events') if isinstance(data.get('events'), list) else [],
                    'sources': data.get('sources') if isinstance(data.get('sources'), dict) else {}}
        except (OSError, ValueError, TypeError):
            return {'events': [], 'sources': {}}

    def _change(self, update):
        # Interpreters and processes merge while holding one cross-process lock.
        # A busy profile cannot hold a playback request indefinitely.
        from file_lock import exclusive
        end = time.monotonic() + .25
        while True:
            try:
                if self.path:
                    os.makedirs(os.path.dirname(self.path), exist_ok=True)
                with _lock, (exclusive(self.path + '.lock', blocking=False) if self.path else contextlib.nullcontext()):
                    data = self._load()
                    known = names()
                    data['events'] = [_clean_event(e) for e in data['events'] if _valid_event(e, known)]
                    data['sources'] = {k: _clean_source(v) for k,v in data['sources'].items() if k in known and isinstance(v,dict)}
                    update(data)
                    now, known = self.clock(), names()
                    data['events'] = [_clean_event(e) for e in data['events'] if _valid_event(e, known)
                                      and 0 <= now - e['at'] <= KEEP][-MAX_EVENTS:]
                    data['sources'] = {k: _clean_source(v) for k, v in data['sources'].items() if k in known and isinstance(v, dict)}
                    if not self.path:
                        self.memory = data
                        return True
                    fd, part = tempfile.mkstemp(dir=os.path.dirname(self.path), prefix='.recovery-')
                    try:
                        with os.fdopen(fd, 'w', encoding='utf-8') as f:
                            json.dump(data, f, separators=(',', ':'), allow_nan=False)
                        atomic_replace(part, self.path)
                    finally:
                        if os.path.exists(part):
                            os.remove(part)
                    return True
            except (BlockingIOError, PermissionError):
                if time.monotonic() >= end:
                    return False
                time.sleep(.005)
            except (OSError, ValueError, TypeError):
                return False

    def event(self, source, event, outcome='ok', until=0, previous=None):
        if not isinstance(source, str) or source not in names() or event not in EVENTS or outcome not in contract.OUTCOMES:
            return False
        if outcome == contract.CANCELED:
            return False
        now = self.clock()
        try:
            until = float(until or 0)
            until = max(0, min(until, now + 86400)) if math.isfinite(until) else 0
        except (ValueError, TypeError):
            until = 0
        item = {'source': source, 'route': route_for(source), 'event': event,
                'outcome': outcome, 'at': now, 'until': until}
        if previous in names():
            item['previous'] = previous
        def update(data):
            entry = data['sources'].setdefault(source, {})
            if event == 'ready' and entry.get('failed'):
                item['event'] = 'recovered'
            if event in ('ready', 'recovered'):
                entry['failed'] = False
            elif outcome not in (contract.OK, contract.EMPTY):
                entry['failed'] = True
            entry.update(event=item['event'], outcome=outcome, at=now, until=until)
            last = next((e for e in reversed(data['events']) if e.get('source') == source), None)
            if (last and last.get('event') == item['event'] and last.get('outcome') == outcome
                    and now - last.get('at', 0) < 60):
                data['events'].remove(last)
                data['events'].append(dict(item))
            else:
                data['events'].append(dict(item))
        return self._change(update)

    def outcome(self, source, outcome, until=0):
        event = {contract.OK: 'ready', contract.EMPTY: 'empty', contract.OFFLINE: 'offline',
                 contract.TIMEOUT: 'offline', contract.ACCOUNT_REQUIRED: 'account',
                 contract.UNSUPPORTED: 'parser', contract.EXPIRED: 'expired',
                 contract.REFUSED: 'waiting', contract.USED_UP: 'waiting'}.get(outcome)
        return self.event(source, event, outcome, until) if event else False

    def events(self, source=None, limit=MAX_EVENTS):
        now, known = self.clock(), names()
        return [_clean_event(e) for e in reversed(self._load()['events']) if _valid_event(e, known)
                and 0 <= now - e['at'] <= KEEP and (source is None or e['source'] == source)][:max(0, min(MAX_EVENTS, limit))]


def _valid_event(e, known):
    return (isinstance(e, dict) and isinstance(e.get('source'), str) and e['source'] in known
            and isinstance(e.get('route'), str) and e['route'] in ROUTES
            and isinstance(e.get('event'), str) and e['event'] in EVENTS
            and isinstance(e.get('outcome'), str) and e['outcome'] in contract.OUTCOMES
            and isinstance(e.get('at'), (int, float)) and math.isfinite(e['at'])
            and isinstance(e.get('until'), (int, float)) and math.isfinite(e['until']))


def _clean_event(e):
    out = {k: e[k] for k in ('source', 'route', 'event', 'outcome', 'at', 'until')}
    if isinstance(e.get('previous'), str) and e['previous'] in names():
        out['previous'] = e['previous']
    return out


def _clean_source(entry):
    out = {}
    for key in ('at', 'until'):
        if isinstance(entry.get(key), (int, float)) and math.isfinite(entry[key]): out[key] = entry[key]
    if entry.get('event') in EVENTS: out['event'] = entry['event']
    if entry.get('outcome') in contract.OUTCOMES: out['outcome'] = entry['outcome']
    if isinstance(entry.get('failed'), bool): out['failed'] = entry['failed']
    return out


def default(profile=None):
    try:
        if profile is None:
            import own_providers
            profile = own_providers.profile_dir()
        return Recovery(profile_path(profile)) if profile else Recovery()
    except Exception:
        return Recovery()
