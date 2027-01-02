"""Anonymous address probes, validated routes, and owner-only pack configuration."""
import http.client
import ipaddress
import json
import os
import socket
import ssl
import time
from urllib.parse import urljoin, urlsplit
from urllib.error import HTTPError

import provider_upstreams

FILE = 'provider-addresses.json'
MAX_BYTES = 2 * 1024 * 1024
KEEP_ROUTE = 30 * 86400      # a check that works keeps a new address in use, one that fails looks again; not seen for this long, the site's own address comes first again


def path(profile, name=FILE):
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap', name)


def load(profile, name=FILE):
    try:
        with open(path(profile, name), encoding='utf-8') as handle:
            data = json.loads(handle.read(65537))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def configuration(profile):
    value = load(profile, 'provider-pack-config.json').get('mediafusion')
    return {'mediafusion': value} if isinstance(value, str) and len(value) <= 4096 else {}


def configure(profile, value):
    import private_file
    import re
    if not isinstance(value, str) or len(value) > 4096 or (value and not re.fullmatch(r'[A-Za-z0-9_.~%-]+', value)):
        raise ValueError('Invalid provider configuration')
    return private_file.write(path(profile, 'provider-pack-config.json'), json.dumps({'mediafusion': value}))


def valid(site, origin):
    import provider_address_search as search
    record = provider_upstreams.inventory().get(site)
    return bool(record and site not in search.EXCLUDED and search._origin(origin) == origin
                and search._same_brand(site, origin, record))


def origins(site, profile, known, data=None):
    row = (load(profile) if data is None else data).get(site) or {}
    if not isinstance(row, dict):
        return tuple(known)
    origin = row.get('origin')
    at = row.get('at')
    if isinstance(at, (int, float)) and 0 <= time.time() - at < KEEP_ROUTE and valid(site, origin):
        return tuple(dict.fromkeys((origin,) + tuple(known)))
    return tuple(known)


def remember(site, profile, result):
    """Only a parser-verified candidate can become the current anonymous route."""
    import private_file
    from file_lock import exclusive
    origin = result.get('origin')
    if result.get('status') != 'new-address-found' or not valid(site, origin):
        return False
    target = path(profile)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with exclusive(target + '.lock'):
        data = {key: row for key, row in load(profile).items()
                if key in provider_upstreams.inventory() and isinstance(row, dict)}
        data[site] = {'origin': origin, 'at': time.time(), 'evidence': {'redirect': 'redirect-and-parser', 'proven': 'proven-before-and-parser'}.get(result.get('evidence'), 'reviewed-publisher-and-parser')}
        saved = private_file.write(target, json.dumps(data, allow_nan=False))
    import proven_addresses
    proven_addresses.note(data_folder(profile), 'p2p:' + site, origin)
    return saved


def current(site, profile):
    """The new address in use for this site, '' when it is asked at its own."""
    known = provider_upstreams.inventory().get(site, {}).get('origins', ())
    first = (origins(site, profile, known) or ('',))[0]
    return first if first not in known else ''


def settle(site, profile, origin):
    """After a check: `origin` (current()) was in use and it worked, so it stays in use; '' = the site's own address works again, so the new one goes."""
    import private_file
    from file_lock import exclusive
    target = path(profile)
    if not os.path.isfile(target):
        return
    with exclusive(target + '.lock'):
        data = load(profile)
        if not isinstance(data.get(site), dict) or (origin and data[site].get('origin') != origin):
            return
        if origin:
            data[site]['at'] = time.time()
        else:
            data.pop(site)
        private_file.write(target, json.dumps(data, allow_nan=False))
    if origin:
        import proven_addresses
        proven_addresses.note(data_folder(profile), 'p2p:' + site, origin)


def data_folder(profile):
    """The app's data folder inside Kodi's userdata folder: where the sign-ins and the P2P switch are, so what torrent_gate and debrid_pick are given. None (the
    running app's own) when there is no userdata folder. Handing them the userdata folder itself finds no sign-in and no switch, and everything is refused."""
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap') if profile else None


