"""AllDebrid, for downloads that go straight to Google Drive (owner, build 160: "a movie im downloading goes onto my phone
still … if i do a large movie it wont ever download"; chose "AllDebrid straight to Drive").

AllDebrid fetches the torrent on its own servers (any size; instantly when it already has it) and gives an HTTPS link per
file; debrid_drive.py copies that link into Google Drive a few MB at a time. Nothing is written to the phone.

The key is the one Umbrella keeps (Umbrella › Accounts › AllDebrid: setting `alldebridtoken`), sent as a bearer token.
API: https://docs.alldebrid.com (v4). Pure functions over an injectable `request(method, url, data, headers)`.
"""
import json
import hashlib
import time
import threading
import re
import urllib.error
import urllib.parse
import urllib.request
import web_name
from reimagined_words import t

API = 'https://api.alldebrid.com'
AGENT = 'KodiIOS'
_HOST_LOCK = threading.Lock()
_HOST_CACHE = {'until': 0, 'domains': None}

READY, FAILED = 4, 5          # magnet statusCode: 0-3 being fetched, 4 ready, 5 and up an error
VIDEO = ('.mkv', '.mp4', '.m4v', '.avi', '.mov', '.webm', '.ts', '.m2ts', '.mts', '.wmv', '.mpg', '.mpeg')


class Problem(Exception):
    """AllDebrid said no; str() is what to tell the owner. `code` is AllDebrid's own error code when it gave one (debrid_account maps it)."""
    def __init__(self, message='', code=None):
        super().__init__(message)
        self.code = code


class Busy(RuntimeError):
    """AllDebrid could not be reached, or answered with something other than its JSON (a busy or maintenance page, an
    empty reply). Not a "no": debrid_drive tries again later (a RuntimeError, like a network error), and the words
    say what came back, so the log shows it (owner, build 191: Inception failed at once with "an answer this app
    cannot read", and nothing said what the answer was). `kind` says which failure it was ('timeout', 'refused' for 403/429/451, else 'offline')."""
    kind = 'offline'


def describe(raw, code=None):
    """A short, safe description of a reply that is not AllDebrid's JSON."""
    text = (raw or b'').decode('utf-8', 'replace').strip()
    kind = 'an empty reply' if not text else ('a web page' if text.startswith('<') else 'text')
    first = re.sub(r'\s+', ' ', re.sub(r'<[^>]*>', ' ', text)).strip()[:80]
    return '%s%s%s' % ('HTTP %d, ' % code if code else '', kind, (': "%s"' % first) if first else '')


ERRORS = {'AUTH_BAD_APIKEY': 'AllDebrid did not accept the key. Sign in to AllDebrid again in Umbrella › Accounts.',
          'AUTH_MISSING_APIKEY': 'Sign in to AllDebrid in Umbrella › Accounts first.',
          'AUTH_BLOCKED': 'AllDebrid blocked this sign-in; open the e-mail AllDebrid sent you to allow it.',
          'AUTH_USER_BANNED': 'AllDebrid says this account is banned.',
          'MUST_BE_PREMIUM': 'AllDebrid needs a premium subscription for this.',
          'MAGNET_TOO_MANY_ACTIVE': 'AllDebrid is already fetching as many torrents as it allows; this one waits.',
          'MAGNET_TOO_MANY': 'AllDebrid is already fetching as many torrents as it allows; this one waits.',
          'MAGNET_INVALID_ID': 'AllDebrid no longer has this torrent.',
          'MAGNET_NO_SERVER': 'AllDebrid cannot fetch this torrent right now.',
          'LINK_DOWN': 'AllDebrid could not fetch this file.'}
COOLDOWN = 'MAGNET_PROCESSING_COOLDOWN'      # not in AllDebrid's documentation (2026-12-29); seen when a torrent was added again seconds after others were added and removed
ERRORS[COOLDOWN] = ERRORS['MAGNET_NO_SERVER']


