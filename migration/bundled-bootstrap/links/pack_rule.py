"""Streaming on a phone never fetches a season pack or a film collection, and never offers one as such (Sir, 2026-12-29: "that should only be for downloads"). No Kodi.

A debrid service fetches a whole torrent, so a pack makes the person wait for a season to see one episode. One kind stays: when no single source is stored, a pack the service already
holds, whose file list was read and has this very episode or film. It is shown as that one file, with its size (many older shows are stored only so). Downloads and Windows do not come here."""
import os
import re
import threading

ASK, ASK_ALLDEBRID, BLIND, LOOK_SECONDS = 12, 3, 2, 4.0      # packs asked about in one play (AllDebrid: by adding and removing, so few; Real-Debrid, which cannot be asked: only looked into), and how long reading the stored ones may take together

# "S02E41-E50", "E01-E13", "01-12", "001 ~ 500": more than two episodes in one torrent. "S01E01-E02" is one double episode.
RANGE = re.compile(r'(?:(?<![A-Za-z0-9-])|(?<=[Ee]))0*(\d{1,4})(?:-|[ ._]*~[ ._]*|[ ._]*-[ ._]*(?=(?:S\d{1,2})?E))(?:(?:S\d{1,2})?EP?)?0*(\d{1,4})(?![A-Za-z0-9])', re.I)
ONE_FILM = re.compile(r'(?i)criterion[ ._-]*collection')      # an edition of one film


def phone():
    return os.name != 'nt'


def applies(request):
    """On a phone always. On Windows for a film only (Sir's Advisor, 2026-12-30: a film never streams from a collection); an episode may still come out of its season there."""
    return phone() or request.get('media_type') == 'movie'


def many(name):
    """True for a name that holds three or more numbered episodes."""
    for m in RANGE.finditer(name):
        first, last = int(m.group(1)), int(m.group(2))
        if last - first >= 2 and not 1900 <= first <= 2099:
            return True
    return False


def _one_episode(name, exp):
    import source_match
    if exp.get('numbering'):      # a show whose releases count differently ("Thousand Year Blood War 48")
        import anime_match
        said = anime_match.names_episode(name, exp)
        if said is not None:
            return said
    keys = exp.get('_keys') or source_match.all_keys(exp)
    for part in [name] + re.split(r'[/\\]', name)[1:]:
        for info in source_match.interpretations(part, keys, exp.get('kind') == 'anime' or bool(exp.get('long')))[0]:
            if info['episodes'] or info['dashed'] or info['absolute'] is not None:
                return True
    return False


def whole(item, request):
    """True when this source is more than the one episode or film asked for."""
    import provider_fallback
    import stream_quality
    name = str((item or {}).get('name') or '')
    exp = provider_fallback.expected(request)
    if request.get('media_type') == 'episode':
        if many(name):
            return True
        return not (stream_quality.SINGLE.search(name) or _one_episode(name, exp))
    for title in exp.get('titles') or ():       # "The Twilight Saga" and "Trilogy of Terror" are names of one film
        words = re.findall(r'\w+', str(title))
        if words:
            name = re.sub(r'(?i)(?<!\w)' + r'[\W_]+'.join(re.escape(w) for w in words) + r'(?!\w)', ' ', name)
    return stream_quality.is_pack(dict(item, name=ONE_FILM.sub(' ', name)), False, {'title': request.get('title'), 'year': request.get('year')})


def _blind(pool):
    """The signed-in service that cannot say what it holds (Real-Debrid): its packs can only be looked into, one by one."""
    for service in pool:
        try:
            if not service.down() and getattr(service.make(), 'look', None):
                return service.name
        except Exception:      # noqa: BLE001 - signed out or damaged: not looked into
            pass
    return ''


def stored_packs(found, request, pool, check, log=None):
    """The packs in `found` that the service holds and that have this episode or film, each now standing for that one file (`file` True, its own size). `check(rows)` marks the stored ones."""
    import integrated_stream
    import own_pipeline
    if not applies(request) or not pool or any(integrated_stream.cooling(s.name) for s in pool):
        return []
    packs = [i for i in found if i.get('torrent_hash') and whole(i, request)]
    only_packs = len(packs) == len(found)
    chosen = set(own_pipeline.pick_for_check(packs, ASK_ALLDEBRID if any(s.name == 'debrid' for s in pool) else ASK))
    packs = [dict(i) for i in packs if str(i['torrent_hash']).lower() in chosen]
    if not packs:
        return []
    check(packs)
    stored = own_pipeline.rank([i for i in packs if i.get('cache') == own_pipeline.CACHED], episode=True, guesses=True)[:ASK_ALLDEBRID]
    blind = _blind(pool) if only_packs and not stored else ''
    if blind:
        stored = [dict(i, cache=own_pipeline.CACHED, cache_service=blind) for i in own_pipeline.rank(packs, episode=True, guesses=True)[:BLIND]]      # offered only if the look below finds the file ready
    sizes = {}

    def look(item):
        try:
            sizes[id(item)] = integrated_stream.size_inside(item, request, pool)
        except Exception as error:      # noqa: BLE001 - a pack that cannot be read is not offered
            if log is not None:
                log('a stored pack could not be read (%s)' % type(error).__name__)
    threads = [threading.Thread(target=look, args=(i,), daemon=True) for i in stored]
    for thread in threads:
        thread.start()
    ends = own_pipeline.time.monotonic() + LOOK_SECONDS
    for thread in threads:
        thread.join(max(0.0, ends - own_pipeline.time.monotonic()))
    good = [dict(i, size=sizes[id(i)], file=True) for i in stored if sizes.get(id(i))]
    if log is not None:
        log('no single source is stored: %d packs asked, %d looked into, %d with this title' % (len(packs), len(stored), len(good)))
    return good


def streamable(items, request, log=None):
    """`items` without packs (but a stored one that stands for its file stays), where the rule applies; else the same list."""
    if not applies(request):
        return items
    kept = [i for i in items if (i.get('file') and i.get('cache') == 'cached') or not whole(i, request)]
    if len(kept) != len(items) and log is not None:
        log('%d of %d sources are packs: not offered for streaming' % (len(items) - len(kept), len(items)))
    return kept
