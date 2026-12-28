"""Our own movie and TV pipeline (Phases 1-3 of docs/TV-MOVIES-PIPELINE.md): find -> check -> rank -> resolve.

Kodi-free: every outside piece (search, debrid services, resolver, clock, log) is injected, so host tests run on saved fixtures and never touch a site.
The pieces it reuses are the ones the backup path already uses: `independent_sites.search_all` (the parallel, budgeted search), `debrid_pick.services`
(AllDebrid, then TorBox, with failover) and `integrated_stream.resolve` (add, wait, pick the file, unlock).

Log lines (xbmc.log, "Kodi iOS own: ..."): one per scraper (found N / empty / the typed outcome), one for the cache check, one for the ranking and one per
resolve attempt. Never a link, a token, a hash, a magnet or a release name.

Order of play: rows marked cached, then unchecked ones (a short wait), then, only when none of those started, the best row the service must fetch first
(the "preparing" state: add the magnet and wait, with a progress callback). With no service signed in the result is `no_service` and carries the best
row by resolution, size and seeders, so the caller can offer a peer stream (behind the existing torrent prompt, after a VPN notice).
"""
from file_lock import replace as atomic_replace
import os as _os_name
import re
import time
from reimagined_words import t

CACHED, UNCHECKED, UNCACHED, UNKNOWN = 'cached', 'unchecked', 'uncached', 'unknown'
MAX_TRIES = 3                      # resolve attempts before giving up on the list
PREPARE_SECONDS = 120              # how long a service may keep fetching a torrent it does not have yet (a fetch the race hands over goes on this long in the background)
PROBE_ROWS = 8                     # rows the service is asked about at once (add, no waiting) while the quality is chosen
PROBE_WAIT = 4.0                   # seconds the play waits for those answers after the quality is known (a chosen quality has usually taken longer than that)
RACE_WIDTH = 3                     # sources the service fetches at the same time when none is stored; the first one ready plays
RACE_STORED_SECONDS = 10           # the same race when a source of another quality is already stored: the chosen quality gets this long to start fetching, then the stored one plays (PC log 2026-12-12: 3 x 8 s of tries and a 30 s race, 64 s, with cached 1080p unused)
RACE_SECONDS = 30                  # then the play moves on to a peer stream while the fetches go on (owner, 2026-12-08: "I want all sources to be fast")
CACHED_SECONDS = 20                # a cached row resolves in a moment
UNCHECKED_SECONDS = 8              # an unchecked row the service already holds opens in a second or two; one it must fetch first is the fetch race's job (PC log 2026-12-12: three 720p rows were waited for 25 s each, one after another, 75 s)
SEARCH_SECONDS = 25                # total search budget (the per-site timeouts live in independent_sites)
RESOLUTION = {'4k': 4, '1440p': 3, '1080p': 2, '720p': 1, '480p': 0, 'sd': 0}
SIZE_CAP_GB = 40.0                 # past this a file is a remux the phone struggles with (deck_picker.HEAVY_GB): bigger stops counting as better
AUDIO = re.compile(r'(?i)atmos|truehd|dts[-. ]?(hd|x)|ddp|dd\+|eac3|e-ac-3|ac3|dd5')
SINGLE = re.compile(r'(?i)\bS\d{1,2}[ ._-]?E\d{1,3}\b|\b\d{1,2}x\d{2,3}\b')
DISC = re.compile(r'(?i)\b(m2ts|bdmv|iso|bd25|bd50|bd66|bd100|disc)\b|complete[ .]u?hd[ .]?blu[ .-]?ray|uhd[ .]bd')
GUESS_SECONDS = {'movie': 110 * 60, 'episode': 45 * 60}      # a typical length when the title's own is not known (as the version page does)
# A release named for another language (a French / Castellano dub) plays its first audio track in that language: it goes after the releases that are not (PC #124: a French 1080p led for an
# English viewer). "VOSTFR" / "SUBFRENCH" keep the original audio and are not penalised. A name that also says English / ENG keeps its place.
FOREIGN = re.compile(r'(?i)(?<![a-z])(true[ ._-]?french|french|vff|vfq|vf2|german|ita(?:lian)?|castellano|latino|spanish|russian|hindi|polish|portuguese|dublado)(?![a-z])')
ENGLISH = re.compile(r'(?i)(?<![a-z])(english|eng|dual[ ._-]?audio)(?![a-z])|vostfr|sub[ ._-]?(french|german|ita|spanish)')
# Dolby Vision with no HDR10 base layer (WEB-DL rips are often profile 5): without Dolby Vision hardware its colours are wrong (purple and green), and Kodi on a PC does not map it. A name that
# also says HDR / HDR10 has the plain HDR10 layer to fall back on and is fine.
DV_ONLY = re.compile(r'(?i)(?<![a-z0-9])(dv|dovi|dolby[ ._-]?vision)(?![a-z0-9])')
HDR10 = re.compile(r'(?i)(?<![a-z0-9])(hdr10\+?|hdr)(?![a-z0-9])')
# Codecs a PC may have to decode in software: AV1 (hardware decode only on newer cards) and 10-bit H.264 (Hi10P: no hardware decode anywhere). 10-bit HEVC is fine.
AV1 = re.compile(r'(?i)(?<![a-z0-9])av1(?![a-z0-9])')
HI10 = re.compile(r'(?i)(?<![a-z0-9])hi10p?(?![a-z0-9])')
BIT10 = re.compile(r'(?i)(?<![a-z0-9])10[ ._-]?bits?(?![a-z0-9])')
H264 = re.compile(r'(?i)(?<![a-z0-9])(x264|h[ ._-]?264|avc)(?![a-z0-9])')
H265 = re.compile(r'(?i)(?<![a-z0-9])(x265|h[ ._-]?265|hevc)(?![a-z0-9])')
# A copy filmed in a cinema or taken from a screener (CAM, HDCAM, TS/HDTS, telesync, TC/telecine, SCR/DVDScr, R5, workprint): the old Umbrella picker listed these last (LOW). A letter or digit
# on either side means it is part of another word (DTS, Camp, TS3), so only a whole tag counts.
LOW_COPY = re.compile(r'(?i)(?<![a-z0-9])(cam(?:[ ._-]?rip)?|hd[ ._-]?cam|(?:hd[ ._-]?)?ts|tele[ ._-]?sync|(?:hd[ ._-]?)?tc|tele[ ._-]?cine|scr|screener|dvd[ ._-]?scr|r5|work[ ._-]?print)(?![a-z0-9])')
HDR = re.compile(r'(?i)\bhdr10\+?\b|\bhdr\b|\bdv\b|dolby[ .-]?vision')