def token_from_settings(xml_text):
    """Umbrella's AllDebrid key from its settings.xml text ('' when not signed in)."""
    m = re.search(r'<setting id="alldebridtoken"[^>]*>([^<]*)</setting>', xml_text or '') or \
        re.search(r'<setting id="alldebridtoken" value="([^"]*)"', xml_text or '')
    return (m.group(1).strip() if m else '')


def default_request(method, url, data=None, headers=None, timeout=30):
    body = urllib.parse.urlencode(data, doseq=True).encode() if data is not None else None
    req = web_name.request(url, data=body, method=method, headers=headers or {})
    if body is not None:
        req.add_header('Content-Type', 'application/x-www-form-urlencoded')
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read()


class AllDebrid(object):
    def __init__(self, token, request=default_request, observe=None, validate_hosts=False):
        if not token:
            raise Problem(t(ERRORS['AUTH_MISSING_APIKEY']), 'AUTH_MISSING_APIKEY')
        self.validate_hosts = validate_hosts
        self.account_key = hashlib.sha256(token.encode()).hexdigest()
        self.token = token
        self.request = request
        self.observe = observe       # observe(None) after a good answer, observe(error) after a failed one (debrid_account.record feeds source health)

    def call(self, path, params=None, post=None):
        try:
            data = self._call(path, params, post)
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

    def _call(self, path, params=None, post=None):
        url = API + path + '?' + urllib.parse.urlencode(dict(params or {}, agent=AGENT), doseq=True)
        code = None
        try:
            raw = self.request('POST' if post is not None else 'GET', url, post, {'Authorization': 'Bearer ' + self.token})
        except urllib.error.HTTPError as error:
            code = error.code
            raw = error.read() if hasattr(error, 'read') else b''
            if not raw:
                busy = Busy(t('AllDebrid did not answer (HTTP %d).') % error.code)
                busy.kind = 'refused' if error.code in (403, 429, 451) else 'offline'
                raise busy
        except (OSError, ValueError) as error:
            busy = Busy(t('AllDebrid could not be reached (%s).') % type(error).__name__)
            busy.kind = 'timeout' if isinstance(error, TimeoutError) else 'offline'
            raise busy
        try:
            answer = json.loads(raw)
            if not isinstance(answer, dict):
                raise ValueError(answer)
        except ValueError:
            raise Busy('AllDebrid gave an answer this app cannot read (%s %s).' % (describe(raw, code), path))
        if answer.get('status') != 'success':
            error = answer.get('error') or {}
            raise Problem(t(ERRORS[error.get('code')]) if error.get('code') in ERRORS else 'AllDebrid: %s' % (error.get('message') or t('unknown problem')), error.get('code'))
        return answer.get('data') or {}

    def add(self, info_hash):
        """Give AllDebrid a torrent by its info-hash. Returns (magnet id, ready now)."""
        data = self.call('/v4/magnet/upload', post={'magnets[]': [info_hash]})
        magnet = (data.get('magnets') or [{}])[0]
        if magnet.get('error'):
            code = magnet['error'].get('code')
            raise Problem(t(ERRORS[code]) if code in ERRORS else 'AllDebrid: %s' % magnet['error'].get('message', code), code)
        return str(magnet['id']), bool(magnet.get('ready'))

    CHECK_LIMIT = 12      # how many torrents one cache check may upload (the account holds at most 30 active ones)

    def cached(self, hashes):
        """{info-hash: True} for the torrents AllDebrid already has (they unlock at once). AllDebrid has no availability call any more: the official API lists no
        `magnet/instant` (the owner's build 1047 log: `error:Problem` on every play), and says only that `magnet/upload` returns `ready` ("whether the magnet is already
        available"). So the hashes are uploaded in one batch, `ready` is read, and every one that is not ready is deleted again at once so it does not start fetching or
        fill the account's 30 active slots. A ready one stays: the play that follows asks for it again and gets it instantly. At most CHECK_LIMIT hashes (the caller
        chooses them); a failed upload raises, so the caller can say "not asked" and not "not cached"."""
        found, stale = {}, []
        wanted = [str(h).lower() for h in hashes if h][:self.CHECK_LIMIT]
        if not wanted:
            return found
        data = self.call('/v4/magnet/upload', post={'magnets[]': wanted})
        for entry in data.get('magnets') or []:
            if not isinstance(entry, dict) or entry.get('error'):
                if isinstance(entry, dict) and isinstance(entry['error'], dict) and entry['error'].get('code') == COOLDOWN:
                    self.cooled = True      # own_pipeline.check tells the play
                continue
            key = str(entry.get('hash') or '').lower()
            if entry.get('ready') and key:
                found[key] = True
            elif entry.get('id') is not None:
                stale.append(entry['id'])
        if stale:        # the tidy-up runs behind the answer: up to twelve serial calls were 1.2 s the play waited for (build 1081 log 5c6fd790)
            import threading

            def tidy():
                for magnet_id in stale:
                    try:
                        self.call('/v4/magnet/delete', post={'id': magnet_id})
                    except Exception:
                        pass          # a leftover is only a tidy-up; the account's own list shows it
            threading.Thread(target=tidy, daemon=True).start()
        return found

    def status(self, magnet_id):
        """(statusCode, fraction fetched 0..1, AllDebrid's words) for a torrent it is fetching."""
        data = self.call('/v4.1/magnet/status', {'id': magnet_id})
        magnet = data.get('magnets') or {}
        if isinstance(magnet, list):
            magnet = magnet[0] if magnet else {}
        self.last_magnet = magnet        # the raw reply (seeders, speed...), read only by the fetch log in integrated_stream
        code = int(magnet.get('statusCode', 0))
        size = float(magnet.get('size') or 0)
        done = float(magnet.get('downloaded') or 0)
        return code, (done / size if size else 0.0), str(magnet.get('status') or '')

    def files(self, magnet_id):
        """[(path inside the torrent, size, AllDebrid link)] for every file of a ready torrent."""
        data = self.call('/v4/magnet/files', post={'id[]': [magnet_id]})
        magnet = (data.get('magnets') or [{}])[0]
        out = []

        def walk(nodes, prefix):
            for node in nodes or []:
                name = str(node.get('n') or '')
                if 'e' in node:
                    walk(node['e'], prefix + name + '/')
                elif node.get('l'):
                    out.append((prefix + name, int(node.get('s') or 0), node['l']))
        walk(magnet.get('files'), '')
        return out

    def magnet_info(self, magnet_id):
        data = self.call('/v4.1/magnet/status', {'id': magnet_id})
        magnet = data.get('magnets') or {}
        if isinstance(magnet, list):
            magnet = next((m for m in magnet if str(m.get('id')) == str(magnet_id)), {})
        return magnet

    def created(self, magnet_id):
        """When AllDebrid first saw this magnet (epoch seconds), or None when it does not say: the proof that this app added it (a magnet already in the account is the person's)."""
        try:
            return float(self.magnet_info(magnet_id).get('uploadDate')) or None
        except (TypeError, ValueError):
            return None

    def delete(self, magnet_id):
        """Remove one magnet from the account's list (never the file on Drive). The caller has checked it is this app's own."""
        return self.call('/v4/magnet/delete', post={'id': str(magnet_id)})

    def restart(self, magnet_id):
        """Only failed magnets may restart; caller must verify hash/account association."""
        return self.call('/v4/magnet/restart', post={'id': str(magnet_id)})

    def host_support(self, link, now=time.monotonic):
        """True=supported domain, False=not listed, None=unknown. Never send the link.

        Cache public domains for six hours; failures retry after five minutes and
        leave unlock available. Internal magnet links bypass hoster classification.
        """
        try:
            parsed=urllib.parse.urlsplit(link)
            host=(parsed.hostname or '').lower().rstrip('.')
        except ValueError:
            return None
        if parsed.scheme not in ('http','https') or not host:
            return None
        if any(host == d or host.endswith('.'+d) for d in ('alldebrid.com','alldebrid.fr','alldebrid.link')):
            return True
        with _HOST_LOCK:
            if now() >= _HOST_CACHE['until']:
                try:
                    # Optional metadata must not alter account/source health.
                    data=self._call('/v4/hosts/domains')
                    groups=[data[k] for k in ('hosts','streams','redirectors')]
                    if not all(isinstance(g,list) for g in groups):raise ValueError()
                    entries=[d for g in groups for d in g]
                    if not entries or not all(isinstance(d,str) and re.fullmatch(r'[a-zA-Z0-9.-]+',d) for d in entries):
                        raise ValueError()
                    domains={d.lower().rstrip('.') for d in entries}
                    _HOST_CACHE.update(domains=domains,until=now()+21600)
                except (Problem,Busy,ValueError,KeyError,TypeError):
                    _HOST_CACHE.update(domains=None,until=now()+300)
            domains=_HOST_CACHE['domains']
            if domains is None:return None
            return any(host == d or host.endswith('.'+d) for d in domains)

    def unlock(self, link):
        """(direct HTTPS URL, file name, size) for one AllDebrid link."""
        if self.validate_hosts and self.host_support(link) is False:
            raise Problem('AllDebrid does not list this file host as supported.', 'LINK_HOST_NOT_SUPPORTED')
        data = self.call('/v4/link/unlock', {'link': link})
        if not data.get('link'):
            raise Problem('AllDebrid did not give a download link for this file yet.')
        return data['link'], str(data.get('filename') or ''), int(data.get('filesize') or 0)


