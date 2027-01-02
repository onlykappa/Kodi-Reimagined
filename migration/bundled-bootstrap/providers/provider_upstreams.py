"""Reviewed upstream inventory plus bounded observations. No automatic trust grants.

Pinned POV/Prism source is evidence of implementation, not live availability or
complete service coverage. Observed names cannot add a domain or install code.
"""
import json
import os
import re
import tempfile
import time
import threading
from urllib.parse import urlsplit
from file_lock import replace as atomic_replace

PRISM_PIN = '3ef39b8a0a185a3c9f1127a2b44f99f830299e2a'
EVIDENCE = {
    'prism': PRISM_PIN,
    'pov': '2c8390c6e65213853a862a00044597946b946132',
    'otaku': 'fcef5fc9673ed75e61c071b136b26663242f230d',
    'jacktook': '7b8a875958c42bc12831c8cc9f521e557d312a71',
}
PACK = {
    'animetosho': ('AnimeTosho', ('https://feed.animetosho.net',), 'anime', 'ready'),
    'mediafusion': ('MediaFusion', ('https://mediafusionfortheweebs.midnightignite.me',), 'search', 'configuration-required'),
    'therarbg': ('TheRARBG', ('https://therarbg.to',), 'site', 'ready'),
    'torrentfunk': ('TorrentFunk', ('https://www.torrentfunk.com',), 'site', 'ready'),
    'dmm': ('DMM', ('https://debridmediamanager.com',), 'search', 'registry-only'),
    'magnetdl': ('MagnetDL', ('https://magnetdl.co', 'https://magnetdl.app'), 'site', 'ready'),
    'showrss': ('ShowRSS', ('https://showrss.info',), 'episode', 'ready'),
    'nekobt': ('NekoBT', ('https://nekobt.to',), 'anime', 'ready'),
    'tsukihime': ('TsukiHime', ('https://api.tsukihime.org',), 'anime', 'ready'),
    'subsplease': ('SubsPlease', ('https://subsplease.org',), 'anime', 'ready'),
    'tokyotosho': ('TokyoTosho', ('https://www.tokyotosho.info',), 'anime', 'ready'),
}
ALIASES = {'tpb': 'apibay', 'thepiratebay': 'apibay', 'piratebay': 'apibay',
           'kickass': 'kick4ss', 'kickass2': 'kick4ss', 'kickasstorrents': 'kick4ss',
           'nyaasi': 'nyaa', 'torrentcsv': 'torrents-csv', 'torrentscsv': 'torrents-csv',
           'tokyotoshokan': 'tokyotosho', 'tgx': 'torrentgalaxy', 'yify': 'yts'}
# Reviewed 2026-12-28: .lol returned a 301 to .fun and our Lime reader
# extracted 40 real name/hash rows there. This is another address of the same
# provider, not a 33rd provider or proof that it answers on the owner's network.
REVIEWED_BACKUPS = {'limetorrents': ('https://www.limetorrents.fun',)}
# Historical per-service declarations retain their original evidence pins.
# Supplemental relationships below carry independently reviewed Round 2 pins.
DECLARED = {
    'jacktook': ('torrentio', 'comet'),
    'pov': ('animetosho', 'bitmagnet', 'comet', 'dmm', 'kick4ss', 'knaben',
            'mediafusion', 'meteor', 'nyaa', 'apibay', 'rutor', 'therarbg',
            'torlock', 'torrentdownload', 'torrentfunk', 'torrentgalaxy',
            'torrentio', 'torrentsdb', 'torz', 'zilean'),
    'prism': ('animetosho', 'dmm', 'mediafusion', 'torrentfunk',
              'magnetdl', 'showrss', 'nekobt', 'tsukihime', 'subsplease',
              'torrentio', 'comet', 'knaben', 'torrentsdb', 'meteor', 'zilean',
              'torz', 'bitmagnet', 'torrents-csv', 'apibay', 'yts', 'eztv',
              'bitsearch', 'torrentgalaxy', 'torlock', 'torrentdownload', 'kick4ss', 'nyaa'),
    'otaku': ('torrentio', 'nyaa', 'animetosho'),
}
# Jacktook is historical only; it is no longer an active backup.
DECLARED.pop('jacktook', None)
SUPPLEMENTAL = {'prism': {'tokyotosho': '3b85cc768a975dab03a9d9e9d70bc830d6f7508b',
                          'therarbg': '3b85cc768a975dab03a9d9e9d70bc830d6f7508b'}}