PLAY, NO_SERVICE, NONE, FAILED, CANCELED = 'play', 'no_service', 'none', 'failed', 'canceled'
BUCKETS = ('4k', '1080p', '720p', 'sd')     # the four qualities the picker offers (DEC-096); 1440p counts with 1080p, 480p and below with SD
CANCEL = 'cancel'                           # what `choose` returns when the person closed the picker
NOBODY = 'nobody'                           # ... when a late count said, with the card open, that nobody can send any of it (p2p_offer, Windows)


def bucket_of(quality):
    quality = str(quality or '').lower()
    return '4k' if quality in ('4k', '2160p') else '1080p' if quality in ('1080p', '1440p') else '720p' if quality == '720p' else 'sd'


class Result(object):
    """kind is PLAY (url set), NO_SERVICE, NONE (nothing found or nothing playable), FAILED (every try failed) or CANCELED."""
    def __init__(self, kind, url='', item=None, why='', tried=(), quality='', wanted=''):
        self.kind, self.url, self.item, self.why, self.tried = kind, url, item, why, list(tried)
        self.quality, self.wanted = quality, wanted      # the quality that plays, and the one asked for (they differ only when it had to be dropped)


_PLAY = {'start': 0.0, 'last': 0.0}
TIMED = ('quality sheet', 'hand-over', 'rank', 'check')   # check services, rank, sheet answer, hand-over: the stages of one play
PLAY_GAP = 90.0          # seconds of quiet that start a new play's timeline


def stamp(now=None):
    """Seconds since this play's first line (a quiet stretch of PLAY_GAP seconds starts a new play). PC #124: the stages of one play were five separate log lines with no total."""
    now = time.monotonic() if now is None else now
    if not _PLAY['last'] or now - _PLAY['last'] > PLAY_GAP:
        _PLAY['start'] = now
    _PLAY['last'] = now
    return now - _PLAY['start']


def line(log, text):
    try:
        mark = stamp()
        if text.startswith(TIMED):       # only the stages a person waits on, so the other lines (and what reads them) stay as they were
            text = '%s [play +%.1f s]' % (text, mark)
        if log is None:
            import xbmc
            xbmc.log('Kodi iOS own: ' + text, xbmc.LOGINFO)
        else:
            log('Kodi iOS own: ' + text)
    except Exception:
        pass


def anime_kind(exp):
    """A show made in Japan is searched as `anime`: release names may carry only the absolute number ("Show - 054") as well as SxxEyy, and the anime identity
    accepts both. Anything else stays `episode`."""
    if exp.get('kind') == 'episode' and 'JP' in (exp.get('countries') or []):
        return dict(exp, kind='anime')
    return exp


def request_from_params(params, enrich=None, offset=None):
    """The request for one movie or episode from the plugin URL's values (title [the show's title for an episode], year, tmdb, imdb, tvdb, season, episode, anime).
    `enrich(exp)` adds TMDb's titles, country and absolute number (source_match.enrich on the phone); `offset(exp)` is how many episodes come before the season
    (drivelibrary.absolute_offset), kept for packs that number episodes straight through. None when the title cannot be identified."""
    import provider_fallback
    import source_match
    kind = params.get('type') or 'movie'
    if kind == 'movie':
        exp = source_match.expected('movie', [params.get('title') or ''], year=params.get('year'), imdb=params.get('imdb'), tmdb=params.get('tmdb'))
    elif kind == 'episode':
        exp = source_match.expected('anime' if params.get('anime') == '1' else 'episode', [params.get('title') or ''], imdb=params.get('imdb'), tmdb=params.get('tmdb'),
                                    season=params.get('season'), episode=params.get('episode'), show_year=params.get('year'), absolute=params.get('absolute'))
    else:
        return None
    if enrich is not None:
        try:
            exp = enrich(exp) or exp
        except Exception:
            pass
    if kind == 'episode':
        exp = anime_kind(exp)
    request = provider_fallback.request_from_expected(exp, 'stream')
    request['integrated_stream'] = True
    if kind == 'episode' and offset is not None:
        try:
            base = offset(exp)
        except Exception:
            base = None
        if base is not None:
            request['absolute_base'] = base
    return request if provider_fallback.eligible(request) else None


def size_gb(candidate):
    import provider_fallback
    return provider_fallback.size_gb(candidate)


def find(request, search_fn, cancel=None, timeout=SEARCH_SECONDS, log=None, on_early=None):
    """-> (candidates, report). `search_fn(request, cancel=, timeout=)` returns (outcome, candidates, {site: outcome}), like independent_sites.search_all.
    One line per site: how many rows it gave (or its typed outcome)."""
    began = time.monotonic()
    outcome, found, report = search_fn(request, cancel=cancel, timeout=timeout, **({'on_early': on_early} if on_early else {}))
    waited = time.monotonic() - began
    per = {}
    for item in found:
        per[item.get('site') or '?'] = per.get(item.get('site') or '?', 0) + 1
    for site in sorted(set(report) | set(per)):
        count = per.get(site, 0)
        line(log, 'find site=%s %s' % (_word(site), 'found=%d' % count if count else 'outcome=%s' % _word(report.get(site, 'empty'))))
    late = sorted(site for site, state in report.items() if state in ('pending', 'timeout'))
    line(log, 'find total=%d outcome=%s took=%.1fs healthy=%d (5+ peers)%s' % (len(found), _word(outcome), waited, sum(1 for i in found if int(i.get('seeders') or 0) >= 5),
                                                                          ' late=' + ','.join(_word(x) for x in late) if late else ''))
    return list(found), report


def _key(item):
    return item.get('_id') or str(item.get('torrent_hash') or '').lower() or id(item)


def _word(value):
    return ''.join(c for c in str(value or '') if c.isalnum() or c in '-_.')[:30] or '?'


QUICK_REFUSAL = 3.0              # a service answering with its own error in under this long is refusing the account, not failing to fetch a torrent
REFUSED_FILE = 'check-refused.json'
REFUSED_SECONDS = 15 * 60        # a service that refused the cache check is not asked again for this long (the owner's phone log: AllDebrid answered error:Problem every play). Six hours kept the check off long after the owner had fixed the cause (VPN), so every source stayed 'unchecked'


