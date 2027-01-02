"""Real-Debrid and Premiumize streams and downloads (Version 1.1 step 5b): the two services next to AllDebrid and TorBox, through the same four-call shape debrid_pick uses
(add -> (id, ready), status -> (code, fraction, words), files -> [(path, size, link)], unlock(link) -> (url, name, size)).

Real-Debrid (https://api.real-debrid.com/rest/1.0, official docs read 2026-12-22). Instant availability is gone there, so a torrent is added (POST /torrents/addMagnet), its
files are all selected (POST /torrents/selectFiles/{id}, files=all) and GET /torrents/info/{id} says `downloaded` when it can be played; POST /unrestrict/link turns one
file's host link into the playable URL; DELETE /torrents/delete/{id} removes a torrent the app added and did not use. The access token is refreshed with the saved
client_id / client_secret / refresh token (POST /oauth/v2/token, grant http://oauth.net/grant_type/device/1.0, code = the refresh token) and saved again through more_token.
The docs do not say how `links` map to `files`: the app pairs the selected files, in order, with the links (the way Real-Debrid's own clients do) and says so in the log when the
counts differ. Limit: 250 requests a minute (HTTP 429 or error_code 34 / 5 is "slow down", never a no about the torrent).
Premiumize (https://www.premiumize.me/api, read 2026-12-22): POST /api/cache/check (items[]) for the cache check, POST /api/transfer/directdl (src) for the direct links of a cached
torrent, POST /api/transfer/create + GET /api/transfer/list + POST /api/transfer/delete for one that is not cached yet. Authorization: Bearer <token> (an OAuth access token or an API key
are both accepted by the docs). Errors come as HTTP 200 {"status": "error", "code": ..., "message": ...}. The docs give Premiumize tokens no lifetime and no refresh grant, so an
expired token asks for a new sign-in.
Plain Python over an injectable `request(method, url, data, headers)` that returns bytes and raises urllib's errors; no Kodi imports. Compatible with Kodi's embedded Python 3.8.
"""
import calendar
import json
import time
import urllib.error
import urllib.parse

import more_debrid
import more_token
import source_contract
from reimagined_words import t

RD_API = 'https://api.real-debrid.com'
RD_REST = RD_API + '/rest/1.0'
PM_API = 'https://www.premiumize.me'
RD_PREFIX, PM_PREFIX = 'rd:', 'pm:'
READY, FAILED = 4, 5               # alldebrid.READY / FAILED: the codes debrid_drive and integrated_stream read
RD_FAILED = ('magnet_error', 'error', 'virus', 'dead')
SELECT_WAIT = (0.0, 0.4, 0.8, 1.2)    # seconds slept between the looks at a new torrent (magnet_conversion takes a moment)
GRANT = 'http://oauth.net/grant_type/device/1.0'
SOON = 90                          # refresh the access token when it ends within this many seconds


class Problem(Exception):
    """The service said no; str() is what to tell the owner. `code` is its own word or number."""
    def __init__(self, message='', code=None, service=''):
        super().__init__(message)
        self.code = code
        self.service = service


class Busy(RuntimeError):
    """The service could not be reached, asked the app to slow down, or answered with something unreadable. Not a "no" about the item: callers try again later.
    `kind` is 'timeout', 'refused' or 'offline'."""
    kind = 'offline'


# ---- words and outcomes ------------------------------------------------------------------------------------------------------------------------------------------