def pack_number(base, episode):
    """The absolute number of a later season's episode. ISSUE-262 (owner screenshot and log e56f8adf, build 406: 22 Naruto
    Shippuden S2 episodes failed "This torrent has no video file"): TMDb numbers some shows' later seasons on from the
    last ("Naruto Shippuden S02E33" is the 33rd episode), others from 1 (S02E01). An episode number past the episodes
    before its season is already absolute; adding them again looked for episode 65 in a 001-500 pack."""
    episode = int(episode)
    return episode if episode > base else base + episode


def pick(files, kind, season=None, episode=None, episodes=None, offset=None, expected=None, release=''):
    """The video files to copy: the largest for a movie, the matching episode for an episode, every episode for a
    season. Samples and extras are left out."""
    videos = [f for f in files if f[0].lower().endswith(VIDEO) and not re.search(r'(?i)(^|[/._ -])(sample|trailer|extras?)([/._ -]|$)', f[0])]
    if kind == 'movie':
        return sorted(videos, key=lambda f: -f[1])[:1]
    def number(name):
        m = re.search(r'(?i)\bS(\d{1,2})[ ._-]?E(\d{1,4})\b', name) or re.search(r'\b(\d{1,2})x(\d{2,3})\b', name)
        return (int(m.group(1)), int(m.group(2))) if m else None
    def span(path):
        """(season, first, last) of the episodes a file's name says, also for a double episode (S01E01E02, S01E01-E02, S01E01-02), or None."""
        name = path.rsplit('/', 1)[-1]
        m = re.search(r'(?i)\bS(\d{1,2})[ ._-]?E(\d{1,4})(?:(?:[ ._]?-?[ ._]?E|-)(\d{1,4}))+(?![A-Za-z0-9])', name)
        if m and int(m.group(2)) < int(m.group(3)) <= int(m.group(2)) + 3:
            return int(m.group(1)), int(m.group(2)), int(m.group(3))
        found = number(name)
        return found and (found[0], found[1], found[1])
    if kind == 'episode' and season and episode:
        target = (int(season), int(episode))
        if expected and expected.get('numbering'):   # anime numbered differently by releases (anime_match.py)
            import anime_match
            videos, named = anime_match.pick_files(videos, expected, release, absolute)
            if named:
                return sorted(named, key=lambda f: -f[1])[:1]
        wanted = [f for f in videos if number(f[0].rsplit('/', 1)[-1]) == target] or [f for f in videos if (span(f[0]) or (None, 0, 0))[0] == target[0] and span(f[0])[1] <= target[1] <= span(f[0])[2]]
        base = 0 if target[0] == 1 else offset
        if not wanted and base is not None:
            # Owner builds 317-328 (end-to-end check, scripts/test_download_e2e.py): a complete-series pack names episodes
            # by absolute number ("Naruto Shippuden Episode 006 ….mkv"); nothing matched S01E06 and every episode job
            # copied the pack's largest file (its film) as "S01E01". Season 1's episodes are the first absolute numbers.
            # Later seasons: absolute = the episodes before this season (TMDb, debrid_drive passes offset) + episode.
            wanted = [f for f in videos if not number(f[0].rsplit('/', 1)[-1]) and absolute(f[0]) == pack_number(base, target[1])
                      and season_folder(f[0]) in (None, target[0])]
        if wanted:
            return sorted(wanted, key=lambda f: -f[1])[:1]
        # A torrent of one video is that episode; with several and none named so, nothing is copied (the job says so)
        # rather than the largest file. One that names another season or episode is not it (a show that releases number differently was settled above).
        return videos if len(videos) == 1 and not span(videos[0][0]) else []
    if episodes and season:   # the episodes picked from a season (a pack holds them all)
        wanted = {(int(season), int(n)) for n in episodes}
        found = sorted([f for f in videos if number(f[0].rsplit('/', 1)[-1]) in wanted], key=lambda f: f[0])
        base = 0 if int(season) == 1 else offset
        if not found and base is not None:   # an absolute-numbered pack
            numbers = {pack_number(base, n) for n in episodes}
            found = sorted([f for f in videos if not number(f[0].rsplit('/', 1)[-1]) and absolute(f[0]) in numbers], key=lambda f: f[0])
        return found
    numbered = [f for f in videos if number(f[0].rsplit('/', 1)[-1])]
    if kind == 'season' and str(season or '').isdigit():
        # Owner (build 252: "season 1-3 of naruto shippuden ... somehow its downloading everything", queue over 500): a
        # complete-series pack names episodes by absolute number ("Episode 001 Homecoming.mkv"), nothing matched SxxEyy
        # and every video in the torrent (500 episodes and the films) was queued for each season. A season copies only
        # that season: SxxEyy names first, then a "Season NN" / "S01" folder; never the whole pack.
        s = int(season)
        by_name = [f for f in numbered if number(f[0].rsplit('/', 1)[-1])[0] == s]
        if by_name:
            return sorted(by_name, key=lambda f: f[0])
        by_folder = [f for f in videos if season_folder(f[0]) == s]
        if by_folder:
            return sorted(by_folder, key=lambda f: f[0])
        if numbered:   # the pack is numbered by season, just not this one
            return []
    chosen = sorted(numbered or videos, key=lambda f: f[0])
    if kind == 'season' and len(chosen) > SEASON_MAX:
        raise TooMany(len(chosen))
    return chosen