def routed_fetch(site, fetch, profile):
    known = provider_upstreams.inventory().get(site, {}).get('origins', ())
    choices = origins(site, profile, known)
    if not choices or choices == known:
        return fetch
    def read(url, timeout):
        import torrent_gate
        p = urlsplit(url)
        if 'https://' + p.netloc not in known:
            return fetch(url, timeout)
        target = choices[0] + (p.path or '/') + ('?' + p.query if p.query else '')
        with torrent_gate.search(fetch, profile=data_folder(profile)) as gate:
            return gate.guard(public_fetch)(target, timeout)[1]
    return read


def public_fetch(url, timeout, follow_redirects=True):
    """No proxy, cookies or accounts; pin a public DNS answer for every HTTPS hop."""
    end = time.monotonic() + min(10, max(.001, timeout))
    for _ in range(5):
        p = urlsplit(url)
        if p.scheme != 'https' or not p.hostname or p.username or p.password or p.port not in (None, 443) or p.fragment:
            raise ValueError('Invalid public address')
        answers = socket.getaddrinfo(p.hostname, 443, type=socket.SOCK_STREAM)
        addresses = list(dict.fromkeys(a[4][0] for a in answers))
        if not addresses or any(not ipaddress.ip_address(a).is_global or ipaddress.ip_address(a).is_multicast for a in addresses):
            raise ValueError('Non-public address')
        left = end - time.monotonic()
        if left <= 0:
            raise TimeoutError('Address probe deadline')
        # Connect to the address just checked; SNI/certificate remain the real name.
        context = ssl.create_default_context()
        connection = http.client.HTTPSConnection(p.hostname, timeout=left, context=context)
        raw = socket.create_connection((addresses[0], 443), timeout=left)
        try:
            connection.sock = context.wrap_socket(raw, server_hostname=p.hostname)
            connection.request('GET', (p.path or '/') + ('?' + p.query if p.query else ''), headers={'User-Agent': 'KodiReimagined', 'Accept': '*/*'})
            response = connection.getresponse()
            if response.status in (301, 302, 303, 307, 308):
                if not follow_redirects:
                    raise HTTPError(url, response.status, '', dict(response.getheaders()), None)
                url = urljoin(url, response.getheader('Location') or '')
                continue
            if not 200 <= response.status < 300:
                raise HTTPError(url, response.status, '', dict(response.getheaders()), None)
            body = bytearray()
            while len(body) <= MAX_BYTES:
                left = end - time.monotonic()
                if left <= 0:
                    raise TimeoutError('Address probe deadline')
                connection.sock.settimeout(left)
                chunk = response.read1(min(65536, MAX_BYTES + 1 - len(body)))
                if not chunk:
                    break
                body.extend(chunk)
            if len(body) > MAX_BYTES:
                raise ValueError('Provider response too large')
            return url, body.decode('utf-8', 'replace')
        finally:
            connection.close()
            raw.close()
    raise ValueError('Too many redirects')


def repair(profile, site, adapter, cancel=lambda: False):
    """Run under the existing VPN pass; keep server waits and account boundaries."""
    import provider_round2
    import provider_address_search
    import provider_recovery
    import torrent_gate
    with torrent_gate.search(profile=data_folder(profile)) as gate:
        if not gate.ok():
            return {'site': site, 'status': 'offline', 'origin': ''}
        def fetch(url, timeout):
            import source_contract
            if cancel():
                raise source_contract.Outcome(source_contract.CANCELED)
            return gate.guard(public_fetch)(url, timeout)
        fetch.gate_session = gate           # one pass for the whole search: nothing below opens a second one
        import stream_providers
        client = adapter.client() if callable(getattr(adapter, 'client', None)) else adapter
        request = stream_providers.sample_for(adapter)[1] or {}
        result = provider_round2.repair_address(site, profile, fetch,
                    provider_address_search.make_probe(client, request, fetch), cancel=cancel)
        if gate.ok() and not cancel() and remember(site, profile, result):
            provider_recovery.default(profile).event(site, 'address-found')
            result['applied'] = True
        elif gate.ok() and not cancel() and result.get('status') == 'known-working' and current(site, profile):
            settle(site, profile, '')       # its own address answers again: back to that one
            result['applied'] = True
        return result