RD_CODES = {      # error_code -> (outcome, words)
    8: (source_contract.ACCOUNT_REQUIRED, 'Real-Debrid did not accept the saved sign-in. Sign in to Real-Debrid again.'),
    9: (source_contract.ACCOUNT_REQUIRED, 'Real-Debrid says this account cannot do this (it is locked or not premium). Check the account on real-debrid.com.'),
    14: (source_contract.ACCOUNT_REQUIRED, 'Real-Debrid says this account is locked. Check the account on real-debrid.com.'),
    15: (source_contract.ACCOUNT_REQUIRED, 'Real-Debrid says this account is not activated yet. Check your email from Real-Debrid.'),
    20: (source_contract.ACCOUNT_REQUIRED, 'Real-Debrid needs a premium account for this. The premium time may have ended.'),
    22: (source_contract.REFUSED, 'Real-Debrid does not accept this connection (the IP address is not allowed). Turn off the VPN or try another network.'),
    18: (source_contract.REFUSED, 'Real-Debrid says the limit for this host is reached. Try again later.'),
    21: (source_contract.REFUSED, 'Real-Debrid says too many downloads are active. Wait for one to finish.'),
    23: (source_contract.REFUSED, 'Real-Debrid says today’s traffic is used up. Try again tomorrow.'),
    36: (source_contract.REFUSED, 'Real-Debrid says the fair usage limit is reached. Try again later.'),
    -1: (source_contract.OFFLINE, 'Real-Debrid had an internal problem. Try again in a moment.'),
    6: (source_contract.OFFLINE, 'Real-Debrid could not reach the source. Try again in a moment.'),
    17: (source_contract.OFFLINE, 'The host is in maintenance on Real-Debrid. Try again later.'),
    19: (source_contract.OFFLINE, 'The host is temporarily unavailable on Real-Debrid. Try again later.'),
    25: (source_contract.OFFLINE, 'Real-Debrid is not available right now. Try again in a moment.'),
    7: (source_contract.EXPIRED, 'Real-Debrid no longer has this torrent.'),
    24: (source_contract.EXPIRED, 'This file is no longer available on Real-Debrid.'),
    16: (source_contract.UNSUPPORTED, 'Real-Debrid does not support this host.'),
    28: (source_contract.UNSUPPORTED, 'Real-Debrid does not allow this file.'),
    29: (source_contract.UNSUPPORTED, 'This torrent is too big for Real-Debrid.'),
    30: (source_contract.UNSUPPORTED, 'Real-Debrid could not read this torrent.'),
    35: (source_contract.UNSUPPORTED, 'Real-Debrid does not allow this file.'),
    33: (source_contract.OK, 'Real-Debrid already has this torrent.'),
    31: (source_contract.OK, 'Already done.'),
}
RD_SLOW = (5, 34)

PM_CODES = {
    'authentication_failed': (source_contract.ACCOUNT_REQUIRED, 'Premiumize did not accept the saved sign-in. Sign in to Premiumize again.'),
    'permission_denied': (source_contract.ACCOUNT_REQUIRED, 'Premiumize says this account cannot do this (it is restricted or not confirmed, or not premium). Check the account on premiumize.me.'),
    'account_limit_reached': (source_contract.REFUSED, 'Premiumize says the account’s fair use limit is reached. Try again later.'),
    'service_limit_reached': (source_contract.REFUSED, 'Premiumize says its service limit is reached. Try again later.'),
    'service_down': (source_contract.OFFLINE, 'Premiumize is down right now. Try again later.'),
    'transient_error': (source_contract.OFFLINE, 'Premiumize had a short problem. Try again in a moment.'),
    'semi_permanent_error': (source_contract.OFFLINE, 'Premiumize has a problem right now. Try again later.'),
    'unknown_error': (source_contract.OFFLINE, 'Premiumize had a problem. Try again in a moment.'),
    'not_found': (source_contract.EXPIRED, 'Premiumize no longer has this.'),
    'invalid_request': (source_contract.UNSUPPORTED, 'Premiumize did not accept this request.'),
    'permanent_error': (source_contract.UNSUPPORTED, 'Premiumize could not do this.'),
}
PM_SLOW = ('rate_limit_reached',)
TABLES = {'realdebrid': RD_CODES, 'premiumize': PM_CODES}


def outcome_for(error):
    """One typed outcome for anything these clients raise. Reads codes and kinds, never the message."""
    if isinstance(error, Problem):
        return TABLES.get(error.service, {}).get(error.code, (source_contract.UNSUPPORTED, ''))[0]
    if isinstance(error, Busy):
        return {'timeout': source_contract.TIMEOUT, 'refused': source_contract.REFUSED}.get(getattr(error, 'kind', ''), source_contract.OFFLINE)
    return source_contract.classify(error)


def _problem(service, code, fallback=''):
    words = TABLES[service].get(code, (None, ''))[1]
    name = 'Real-Debrid' if service == 'realdebrid' else 'Premiumize'
    return Problem(t(words) if words else fallback or t('%s said no (%s).') % (name, code), code, service)


