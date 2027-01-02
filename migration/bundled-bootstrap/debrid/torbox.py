"""TorBox, the second debrid service (owner, 2026-12-04: "add torbox as the second debrid ... coded just like alldebrid").

Written like alldebrid.py: pure functions over an injectable `request(method, url, data, headers)`, typed errors (`Problem` = TorBox said no, `Busy` =
TorBox could not be reached or gave something other than its JSON), an `observe` hook that feeds source health. API: https://api.torbox.app/docs (the
OpenAPI file, read 2026-12-04). Every answer is {"success": bool, "error": CODE|null, "detail": text, "data": ...}; the key goes in an
`Authorization: Bearer` header.

This module is the client: sign-in (device code), the account's own details, the cache check, adding a torrent and asking for a download link. The sign-in
flow is torbox_account.py, the key store torbox_token.py, the sheet torbox_signin_ui.py.
"""
import json
import re
import urllib.error
import urllib.parse
import urllib.request
import web_name
from reimagined_words import t

API = 'https://api.torbox.app'
BASE = API + '/v1/api'
USER_AGENT = 'KodiIOS/1.0'   # TorBox is behind Cloudflare, which refuses Python's default urllib agent (error 1010, found by the live check 2026-12-04)
APP = 'Kodi iOS'          # shown on TorBox's own approval page ("Kodi iOS wants to link to your account")
READY_STATES = ('cached', 'completed', 'uploading', 'seeding', 'stalled (no seeds)')   # TorBox's `download_state` values that mean the files can be asked for


class Problem(Exception):
    """TorBox said no; str() is what to tell the owner. `code` is TorBox's own error code when it gave one (torbox_account maps it)."""
    def __init__(self, message='', code=None):
        super().__init__(message)
        self.code = code


class Busy(RuntimeError):
    """TorBox could not be reached, or answered with something other than its JSON (a maintenance page, an empty reply). Not a "no": callers try again later.
    `kind` is 'timeout', 'refused' (403/429/451) or 'offline'."""
    kind = 'offline'


def describe(raw, code=None):
    """A short, safe description of a reply that is not TorBox's JSON (same words as alldebrid.describe)."""
    text = (raw or b'').decode('utf-8', 'replace').strip()
    kind = 'an empty reply' if not text else ('a web page' if text.startswith('<') else 'text')
    first = re.sub(r'\s+', ' ', re.sub(r'<[^>]*>', ' ', text)).strip()[:80]
    return '%s%s%s' % ('HTTP %d, ' % code if code else '', kind, (': "%s"' % first) if first else '')


ERRORS = {'NO_AUTH': 'Sign in to TorBox first.',
          'BAD_TOKEN': 'TorBox did not accept the key. Sign in to TorBox again.',
          'AUTH_ERROR': 'TorBox could not check the key right now.',
          'PLAN_RESTRICTED_FEATURE': 'TorBox needs a paid plan for this.',
          'MONTHLY_LIMIT': 'TorBox says this account has used its monthly downloads. A paid plan has more.',
          'COOLDOWN_LIMIT': 'TorBox asks for a short wait before adding more torrents.',
          'ACTIVE_LIMIT': 'TorBox is already fetching as many torrents as the plan allows; this one waits.',
          'DOWNLOAD_NOT_CACHED': 'TorBox does not have this torrent yet.',
          'DAILY_BANDWIDTH_LIMIT_EXCEEDED': 'TorBox says today’s download limit is used up.',
          'DEVICE_CODE_NOT_USED': 'The code has not been entered yet.',
          'DEVICE_CODE_USED': 'This code was already used. Start again.',
          'ITEM_NOT_FOUND': 'TorBox no longer has this torrent.'}


class Form(dict):
    """Fields sent as multipart/form-data (TorBox's createtorrent takes nothing else); every other call sends JSON."""


