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
PHONE_SECONDS = 35                 # a phone: everything after the quality is known, all qualities together (a phone has no peers to go on to; Sir's log 2026-12-29 took 51 s)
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
FOREIGN = re.compile(r'(?i)(?<![a-z])(true[ ._-]?french|french|vff|vfq|vf2|german|ita(?:lian)?|castellano|latino|spanish|russian|hindi|polish|portuguese|dublado|turkish|turko|t[uü]rk[cç]e|rus|mvo|ukr(?:ainian)?|czech|hun(?:garian)?|romanian|greek|tamil|telugu)(?![a-z])')
ENGLISH = re.compile(r'(?i)(?<![a-z])(english|eng|dual[ ._-]?audio)(?![a-z])|vostfr|sub[ ._-]?(french|german|ita|spanish)')
FOREIGN_SUBS = re.compile(r'(?i)vostfr|(?<![a-z])(vose|legendad[oa]|subtitulad[oa]|subs?[ ._-]?(french|fr|german|ger|ita(?:lian)?|spanish|esp|latino|portuguese|russian|rus))(?![a-z])')      # the original sound, but subtitles in another language than English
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
# What says SD itself. A name with no resolution at all also counts as SD, and may be anything: an 8.4 GB one behind the SD button was 3840x2160 (PC, 2026-12-30).
SD_NAMED = re.compile(r'(?i)(?:360|480|576)[pi]|(?<![a-z0-9])(?:sd|sdtv|pdtv|dsr|dvd[ ._-]?(?:rip|r|5|9|scr)?|vhs(?:[ ._-]?rip)?|xvid|divx)(?![a-z0-9])')
SD_GB_HOUR, SD_GB = 1.2, {'movie': 3.0, 'episode': 1.0}      # more than this per hour (or in all, with the length unknown) is no SD picture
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
    def __init__(self, kind, url='', item=None, why='', tried=(), quality='', wanted='', empty=False):
        self.empty = empty      # the search found not one torrent: P2P would have nothing to play either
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


def catalogue_extras(request, found, cancel=None):
    """Saved metadata missing from a live search; no advertised peers are reused."""
    import torrent_gate
    if not request.get('integrated_stream') or not torrent_gate.may_search() or (cancel and cancel()):
        return []
    import independent_sites
    import provider_fallback
    import source_match
    rows = []
    independent_sites._catalogue_discover(request, found, (), cancel, rows.extend)
    expected = provider_fallback.expected(request)
    excluded = set(request.get('excluded_names') or [])
    profile = request.get('profile') or {}
    wanted = provider_fallback.QUALITY.get(str(request.get('quality') or profile.get('quality') or '').lower())
    result = []
    for row in rows[:30]:
        # Rebuild from metadata only. Never accept a persisted cached/live flag.
        item = provider_fallback.normalize({key: row[key] for key in
            ('name', 'torrent_hash', 'magnet', 'size', 'sites') if key in row}, 'local')
        if not item or item['name'] in excluded or not source_match.check(item['name'], expected, result=item)[0]:
            continue
        if profile.get('strict_quality') and wanted and item['quality'] != wanted:
            continue
        item.update(seeders=0, seeders_known=False, catalogue_metadata_only=True,
                    needs_availability_check=True, site=(item.get('sites') or ['catalogue'])[0])
        result.append(item)
    return result


def admit_catalogue(checked, scan=None, cancel=None, log=None):
    """Only current cache hits or positive peer answers admit archive-only rows.

    Tracker silence does not prove failure, but cannot promote saved metadata.
    The supplied existing scanner retains its own VPN/permission/traffic gates.
    """
    if cancel and cancel():
        return []
    waiting = [row for row in checked if row.get('catalogue_metadata_only') and row.get('cache') != CACHED]
    if waiting and scan:
        try:
            scan.apply(waiting, scan.scan(waiting))
        except Exception:
            pass
    if cancel and cancel():
        return []
    kept = []
    for row in checked:
        if not row.get('catalogue_metadata_only'):
            kept.append(row)
            continue
        live = row.get('live')
        peers = isinstance(live, (tuple, list)) and len(live) == 2 and type(live[0]) is int and live[0] > 0
        if row.get('cache') == CACHED or peers:
            row.update(needs_availability_check=False, catalogue_availability='cache' if row.get('cache') == CACHED else 'peers')
            kept.append(row)
    if len(checked) != len(kept):
        line(log, 'catalogue: %d saved candidate(s) await availability proof' % (len(checked) - len(kept)))
    return kept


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
    left = {}      # the sites that were not asked, by the reason (independent_sites.search_all)
    for site, why in (getattr(report, 'unasked', None) or {}).items():
        left.setdefault(_word(why), []).append(_word(site))
    if left:
        line(log, 'find not asked: ' + ' | '.join('%s: %s' % (why, ', '.join(sorted(names))) for why, names in sorted(left.items())))
    return singles_marked(list(found), request), report