def _log_network(text):
    """One line in kodi.log when a service call fails below HTTP (no token, no id: the method, the path stem and the error name), so "could not be reached" can be told apart."""
    try:
        import xbmc
        xbmc.log('Kodi iOS more_stream: ' + text, xbmc.LOGWARNING)
    except Exception:
        pass


def _busy(name, kind, text):
    busy = Busy('%s %s' % (name, text))
    busy.kind = kind
    return busy


# ---- health (the shared source-health file, one entry per service) ---------------------------------------------------------------------------------------------

UNAVAILABLE_AFTER = 3
SERVICE_DOWN = (source_contract.OFFLINE, source_contract.TIMEOUT, source_contract.REFUSED)


def record(health, source, error=None):
    if health is None:
        return
    health.record(source, source_contract.OK if error is None else outcome_for(error))


def unavailable(health, source, now=None):
    """True only after several service-level failures in a row that are still cooling down: one bad answer never flips it."""
    entry = (health.data.get(source) or {}) if health is not None else {}
    return bool(entry and entry.get('fails', 0) >= UNAVAILABLE_AFTER and entry.get('kind') in SERVICE_DOWN and health.state(source, now) == 'cooldown')


def _shared():
    import debrid_account
    return debrid_account.shared_health()


def observer(source):
    return lambda error: record(_shared(), source, error)


def is_unavailable(source):
    return unavailable(_shared(), source)


# ---- Real-Debrid -------------------------------------------------------------------------------------------------------------------------------------------------

def _body(raw):
    if not raw:
        return None
    try:
        return json.loads(raw.decode('utf-8', 'replace') if isinstance(raw, bytes) else raw)
    except ValueError:
        raise _busy('Real-Debrid', 'offline', 'gave an answer this app cannot read.')


class RealDebrid(object):
    """The Real-Debrid client: one method per API call the app needs. The access token is read from, and refreshed into, more_token."""
    def __init__(self, profile=None, request=more_debrid.default_request, observe=None, clock=time.time, sleep=time.sleep):
        self.profile, self.request, self.observe, self.clock, self.sleep = profile, request, observe, clock, sleep
        self.record = more_token.read('realdebrid', profile)
        if not self.record.get('access'):
            raise _problem('realdebrid', 8)

    # token
    def _expired(self):
        end = self.record.get('expires_at')
        try:
            return bool(end) and float(end) - SOON <= self.clock()
        except (TypeError, ValueError):
            return False

    def refresh(self):
        """A new access token from the saved refresh token. Saved through more_token (the account name and date are kept). Raises Problem 8 when it cannot."""
        rec = self.record
        if not (rec.get('refresh') and rec.get('client_id') and rec.get('client_secret')):
            raise _problem('realdebrid', 8)
        try:
            data = _body(self.request('POST', RD_API + '/oauth/v2/token', {'client_id': rec['client_id'], 'client_secret': rec['client_secret'], 'code': rec['refresh'], 'grant_type': GRANT}, {}))
        except urllib.error.HTTPError:
            raise _problem('realdebrid', 8)         # the refresh token itself was refused (the person revoked the app): sign in again
        except (urllib.error.URLError, OSError):
            raise _busy('Real-Debrid', 'offline', 'could not be reached.')
        if not isinstance(data, dict) or not data.get('access_token'):
            raise _problem('realdebrid', 8)
        new = dict(rec)
        new['access'] = data['access_token']
        if data.get('refresh_token'):
            new['refresh'] = data['refresh_token']
        if data.get('expires_in'):
            new['expires_at'] = int(self.clock() + int(data['expires_in']))
        more_token.save('realdebrid', new, self.profile)
        self.record = new

    # one call
    def call(self, method, path, data=None, ok_empty=True):
        try:
            result = self._call(method, path, data, ok_empty)
        except (Problem, Busy) as error:
            self._seen(error)
            raise
        self._seen(None)
        return result

    def _seen(self, error):
        if self.observe is not None:
            try:
                self.observe(error)
            except Exception:
                pass

    def _call(self, method, path, data, ok_empty, again=True):
        if self._expired():
            self.refresh()
        try:
            raw = self.request(method, RD_REST + path, data, {'Authorization': 'Bearer ' + self.record['access']})
        except urllib.error.HTTPError as error:
            status = getattr(error, 'code', 0)
            try:
                body = json.loads(error.read().decode('utf-8', 'replace'))
            except Exception:
                body = {}
            code = body.get('error_code') if isinstance(body, dict) else None
            if status == 401 or code == 8:
                if again and self.record.get('refresh'):
                    self.refresh()
                    return self._call(method, path, data, ok_empty, False)
                raise _problem('realdebrid', 8)
            if status == 429 or code in RD_SLOW:
                raise _busy('Real-Debrid', 'refused', 'asked this app to slow down. Try again in a minute.')
            if status >= 500 and code is None:
                raise _busy('Real-Debrid', 'offline', 'did not answer (HTTP %d).' % status)
            if status == 403 and code is None:
                code = 9
            raise _problem('realdebrid', code if isinstance(code, int) else status, str(body.get('error') or '') if isinstance(body, dict) else '')
        except (urllib.error.URLError, OSError) as error:
            reason = str(getattr(error, 'reason', error)).lower()
            _log_network(t('Real-Debrid %s %s: %s (%s)') % (method, path.split('?')[0].rsplit('/', 1)[0] if path.count('/') > 2 else path.split('?')[0], type(error).__name__, reason[:120]))
            raise _busy('Real-Debrid', 'timeout' if 'timed out' in reason else 'offline', 'could not be reached.')
        return _body(raw)

    # the calls
    def user(self):
        return self.call('GET', '/user') or {}

    def add_magnet(self, magnet):
        data = self.call('POST', '/torrents/addMagnet', {'magnet': magnet}) or {}
        if not data.get('id'):
            raise _problem('realdebrid', 2, 'Real-Debrid did not accept this torrent.')
        return str(data['id'])

    def select_all(self, ident):
        self.call('POST', '/torrents/selectFiles/' + ident, {'files': 'all'})

    def info(self, ident):
        data = self.call('GET', '/torrents/info/' + ident)
        return data if isinstance(data, dict) else {}

    def torrents(self):
        data = self.call('GET', '/torrents?limit=5000')      # the documented most; an empty account answers with nothing
        return [i for i in data if isinstance(i, dict)] if isinstance(data, list) else []

    def delete(self, ident):
        self.call('DELETE', '/torrents/delete/' + ident)
        return True

    def unrestrict(self, link):
        data = self.call('POST', '/unrestrict/link', {'link': link}) or {}
        return data