ADVISOR_ONLY = {'otaku': ('nekobt', 'tsukihime')}
REVIEW_PINS = {'pov': 'dcc953a0cbbefbab8fae6c48abcc3d641e4ab85f',
               'otaku': '042a5b60b495247fd6ea8de62fff7ff7e31e7f4b',
               'prism': '84f879beee80343cc78feaae392a9fbcf2a66312',
               'a4k': '3b85cc768a975dab03a9d9e9d70bc830d6f7508b'}
_LOCK = threading.RLock()
FILE = 'provider-upstreams.json'
MAX_BYTES, MAX_OBSERVATIONS, KEEP = 128 * 1024, 256, 7 * 86400


def _key(value):
    return re.sub('[^a-z0-9]', '', value.lower()) if isinstance(value, str) and len(value) <= 80 else ''


def inventory():
    import independent_sites
    from stream_providers import NAMES
    records = {}
    for adapter in independent_sites.SIMPLE + (independent_sites.Leet(),):
        origins = tuple(getattr(adapter, 'mirrors', ()) or (getattr(adapter, 'host', ''),))
        origins = tuple(dict.fromkeys(origins + REVIEWED_BACKUPS.get(adapter.name, ())))
        records[adapter.name] = {'id': adapter.name, 'name': NAMES.get(adapter.name, adapter.name),
                                 'origins': tuple(o for o in origins if approved_origin(o, origins)),
                                 'kind': 'existing', 'readiness': 'existing', 'adapter': adapter.name,
                                 'evidence': 'first-party-adapter'}
    for key, (name, origins, kind, readiness) in PACK.items():
        records[key] = {'id': key, 'name': name, 'origins': origins, 'kind': kind,
                        'readiness': readiness, 'adapter': key if key != 'dmm' else None,
                        'evidence': 'official-api-docs' if key == 'dmm' else 'public-rss-reference' if key == 'tokyotosho' else 'pinned-provider-source'}
    return records


def canonical(value):
    key = _key(value)
    if key in ALIASES:
        return ALIASES[key]
    for ident, entry in inventory().items():
        if key in (_key(ident), _key(entry['name'])):
            return ident
    return None


def approved_origin(value, allowed):
    try:
        p = urlsplit(value)
        origin = 'https://' + (p.hostname or '')
        return (p.scheme == 'https' and not p.username and not p.password
                and p.port in (None, 443) and not p.query and not p.fragment
                and p.path in ('', '/') and origin in tuple(allowed))
    except (ValueError, TypeError):
        return False


def service_ids():
    return set(inventory()) | set(DECLARED)