class Refusals(object):
    """Which services refused the cache check lately, kept in the profile so the next play does not ask again. Best effort: no profile means no memory."""
    def __init__(self, profile=None, clock=time.time):
        self.profile, self.clock = profile, clock

    def _path(self):
        import os
        if self.profile is None:
            try:
                import own_providers
                self.profile = own_providers.profile_dir() or ''
            except Exception:
                self.profile = ''
        return os.path.join(str(self.profile), 'addon_data', 'service.kodi.ios.bootstrap', REFUSED_FILE) if self.profile else ''

    def _load(self):
        import json
        try:
            with open(self._path(), encoding='utf-8') as handle:
                data = json.load(handle)
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError, TypeError):
            return {}

    def clear(self, name):
        import json
        import os
        target = self._path()
        data = self._load()
        if target and data.pop(name, None) is not None:
            try:
                with open(target + '.tmp', 'w', encoding='utf-8') as handle:
                    json.dump(data, handle)
                atomic_replace(target + '.tmp', target)
            except OSError:
                pass

    def active(self, name):
        try:
            at = float(self._load().get(name) or 0)
            return at > 0 and self.clock() - at < REFUSED_SECONDS
        except (TypeError, ValueError):
            return False

    def note(self, name):
        import json
        import os
        target = self._path()
        if not target:
            return
        try:
            data = self._load()
            data[name] = int(self.clock())
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with open(target + '.tmp', 'w', encoding='utf-8') as handle:
                json.dump(data, handle)
            atomic_replace(target + '.tmp', target)
        except OSError:
            pass


def pick_for_check(items, limit):
    """The info-hashes worth asking a service that checks only `limit` at a time: the most-seeded rows of each quality in turn (so every quality gets an answer for its
    best candidates before any quality gets a second one)."""
    groups = {}
    for item in items:
        if item.get('torrent_hash'):
            groups.setdefault(bucket_of(item.get('quality')), []).append(item)
    for rows in groups.values():
        rows.sort(key=lambda i: -(i.get('seeders') or 0))
    chosen = []
    for depth in range(limit):
        for key in BUCKETS:
            rows = groups.get(key, [])
            if depth < len(rows) and len(chosen) < limit:
                chosen.append(str(rows[depth]['torrent_hash']).lower())
    return chosen


CHECK_CAP = 9.0        # Windows only: seconds the whole debrid cache check may take (build 152 rerun: Severance 4K waited 30 s for one slow service; the other services answered in 0.4 s)


def _capped(call, cap):
    """call() on a thread, waited for at most `cap` seconds. -> (answered, value). A call that is still running is left to finish by itself (its answer is dropped)."""
    import threading
    box = []

    def work():
        try:
            box.append(('ok', call()))
        except Exception as error:   # noqa: BLE001
            box.append(('error', error))
    worker = threading.Thread(target=work, daemon=True)
    worker.start()
    worker.join(max(0.1, cap))
    if not box:
        return False, None
    if box[0][0] == 'error':
        raise box[0][1]
    return True, box[0][1]


def check(items, pool, log=None, refused=None):
    """Mark each row cached / unchecked / uncached / unknown, in place. One batched call per service that can answer (TorBox's checkcached); a
    service that cannot answer leaves its rows `unchecked` (AllDebrid answers through magnet/instant, as Umbrella does). A failed call leaves them `unknown`."""
    hashes = [str(i.get('torrent_hash') or '').lower() for i in items if i.get('torrent_hash')]
    for item in items:
        item['cache'] = UNCHECKED if pool else UNKNOWN
        item['cache_service'] = ''
    # A service with no availability call (AllDebrid in this app) may well have a row another service says it does not: "not cached" is only true when every
    # service in the pool could be asked. A row with no hash cannot be asked about at all.
    blind = False
    for service in pool:
        if refused is not None and refused.active(service.name):
            blind = True
            continue
        try:
            api = service.make()
            client = getattr(api, 'client', api)         # TorBox's api wraps its client; AllDebrid's client is the api itself
            if getattr(client, 'cached', None) is None:
                blind = True
        except Exception:
            blind = True
    answered = False
    began = time.monotonic()
    for service in pool:
        if not hashes:
            break
        if refused is not None and refused.active(service.name):
            line(log, 'check service=%s outcome=skipped (refused lately)' % _word(service.name))
            continue
        try:
            api = service.make()
            client = getattr(api, 'client', api)
            ask = getattr(client, 'cached', None)
            if ask is None:
                continue
            limit = getattr(client, 'CHECK_LIMIT', 0)
            asked = set(pick_for_check(items, limit)) if limit else set(hashes)
            if _os_name.name == 'nt':
                left = CHECK_CAP - (time.monotonic() - began)
                if left <= 0.2:
                    line(log, 'check service=%s outcome=skipped (the check budget of %.0f s is spent)' % (_word(service.name), CHECK_CAP))
                    blind = True
                    continue
                answered_in_time, hit = _capped(lambda: ask([h for h in hashes if h in asked]) if limit else ask(hashes), left)
                if not answered_in_time:
                    line(log, 'check service=%s outcome=slow (no answer in %.0f s, rows stay unchecked)' % (_word(service.name), left))
                    blind = True
                    for item in items:
                        if item['cache'] == UNCHECKED:
                            item['cache'] = UNKNOWN
                    continue
            else:
                hit = ask([h for h in hashes if h in asked]) if limit else ask(hashes)
        except Exception as error:
            line(log, 'check service=%s outcome=error:%s code=%s' % (_word(service.name), type(error).__name__, _word(getattr(error, 'code', ''))))
            blind = True        # a service that could not answer must not let another's "not cached" stand for it
            if refused is not None:
                refused.note(service.name)
            for item in items:
                if item['cache'] == UNCHECKED:
                    item['cache'] = UNKNOWN
            continue
        answered = True
        if refused is not None:
            refused.clear(service.name)       # it answered: a past refusal no longer holds
        for item in items:
            key = str(item.get('torrent_hash') or '').lower()
            if item['cache'] == CACHED or not key:
                continue
            if key not in asked:
                continue          # not asked (a service that can check only a few at a time): it stays unchecked, never "not cached"
            if hit.get(key):
                item['cache'], item['cache_service'] = CACHED, service.name
            elif not blind:
                item['cache'], item['cache_service'] = UNCACHED, ''
    counts = {}
    for item in items:
        counts[item['cache']] = counts.get(item['cache'], 0) + 1
    line(log, 'check services=%d asked=%s %s' % (len(pool), 'yes' if answered else 'no', ' '.join('%s=%d' % kv for kv in sorted(counts.items())) or 'rows=0'))
    return items