def doubts_marked(rows, request):
    """`doubt` on a source that may be a better known show of the same name (source_match.doubtful): behind the sure ones and never the best fit."""
    try:
        import provider_fallback
        import source_match
        exp = provider_fallback.expected(request)
        hand = str(request.get('hand') or '')      # the file a person tapped for this season although it was in doubt (stream_quality.taken): theirs, no doubt any more
        for item in rows if exp.get('rivals') else ():
            if source_match.doubtful(item.get('name'), exp, item) and not (hand and file_id(item) == hand):
                item['doubt'] = True
            else:
                item.pop('doubt', None)
    except Exception:      # noqa: BLE001 - not known is not doubtful
        pass
    return rows


def file_id(item):
    """Which file this is, also tomorrow: its torrent, else its name and size."""
    size = size_gb(item)
    return str(item.get('torrent_hash') or '').lower() or ('%s|%.2f' % (item.get('name'), size / float(1 << 30) if size > 1e5 else size) if item.get('name') else '')      # a hosted file counts in bytes


def singles_marked(rows, request):
    """An episode whose name says only its number ("Detective Conan - 1100") is one episode, not a season: `single`, for the card (stream_quality.is_pack), which sees the name alone."""
    if request.get('media_type') == 'episode':
        import pack_rule
        import stream_quality
        for item in rows:
            try:
                if stream_quality.is_pack(item, True) and not pack_rule.whole(item, request):
                    item['single'] = True
            except Exception:      # noqa: BLE001 - a name that cannot be read stays what the card takes it for
                pass
        doubts_marked(rows, request)
    return rows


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
PHONE_CHECK_SECONDS = 30.0      # a phone: the longest a tap waits for the answer
CARD_WAIT = 2.0        # the card is filled at most this long after the search, the cache answer or not (fast start, Sir 2026-12-30): the marks follow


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


def check(items, pool, log=None, refused=None, capped=True):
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
            if capped and _os_name.name == 'nt':      # not capped: a check on its own thread (EarlyCheck) does the waiting itself and keeps the late answer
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
        if getattr(client, 'cooled', False):
            import integrated_stream
            integrated_stream.cooled(service.name)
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
    """The cache check, on threads: started on the first candidates while the slower sites still answer (owner, 2026-12-06), then on the rows that came after. No row
    is asked twice and no answer is thrown away (fast start, Sir 2026-12-30: a slow first answer was dropped at 9 s and the same rows asked again): the card does not
    wait for a slow one (Marking), a tap waits at most CHECK_CAP on Windows, and an answer that comes later still marks its rows."""
    def __init__(self, pool, log, refused):
        self.pool, self.log, self.refused = pool, log, refused
        self.batches, self.rows = [], []       # [(thread, {hash asked}, rows, began)], the whole list once it is known

    def start(self, items):
        if not self.batches and items:
            self._ask(list(items))

    def _ask(self, items):
        import threading
        for item in items:
            item['cache'], item['cache_service'] = UNCHECKED if self.pool else UNKNOWN, ''

        def work():
            try:
                check(items, self.pool, log=self.log, refused=self.refused, capped=False)
            except Exception:
                pass
        thread = threading.Thread(target=work, daemon=True)
        self.batches.append((thread, {_hash(item) for item in items} - {''}, items, time.monotonic()))
        thread.start()

    def finish(self, found, wait=None, cancel=None):
        """The whole list: the rows the early start did not ask are asked now. Waits for the answers, at most `wait` seconds when given. -> `found`, marked in place."""
        asked = set().union(*[batch[1] for batch in self.batches]) if self.batches else set()
        rest = [item for item in found if _hash(item) not in asked] if self.batches else list(found)
        self.rows = found
        if rest:
            self._ask(rest)
        self.join(wait, cancel)
        return found

    def join(self, wait=None, cancel=None):
        limit = CHECK_CAP if _os_name.name == 'nt' else PHONE_CHECK_SECONDS
        end = max([began + limit for _, _, _, began in self.batches] or [0.0])
        if wait is not None:
            end = min(end, time.monotonic() + wait)
        for thread, _, _, _ in list(self.batches):
            while thread.is_alive() and time.monotonic() < end and not (cancel and cancel()):
                thread.join(0.05)
        self.copy()

    def copy(self):
        """The same source listed twice (two sites) is asked once: its twin gets the mark too."""
        known = {}
        for _, _, items, _ in self.batches:
            for item in items:
                if item.get('cache') in (CACHED, UNCACHED):
                    known.setdefault(_hash(item), (item['cache'], item.get('cache_service') or ''))
        for item in self.rows:
            if item.get('cache') not in (CACHED, UNCACHED) and _hash(item) in known:
                item['cache'], item['cache_service'] = known[_hash(item)]

    def settled(self):
        return not any(thread.is_alive() for thread, _, _, _ in self.batches)

    def waiting(self, item):
        """No answer yet for this row."""
        key = _hash(item)
        return item.get('cache') not in (CACHED, UNCACHED) and any(thread.is_alive() and key in keys for thread, keys, _, _ in self.batches)


def _hash(item):
    return str(item.get('torrent_hash') or '').lower()