SEASON_MAX = 60   # more video files than any season: a whole-series pack, never queued blindly


class TooMany(Exception):
    def __init__(self, count):
        Exception.__init__(self, t('This version holds %d videos (a whole series), not one season. Pick a season pack.') % count)
        self.count = count


ABSOLUTE = re.compile(r'(?i)(?:\bepisode[\s._-]*|\bep\.?[\s._-]*|\s[-–][\s._-]*|\bE)(\d{1,4})(?![\dpP])\b')


def absolute(path):
    """The episode number of a name with no season: 'Show Episode 006 Title.mkv', '[Sub] Show - 006 [1080p].mkv',
    'Show E006.mkv' -> 6; None when there is none."""
    base = re.sub(r'\[[^\]]*\]|\([^)]*\)', ' ', str(path).rsplit('/', 1)[-1])
    base = re.sub(r'[._]+', ' ', re.sub(r'\.[A-Za-z0-9]{2,4}$', '', base))
    m = ABSOLUTE.search(base)
    return int(m.group(1)) if m else None


def season_folder(path):
    """The season a file's folders name ('Show (001-500)/Season 01 (001-032)/Episode 001.mkv' -> 1), or None."""
    for part in str(path).split('/')[:-1]:
        m = re.search(r'(?i)\bseason[ ._-]*0*(\d{1,2})\b', part) or re.search(r'(?i)^S0*(\d{1,2})(?:\b|$)', part.strip())
        if m:
            return int(m.group(1))
    return None
