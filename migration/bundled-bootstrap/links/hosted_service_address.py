"""Reviewed Sootio origins and explicit repair, no account configuration stored.

The developer's move announcement names sooti.click and the old sooti.info.
Manifest identity proves a service endpoint, never a working media file.
"""
import json
import time
from urllib.parse import urlsplit

HOSTS = ('sooti.click', 'sooti.info')
IDENTITY = 'com.sootio.debrid-search'
MEMORY = 'service:sootio'


def base(profile=None):
    import free_http
    import proven_addresses
    for host, _ in proven_addresses.known(free_http.data_folder(profile), MEMORY):
        if host in HOSTS:
            return 'https://' + host
    return 'https://' + HOSTS[0]


def refresh(profile, fetch, cancel=None, clock=time.monotonic, until=None):
    """At most two reviewed manifests, within six seconds. Never guesses domains.

    Only the canonical host is retained. A redirect outside the reviewed set is
    not adopted, even when a copied manifest claims the expected identity.
    """
    import free_http
    import proven_addresses
    end = min(clock() + 6, until) if until is not None else clock() + 6
    last = {'status': 'unavailable', 'http': 0, 'requests': 0}
    for host in HOSTS:
        if (cancel and cancel()) or clock() >= end:
            return dict(last, status='stopped' if cancel and cancel() else 'time-limit')
        url = 'https://' + host + '/manifest.json'
        response = fetch(url, headers={'Accept': 'application/json'}, timeout=min(3, end - clock()))
        last.update(http=response.get('status') or 0, requests=last['requests'] + 1)
        if cancel and cancel():      # an answer in hand is read even at the limit; the loop asks nothing more after it
            return dict(last, status='stopped')
        try:
            final = urlsplit(response.get('final') or url)
            valid = (final.scheme == 'https' and final.hostname in HOSTS and final.port in (None, 443)
                and not final.username and not final.password and not final.query and not final.fragment and final.path == '/manifest.json')
        except ValueError:
            valid = False
        if not valid:
            return dict(last, status='address-review-needed')
        if last['http'] in (401, 403, 429):
            # Do not try another origin to evade a refusal or rate limit.
            import stremio_source
            return dict(last, status='refused', retry_after=stremio_source.retry_after(response.get('headers')) or 900)
        try:
            text = response.get('body') or ''
            if last['http'] != 200 or len(text) > 65536:
                continue
            manifest = json.loads(text)
            resources = [r if isinstance(r, str) else r.get('name') for r in manifest.get('resources', [])]
            if manifest.get('id') != IDENTITY or 'stream' not in resources or 'movie' not in manifest.get('types', []):
                last['status'] = 'manifest-refused'
                continue
        except (ValueError, TypeError, AttributeError):
            if last['http'] == 200:
                last['status'] = 'manifest-refused'
            continue
        proven_addresses.note(free_http.data_folder(profile), MEMORY, final.hostname)
        return dict(last, status='service-reachable', origin='https://' + final.hostname)
    return last