class EarlyCheck(object):
    """The cache check, started on the first candidates while the slower sites are still answering (owner, 2026-12-06: the check waited for the whole search, 1.2 s in the
    Breaking Bad log). `start(items)` checks them on a thread, marking each row in place; `finish(found)` waits for that, then checks only the rows it did not
    answer (a row it marked cached or uncached is kept), and returns the whole list marked."""
    def __init__(self, pool, log, refused):
        self.pool, self.log, self.refused, self.thread, self.items = pool, log, refused, None, []

    def start(self, items):
        import threading
        if self.thread is not None or not items:
            return
        self.items = list(items)

        def work():
            try:
                check(self.items, self.pool, log=self.log, refused=self.refused)
            except Exception:
                pass
        self.thread = threading.Thread(target=work, daemon=True)
        self.thread.start()

    def finish(self, found):
        if self.thread is not None:
            self.thread.join(30)
        done = {id(item) for item in self.items if item.get('cache') in (CACHED, UNCACHED)}
        rest = [item for item in found if id(item) not in done]
        if len(rest) == len(found):
            return check(found, self.pool, log=self.log, refused=self.refused)
        if rest:
            check(rest, self.pool, log=self.log, refused=self.refused)
        return found


def heavy(item, fit):
    """A raw disc copy, a file bigger than SIZE_CAP_GB, or (once the connection's limit is known) one whose average bitrate (size over the title's length) is over it:
    listed after the lighter ones, never dropped (the version page of Umbrella did the same, ISSUE-497)."""
    name = str(item.get('name') or '')
    if size_gb(item) > SIZE_CAP_GB or DISC.search(name):
        return 1
    limit, runtime = (fit or {}).get('limit') or 0, (fit or {}).get('runtime') or 0
    return 1 if limit > 0 and runtime > 0 and size_gb(item) * 8590.0 / runtime > limit else 0


def mbps(item, fit):
    runtime = (fit or {}).get('runtime') or 0
    return size_gb(item) * 8590.0 / runtime if runtime > 0 else 0.0


def speed_key(item):
    """'alldebrid|apibay' for the source-speed memory (the same key shape as Umbrella's sources): the service that has it and the site that found it."""
    service = {'debrid': 'alldebrid'}.get(item.get('cache_service') or '', item.get('cache_service') or '')
    return '%s|%s' % (service, str(item.get('site') or item.get('provider') or '').lower())


def codec_risk(item, fit=None):
    """0 plays in hardware, 1 may decode in software, 2 may decode in software at 4K (the stutter case). Windows only (owner-approved recommendation work, 2026-12-14). AV1 is fine
    when the card is known to decode it (fit['av1'] True, from gpu_probe); unknown counts as no. Hi10P never has hardware decode."""
    if _os_name.name != 'nt':
        return 0
    name = str(item.get('name') or '')
    av1 = bool(AV1.search(name)) and (fit or {}).get('av1') is not True
    hi10 = bool(HI10.search(name)) or (bool(BIT10.search(name)) and bool(H264.search(name)) and not H265.search(name))
    if not (av1 or hi10):
        return 0
    return 2 if bucket_of(item.get('quality')) == '4k' else 1


def same_release(item, fit=None):
    """0 when the file is from the release group that last played for this show (fit['last'], from last_release), 1 otherwise; 0 for all when no group is known. Windows only
    (owner-approved recommendation work, 2026-12-14): between two otherwise equal files the next episode comes from the same encode, so audio, subtitles and picture stay alike."""
    last = (fit or {}).get('last')
    if _os_name.name != 'nt' or not last:
        return 0
    import last_release
    return 0 if last_release.group_of(item.get('name')) == last else 1


def dv_risk(item):
    """1 for a Dolby Vision file with no HDR10 layer named. Windows only (owner-approved recommendation work, 2026-12-14): after every file that shows right colours."""
    name = str(item.get('name') or '')
    return 1 if _os_name.name == 'nt' and DV_ONLY.search(name) and not HDR10.search(name) else 0


def hdr_bonus(item, fit=None):
    """The HDR / Dolby Vision tiebreak (1, else 0). Windows only: when the display is known not to be in HDR mode (fit['hdr'] is False) there is no bonus, as HDR on an SDR screen needs
    tone mapping. Unknown (None) and every other system keep the bonus."""
    if not HDR.search(str(item.get('name') or '')):
        return 0
    return 0 if _os_name.name == 'nt' and (fit or {}).get('hdr') is False else 1


def low_copy(item):
    """1 for a cinema or screener copy. Windows only (owner-approved recommendation work, 2026-12-14): such a copy goes after every other source, even one the service must still fetch,
    and plays only when nothing else exists. Other systems keep the old order."""
    return 1 if _os_name.name == 'nt' and LOW_COPY.search(str(item.get('name') or '')) else 0


def rank_key(item, episode=False, fit=None):
    """Smaller sorts first: cached, then (with a `fit`: files that never opened on this phone last, then ones too heavy for the connection after the lighter ones),
    resolution, then size (a bitrate proxy, capped), then audio and HDR, then the sources that opened fast before, then seeders."""
    name = str(item.get('name') or '')
    order = {CACHED: 0, UNCHECKED: 1, UNKNOWN: 2, UNCACHED: 3}
    # An episode that the service has to fetch first is quicker as its own torrent than as a whole season pack; a cached pack is instant either way.
    pack = 0 if item.get('cache') == CACHED or not episode else (0 if SINGLE.search(name) else 1)
    speed = (fit or {}).get('speed')
    bad = 1 if speed is not None and speed.is_bad(speed_fingerprint(item)) else 0
    learned = -speed.score(speed_key(item), item.get('cache') == CACHED) if speed is not None else 0
    foreign = 1 if FOREIGN.search(name) and not ENGLISH.search(name) else 0
    return (low_copy(item), order.get(item.get('cache'), 2), pack, bad, foreign, heavy(item, fit) if fit else 0, dv_risk(item), 1 if codec_risk(item, fit) == 2 else 0, live_tier(item), -RESOLUTION.get(item.get('quality'), 0), 1 if codec_risk(item, fit) else 0, same_release(item, fit), -min(size_gb(item), SIZE_CAP_GB),
            -(1 if AUDIO.search(name) else 0) - hdr_bonus(item, fit), learned, -(item.get('seeders') or 0))