def _hash(value):
    import torbox
    return torbox.hash_of(value)


def _magnet(digest):
    return 'magnet:?xt=urn:btih:' + digest


def _epoch(text):
    try:
        return float(calendar.timegm(time.strptime(str(text)[:19], '%Y-%m-%dT%H:%M:%S')))
    except (ValueError, TypeError):
        return None


class RealDebridApi(object):
    """The shape debrid_pick wants. Links are 'rd:<Real-Debrid host link>'. Raises Problem / Busy."""
    name = 'realdebrid'

    def __init__(self, client, log=lambda text: None):
        self.client, self.log, self.names = client, log, {}

    def _settle(self, ident):
        """Look at a torrent until it has left magnet_conversion (a moment), choosing all its files when it asks. Returns its last info."""
        info = {}
        for pause in RD_WAIT(self.client):
            if pause:
                self.client.sleep(pause)
            info = self.client.info(ident)
            state = info.get('status')
            if state == 'waiting_files_selection':
                self.client.select_all(ident)
                info = self.client.info(ident)
                break
            if state not in ('magnet_conversion', 'queued', None):
                break
        return info

    def add(self, info_hash):
        digest = _hash(info_hash)
        if not digest:
            raise _problem('realdebrid', 2, 'Real-Debrid did not accept this torrent.')
        ident = self.client.add_magnet(_magnet(digest))
        info = self._settle(ident)
        return ident, info.get('status') == 'downloaded'

    def look(self, info_hash):
        """The files of a torrent when Real-Debrid has it ready at this moment, else [] (it cannot be asked without adding). One the person already has is only read; one added
        here is always removed again: a play adds it anew."""
        digest = _hash(info_hash)
        mine = [i for i in self.client.torrents() if str(i.get('hash') or '').lower() == digest]
        if mine:
            ready = next((i for i in mine if i.get('status') == 'downloaded' and i.get('id')), None)
            return self.files(str(ready['id'])) if ready else []
        ident = self.client.add_magnet(_magnet(digest))
        try:
            return self.files(ident) if self._settle(ident).get('status') == 'downloaded' else []
        finally:
            self.discard(ident)

    def status(self, ident):
        info = self.client.info(ident)
        state = str(info.get('status') or '')
        if state == 'waiting_files_selection':
            self.client.select_all(ident)
            state, info = 'queued', {}
        if state == 'downloaded':
            return READY, 1.0, state
        if state in RD_FAILED:
            return FAILED, 0.0, state
        try:
            fraction = max(0.0, min(1.0, float(info.get('progress') or 0) / 100.0))
        except (TypeError, ValueError):
            fraction = 0.0
        return 1, fraction, state

    def files(self, ident):
        info = self.client.info(ident)
        chosen = [f for f in info.get('files') or [] if f.get('selected')]
        links = list(info.get('links') or [])
        if len(chosen) != len(links):
            self.log('Real-Debrid: %d selected files and %d links; pairing them in order' % (len(chosen), len(links)))
        out = []
        for entry, link in zip(chosen, links):
            tag = RD_PREFIX + link
            path = str(entry.get('path') or '').lstrip('/')
            self.names[tag] = (path, int(entry.get('bytes') or 0))
            out.append((path, int(entry.get('bytes') or 0), tag))
        return out

    def unlock(self, link):
        data = self.client.unrestrict(link[len(RD_PREFIX):] if link.startswith(RD_PREFIX) else link)
        url = str(data.get('download') or '')
        if not url.startswith('http'):
            raise _problem('realdebrid', 24, 'Real-Debrid did not give a download link for this file yet.')
        path, size = self.names.get(link, ('', 0))
        return url, str(data.get('filename') or path.rsplit('/', 1)[-1]), int(data.get('filesize') or size or 0)

    def created(self, ident):
        return _epoch(self.client.info(ident).get('added'))

    def delete(self, ident):
        return self.client.delete(ident)

    def discard(self, ident):
        """Remove a torrent the app added and did not use, so the account does not fill up. Never raises."""
        try:
            self.client.delete(ident)
        except Exception as error:
            self.log('Real-Debrid: could not remove an unused torrent (%s)' % type(error).__name__)

    def magnet_info(self, ident):
        return {}