def multipart(fields, boundary):
    parts = []
    for name, value in fields.items():
        text = ('true' if value else 'false') if isinstance(value, bool) else str(value)
        parts.append('--%s\r\nContent-Disposition: form-data; name="%s"\r\n\r\n%s\r\n' % (boundary, name, text))
    return ''.join(parts + ['--%s--\r\n' % boundary]).encode('utf-8')


def default_request(method, url, data=None, headers=None, timeout=30):
    """The real network call: `data` goes as JSON, or as multipart/form-data when it is a Form."""
    req_headers = {'User-Agent': USER_AGENT, 'Accept': 'application/json'}
    req_headers.update(headers or {})
    body = None
    if isinstance(data, Form):
        boundary = 'KodiIOS' + format(abs(hash(url)) % (1 << 32), 'x') + format(len(data), 'x')
        body = multipart(data, boundary)
        req_headers['Content-Type'] = 'multipart/form-data; boundary=' + boundary
    elif data is not None:
        body = json.dumps(data).encode()
        req_headers['Content-Type'] = 'application/json'
    req = web_name.request(url, data=body, method=method, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()


def token_from_settings(xml_text):
    """Umbrella's TorBox key from its settings.xml text ('' when not signed in)."""
    m = re.search(r'<setting id="torboxtoken"[^>]*>([^<]*)</setting>', xml_text or '') or \
        re.search(r'<setting id="torboxtoken" value="([^"]*)"', xml_text or '')
    return (m.group(1).strip() if m else '')


def hash_of(magnet_or_hash):
    """The 40-hex info-hash of a magnet link or a bare hash, lower case; '' when there is none (a base32 hash is not converted: Umbrella gives hex)."""
    m = re.search(r'(?i)btih:([0-9a-f]{40})', str(magnet_or_hash or '')) or re.fullmatch(r'(?i)([0-9a-f]{40})', str(magnet_or_hash or '').strip())
    return m.group(1).lower() if m else ''


class TorBox(object):
    def __init__(self, token, request=default_request, observe=None):
        if not token:
            raise Problem(t(ERRORS['NO_AUTH']), 'NO_AUTH')
        self.token = token
        self.request = request
        self.observe = observe       # observe(None) after a good answer, observe(error) after a failed one (torbox_account.record feeds source health)

    def call(self, method, path, params=None, post=None, auth=True):
        try:
            data = self._call(method, path, params, post, auth)
        except (Problem, Busy) as error:
            self._seen(error)
            raise
        self._seen(None)
        return data

    def _seen(self, error):
        if self.observe is not None:
            try:
                self.observe(error)
            except Exception:
                pass

    def _call(self, method, path, params=None, post=None, auth=True):
        return call(self.request, method, path, params, post, self.token if auth else '')

    def user(self):
        """The account's own details: {'plan': 0..3, 'is_subscribed': bool, 'premium_expires_at': ..., ...}."""
        return self.call('GET', '/user/me')

    def cached(self, hashes):
        """{info-hash: True} for the torrents TorBox already has (cached ones play at once). Up to about 100 hashes per call."""
        found = {}
        wanted = [h for h in (hash_of(x) for x in hashes) if h]
        for start in range(0, len(wanted), 100):
            data = self.call('GET', '/torrents/checkcached', {'hash': ','.join(wanted[start:start + 100]), 'format': 'object'})
            for key, value in (data or {}).items() if isinstance(data, dict) else []:
                if value:
                    found[str(key).lower()] = True
        return found

    def add(self, magnet_or_hash, only_if_cached=False):
        """Give TorBox a torrent. Returns (torrent id, hash). `only_if_cached` adds it only when it plays at once (a miss raises Problem DOWNLOAD_NOT_CACHED)."""
        info = hash_of(magnet_or_hash)
        magnet = magnet_or_hash if str(magnet_or_hash).startswith('magnet:') else 'magnet:?xt=urn:btih:' + info
        data = self.call('POST', '/torrents/createtorrent', post=Form({'magnet': magnet, 'seed': 3, 'allow_zip': False, 'add_only_if_cached': bool(only_if_cached)}))
        return str((data or {}).get('torrent_id') or (data or {}).get('queued_id') or ''), str((data or {}).get('hash') or info)

    def torrent(self, torrent_id):
        """One torrent as TorBox lists it ({} when it is not there)."""
        data = self.call('GET', '/torrents/mylist', {'id': torrent_id, 'bypass_cache': 'true'})
        return data if isinstance(data, dict) else ((data or [{}])[0] if isinstance(data, list) else {})

    def status(self, torrent_id):
        """(ready, fraction fetched 0..1, TorBox's words) for a torrent it is fetching."""
        item = self.torrent(torrent_id)
        state = str(item.get('download_state') or '')
        ready = bool(item.get('download_finished')) or state in READY_STATES or bool(item.get('cached'))
        return ready, (1.0 if ready else float(item.get('progress') or 0)), state

    def created(self, torrent_id):
        """When TorBox added this torrent (epoch seconds), or None when it does not say."""
        import calendar
        import time
        text = str(self.torrent(torrent_id).get('created_at') or '')
        try:
            return float(calendar.timegm(time.strptime(text[:19], '%Y-%m-%dT%H:%M:%S'))) if text else None
        except ValueError:
            return None

    def delete(self, torrent_id):
        """Remove one torrent from the account's list (never the file on Drive). The caller has checked it is this app's own."""
        return self.call('POST', '/torrents/controltorrent', post={'torrent_id': int(torrent_id) if str(torrent_id).isdigit() else torrent_id, 'operation': 'delete'})

    def files(self, torrent_id):
        """[(path inside the torrent, size, file id)] of a ready torrent, the same shape alldebrid.files has (the third item is a file id here, not a link)."""
        out = []
        for entry in self.torrent(torrent_id).get('files') or []:
            name = str(entry.get('name') or entry.get('short_name') or '')
            out.append((name.split('/', 1)[1] if '/' in name else name, int(entry.get('size') or 0), str(entry.get('id'))))
        return out

    def link(self, torrent_id, file_id):
        """The direct HTTPS download URL of one file."""
        url = self.call('GET', '/torrents/requestdl', {'token': self.token, 'torrent_id': torrent_id, 'file_id': file_id})
        if not isinstance(url, str) or not url.startswith('https://'):
            raise Problem('TorBox did not give a download link for this file yet.')
        return url


def call(request, method, path, params=None, post=None, token=''):
    """One TorBox call: returns the answer's `data`, raises Problem or Busy. Shared by the client and the sign-in flow (which has no key yet)."""
    url = BASE + path + (('?' + urllib.parse.urlencode(params, doseq=True)) if params else '')
    headers = {'Authorization': 'Bearer ' + token} if token else {}
    code = None
    try:
        raw = request(method, url, post, headers)
    except urllib.error.HTTPError as error:
        code = error.code
        raw = error.read() if hasattr(error, 'read') else b''
        if not raw:
            busy = Busy(t('TorBox did not answer (HTTP %d).') % error.code)
            busy.kind = 'refused' if error.code in (403, 429, 451) else 'offline'
            raise busy
    except (OSError, ValueError) as error:
        busy = Busy(t('TorBox could not be reached (%s).') % type(error).__name__)
        busy.kind = 'timeout' if isinstance(error, TimeoutError) else 'offline'
        raise busy
    try:
        answer = json.loads(raw)
        if not isinstance(answer, dict):
            raise ValueError(answer)
    except ValueError:
        raise Busy('TorBox gave an answer this app cannot read (%s %s).' % (describe(raw, code), path))
    if not answer.get('success'):
        name = answer.get('error')
        if name == 'RATE_LIMIT_EXCEEDED':     # asked too often: not a "no" about this request
            busy = Busy(t('TorBox asked this app to slow down.'))
            busy.kind = 'refused'
            raise busy
        raise Problem(t(ERRORS[name]) if name in ERRORS else 'TorBox: %s' % (answer.get('detail') or t('unknown problem')), name)
    return answer.get('data')