class Marking(list):
    """The card's rows while the cache answer is still on its way. The card shows them at once; `later(draw)` fills the marks in when the answer lands, and `settle()`
    is waited for before anything is opened or fetched: a row without an answer is never started as if it were stored."""
    def __init__(self, rows, early, finish, order):
        import threading
        list.__init__(self, rows)
        self.early, self._finish, self._order = early, finish, order      # finish() -> the rows as the answer leaves them; order(rows) -> ranked again
        self.lock, self.done = threading.Lock(), False

    def unmarked(self, row):
        return self.early.waiting(row)

    def settle(self, cancel=None):
        while not self.lock.acquire(timeout=0.05):      # the card's own thread waits already: Cancel must not wait with it
            if cancel and cancel():
                return self
        try:
            if not self.done:
                self.early.join(cancel=cancel)
                if not (cancel and cancel()):
                    self[:] = self._finish()
                    self.done = True
        finally:
            self.lock.release()
        return self

    def later(self, draw, pause=0.05, most=40.0):
        import threading

        def watch():
            try:
                self.settle()
                draw(self)
                end = time.monotonic() + most
                while not self.early.settled() and time.monotonic() < end:      # past the cap: the card stays open, the late answer still marks it
                    time.sleep(pause)
                    if self.early.settled():
                        self.early.copy()
                        self[:] = self._order(list(self))
                        draw(self)
            except Exception:
                pass
        threading.Thread(target=watch, daemon=True).start()


class Probed(list):
    """The card's rows while the service is asked about the best few by adding them (_start_probe). The answers move the stored ones to the front: the card then shows the size of the file that
    will play, not that of the best one nobody holds (live 2026-12-30: the box said 15.2 GB, 14.9 GB played)."""
    seeders = True      # the card also asks the trackers, as for any list

    def __init__(self, rows, finish, further=None):
        """further(rows): asks about the next files of the qualities none of whose asked ones is stored; None, or (the qualities, what waits for the answers and gives the rows)."""
        import threading
        list.__init__(self, rows)
        self._finish, self.lock, self.done = finish, threading.Lock(), False
        self._further, self._second, self.further_of = further, None, ()

    def settle(self):
        with self.lock:
            if not self.done:
                self[:], self.done = self._finish(list(self)), True
        return self

    def later(self, draw):
        import threading

        def watch():
            try:
                self.settle()
                draw(self)
                with self.lock:
                    more = self._further(list(self)) if self._further else None
                    self._further = None
                    if more:
                        self.further_of, self._second = more
                if more:
                    self.settle_further()
                    draw(self)
            except Exception:
                pass
        threading.Thread(target=watch, daemon=True).start()

    def settle_further(self, wanted=None):
        """The answers of the second question. wanted: the tapped quality; another one than was asked about waits for nothing."""
        with self.lock:
            self._further = None      # tapped: no new question for the card
            second = self._second if wanted is None or wanted in self.further_of else None
        if second:
            rows = second(list(self))
            with self.lock:
                self[:] = rows
        return self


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
    """0 when the file is from the release group that last played for this show (fit['last'], from last_release), 1 otherwise; 0 for all when no group is known
    (owner-approved recommendation work, 2026-12-14; the phones too since 1.5): between two otherwise equal files the next episode comes from the same encode, so audio, subtitles and picture stay alike."""
    last = (fit or {}).get('last')
    if not last:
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
    """1 for a cinema or screener copy (owner-approved recommendation work, 2026-12-14; the phones too since 1.5): such a copy goes after every other source, even one the service must still fetch,
    and plays only when nothing else exists."""
    return 1 if LOW_COPY.search(str(item.get('name') or '')) else 0


