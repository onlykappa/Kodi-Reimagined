"""stremio_addon: a protocol adapter for ONE Stremio addon the owner chose (a manifest URL typed into Settings). Written from the public addon protocol
(manifest.json, /stream/<type>/<id>.json, behaviorHints); no code taken from Sootio or any other addon, and it knows nothing about what any addon scrapes.

What it does: reads the manifest, checks the addon answers `stream` for movies or series with IMDb ids, asks for one movie or one episode, and turns the
`streams` list into candidates for the existing picker (provider_fallback.normalize shape). What it does NOT do: supply headers, subtitles, episode matching or
a proxy the addon does not return; run a Cloudflare solver; use a proxy; or log the manifest URL (it can carry the owner's keys in its path).

Pure Python 3.8, no Kodi imports. `fetch(url, headers, timeout, cancel)` is injected (tests use a local mock addon)."""
import hashlib
import json
import re
import time
import urllib.parse
import urllib.request

MANIFEST_SECONDS = 8
STREAM_SECONDS = 12
MAX_BODY = 2 * 1024 * 1024
MAX_STREAMS = 40
MAX_PARSED_STREAMS = 520
MAX_REDIRECTS = 3
LOCAL_HOSTS = ('localhost', '127.0.0.1', '[::1]', '::1')
TYPES = {'movie': 'movie', 'episode': 'series'}
QUALITY = re.compile(r'(?i)(2160p|1440p|1080p|720p|480p|4k)')
SXXEYY = re.compile(r'(?i)\bS(\d{1,2})[ ._-]?E(\d{1,3})\b|\b(\d{1,2})x(\d{2,3})\b')
# 'rarUrls' / 'zipUrls' are the protocol's fields for COMPRESSED archives (a stream that is a .rar or .zip to unpack); they have nothing to do with the Internet Archive, whose streams
# are ordinary video files at archive.org and are kept. A plain URL that ends in a compressed-archive extension is dropped for the same reason.
SKIPPED = ('notWebReady', 'ytId', 'externalUrl', 'nzbUrl', 'rarUrls', 'zipUrls', 'compressed', 'infoHash', 'no_url', 'bad_url', 'bad_headers')
COMPRESSED = re.compile(r'(?i)\.(rar|zip|7z|tar|gz|tgz|r\d\d)$')


class AddonError(Exception):
    """`kind` is one of: bad_url, config_needed, unsupported, offline, timeout, refused, layout, canceled. `str()` is safe to show or log (never the URL)."""

    def __init__(self, kind, text=''):
        Exception.__init__(self, kind + (': ' + text if text else ''))
        self.kind = kind


# ---- the manifest URL: a secret ----
def parse_manifest_url(text):
    """-> (manifest_url, base). Accepts https://host/.../manifest.json or stremio://...; http only for this computer. No user:pass in it."""
    raw = str(text or '').strip()
    if raw.lower().startswith('stremio://'):
        raw = 'https://' + raw[len('stremio://'):]
    parts = urllib.parse.urlsplit(raw)
    local = (parts.hostname or '') in LOCAL_HOSTS
    if parts.scheme not in ('https', 'http') or not parts.hostname or parts.username or parts.password or (parts.scheme == 'http' and not local):
        raise AddonError('bad_url', 'an https address ending in /manifest.json')
    if not parts.path.endswith('/manifest.json') or parts.fragment:
        raise AddonError('bad_url', 'the address must end in /manifest.json')
    base = urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path[:-len('/manifest.json')], '', ''))
    return urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, parts.query, '')), base


def label(manifest_url):
    """What logs and the Settings row may show: the host and a short tag, never the path or query (that is where the keys live)."""
    parts = urllib.parse.urlsplit(str(manifest_url or ''))
    return '%s#%s' % (parts.hostname or '?', hashlib.sha256(str(manifest_url or '').encode()).hexdigest()[:6])


def redact(text, *secrets):
    """Takes every known secret (manifest URL, its base, its path) and any https URL out of a line before it is logged."""
    out = str(text)
    for secret in secrets:
        for piece in (secret, urllib.parse.urlsplit(str(secret)).path.strip('/')):
            if piece and len(piece) > 6:
                out = out.replace(piece, '[addon]')
    return re.sub(r'(?i)https?://[^\s"\'<>|]+', '[URL]', out)


