"""Review queue for reported upstream names. Approval never grants network trust."""
import re
import time
import threading

import catalogue_drive_sync as storage
import catalogue_refresh as records

FILE = 'provider-discovery.json'
MAX_ITEMS = 256
SERVICES = ('torrentio', 'torrentsdb', 'knaben', 'comet', 'mediafusion', 'meteor', 'torz', 'sootio', 'zilean')
REFERENCES = (
    ('torrentio', 'https://torrentio.strem.fun/configure', 'torrentio'),
    ('comet', 'https://raw.githubusercontent.com/g0ldyy/comet/main/README.md', 'comet'),
)


def label(value):
    if not isinstance(value, str):
        return ''
    value = value.strip()
    return value if (re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9 ._+-]{0,63}', value)
                     and not re.search(r'[A-Za-z0-9_-]{24,}', value)) else ''


def identity(value):
    return re.sub('[^a-z0-9]', '', label(value).lower())


def rows(profile, decision=None):
    value = storage.read(profile, FILE).get('items', {})
    if not isinstance(value, dict):
        return []
    result = []
    for key, item in list(value.items())[:MAX_ITEMS]:
        if (isinstance(item, dict) and key == identity(item.get('name')) and key
                and item.get('decision') in ('pending', 'approved', 'denied')):
            if decision is None or item['decision'] == decision:
                result.append(dict(item, id=key, integration='reader-review-required', active=False))
    return sorted(result, key=lambda row: (row['decision'] != 'pending', row['name'].lower()))


def observe(profile, service, names, evidence='reported-response', now=None):
    if service not in SERVICES or not isinstance(names, (list, tuple)):
        return 0
    import provider_upstreams
    now = time.time() if now is None else now
    candidates = {identity(name): label(name) for name in names[:120] if label(name)}
    # A result from a source already integrated is useful provenance, not a new provider.
    inventory = provider_upstreams.inventory()
    candidates = {key: name for key, name in candidates.items()
                  if not inventory.get(provider_upstreams.canonical(name), {}).get('adapter')}
    count = [0]
    def change(value):
        items = value.setdefault('items', {})
        if not isinstance(items, dict):
            items = value['items'] = {}
        for key, name in candidates.items():
            if not key or key not in items and len(items) >= MAX_ITEMS:
                continue
            old = items.get(key) if isinstance(items.get(key), dict) else {}
            sources = old.get('services') if isinstance(old.get('services'), dict) else {}
            sources[service] = {'at': now, 'evidence': evidence, 'certainty': 'PROVEN',
                                'scope': 'declared-or-reported-name-only'}
            items[key] = dict(old, name=name, decision=old.get('decision', 'pending'),
                             first_seen=old.get('first_seen', now), last_seen=now, services=sources)
            count[0] += 1
    if candidates:
        records.update(profile, change, name=FILE)
    return count[0]


def decide(profile, key, decision):
    if decision not in ('approved', 'denied', 'pending') or key != identity(key):
        raise ValueError('Invalid source review decision')
    def change(value):
        item = value.get('items', {}).get(key)
        if not isinstance(item, dict):
            raise ValueError('Unknown source candidate')
        item.update(decision=decision, decided_at=time.time())
    records.update(profile, change, name=FILE)


def extract(text, kind):
    """Parse public declarations as data; never execute upstream code or adopt URLs."""
    if not isinstance(text, str) or len(text) > 512 * 1024:
        raise ValueError('Invalid upstream declaration')
    if kind == 'torrentio':
        match = re.search(r'Currently supports\s+(.{1,8000}?)</', text, re.S | re.I)
        if not match:
            raise ValueError('Provider declaration changed')
        names = re.findall(r'([A-Za-z0-9][A-Za-z0-9 ._+-]{0,63})\s*\(\+\)', match.group(1))
    elif kind == 'comet':
        match = re.search(r'Supported Scrapers:\s*([^\r\n]{1,4000})', text)
        if not match:
            raise ValueError('Scraper declaration changed')
        names = [part.strip().strip('*') for part in match.group(1).split(',')]
    else:
        raise ValueError('Unreviewed declaration source')
    return sorted({label(name) for name in names if label(name)})