def RD_WAIT(client):
    return SELECT_WAIT


# ---- Premiumize --------------------------------------------------------------------------------------------------------------------------------------------------

class Premiumize(object):
    def __init__(self, profile=None, request=more_debrid.default_request, observe=None):
        self.profile, self.request, self.observe = profile, request, observe
        self.record = more_token.read('premiumize', profile)
        if not self.record.get('access'):
            raise _problem('premiumize', 'authentication_failed')

    def call(self, method, path, data=None):
        try:
            result = self._call(method, path, data)
        except (Problem, Busy) as error:
            self._seen(error)
            raise
        self._seen(None)
        return result

    def _seen(self, error):
        if self.observe is not None:
            try:
                self.observe(error)
            except Exception:
                pass

    def _auth(self, path, data):
        """(path, data, headers) carrying the sign-in: the device-code token as a Bearer header, an API key (more_debrid.sign_in_with_key) as Premiumize's apikey field."""
        access = self.record['access']
        if self.record.get('method') != more_debrid.APIKEY:
            return path, data, {'Authorization': 'Bearer ' + access}
        if data is None:
            return path + ('&' if '?' in path else '?') + 'apikey=' + urllib.parse.quote(access, safe=''), data, {}
        if isinstance(data, dict):
            return path, dict(data, apikey=access), {}
        return path, list(data) + [('apikey', access)], {}

    def _call(self, method, path, data):
        try:
            path, data, head = self._auth(path, data)
            raw = self.request(method, PM_API + path, data, head)
        except urllib.error.HTTPError as error:
            status = getattr(error, 'code', 0)
            if status == 429:
                raise _busy('Premiumize', 'refused', 'asked this app to slow down. Try again in a minute.')
            if status in (401, 403):
                raise _problem('premiumize', 'authentication_failed')
            raise _busy('Premiumize', 'offline', 'did not answer (HTTP %d).' % status)
        except (urllib.error.URLError, OSError) as error:
            reason = str(getattr(error, 'reason', error)).lower()
            raise _busy('Premiumize', 'timeout' if 'timed out' in reason else 'offline', 'could not be reached.')
        try:
            data = json.loads(raw.decode('utf-8', 'replace'))
        except ValueError:
            raise _busy('Premiumize', 'offline', 'gave an answer this app cannot read.')
        if not isinstance(data, dict):
            raise _busy('Premiumize', 'offline', 'gave an answer this app cannot read.')
        if data.get('status') == 'error':
            code = str(data.get('code') or '')
            if code in PM_SLOW:
                raise _busy('Premiumize', 'refused', 'asked this app to slow down. Try again in a minute.')
            raise _problem('premiumize', code or 'unknown_error', str(data.get('message') or ''))
        return data

    def cached(self, hashes):
        """{info-hash: True} for the torrents Premiumize already holds (they play at once)."""
        wanted = [h for h in (_hash(x) for x in hashes) if h]
        found = {}
        for start in range(0, len(wanted), 50):
            chunk = wanted[start:start + 50]
            data = self.call('POST', '/api/cache/check', [('items[]', _magnet(h)) for h in chunk])
            answers = data.get('response') or []
            for digest, hit in zip(chunk, answers):
                if hit is True:
                    found[digest] = True
        return found

    def direct(self, digest):
        """The files of a cached torrent: [(path, size, link)]."""
        data = self.call('POST', '/api/transfer/directdl', {'src': _magnet(digest)})
        out = []
        for entry in data.get('content') or []:
            link = str(entry.get('link') or '')
            if link:
                out.append((str(entry.get('path') or '').lstrip('/'), int(float(entry.get('size') or 0)), link))
        return out

    def create(self, digest):
        data = self.call('POST', '/api/transfer/create', {'src': _magnet(digest)})
        return str(data.get('id') or '')

    def transfers(self):
        return self.call('GET', '/api/transfer/list').get('transfers') or []

    def delete(self, ident):
        self.call('POST', '/api/transfer/delete', {'id': ident})
        return True

    def user(self):
        return self.call('GET', '/api/account/info')