# ---- the network ----
class _Hops(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urllib.parse.urlsplit(newurl).scheme not in ('http', 'https'):
            raise AddonError('refused', 'redirect to another kind of address')
        return urllib.request.HTTPRedirectHandler.redirect_request(self, req, fp, code, msg, headers, newurl)


def default_fetch(url, headers=None, timeout=STREAM_SECONDS, cancel=None):
    if cancel and cancel():
        raise AddonError('canceled')
    opener = urllib.request.build_opener(_Hops)
    req = urllib.request.Request(url, headers=dict({'User-Agent': 'KodiReimagined', 'Accept': 'application/json'}, **(headers or {})))
    try:
        with opener.open(req, timeout=timeout) as resp:
            body = resp.read(MAX_BODY + 1)
    except AddonError:
        raise
    except urllib.error.HTTPError as error:
        raise AddonError('refused' if error.code in (401, 403, 429) else 'offline', 'HTTP %d' % error.code)
    except (urllib.error.URLError, OSError) as error:
        raise AddonError('timeout' if 'timed out' in str(error) else 'offline', type(error).__name__)
    if len(body) > MAX_BODY:
        raise AddonError('layout', 'answer too large')
    if cancel and cancel():
        raise AddonError('canceled')
    return body.decode('utf-8', 'replace')


def _json(text, what):
    try:
        data = json.loads(text)
    except ValueError:
        raise AddonError('layout', what + ' is not JSON')
    if not isinstance(data, dict):
        raise AddonError('layout', what + ' is not an object')
    return data


# ---- discovery ----
def read_manifest(manifest_url, fetch=default_fetch, cancel=None):
    """-> {'name', 'version', 'types', 'prefixes'} for the stream resource, or raises AddonError (unsupported / config_needed)."""
    data = _json(fetch(manifest_url, None, MANIFEST_SECONDS, cancel), 'manifest')
    hints = data.get('behaviorHints') if isinstance(data.get('behaviorHints'), dict) else {}
    if hints.get('configurationRequired'):
        raise AddonError('config_needed', 'the addon says it must be configured first (use its own configure page to make a new address)')
    types, prefixes, found = set(), set(), False
    for res in data.get('resources') or []:
        if res == 'stream':
            found = True
            types.update(data.get('types') or [])
            prefixes.update(data.get('idPrefixes') or [])
        elif isinstance(res, dict) and res.get('name') == 'stream':
            found = True
            types.update(res.get('types') or data.get('types') or [])
            prefixes.update(res.get('idPrefixes') or data.get('idPrefixes') or [])
    if not found:
        raise AddonError('unsupported', 'the addon offers no stream resource')
    types &= set(TYPES.values())
    if not types:
        raise AddonError('unsupported', 'the addon streams neither movies nor series')
    if prefixes and not any(p == 'tt' or p.startswith('tt') for p in prefixes):
        raise AddonError('unsupported', 'the addon does not use IMDb ids')
    return {'name': str(data.get('name') or '')[:60], 'version': str(data.get('version') or '')[:20], 'types': sorted(types), 'prefixes': sorted(prefixes)}


def stream_url(base, request, info):
    """The addon's stream address for one movie or one episode, or raises AddonError('unsupported')."""
    kind = TYPES.get(request.get('media_type') or 'movie')
    imdb = str(request.get('imdb') or '')
    if kind not in info['types']:
        raise AddonError('unsupported', 'the addon does not stream ' + kind)
    if not re.fullmatch(r'tt\d{5,9}', imdb):
        raise AddonError('unsupported', 'no IMDb id for this title')
    if kind == 'series':
        try:
            imdb += ':%d:%d' % (int(request['season']), int(request['episode']))
        except (KeyError, TypeError, ValueError):
            raise AddonError('unsupported', 'no season and episode')
    return '%s/stream/%s/%s.json' % (base, kind, urllib.parse.quote(imdb, safe=':'))


# ---- the answer -> candidates ----
def _headers(hints):
    """behaviorHints.proxyHeaders.request only, as the protocol defines it. Anything odd drops the stream (never guessed)."""
    proxy = hints.get('proxyHeaders')
    if proxy is None:
        return {}
    request = proxy.get('request') if isinstance(proxy, dict) else None
    if not isinstance(request, dict) or len(request) > 8:
        raise ValueError('headers')
    out = {}
    for key, value in request.items():
        if not isinstance(key, str) or not isinstance(value, str) or re.search(r'[\r\n\x00|&=]', key) or re.search(r'[\r\n\x00]', value) or len(value) > 2048:
            raise ValueError('headers')
        out[key] = value
    return out


SIZE = re.compile(r'(?i)(\d+(?:[.,]\d+)?)\s*(GB|MB)\b')


def _releases_call_it_so(request, names):
    """A name that shows another SxxEyy than TMDb's may still be the episode asked: releases number some shows differently ("S17E05" for TMDb's
    S02E05). Only anime_match's table says so, and only the line that carries the number is judged."""
    exp = request.get('expected')
    if not isinstance(exp, dict) or not exp.get('numbering'):
        return False
    line = next((line for line in names.split('\n') if SXXEYY.search(line)), '')
    try:
        import anime_match
        return anime_match.judge(line.strip(), exp) is True
    except Exception:
        return False


def parse_streams(text, request, name='addon', allow_not_web_ready=False, max_streams=MAX_STREAMS):
    """-> (candidates, skipped) where skipped counts why a stream was left out. A stream whose own file name shows another episode is left out too.
    allow_not_web_ready: keep a stream the addon flags notWebReady (marked web_ready False) so the caller can judge the real URL, protocol, headers and dependencies; the default drops it."""
    data = _json(text, 'stream answer')
    items = data.get('streams')
    if not isinstance(items, list):
        raise AddonError('layout', 'no streams list')
    found, skipped = [], {}

    def skip(why):
        skipped[why] = skipped.get(why, 0) + 1
    if type(max_streams) is not int or not 1 <= max_streams <= MAX_PARSED_STREAMS:
        raise AddonError('layout', 'invalid stream limit')
    for item in items[:max_streams]:
        if not isinstance(item, dict):
            skip('bad_url')
            continue
        hints = item.get('behaviorHints') if isinstance(item.get('behaviorHints'), dict) else {}
        if hints.get('notWebReady') and not allow_not_web_ready:
            skip('notWebReady')      # the addon says it needs its own proxy or a player trick; this adapter supplies neither
            continue
        if item.get('infoHash'):
            skip('infoHash')         # a torrent: only the P2P update's own rules may touch those, never this adapter
            continue
        for other in ('ytId', 'externalUrl', 'nzbUrl', 'rarUrls', 'zipUrls'):
            if item.get(other):
                skip(other)
                break
        else:
            url = item.get('url')
            if not isinstance(url, str) or not url:
                skip('no_url')
                continue
            parts = urllib.parse.urlsplit(url)
            if parts.scheme not in ('http', 'https') or not parts.hostname or parts.username or parts.password or re.search(r'[\r\n\x00|]', url):
                skip('bad_url')
                continue
            if COMPRESSED.search(urllib.parse.unquote(parts.path)):
                skip('compressed')
                continue
            try:
                headers = _headers(hints)
            except ValueError:
                skip('bad_headers')
                continue
            filename = str(hints.get('filename') or hints.get('fileName') or '')
            body = ' '.join(str(item.get(k) or '') for k in ('name', 'title', 'description')) + ' ' + filename
            quality = QUALITY.search(body)
            episode = SXXEYY.search(filename or str(item.get('title') or ''))
            if request.get('media_type') == 'episode' and episode:
                got = (int(episode.group(1) or episode.group(3)), int(episode.group(2) or episode.group(4)))
                if got != (int(request.get('season') or 0), int(request.get('episode') or 0)) and not _releases_call_it_so(request, filename or str(item.get('title') or '')):
                    skip('other_episode')
                    continue
            try:
                size = float(hints.get('videoSize') or 0)
            except (TypeError, ValueError):
                size = 0.0
            if not size:
                shown = SIZE.search(str(item.get('title') or ''))
                if shown:
                    size = float(shown.group(1).replace(',', '.')) * (1 << 30 if shown.group(2).upper() == 'GB' else 1 << 20)
            if not quality and re.search(r'(?i)\b(2160p|1440p|1080p|720p|480p|4k)\b', str(item.get('resolution') or '')):
                quality = re.search(r'(?i)(2160p|1440p|1080p|720p|480p|4k)', str(item.get('resolution')))
            subs = [s for s in (item.get('subtitles') or []) if isinstance(s, dict) and isinstance(s.get('url'), str) and s['url'].startswith(('http://', 'https://'))][:8]
            found.append({'name': (filename or str(item.get('title') or '').split('\n')[0] or str(item.get('name') or '')).strip()[:300] or 'Addon stream',
                          'quality': (quality.group(1).lower() if quality else ''), 'size': size / float(1 << 30), 'url': url, 'headers': headers, 'cached': True,
                          'subtitles': [{'url': s['url'], 'lang': str(s.get('lang') or '')[:12]} for s in subs], 'info': name, 'web_ready': not hints.get('notWebReady')})
            # Preserve an explicit service-supplied source label; never infer it
            # from a film name or hostname. The host validates known providers.
            upstream = re.sub(r'[^a-z0-9]', '', str(item.get('httpProvider') or '').casefold())
            if 0 < len(upstream) <= 40:
                found[-1]['http_upstreams'] = [upstream]
    return found, skipped


def search(manifest_url, request, fetch=default_fetch, cancel=None, clock=time.monotonic, seconds=20.0):
    """-> (candidates, skipped, info). One manifest read and one stream request, both bounded by `seconds`; raises AddonError with a plain `kind`."""
    deadline = clock() + seconds
    url, base = parse_manifest_url(manifest_url)
    info = read_manifest(url, fetch, cancel)
    if cancel and cancel():
        raise AddonError('canceled')
    asked = stream_url(base, request, info)
    candidates, skipped = parse_streams(fetch(asked, None, max(1.0, min(STREAM_SECONDS, deadline - clock())), cancel), request, info['name'] or 'addon')
    return candidates, skipped, info