def refresh(profile, cancel=lambda: False, fetch=None, clock=time.monotonic, sleep=time.sleep):
    import hosted_sources
    import torrent_gate
    if cancel():
        return {'status': 'stopped', 'requests': 0}
    with torrent_gate.search(profile=profile) as gate:
        if not gate.ok():
            return {'status': 'not-allowed', 'requests': 0}
        return _refresh(profile, lambda: cancel() or not gate.ok(),
                        gate.guard(fetch or hosted_sources.default_fetch), clock, sleep)


def _refresh(profile, cancel, fetch, clock, sleep):
    import hosted_sources
    import stremio_source
    before = storage.read(profile, FILE)
    if time.time() < settings_read(profile).get('not_before', 0):
        return {'status': 'waiting', 'requests': 0}
    result = {'status': 'review-updated', 'requests': 0, 'observations': 0}
    read = hosted_sources.bounded_fetch(fetch or hosted_sources.default_fetch, cancel, clock() + 20, clock)
    for index, (service, url, kind) in enumerate(REFERENCES):
        if cancel():
            result['status'] = 'stopped'
            break
        if index:
            end = clock() + 2
            while clock() < end and not cancel():
                sleep(min(.1, end - clock()))
        if cancel():
            result['status'] = 'stopped'
            break
        try:
            result['requests'] += 1
            response = read(url, timeout=8)
            if cancel():
                result['status'] = 'stopped'
                break
            if response.get('status') != 200:
                result['status'] = 'source-unavailable'
                if response.get('status') in (403, 429):
                    wait = stremio_source.retry_after(response.get('headers')) or 900
                    records.update(profile, lambda value: value.update(not_before=time.time() + wait), name=FILE)
                    break
                continue
            names = extract(response.get('body', ''), kind)
            result['observations'] += observe(profile, service, names, evidence='public-declaration')
        except hosted_sources.Stop:
            result['status'] = 'stopped' if cancel() else 'time-limit'
            break
        except (ValueError, OSError):
            result['status'] = 'declaration-needs-review'
    records.update(profile, lambda value: value.update(last_check=time.time(), last_result=result), name=FILE)
    return result


def settings(profile, **changes):
    def change(value):
        value.setdefault('enabled', False)
        for key in ('requested', 'handled', 'stop', 'next_at', 'not_before'):
            if type(value.get(key)) not in (int, float):
                value[key] = 0
        value.update(changes)
    return records.update(profile, change, name=FILE)


def request(profile):
    return records.update(profile, lambda value: value.update(requested=settings_read(profile).get('requested', 0) + 1), name=FILE)


def stop(profile):
    return records.update(profile, lambda value: value.update(stop=settings_read(profile).get('stop', 0) + 1), name=FILE)


def settings_read(profile):
    value = storage.read(profile, FILE)
    return {key: value.get(key, 0) if type(value.get(key, 0)) in (int, float) else 0
            for key in ('requested', 'handled', 'stop', 'next_at', 'not_before')}


def get_state(profile):
    value = storage.read(profile, FILE)
    entries = rows(profile)
    return {'enabled': value.get('enabled') is True, 'running': value.get('running') is True,
            'last_check': value.get('last_check', 0), 'last_result': value.get('last_result', {}),
            'pending': sum(row['decision'] == 'pending' for row in entries), 'rows': entries}


class Worker:
    def __init__(self, profile, abort=lambda: False, wall=time.time):
        self.profile, self.abort, self.wall = profile, abort, wall
        self.thread = None

    def step(self):
        if self.abort() or self.thread and self.thread.is_alive():
            return 3
        options = dict(storage.read(self.profile, FILE), **settings_read(self.profile))
        manual = options['requested'] > options['handled']
        now = self.wall()
        if now < options['not_before'] or not (manual or options.get('enabled') is True and now >= options['next_at']):
            return 3
        generation = options['stop']
        settings(self.profile, running=True, handled=options['requested'], next_at=now + 7 * 86400)
        def canceled():
            return self.abort() or settings_read(self.profile)['stop'] != generation
        def work():
            try:
                refresh(self.profile, cancel=canceled)
            except Exception:
                settings(self.profile, last_result={'status': 'review-unavailable'})
            finally:
                settings(self.profile, running=False)
        self.thread = threading.Thread(target=work, name='provider-discovery-review', daemon=True)
        self.thread.start()
        return 3