HEALTHY_PEERS = 5


def live_tier(item):
    """For a source the service must still fetch: 0 when the trackers' live count (swarm_scan, set as `live`) shows enough people, 1 when no live count is known (the sites' own
    numbers are often stale, so they only break ties), 2 when only a few are there (1-4: the fetch may crawl or never finish). Stored sources are 0, they come from the service.
    Sits before resolution: a 1080p with two peers waits behind a 720p with forty (owner: "not just looking for quality, also for a seeder available")."""
    live = item.get('live')
    if item.get('cache') == CACHED:
        return 0
    if not live:
        return 1
    return 0 if live[0] + live[1] >= HEALTHY_PEERS else 2


def speed_fingerprint(item):
    import source_speed
    return source_speed.fingerprint(item)


def rank(items, episode=False, fit=None):
    import burnt_subs
    items = burnt_subs.without(items)          # burned-in subtitles cannot be switched off: used only when nothing else exists (owner log d4104513)
    return sorted(items, key=lambda item: rank_key(item, episode, fit))


def make_fit(request, limit=0.0, speed=None, runtime=0):
    """What the ranking knows about this phone and title: `limit` (Mbit/s a version may average, connection_speed.allowed; 0 = unknown), the title's length in
    seconds (a typical one when `runtime` is 0) and the source-speed memory."""
    kind = 'episode' if request.get('media_type') == 'episode' else 'movie'
    return {'limit': float(limit or 0), 'runtime': float(runtime or GUESS_SECONDS[kind]), 'guessed': not runtime, 'speed': speed}


def fit_text(item, fit):
    """One short line for the version sheet: 'Fits your connection, needs 5 Mbit/s' / 'Heavy, needs 12 Mbit/s' / ''."""
    need = mbps(item, fit)
    if not fit or need <= 0 or not fit.get('limit'):
        return ''
    line = t('Heavy, needs %s%d Mbit/s') if heavy(item, fit) else t('Fits your connection, needs %s%d Mbit/s')
    return line % (t('about ', 'Mbit') if fit.get('guessed') else '', max(1, int(round(need))))


def describe(item):
    return {'provider': item.get('site') or item.get('provider'), 'quality': item.get('quality'), 'size': size_gb(item),
            'debrid': item.get('cache_service'), 'source': (item.get('cache') or UNKNOWN).upper()}


def resolve(ranked, request, token, resolve_fn, cancel=None, clock=time.monotonic, log=None, skip=(), prepare=False, preparing=None, speed=None, race_seconds=None):
    """Try the best rows in order. Normal pass: cached then unchecked, at most MAX_TRIES, rows known uncached skipped. `prepare=True`: the best row not in
    `skip` that the service must fetch first, once, with the long wait; `preparing(True/False)` tells the caller to show or clear its progress. -> Result."""
    import pick_trace
    import source_contract
    cancel = cancel or (lambda: False)
    if prepare:
        return _race(ranked, request, token, resolve_fn, cancel, clock, log, skip, preparing, speed, first=race_seconds)
    tried, skipped, count, quick, codes = [], 0, 0, 0, set()
    dead = []      # torrents an answer was about (backup_links.about_torrent); told only when the service was not refusing everything
    for item in ranked:
        if cancel():
            return Result(CANCELED, tried=tried)
        if _key(item) in skip:
            continue
        if not prepare and item.get('cache') == UNCACHED:
            skipped += 1
            continue
        if count >= (1 if prepare else MAX_TRIES):
            break
        count += 1
        tried.append(_key(item))
        limit = PREPARE_SECONDS if prepare else CACHED_SECONDS if item.get('cache') == CACHED else UNCHECKED_SECONDS
        started = clock()
        if prepare:
            line(log, 'prepare state=preparing limit=%ds' % limit)
            if preparing:
                preparing(True)
        try:
            url = item.get('prelink') or resolve_fn(item, request, token, cancel=cancel, timeout=limit)      # prelink: unlocked while the page was open
            error = None if url else RuntimeError('no link')
        except Exception as caught:
            url, error = '', caught
        finally:
            if prepare and preparing:
                preparing(False)
        took = clock() - started
        if speed is not None:        # what opened, and how fast, is remembered against its service and site (labels only) for the next ranking
            try:
                speed.fail(speed_key(item)) if error else speed.ok(speed_key(item), took)
            except Exception:
                pass
        name = 'resolved' if not error else ('no_link' if str(error) == 'no link' else pick_trace.outcome_name(error))
        if error and getattr(error, 'code', None):
            name += ' code=%s' % _word(error.code)
        if error and type(error).__name__ in ('Problem', 'Busy') and took < QUICK_REFUSAL:
            quick += 1
            codes.add(getattr(error, 'code', None))
        pick_trace.attempt(dict(describe(item), source='PREPARING' if prepare else describe(item)['source']), name, took, route='own',
                           log=(lambda text: line(log, text.replace('Kodi iOS pick: ', '', 1))))
        if not error:
            _not_again(dead)
            return Result(PLAY, url=url, item=item, tried=tried)
        if source_contract.classify(error) == source_contract.CANCELED:
            return Result(CANCELED, tried=tried)
        if item.get('torrent_hash'):
            try:
                import backup_links
                if backup_links.about_torrent(error):
                    dead.append(item['torrent_hash'])
            except Exception:
                pass
    if count == 0 and skipped:
        return Result(NONE, why='only_uncached', tried=tried)
    result = Result(FAILED, why='tries=%d' % count, tried=tried)
    result.refused = bool(count >= 2 and quick == count and not prepare)   # every source was answered "no" at once: the service itself is refusing, not these torrents
    if not result.refused:
        _not_again(dead)
    # AllDebrid's NO_SERVER on every try: it refuses calls from a VPN (or data centre) address it has not been told about (PC 2026-12-18, ProtonVPN on: the account check passed,
    # every stream was refused). The person is told that, instead of "said no".
    result.blocked = 'NO_SERVER' if (result.refused and codes == {'NO_SERVER'}) else ''
    return result


def _not_again(dead):
    """A remembered link that gave nothing is not offered as a backup for a while."""
    for digest in dead:
        try:
            import backup_links
            backup_links.failed(digest)
        except Exception:
            pass