class PremiumizeApi(object):
    """The shape debrid_pick wants. The id is the torrent's hash, or '<hash>.<transfer id>' once Premiumize has to fetch it; a link is 'pm:<direct link>'."""
    name = 'premiumize'

    def __init__(self, client, log=lambda text: None):
        self.client, self.log, self.names = client, log, {}

    @staticmethod
    def _split(ident):
        digest, _, transfer = str(ident).partition('.')
        return digest, transfer

    def add(self, info_hash):
        digest = _hash(info_hash)
        if not digest:
            raise _problem('premiumize', 'invalid_request', 'Premiumize did not accept this torrent.')
        if self.client.cached([digest]).get(digest):
            return digest, True
        transfer = self.client.create(digest)
        return (digest + '.' + transfer) if transfer else digest, False

    def status(self, ident):
        digest, transfer = self._split(ident)
        if not transfer:
            return READY, 1.0, 'cached'
        for item in self.client.transfers():
            if str(item.get('id')) == transfer:
                state = str(item.get('status') or '')
                if state in ('finished', 'seeding'):
                    return READY, 1.0, state
                if state == 'error':
                    return FAILED, 0.0, str(item.get('message') or state)
                try:
                    fraction = max(0.0, min(1.0, float(item.get('progress') or 0)))
                except (TypeError, ValueError):
                    fraction = 0.0
                return 1, fraction, state
        return FAILED, 0.0, 'gone'          # Premiumize no longer lists it

    def files(self, ident):
        digest, _ = self._split(ident)
        out = []
        for path, size, link in self.client.direct(digest):
            tag = PM_PREFIX + link
            self.names[tag] = (path, size)
            out.append((path, size, tag))
        return out

    def unlock(self, link):
        url = link[len(PM_PREFIX):] if link.startswith(PM_PREFIX) else link
        if not url.startswith('http'):
            raise _problem('premiumize', 'not_found', 'Premiumize did not give a download link for this file.')
        path, size = self.names.get(link, ('', 0))
        return url, path.rsplit('/', 1)[-1], size

    def created(self, ident):
        return None

    def delete(self, ident):
        _, transfer = self._split(ident)
        return self.client.delete(transfer) if transfer else True

    def discard(self, ident):
        try:
            self.delete(ident)
        except Exception as error:
            self.log('Premiumize: could not remove an unused transfer (%s)' % type(error).__name__)

    def magnet_info(self, ident):
        return {}