def foreign_subs(name):
    """Does the name say subtitles in another language, and no English?"""
    return bool(FOREIGN_SUBS.search(name) and not re.search(r'(?i)(?<![a-z])(english|eng|multi[ ._-]?subs?)(?![a-z])', name))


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
    return (low_copy(item), order.get(item.get('cache'), 2), pack, bad, foreign, heavy(item, fit) if fit else 0, dv_risk(item), 1 if codec_risk(item, fit) == 2 else 0, live_tier(item), -RESOLUTION.get(item.get('quality'), 0), 1 if foreign_subs(name) else 0, 1 if codec_risk(item, fit) else 0, same_release(item, fit), -min(size_gb(item), SIZE_CAP_GB),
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


def unknown_quality(item, episode=False, fit=None):
    """True when nobody said what the picture is: no word in the release's name or in the name of the file inside it (provider_fallback.normalize reads both), and the size for the length
    does not say SD either. An episode's pack weighs what the whole pack weighs, so its size says nothing."""
    name = '%s %s' % (item.get('name') or '', item.get('file_name') or '')
    if not name.strip() or bucket_of(item.get('quality')) != 'sd' or SD_NAMED.search(name) or LOW_COPY.search(name):
        return False      # a file without a name: its site said SD
    size = size_gb(item)
    if not size or (episode and not item.get('file') and not SINGLE.search(name)):      # `file`: a pack that was looked into and stands for the one file (pack_rule)
        return True
    hours = ((fit or {}).get('runtime') or 0) / 3600.0
    return size > (SD_GB_HOUR * hours if hours else SD_GB['episode' if episode else 'movie'])


def without_guesses(items, episode=False, fit=None):
    """The rows without files of unknown quality: those stand behind no button. They are all there is only when nothing else was found, and then the card says so (Sir's rule, 2026-12-30)."""
    rows = list(items)
    return [i for i in rows if not unknown_quality(i, episode, fit)] or rows


def titles_of(request):
    """The names of the title, for what must not be read as a word about the picture (release_kind)."""
    import provider_fallback
    try:
        return [str(t) for t in provider_fallback.expected(request).get('titles') or ()] + [str(request.get('title') or '')]
    except Exception:
        return [str(request.get('title') or '')]


def rank(items, episode=False, fit=None, titles=(), guesses=False):
    """guesses: files of unknown quality stay in the list (packs that are still to be looked into). What may be another show (doubts_marked) stands behind everything that is surely this one."""
    items = list(items)
    doubts = [i for i in items if i.get('doubt')]
    if doubts and len(doubts) < len(items):
        return rank([i for i in items if not i.get('doubt')], episode, fit, titles, guesses) + rank(doubts, episode, fit, titles, guesses)
    import burnt_subs
    import release_kind
    items = release_kind.without_3d(items, titles)      # two pictures in one: only when nothing else exists
    items = items if guesses else without_guesses(items, episode, fit)
    groups = {}
    for item in items:
        groups.setdefault(bucket_of(item.get('quality')), []).append(item)
    items = [item for rows in groups.values() for item in burnt_subs.without(rows)]      # burned-in subtitles cannot be switched off: only where a quality has nothing else, and behind every clean file (owner log d4104513)
    return sorted(items, key=lambda item: (burnt_subs.burnt(item.get('name')), rank_key(item, episode, fit)))


def avoid_first(ranked, avoid, log=None):
    """The qualities in `avoid` (a send to the TV failed with them, airplay_failed) move behind the others, so the version the person is sent to next is not the one that failed. Nothing else changes."""
    if not avoid:
        return ranked
    good = [i for i in ranked if bucket_of(i.get('quality')) not in avoid]
    if not good or len(good) == len(ranked):
        return ranked
    if log is not None:
        line(log, 'rank: %s did not play on the TV; offered after the others' % ', '.join(sorted(avoid)))
    return good + [i for i in ranked if bucket_of(i.get('quality')) in avoid]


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


def resolve(ranked, request, token, resolve_fn, cancel=None, clock=time.monotonic, log=None, skip=(), prepare=False, preparing=None, speed=None, race_seconds=None, until=None, every=False):
    """Try the best rows in order. Normal pass: cached then unchecked, at most MAX_TRIES, rows known uncached skipped. `prepare=True`: the best row not in
    `skip` that the service must fetch first, once, with the long wait; `preparing(True/False)` tells the caller to show or clear its progress. `until` (clock time) is the end of the
    whole play: nothing is started after it and no wait goes past it. `every`: a tapped quality, all of its stored files get their turn (the others keep the limit: each is a new
    download for the service), unless the service said no to all of them at once. -> Result."""
    import pick_trace
    import source_contract
    cancel = cancel or (lambda: False)
    if until is not None and clock() >= until:
        line(log, 'the time for this play is over')
        return Result(FAILED, why='slow_fetch')
    if prepare:
        if until is not None:
            race_seconds = min(RACE_SECONDS if race_seconds is None else race_seconds, until - clock())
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
        more = every and item.get('cache') == CACHED and quick < count
        if count >= (1 if prepare else MAX_TRIES) and not more or (until is not None and count and clock() >= until):
            break
        count += 1
        tried.append(_key(item))
        limit = PREPARE_SECONDS if prepare else CACHED_SECONDS if item.get('cache') == CACHED else UNCHECKED_SECONDS
        started = clock()
        if until is not None:
            limit = min(limit, max(1, until - started))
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
    rows = [i for i in rows if bool(i.get('doubt')) == bool(rows[0].get('doubt'))]      # what may be another show never races against a sure one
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


def _attempt(ranked, request, token, resolve_fn, cancel, clock, log, preparing, speed, race_seconds=None, until=None, every=False):
    """The usual way through a ranked list: cached and unchecked rows first, then (only when none started) the best row the service must fetch first."""
    result = resolve(ranked, request, token, resolve_fn, cancel=cancel, clock=clock, log=log, speed=speed, until=until, every=every)
    if result.kind == FAILED and getattr(result, 'refused', False):
        return result           # the account is refused: fetching a torrent first would only be refused again
    if result.kind in (NONE, FAILED) and result.why != 'no_sources':
        later = resolve(ranked, request, token, resolve_fn, cancel=cancel, clock=clock, log=log, skip=result.tried, prepare=True, preparing=preparing, speed=speed, race_seconds=race_seconds, until=until)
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


def _further_probe(asked, ranked, request, token, probe, pool, log, fit, clock=time.monotonic):
    """The next files of each quality of which the service holds none of the asked ones, while others are stored (tester, 2026-12-30: the box said 3.6 GB, 0.85 GB played: the stored one was
    only found after the tap). (the qualities, the function that waits and ranks) or None."""
    before, groups = {id(i) for i in asked.rows}, {}
    for item in ranked:
        groups.setdefault(bucket_of(item.get('quality')), []).append(item)
    held = {key for key, rows in groups.items() if any(i.get('cache') == CACHED for i in rows)}
    if not held:
        return None
    chosen, keys = [], []
    for key in BUCKETS:
        rows = [] if key in held else [i for i in groups.get(key, []) if i.get('torrent_hash') and id(i) not in before and i.get('cache') not in (CACHED, UNCACHED)][:MAX_TRIES]
        if rows and len(chosen) + len(rows) <= PROBE_ROWS:
            chosen += rows
            keys.append(key)
    state = _start_probe(ranked, request, token, probe, pool, log, only=chosen) if chosen else None
    return (tuple(keys), lambda rows: _finish_probe(state, rows, pool, log, request, fit, clock)) if state else None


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
    return rank(ranked, episode=request.get('media_type') == 'episode', fit=fit, titles=titles_of(request)) if (stored or fresh) else ranked


def run(request, search_fn, pool, token, resolve_fn, cancel=None, clock=time.monotonic, log=None, preparing=None, fit=None, choose=None, refused=None, saved=None, keep=None, kick=None, scan=None, probe=None, count=None, avoid=(), mark=None):
    """The whole movie pipeline. `pool` is debrid_pick.services(...): empty means nobody is signed in (the result then carries the best row for a peer stream).
    `fit` is make_fit(...), or a function that gives it once the search is over: the connection's limit and the source-speed memory the ranking uses. `choose(ranked)` answers the quality question (DEC-096): a quality
    in BUCKETS, CANCEL, or None for Best match. A chosen quality is tried first, source by source in the automatic order, with the same cached-first and fetch-first
    passes. When none of its sources starts the card asks again (`choose.again(rows, wanted)`) if a person tapped it (`choose.tapped()`); for a kept quality a smaller one plays by itself
    (Result.wanted then differs from Result.quality) and only bigger ones are asked about; a chooser without `again`: nothing bigger plays.
    `count(ranked, request, cancel)` (p2p_offer, Windows, from peers only): who can send is counted before the quality question, and only those qualities are asked about."""
    started = clock()
    refused = refused if refused is not None else Refusals()
    import pack_rule
    phone = pack_rule.phone()
    if phone:
        request = dict(request, streaming=True)      # integrated_stream: a play, not a download
    singles = lambda rows, log_=None: pack_rule.streamable(rows, request, log_)      # a phone never streams from a pack (Windows: every row)
    say = lambda text: line(log, text)
    mark = mark or (lambda name: None)      # the steps of the one start line (open_trace)
    early, later = None, None               # later: the cache answer is still on its way while the card is shown
    nothing = saved is not None and not saved      # searched a moment ago on the title's page: no site has a source (own_prefetch.take)
    if saved:
        saved = singles_marked(singles(saved, say), request)      # a kept search may be older than the mark
    if saved:
        checked = list(saved)           # found and checked while the title's page was open (own_prefetch): straight to ranking
    else:
        early = EarlyCheck(pool, log, refused) if pool else None
        mark('search')
        try:
            found, report = ([], {}) if nothing else find(request, search_fn, cancel=cancel, log=log,
                                 on_early=(lambda rows: early.start(singles(rows))) if early and getattr(search_fn, 'takes_early', False) else None)
            mark('found')
        except Exception as error:
            line(log, 'play result=failed why=search_error:%s took=%.1fs' % (type(error).__name__, clock() - started))
            return Result(FAILED, why='search_error')
        try:
            found.extend(singles_marked(catalogue_extras(request, found, cancel=cancel), request))
        except Exception as error:
            line(log, 'catalogue: metadata unavailable:%s' % type(error).__name__)
        if cancel and cancel():
            return Result(CANCELED)
        if not found:
            line(log, 'play result=none why=no_sources took=%.1fs' % (clock() - started))
            return Result(NONE, why='no_sources', empty=True)
        alone = singles(found, say)      # before the check: AllDebrid is asked by adding the torrent
        if early:
            follow = choose is not None and not any(i.get('catalogue_metadata_only') for i in alone)      # a saved candidate needs its proof before it is shown
            checked = early.finish(alone, wait=CARD_WAIT if follow else None, cancel=cancel)
            if follow and not early.settled() and not (cancel and cancel()):
                later = early
                line(log, 'check: the answer is still on its way, the card is filled without marks')
        else:
            checked = check(alone, pool, log=log, refused=refused)
    if callable(fit):
        fit = fit()      # read beside the search (the title's length), so it never holds the search back

    def allowed(checked):
        """What the cache answer leaves of the rows found now. -> (rows, why none)."""
        mark('cache')
        if pack_rule.applies(request) and not any(i.get('cache') == CACHED for i in checked) and not (cancel and cancel()):
            checked = checked + pack_rule.stored_packs(found, request, pool, lambda rows: check(rows, pool, log=log, refused=refused), say)
        admitted = admit_catalogue(checked, scan=scan, cancel=cancel, log=log)
        if not admitted:
            return [], 'no_available_catalogue_sources' if checked else 'no_sources'
        if keep and request.get('imdb') and not (cancel and cancel()):      # a list made without the IMDb number is short (several sites cannot be asked): not saved
            try:
                import independent_sites
                keep(admitted, **({'incomplete': True} if independent_sites.incomplete(report, found, request) else {}))       # a second tap on the same title within minutes reuses this list (own_prefetch), as Umbrella's source cache does
            except Exception:
                pass
        return admitted, ''

    known_as = titles_of(request)

    def ordered(rows):
        import stream_recovery
        doubts_marked(rows, request)      # here, where every list comes by: found now, saved by an older version, a pack added later
        return stream_recovery.arrange(avoid_first(rank(rows, episode=request.get('media_type') == 'episode', fit=fit, titles=known_as), avoid), request.get('lost'))

    def ready(rows):
        """Ranked, and without a pack nobody has answered for: a pack that may not be stored is never started or fetched (Sir's debrid rule)."""
        rows = ordered(rows)
        if early is not None:
            packs = [i for i in rows if early.waiting(i) and pack_rule.whole(i, request)]
            if packs:
                line(log, 'check: %d pack(s) with no answer are not started' % len(packs))
                rows = [i for i in rows if i not in packs]
        line(log, 'rank top=%s' % ' | '.join('%s %s %.1fGB' % (i.get('cache'), i.get('quality'), size_gb(i)) for i in rows[:3]))
        if fit:
            line(log, 'rank fit limit=%.1f length=%d min%s heavy=%d' % (fit.get('limit') or 0, (fit.get('runtime') or 0) // 60, ' (guess)' if fit.get('guessed') else '',
                                                                          sum(heavy(i, fit) for i in rows)))
        return rows

    none_why = ''
    if not saved and later is None:
        checked, none_why = allowed(checked)
        if cancel and cancel():
            return Result(CANCELED)
        if not checked:
            line(log, 'play result=none why=%s took=%.1fs' % (none_why, clock() - started))
            return Result(NONE, why=none_why)
    if later is None:
        ranked = ready(checked)
        if not ranked:
            line(log, 'play result=none why=no_sources took=%.1fs' % (clock() - started))
            return Result(NONE, why='no_sources')
    else:
        ranked = ordered(checked)
    speed = (fit or {}).get('speed')

    def card_row(rows):
        """{quality: which file its box stands for}: the card's own choice (stream_quality.best_of)."""
        import stream_quality
        try:
            return {key: _key(item) for key, item in stream_quality.best_of(list(rows), request.get('media_type') == 'episode', {'title': request.get('title'), 'year': request.get('year')}, True).items()}
        except Exception:
            return {}

    def tapped_file(rows, quality):
        """The file that stood in the tapped box. The card says it (choose.file): the answer of the service may have changed the list just before the box was drawn again."""
        asked = getattr(choose, 'file', None)
        return (asked() if asked else None) or card_row(rows).get(quality)
    shown = None

    def sure(rows):
        """What may start: nothing that is maybe another show, unless the box that was tapped says so itself (HOME PC, 2027-01-01: the quality kept for the season started one from a saved search)."""
        rows = list(rows)
        if choose is None or any(i.get('doubt') and _key(i) == shown for i in everything):
            return rows
        return [i for i in rows if not i.get('doubt')]
    everything = list(ranked)
    if not pool:
        import p2p_switch
        if choose and p2p_switch.peers():      # board settings-14: the person picks the quality; only that quality's sources go on to the peers
            counted = count(ranked, request, cancel) if count else None
            try:
                if cancel and cancel():
                    line(log, 'play result=canceled at=count took=%.1fs' % (clock() - started))
                    return Result(CANCELED)
                shown_rows = counted.offered() if counted else ranked
                try:
                    answer = choose(shown_rows) if shown_rows else NOBODY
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
                shown = tapped_file(shown_rows, answer)
                ranked = in_place_of(sure(ranked), answer)
                if not ranked:
                    line(log, 'play result=none why=no_peers took=%.1fs' % (clock() - started))
                    return Result(NONE, why='no_peers')
        line(log, 'play result=no_service rows=%d took=%.1fs' % (len(ranked), clock() - started))
        result = Result(NO_SERVICE, item=ranked[0])
        result.candidates = list(ranked)      # every ranked source goes to the peers route, so a swarm with no peers falls to the next one
        return result
    def nobody_shares(rows):
        """Nothing is stored anywhere: sources nobody shares are not offered (owner, log 1fecf60d: it listed 1080p, then found no peers)."""
        if scan and not any(i.get('cache') == CACHED for i in rows):
            rows = without_dead(rows, scan, log)
            rows = ordered(rows)      # the live peer counts now order the rest (live_tier)
        elif scan and getattr(scan, 'known', None):
            try:
                scan.known([i for i in rows if i.get('cache') != CACHED])      # a mixed list: the seeders line of the peer-stream boxes, from what the page's own scan already learned
            except Exception:
                pass
        return rows
    moves = {}

    def early_moves(rows):
        """What the service is asked to do while the quality is chosen: only once it has answered what it holds."""
        # A phone does not ask again (by adding) about rows the check already answered: many adds in a row bring AllDebrid's cooldown.
        unasked = [i for i in rows if i.get('cache') != UNCACHED] if phone else rows
        moves['probing'] = _start_probe(unasked, request, token, probe, pool, log) if probe and unasked and not any(i.get('cache') == CACHED for i in rows) else None
        if kick and not moves['probing'] and rows and rows[0].get('cache') == UNCACHED:       # nothing is stored: the service starts fetching the best few now, while the quality is chosen (the race finds them under way)
            import threading
            group = race_group(rows)
            line(log, 'prefetch: nothing is stored, the service starts fetching %d source(s) while the quality is chosen' % len(group))

            def start(items=group):
                for item in items:
                    try:
                        kick(item, request, token)
                    except Exception as error:
                        line(log, 'prefetch: fetch not started (%s)' % type(error).__name__)
            threading.Thread(target=start, daemon=True).start()

    def answered():
        rows, moves['why'] = allowed(checked)
        if not rows:
            return []
        rows = nobody_shares(ready(rows))
        if not (cancel and cancel()):
            early_moves(rows)
        return rows
    wanted = ''
    if later is None:
        ranked = nobody_shares(ranked)
        if not ranked:
            line(log, 'play result=none why=no_peers took=%.1fs' % (clock() - started))
            return Result(NONE, why='no_peers')
        early_moves(ranked)
        if choose and moves.get('probing'):
            asked = moves.pop('probing')
            ranked = Probed(ranked, lambda rows: _finish_probe(asked, rows, pool, log, request, fit, clock),
                            None if phone else lambda rows: _further_probe(asked, rows, request, token, probe, pool, log, fit, clock))      # not on a phone: many adds bring AllDebrid's cooldown
    else:
        ranked = Marking(ranked, later, answered, ordered)
    everything = list(ranked)

    def to_peers(why, reason='service_refused', wanted=''):
        rows = in_place_of(sure(everything), wanted) if wanted else sure(everything)      # a picked quality goes along
        if not rows:
            line(log, 'play result=failed why=%s: only bigger ones are left' % reason)
            return Result(FAILED, why=reason)
        line(log, 'play result=%s: the sources go to the peers route (%s)' % (reason, why))
        sent = Result(NO_SERVICE, item=rows[0], why=reason, wanted=wanted)
        sent.candidates = rows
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
        shown = tapped_file(ranked, wanted)
    if later is not None:       # nothing is opened or fetched before the answer is in (or the longest a tap waits for it is over)
        ranked = list(ranked.settle(cancel))
        everything = list(ranked)
        if cancel and cancel():
            return Result(CANCELED)
        if not ranked:
            why = moves.get('why') or 'no_sources'
            line(log, 'play result=none why=%s took=%.1fs' % (why, clock() - started))
            return Result(NONE, why=why)
    elif isinstance(ranked, Probed):
        ranked.settle()
        moves['further'] = ranked.further_of
        ranked = list(ranked.settle_further(wanted) if wanted else ranked)
        tapped = [i for i in ranked if _key(i) == shown and i.get('torrent_hash') and i.get('cache') not in (CACHED, UNCACHED)] if wanted else []
        if probe and tapped and any(i.get('cache') == CACHED and bucket_of(i.get('quality')) == wanted for i in ranked):      # nobody asked about this one: a second, not 8 s of trying it
            late = _start_probe(ranked, request, token, probe, pool, log, only=tapped)
            ranked = _finish_probe(late, ranked, pool, log, request, fit, clock) if late else ranked
    probing = moves.get('probing')
    if probing:
        ranked = _finish_probe(probing, ranked, pool, log, request, fit, clock)
    result = None
    until = clock() + PHONE_SECONDS if phone else None      # one end for the whole play, all qualities together
    again = getattr(choose, 'again', None)
    unsure = [i for i in ranked if i.get('doubt')] if again and not wanted else []
    if unsure and len(unsure) < len(ranked):      # Best match: the sure ones first, and when none of them starts the card asks about the rest
        result = _attempt(sure(ranked), request, token, resolve_fn, cancel, clock, log, preparing, speed, until=until)
        if getattr(result, 'refused', False) or result.why == 'slow_fetch':
            return to_peers('all qualities', refusal(result) if getattr(result, 'refused', False) else 'slow_fetch')
        if result.kind in (PLAY, CANCELED):
            ranked = []
        else:
            tried_first = bucket_of(sure(ranked)[0].get('quality'))
            answer, ranked = again(unsure, tried_first), unsure
            if answer not in BUCKETS or (cancel and cancel()):
                line(log, 'play result=canceled at=quality took=%.1fs' % (clock() - started))
                return Result(CANCELED)
            wanted, shown = answer, tapped_file(ranked, answer)
    while wanted:
        strict = bool(again and getattr(choose, 'tapped', bool)())      # Sir, 2026-12-31: all files of the tapped quality one after another, then the card asks; no other quality by itself
        mine = sure(i for i in ranked if bucket_of(i.get('quality')) == wanted)
        others = [i for i in ranked if bucket_of(i.get('quality')) != wanted]
        stored_elsewhere = any(i.get('cache') == CACHED for i in others)
        unchecked = [i for i in mine if i.get('torrent_hash') and i.get('cache') not in (CACHED, UNCACHED)][:MAX_TRIES]
        if probe and stored_elsewhere and unchecked and wanted not in moves.get('further', ()) and not any(i.get('cache') == CACHED for i in mine):
            # Stored sources exist but none of the chosen quality, whose rows nobody asked the service about: ask the best few together now (about a second) instead of
            # waiting 8 s on each in turn (PC log 2026-12-12: 3 x 8.4 s). Rows it does not hold go straight to the fetch race.
            late = _start_probe(ranked, request, token, probe, pool, log, only=unchecked)
            if late:
                ranked = _finish_probe(late, ranked, pool, log, request, fit, clock)
                mine = sure(i for i in ranked if bucket_of(i.get('quality')) == wanted)
        mine.sort(key=lambda i: _key(i) != shown)      # the version whose size the card showed is the one that is tried first
        line(log, 'quality wanted=%s rows=%d' % (wanted, len(mine)))
        fetching = False
        for rows in (mine, None):
            if rows is None:      # none of it started. A quality nobody tapped (kept for the season): a smaller one may play (the banner says so), a bigger one never without asking
                line(log, 'quality dropped=%s' % wanted)
                rows = [] if strict else [i for i in smaller(sure(ranked), wanted) if not fetching or i.get('cache') == CACHED]
            if not rows:
                continue
            tried = _attempt(rows, request, token, resolve_fn, cancel, clock, log, preparing, speed, race_seconds=RACE_STORED_SECONDS if stored_elsewhere and rows is mine else None, until=until, every=strict)
            if getattr(tried, 'refused', False):
                return to_peers('chosen quality', refusal(tried), wanted)
            if tried.why == 'slow_fetch':
                # The chosen quality is only on the service's slow path. A smaller one that the service already holds plays at once instead of waiting on peers;
                # the fetch of the chosen one goes on, so it is stored for next time (PC log 2026-12-12: 720p picked, every 720p row unstored).
                fetching = True
                line(log, 'quality wanted=%s is still fetching: stored sources of another quality are tried before peers' % wanted)
            result = tried
            if result.kind in (PLAY, CANCELED):
                result.quality, result.wanted = (bucket_of(result.item.get('quality')) if result.item else ''), wanted
                line(log, 'play result=%s took=%.1fs quality=%s' % (result.kind, clock() - started, result.quality or '-'))
                return result
        left, tried = set(map(id, others if strict else bigger(ranked, wanted))), set(map(id, sure(ranked)))
        ranked = [i for i in ranked if (id(i) in left or id(i) not in tried) and (not fetching or i.get('cache') == CACHED)]      # what is in doubt was not tried: the card shows it
        if ranked and again:      # only others are left: the card asks, with a line that says why
            thinks = clock()
            try:
                answer = again(ranked, wanted)
            except Exception as error:
                line(log, 'quality sheet failed:%s' % type(error).__name__)
                answer = CANCEL
            if answer == CANCEL or (cancel and cancel()):
                line(log, 'play result=canceled at=quality took=%.1fs' % (clock() - started))
                return Result(CANCELED)
            if until is not None:
                until += clock() - thinks      # the time a person thinks is not the time of the start
            shown = tapped_file(ranked, answer)
            wanted = answer if answer in BUCKETS else ''
            continue
        if fetching:
            return to_peers('chosen quality, still fetching', 'slow_fetch', wanted)
        if result is None:
            result = Result(FAILED, why='quality')
        break
    if not wanted and sure(ranked):
        result = _attempt(sure(ranked), request, token, resolve_fn, cancel, clock, log, preparing, speed, until=until)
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


def smaller(rows, wanted):
    """The rows of the qualities under `wanted`, the nearest first: what may play in its place without asking."""
    place = BUCKETS.index(wanted)
    return sorted((i for i in rows if BUCKETS.index(bucket_of(i.get('quality'))) > place), key=lambda i: BUCKETS.index(bucket_of(i.get('quality'))))


def bigger(rows, wanted):
    """The rows of the qualities above `wanted`: never played in its place without asking."""
    return [i for i in rows if BUCKETS.index(bucket_of(i.get('quality'))) < BUCKETS.index(wanted)]


def in_place_of(rows, wanted):
    """What may go to the peers for a picked quality: that quality, else the smaller ones."""
    return [i for i in rows if bucket_of(i.get('quality')) == wanted] or smaller(rows, wanted)


def resume_offset(entry):
    """Seconds to start from for a saved Continue Watching entry: its position when it is past a minute and not within the last 5 % (finished)."""
    try:
        position, total = float(entry.get('position') or 0), float(entry.get('total') or 0)
    except (AttributeError, TypeError, ValueError):
        return 0
    return int(position) if position >= 60 and (total <= 0 or position < total * .95) else 0