def refusal(result):
    """The reason to_peers gives for a refused service: 'vpn_blocked' when AllDebrid refused this VPN, else 'service_refused'."""
    return 'vpn_blocked' if getattr(result, 'blocked', '') == 'NO_SERVER' else 'service_refused'


def swarm_tier(item):
    """0 many peers, 1 some, 2 not reported (a site that sends no count gives 0), 3 only a few: the service fetches a well-seeded torrent in seconds and a bare one may never finish."""
    peers = item.get('seeders') or 0
    return 0 if peers >= 20 else 1 if peers >= 5 else 3 if peers >= 1 else 2


def race_group(ranked, skip=(), width=RACE_WIDTH):
    """The sources to fetch together: the ones in the best row's quality, best-seeded first (ties keep the ranking), topped up from the rest when that quality has fewer."""
    rows = [i for i in ranked if _key(i) not in skip]
    if not rows:
        return []
    same = [i for i in rows if bucket_of(i.get('quality')) == bucket_of(rows[0].get('quality'))]
    order = sorted(range(len(same)), key=lambda n: (swarm_tier(same[n]), n))
    group = [same[n] for n in order][:width]
    return group + [i for i in rows if i not in group][:max(0, width - len(group))]


def _race(ranked, request, token, resolve_fn, cancel, clock, log, skip, preparing, speed, sleep=time.sleep, first=None):
    """The fetch-first pass: up to RACE_WIDTH sources go to the service at once. The first link wins and the others stop; when RACE_SECONDS pass with none ready the result
    is FAILED why=slow_fetch (the caller hands over to peers; the fetches keep going on the service's side). A person's cancel stops everything."""
    import threading
    import pick_trace
    first = RACE_SECONDS if first is None else first
    group = race_group(ranked, skip)
    if not group:
        return Result(FAILED, why='tries=0')
    stop, lock, done, won, asked, began = threading.Event(), threading.Lock(), [], [], [], clock()
    line(log, 'prepare state=preparing race=%d limit=%ds first=%ds peers=%s' % (len(group), PREPARE_SECONDS, first, ','.join(str(i.get('seeders') or 0) for i in group)))
    if preparing:
        preparing(True)

    def work(item):
        started = clock()
        try:
            url = item.get('prelink') or resolve_fn(item, request, token, cancel=lambda: stop.is_set() and not lingering, timeout=PREPARE_SECONDS)
            error = None if url else RuntimeError('no link')
        except Exception as caught:
            url, error = '', caught
            import source_contract
            if source_contract.classify(caught) == source_contract.CANCELED and not stop.is_set():
                asked.append(item)         # the wait itself was cancelled (not by a winner): the person is done
        with lock:
            done.append((item, url, error, clock() - started))
            if url and not error and not won:
                won.append(item)
                stop.set()
    lingering = False
    workers = [threading.Thread(target=work, args=(i,), daemon=True) for i in group]
    for w in workers:
        w.start()
    outcome = None
    try:
        while outcome is None:
            if cancel() or (asked and not won):
                stop.set()
                outcome = 'canceled'
            elif won:
                outcome = 'won'
            elif len(done) >= len(group):
                outcome = 'failed'
            elif clock() - began >= first:
                outcome = 'slow'
            else:
                sleep(0.1)
    finally:
        if preparing:
            preparing(False)
    if outcome == 'slow':
        lingering = True          # the fetches go on for the rest of their 120 s: a title that finishes now opens at once next time
    with lock:
        finished = list(done)
    for item, url, error, took in finished:
        if speed is not None:
            try:
                speed.fail(speed_key(item)) if error else speed.ok(speed_key(item), took)
            except Exception:
                pass
        name = 'resolved' if not error else ('no_link' if str(error) == 'no link' else pick_trace.outcome_name(error))
        if error and getattr(error, 'code', None):
            name += ' code=%s' % _word(error.code)
        pick_trace.attempt(dict(describe(item), source='PREPARING'), name, took, route='own', log=(lambda text: line(log, text.replace('Kodi iOS pick: ', '', 1))))
    tried = [_key(i) for i in group]
    if outcome == 'canceled':
        return Result(CANCELED, tried=tried)
    if outcome == 'won':
        item, url = next((i, u) for i, u, e, t in finished if i is won[0])[:2]
        line(log, 'prepare race won by %s %s %.1fGB after %.1fs (%d of %d finished)' % (item.get('site') or item.get('provider'), item.get('quality'), size_gb(item), clock() - began, len(finished), len(group)))
        return Result(PLAY, url=url, item=item, tried=tried)
    if outcome == 'slow':
        line(log, 'prepare race: nothing ready after %ds, the fetches go on and the play moves to peers' % first)
        return Result(FAILED, why='slow_fetch', tried=tried)
    return Result(FAILED, why='tries=%d' % len(group), tried=tried)


def _attempt(ranked, request, token, resolve_fn, cancel, clock, log, preparing, speed, race_seconds=None):
    """The usual way through a ranked list: cached and unchecked rows first, then (only when none started) the best row the service must fetch first."""
    result = resolve(ranked, request, token, resolve_fn, cancel=cancel, clock=clock, log=log, speed=speed)
    if result.kind == FAILED and getattr(result, 'refused', False):
        return result           # the account is refused: fetching a torrent first would only be refused again
    if result.kind in (NONE, FAILED) and result.why != 'no_sources':
        later = resolve(ranked, request, token, resolve_fn, cancel=cancel, clock=clock, log=log, skip=result.tried, prepare=True, preparing=preparing, speed=speed, race_seconds=race_seconds)
        if later.kind in (PLAY, CANCELED) or later.why != 'tries=0':
            result = later
    return result


def without_dead(ranked, scan, log=None):
    """`ranked` without the sources the trackers say nobody is sharing (swarm_scan, about 3 s, the stored sources are not asked: they play at once). A source no tracker
    answered for stays, since silence is not proof. Never raises: on any trouble every source stays."""
    try:
        asked = [i for i in ranked if i.get('cache') != CACHED and i.get('torrent_hash')]
        answered, dead, alive = scan.apply(asked, scan.scan(asked))
        if dead and getattr(scan, 'rescue', None):      # nobody on the trackers: the DHT may still know people (dht_peers, a few seconds at most)
            looked, back = scan.rescue(asked)
            line(log, 'peer check: %d tracker-dead swarms asked of the DHT, %d have people' % (looked, back))
            dead, alive = dead - back, alive + back
        line(log, 'peer check: %d of %d swarms answered, %d with peers, %d with nobody seen%s' % (answered, len(asked), alive, dead, (' (trackers: %s)' % scan.report()) if getattr(scan, 'report', None) and scan.report() and not answered else ''))
        return [i for i in ranked if not i.get('dead')]
    except Exception as error:
        line(log, 'peer check failed:%s' % type(error).__name__)
        return ranked


