"""The next episode made ready while this one still plays (Laptop tester 2026-12-30: 39 and 45 s from the end of an episode to the picture of the next).

In the last binge.AHEAD_SECONDS of an episode the same search, cache check and unlock run as on an open title page (own_prefetch), for the episode that the end would start. The play then
uses the saved list and link. The file unlocked is the one the play will take: of the quality kept for the season, else a smaller one; with Best match the top one. Where the quality is
asked, only the search is saved. With nobody signed in the free hosted files are looked for instead, once (hosted_ahead). Nothing is fetched for a debrid account ahead of time, and nothing is searched that a title page would not search either, nor on mobile data or
while the video on screen is short of data (binge.py)."""
import threading
from urllib.parse import parse_qsl


def values_of(item, current, seasons):
    """The own_play values of the episode after `item`, or None (the last one, a downloaded copy, another player)."""
    import next_episode
    how, target = next_episode.plan(item, -1, 0, current, seasons)
    values = dict(parse_qsl(target.split('?', 1)[1])) if how == 'play' and '?' in target else {}
    return values if values.get('action') == 'own_play' else None


def wanted_first(rows, kept, auto):
    """The rows the play would choose from without a question: [] when it asks."""
    import own_pipeline as op
    if not kept:
        return rows if auto else []
    for quality in op.BUCKETS[op.BUCKETS.index(kept):] if kept in op.BUCKETS else ():
        found = [row for row in rows if op.bucket_of(row.get('quality')) == quality]
        if found:
            return found
    return []


def allowed(pool):
    """'' when a search may run in silence, else why not: the rules of an open title page."""
    import free_http
    import own_play
    import p2p_ask
    import torrent_gate
    if free_http.eligible(own_play.profile_dir(), has_debrid=bool(pool)):
        return 'free route, no torrent search'
    if p2p_ask.holds():
        return 'it is asked before P2P'
    return '' if torrent_gate.may_search() else 'P2P off or VPN not confirmed'


def prepare(values, store, stop, pool, allowed, search, request_for, resolve, quality, fit, token, log):
    """One preparation, blocking. -> True when a list was saved."""
    import own_pipeline
    import own_prefetch
    why = allowed(pool)
    if why:
        own_pipeline.line(log, 'next episode: not prepared (%s)' % why)
        return False

    def unlock(request, rows, key):
        if not pool:
            return
        kept, auto = quality(values)
        rows = wanted_first(rows, kept, auto)
        if rows:
            own_prefetch.unlock_best(store, key, request, rows, token, resolve, None, stop.is_set, log=log, episode=True, fit=fit(request))      # no opening is read: this episode needs the line
    own_pipeline.line(log, 'next episode: made ready while this one plays')
    return own_prefetch.prefetch(values, store, request_for, search, pool, stop.is_set, log=log, after=unlock)


def hosted(values, stop, pool, request_for, quality, log):
    """The free route (nobody signed in): the hosted files, never a torrent search. -> True when this was the route."""
    import free_http
    import own_play
    if pool or not free_http.eligible(has_debrid=False):
        return False
    import hosted_ahead
    import hosted_sources
    import own_pipeline
    if not hosted_sources.enabled(profile=own_play.profile_dir()):
        return True
    request = request_for(values)
    if request is None:
        own_pipeline.line(log, 'next episode: not prepared (the title could not be identified)')
        return True
    import stream_spare
    import xbmcgui
    held = stream_spare.slow(xbmcgui.Window(10000))
    if held:      # a host that held this film back comes last for the next one too
        request = dict(request, slow_hosts=held)
    kept, auto = quality(values)
    hosted_ahead.prepare(values, request, stop, xbmcgui.Window(10000), lambda asked, cancel=None, log=None: hosted_sources.start(asked, cancel=cancel, log=log, has_debrid=False, part=hosted_sources.AHEAD),
                         kept=kept, auto=auto, log=log)
    return True


def start(item, total=0, log=None):
    """-> the Event that ends it. Runs on its own thread."""
    stop = threading.Event()

    def work():
        import own_pipeline
        try:
            import cache_tune
            if cache_tune.on_mobile():
                own_pipeline.line(log, 'next episode: not prepared (mobile data)')
                return
            import debrid_pick
            import debrid_token
            import independent_sites
            import integrated_stream
            import next_episode
            import own_play
            import own_prefetch
            import stream_quality
            current = next_episode.current_now(item)
            values = None if next_episode.from_download(item) else values_of(item, current, next_episode.show_seasons(item, current))
            if values is None or stop.is_set():
                return

            def fit(request):
                import last_release
                return own_play.connection_fit(request, runtime=total, last=last_release.get(own_play.profile_dir(), values.get('tmdb')))
            token = debrid_token.get()
            pool = debrid_pick.services(alldebrid_token=token)
            request_for = lambda v: own_pipeline.request_from_params(v, enrich=own_play.tv_details, offset=own_play.season_offset)
            quality = lambda v: (own_play.kept_quality(v), stream_quality.auto_on())
            if hosted(values, stop, pool, request_for, quality, log):
                return
            prepare(values, own_prefetch.Store(own_play.profile_dir()), stop, pool, allowed,
                    lambda request, cancel=None, timeout=0: independent_sites.search_all(request, cancel=cancel, timeout=timeout),
                    request_for, integrated_stream.resolve, quality, fit, token, log)
        except Exception as error:
            own_pipeline.line(log, 'next episode: not prepared (%s)' % type(error).__name__)
    threading.Thread(target=work, daemon=True).start()
    return stop