class Registry:
    def __init__(self, profile='', clock=time.time):
        self.clock = clock
        self.profile = profile
        self.path = os.path.join(str(profile), 'addon_data/service.kodi.ios.bootstrap', FILE) if profile else ''
        self.memory = []

    def _read(self):
        try:
            if not self.path:
                data = self.memory
            else:
                with open(self.path, 'rb') as f:
                    raw = f.read(MAX_BYTES + 1)
                data = json.loads(raw) if len(raw) <= MAX_BYTES else []
            known, services, now = inventory(), service_ids(), self.clock()
            return [{'service': r['service'], 'site': r['site'], 'at': r['at']}
                    for r in (data if isinstance(data, list) else [])[:MAX_OBSERVATIONS]
                    if isinstance(r, dict) and isinstance(r.get('service'), str) and r['service'] in services
                    and isinstance(r.get('site'), str) and r['site'] in known
                    and isinstance(r.get('at'), (int, float)) and 0 <= now - r['at'] <= KEEP]
        except (OSError, ValueError, TypeError):
            return []

    def observe(self, service, values):
        if not isinstance(service, str) or service not in service_ids() or not isinstance(values, (list, tuple)):
            return False
        if self.profile:
            try:
                import provider_discovery
                provider_discovery.observe(self.profile, service, values)
            except (OSError, ValueError, TypeError):
                pass
        sites = {canonical(v) for v in values[:120]} - {None}
        if not sites:
            return False
        from file_lock import exclusive
        import contextlib
        deadline = time.monotonic() + .25
        while True:
            part = None
            try:
                if self.path:
                    os.makedirs(os.path.dirname(self.path), exist_ok=True)
                with _LOCK, (exclusive(self.path + '.lock', blocking=False) if self.path else contextlib.nullcontext()):
                    rows = [r for r in self._read() if not (r['service'] == service and r['site'] in sites)]
                    rows += [{'service': service, 'site': key, 'at': self.clock()} for key in sorted(sites)]
                    rows = rows[-MAX_OBSERVATIONS:]
                    if not self.path:
                        self.memory = rows
                    else:
                        fd, part = tempfile.mkstemp(dir=os.path.dirname(self.path), prefix='.upstreams-')
                        with os.fdopen(fd, 'w', encoding='utf-8') as f:
                            json.dump(rows, f, allow_nan=False)
                        atomic_replace(part, self.path)
                    return True
            except (BlockingIOError, PermissionError):
                if time.monotonic() >= deadline:
                    return False
                time.sleep(.005)
            except (OSError, ValueError, TypeError):
                return False
            finally:
                if part and os.path.exists(part):
                    try:
                        os.remove(part)
                    except OSError:
                        pass

    def relationships(self, service):
        if not isinstance(service, str) or service not in service_ids():
            return []
        observed = {r['site']: r['at'] for r in self._read() if r['service'] == service}
        declared = set(DECLARED.get(service, ())) | set(SUPPLEMENTAL.get(service, {}))
        reported = set(ADVISOR_ONLY.get(service, ()))
        keys = declared | reported | set(observed)
        if service in inventory():
            keys.add(service)
        return [dict(inventory()[key], documented=key in declared, advisor_reported=key in reported,
                     observed_at=observed.get(key), coverage='partial',
                     evidence_revision=SUPPLEMENTAL.get(service, {}).get(key, EVIDENCE.get(service)) if key in declared else None) for key in sorted(keys)]

    def search(self, query='', service=None):
        rows = self.relationships(service) if service else list(inventory().values())
        query = str(query or '').strip().lower()[:100]
        return [dict(r) for r in rows if not query or query in (' '.join((r['id'], r['name']) + tuple(r['origins']))).lower()]


def reported_names(profile, service, record=None):
    import source_provenance
    import stream_providers
    record = stream_providers.load(profile).get(service, {}) if record is None else record
    observed = [r['name'] for r in Registry(profile).relationships(service)
                if r.get('observed_at') and r['id'] != service]
    names = source_provenance.names(list(record.get('origin_sites') or []) + observed)
    return [name for name in names if canonical(name) != service]


def settings_rows(profile, query='', service=None):
    """Ready for the beta's Settings list; no network or page-generation side effects."""
    import source_health
    import stream_providers
    health = source_health.Health(os.path.join(str(profile), 'addon_data/service.kodi.ios.bootstrap/source-health.json'))
    disabled = stream_providers.off_keys(profile)
    rows = Registry(profile).search(query, service)
    existing = {canonical(r['name']) or r['name'].lower() for r in rows}
    for name in reported_names(profile, service) if service else []:
        key = canonical(name)
        if (key or name.lower()) in existing or (query and query.lower() not in name.lower()):
            continue
        row = inventory().get(key)
        rows.append(dict(row) if row else {'id': 'reported-' + _key(name), 'name': name,
                    'origins': (), 'kind': 'reported', 'readiness': 'reported-only', 'documented': False})
    return [dict(r, off=r['id'] in disabled, health=health.state(r['id'])) for r in rows]