class _Probe(object):
    def __init__(self):
        self.rows, self.answers, self.threads, self.began = [], {}, [], 0.0


def _start_probe(ranked, request, token, probe, pool, log, clock=time.monotonic, only=None):
    """Ask the signed-in service, for the best rows of every quality, whether it already holds them: a service that cannot check a hash first (AllDebrid in this app)
    answers `stored already` to the add itself. Runs in the background so the quality sheet is not held; _finish_probe reads the answers."""
    import threading
    groups = {}
    for item in ranked:
        if item.get('torrent_hash'):
            groups.setdefault(bucket_of(item.get('quality')), []).append(item)
    chosen = list(only) if only else []
    for depth in range(0 if only else PROBE_ROWS):
        for key in BUCKETS:
            rows = groups.get(key, [])
            if depth < len(rows) and len(chosen) < PROBE_ROWS:
                chosen.append(rows[depth])
    if not chosen:
        return None
    state = _Probe()
    state.rows, state.began = chosen, clock()

    def ask(item):
        try:
            state.answers[id(item)] = probe(item, request, token)
        except Exception as error:
            state.answers[id(item)] = None
            line(log, 'probe: %s %s not asked (%s)' % (item.get('site') or item.get('provider') or '?', item.get('quality') or '?', type(error).__name__))
    for item in chosen:
        thread = threading.Thread(target=ask, args=(item,), daemon=True)
        state.threads.append(thread)
        thread.start()
    return state


def _finish_probe(state, ranked, pool, log, request, fit, clock=time.monotonic):
    """Wait (at most PROBE_WAIT s from the start) for the answers, mark the rows and rank again: rows the service holds go first; with one service in the pool a row it did not
    hold is known uncached (the first pass skips it and the fetch race takes it), with more the other services may still hold it and it stays unchecked."""
    for thread in state.threads:
        thread.join(max(0.0, PROBE_WAIT - (clock() - state.began)))
    service = pool[0] if pool else None
    stored = fresh = unanswered = 0
    for item in state.rows:
        answer = state.answers.get(id(item), None)
        if answer is True:
            item['cache'], item['cache_service'] = CACHED, getattr(service, 'name', '')
            stored += 1
        elif answer is False and len(pool) == 1 and item.get('cache') != CACHED:
            item['cache'], item['cache_service'] = UNCACHED, ''
            fresh += 1
        else:
            unanswered += 1
    line(log, 'probe: %d rows asked, %d stored on the service, %d not stored, %d unanswered after %.1fs' % (len(state.rows), stored, fresh, unanswered, clock() - state.began))
    return rank(ranked, episode=request.get('media_type') == 'episode', fit=fit) if (stored or fresh) else ranked


def run(request, search_fn, pool, token, resolve_fn, cancel=None, clock=time.monotonic, log=None, preparing=None, fit=None, choose=None, refused=None, saved=None, keep=None, kick=None, scan=None, probe=None, count=None):
    """The whole movie pipeline. `pool` is debrid_pick.services(...): empty means nobody is signed in (the result then carries the best row for a peer stream).
    `fit` is make_fit(...): the connection's limit and the source-speed memory the ranking uses. `choose(ranked)` answers the quality question (DEC-096): a quality
    in BUCKETS, CANCEL, or None for Best match. A chosen quality is tried first, source by source in the automatic order, with the same cached-first and fetch-first
    passes; only when none of its sources start does the play fall to the other qualities (Result.wanted then differs from Result.quality).
    `count(ranked, request, cancel)` (p2p_offer, Windows, from peers only): who can send is counted before the quality question, and only those qualities are asked about."""
    started = clock()
    refused = refused if refused is not None else Refusals()
    if saved:
        checked = list(saved)           # found and checked while the title's page was open (own_prefetch): straight to ranking
    else:
        early = EarlyCheck(pool, log, refused) if pool and getattr(search_fn, 'takes_early', False) else None
        try:
            found, _ = find(request, search_fn, cancel=cancel, log=log, on_early=early.start if early else None)
        except Exception as error:
            line(log, 'play result=failed why=search_error:%s took=%.1fs' % (type(error).__name__, clock() - started))
            return Result(FAILED, why='search_error')
        if not found:
            line(log, 'play result=none why=no_sources took=%.1fs' % (clock() - started))
            return Result(NONE, why='no_sources')
        checked = early.finish(found) if early else check(found, pool, log=log, refused=refused)
        if keep and request.get('imdb'):      # a list made without the IMDb number is short (several sites cannot be asked): not saved
            try:
                keep(checked)       # a second tap on the same title within minutes reuses this list (own_prefetch), as Umbrella's source cache does
            except Exception:
                pass
    ranked = rank(checked, episode=request.get('media_type') == 'episode', fit=fit)
    line(log, 'rank top=%s' % ' | '.join('%s %s %.1fGB' % (i.get('cache'), i.get('quality'), size_gb(i)) for i in ranked[:3]))
    if fit:
        line(log, 'rank fit limit=%.1f length=%d min%s heavy=%d' % (fit.get('limit') or 0, (fit.get('runtime') or 0) // 60, ' (guess)' if fit.get('guessed') else '',
                                                                      sum(heavy(i, fit) for i in ranked)))
    speed = (fit or {}).get('speed')
    if not pool:
        import p2p_switch
        if choose and p2p_switch.peers():      # board settings-14: the person picks the quality; only that quality's sources go on to the peers
            counted = count(ranked, request, cancel) if count else None
            try:
                if cancel and cancel():
                    line(log, 'play result=canceled at=count took=%.1fs' % (clock() - started))
                    return Result(CANCELED)
                shown = counted.offered() if counted else ranked
                try:
                    answer = choose(shown) if shown else NOBODY
                except Exception as error:
                    line(log, 'quality sheet failed:%s' % type(error).__name__)
                    answer = None
            finally:
                if counted:
                    counted.stop()
            if answer == CANCEL:
                line(log, 'play result=canceled at=quality took=%.1fs' % (clock() - started))
                return Result(CANCELED)
            if answer == NOBODY:
                line(log, 'play result=none why=no_peers took=%.1fs' % (clock() - started))
                return Result(NONE, why='no_peers')
            if answer in BUCKETS:
                ranked = [i for i in ranked if bucket_of(i.get('quality')) == answer] or ranked
        line(log, 'play result=no_service rows=%d took=%.1fs' % (len(ranked), clock() - started))
        result = Result(NO_SERVICE, item=ranked[0])
        result.candidates = list(ranked)      # every ranked source goes to the peers route, so a swarm with no peers falls to the next one
        return result
    if scan and not any(i.get('cache') == CACHED for i in ranked):
        ranked = without_dead(ranked, scan, log)      # nothing is stored anywhere: sources nobody shares are not offered (owner, log 1fecf60d: it listed 1080p, then found no peers)
        ranked = rank(ranked, episode=request.get('media_type') == 'episode', fit=fit)      # the live peer counts now order the rest (live_tier)
        if not ranked:
            line(log, 'play result=none why=no_peers took=%.1fs' % (clock() - started))
            return Result(NONE, why='no_peers')
    elif scan and getattr(scan, 'known', None):
        try:
            scan.known([i for i in ranked if i.get('cache') != CACHED])      # a mixed list: the seeders line of the peer-stream boxes, from what the page's own scan already learned
        except Exception:
            pass
    wanted = ''
    everything = list(ranked)
    probing = _start_probe(ranked, request, token, probe, pool, log) if probe and not any(i.get('cache') == CACHED for i in ranked) else None
    if kick and not probing and ranked[0].get('cache') == UNCACHED:       # nothing is stored: the service starts fetching the best few now, while the quality is chosen (the race finds them under way)
        import threading
        group = race_group(ranked)
        line(log, 'prefetch: nothing is stored, the service starts fetching %d source(s) while the quality is chosen' % len(group))

        def start(items=group):
            for item in items:
                try:
                    kick(item, request, token)
                except Exception as error:
                    line(log, 'prefetch: fetch not started (%s)' % type(error).__name__)
        threading.Thread(target=start, daemon=True).start()

    def to_peers(why, reason='service_refused'):
        line(log, 'play result=%s: the sources go to the peers route (%s)' % (reason, why))
        sent = Result(NO_SERVICE, item=everything[0], why=reason)
        sent.candidates = everything
        return sent
    if choose:
        try:
            answer = choose(ranked)
        except Exception as error:
            line(log, 'quality sheet failed:%s' % type(error).__name__)
            answer = None
        if answer == CANCEL:
            line(log, 'play result=canceled at=quality took=%.1fs' % (clock() - started))
            return Result(CANCELED)
        wanted = answer if answer in BUCKETS else ''
    if probing:
        ranked = _finish_probe(probing, ranked, pool, log, request, fit, clock)
    result = None
    if wanted:
        mine = [i for i in ranked if bucket_of(i.get('quality')) == wanted]
        stored_elsewhere = any(i.get('cache') == CACHED for i in ranked if bucket_of(i.get('quality')) != wanted)
        unchecked = [i for i in mine if i.get('torrent_hash') and i.get('cache') not in (CACHED, UNCACHED)][:MAX_TRIES]
        if probe and stored_elsewhere and unchecked and not any(i.get('cache') == CACHED for i in mine):
            # Stored sources exist but none of the chosen quality, whose rows nobody asked the service about: ask the best few together now (about a second) instead of
            # waiting 8 s on each in turn (PC log 2026-12-12: 3 x 8.4 s). Rows it does not hold go straight to the fetch race.
            late = _start_probe(ranked, request, token, probe, pool, log, only=unchecked)
            if late:
                ranked = _finish_probe(late, ranked, pool, log, request, fit, clock)
                mine = [i for i in ranked if bucket_of(i.get('quality')) == wanted]
        line(log, 'quality wanted=%s rows=%d' % (wanted, len(mine)))
        if mine:
            result = _attempt(mine, request, token, resolve_fn, cancel, clock, log, preparing, speed, race_seconds=RACE_STORED_SECONDS if stored_elsewhere else None)
            if getattr(result, 'refused', False):
                return to_peers('chosen quality', refusal(result))
            if result.why == 'slow_fetch':
                # The chosen quality is only on the service's slow path. A source of another quality that the service already holds plays at once instead of waiting on peers;
                # the fetch of the chosen one goes on, so it is stored for next time (PC log 2026-12-12: 720p picked, every 720p row unstored, cached 1080p sat unused).
                stored = [i for i in ranked if bucket_of(i.get('quality')) != wanted and i.get('cache') == CACHED]
                if not stored:
                    return to_peers('chosen quality, still fetching', 'slow_fetch')
                line(log, 'quality wanted=%s is still fetching: %d stored source(s) of another quality are tried before peers' % (wanted, len(stored)))
            if result.kind in (PLAY, CANCELED):
                result.quality, result.wanted = (bucket_of(result.item.get('quality')) if result.item else ''), wanted
                line(log, 'play result=%s took=%.1fs quality=%s' % (result.kind, clock() - started, result.quality or '-'))
                return result
        ranked = [i for i in ranked if bucket_of(i.get('quality')) != wanted]
        line(log, 'quality dropped=%s' % wanted)
    if ranked:
        result = _attempt(ranked, request, token, resolve_fn, cancel, clock, log, preparing, speed)
        if getattr(result, 'refused', False):
            return to_peers('all qualities', refusal(result))
        if result.why == 'slow_fetch':
            return to_peers('still fetching', 'slow_fetch')
    if result is None:
        result = Result(FAILED, why='tries=0')
    result.wanted = wanted
    if result.kind == PLAY and result.item:
        result.quality = bucket_of(result.item.get('quality'))
    line(log, 'play result=%s took=%.1fs%s' % (result.kind, clock() - started, ' why=' + result.why if result.why else ''))
    return result


def resume_offset(entry):
    """Seconds to start from for a saved Continue Watching entry: its position when it is past a minute and not within the last 5 % (finished)."""
    try:
        position, total = float(entry.get('position') or 0), float(entry.get('total') or 0)
    except (AttributeError, TypeError, ValueError):
        return 0
    return int(position) if position >= 60 and (total <= 0 or position < total * .95) else 0
