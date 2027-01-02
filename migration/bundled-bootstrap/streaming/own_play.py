"""Kodi side of the own movie pipeline: read the plugin URL, run own_pipeline, hand the link to Kodi, so TMDb Helper, Trakt and Continue Watching see a normal play.
Words shown to the person never name a source. `deps` lets the desktop rig replace the network pieces (search, services, resolver, peer stream) and nothing else."""
from file_lock import replace as atomic_replace
import os as _os_name
import time
import urllib.parse
from reimagined_words import t


def params(argv):
    query = argv[2][1:] if len(argv) > 2 and argv[2].startswith('?') else (argv[2] if len(argv) > 2 else '')
    return {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}


def fallback(values):
    import xbmc
    if not values.get('tmdb'):
        return False
    kind = 'tv&season=%s&episode=%s' % (values.get('season') or '', values.get('episode') or '') if values.get('type') == 'episode' else 'movie'
    xbmc.executebuiltin('PlayMedia(plugin://plugin.video.themoviedb.helper/?info=play&tmdb_type=%s&tmdb_id=%s&ios_choose=1)' % (kind, values['tmdb']))
    return True


def no_service_text(why, vpn, has_key, peers=True):
    """The notification when no streaming service can play the title and peers are offered. Owner log 3666521a: "a VPN is needed" showed with a VPN on, because the text ignored the VPN check
    the torrent prompt uses (ISSUE-698). `vpn` is vpn_hint's state: tunnel, direct or unknown."""
    if why == 'vpn_blocked':      # AllDebrid NO_SERVER on every try (own_pipeline.refusal): the VPN, not the account or the title
        return t('AllDebrid blocks this VPN. Allow it at alldebrid.com/vpn, or turn the VPN off to stream through AllDebrid.')
    head = (t('Your streaming service is still fetching this') if why == 'slow_fetch' else
            t('Your streaming service said no') if why == 'service_refused' else
            (t('No streaming service is signed in') if not has_key else t('No streaming service could play this')))
    if not peers:      # a phone: there is no peers route to speak of
        return head
    if vpn == 'tunnel':
        return head + t('. Trying peers')
    if vpn == 'direct':
        return head + t('. A VPN is needed to stream from peers')
    return head + t('. Use a VPN to stream from peers')


def no_service_notice(why, vpn, has_key, windows=None, say=None):
    """The "no streaming service ... peers" notification. Windows (owner, 2026-12-19): not shown, the peer card and the VPN card that follow say what is happening (the toast was a plain Kodi
    banner over the tab bar, cut off, and its VPN advice read the phone's hint, which cannot tell on a PC). The one about AllDebrid blocking the VPN is different advice and stays."""
    on_pc = (_os_name.name == 'nt') if windows is None else windows
    if on_pc and why != 'vpn_blocked':
        return False
    (say or tell)(no_service_text(why, vpn, has_key, peers=on_pc))
    return True


def start_hosted(deps, request, cancel=None, debrid_on=None, ready=None):
    """The entry of the free HTTP pathway (hosted_sources.py: 4KHDHub, the Internet Archive, Pixeldrain known links). It runs ONLY when no streaming service is signed in AND P2P is off
    (free_http.check, the one shared check; an unreadable state counts as no). None when not wanted. Never raises.
    `ready(begin)`: what was prepared while the episode before it played (hosted_ahead.take), or None."""
    try:
        import free_http
        on = bool(deps.get('pool')) if debrid_on is None else debrid_on
        if not free_http.eligible(has_debrid=on):      # no folder: the P2P switch and the sign-ins live in the add-on's data folder, not in profile_dir() (the Kodi root)
            return None
        starter = deps.get('hosted')
        if starter is None:
            import hosted_sources
            if not hosted_sources.enabled(profile=profile_dir()):      # the testing file hosted_sources.off does live in the Kodi root
                return None
            starter = lambda req, cancel=None, log=None: hosted_sources.start(req, cancel=cancel, log=log, has_debrid=on)
        begin = lambda: starter(request, cancel=cancel, log=deps.get('log'))
        if deps.get('hosted') is None:      # one of the sites alone, or all but that one (hosted_open_page: the others were asked while the page was open)
            begin.part = lambda part: hosted_sources.start(request, cancel=cancel, log=deps.get('log'), has_debrid=on, part=part)
        found = ready(begin) if ready else None
        return with_length(begin() if found is None else found, request, lambda req: starter(req, cancel=cancel, log=deps.get('log')))
    except Exception:
        return None


def load_ahead(load=__import__):
    """The hosted search's own files are loaded beside the card that opens now: Python is free while Kodi puts a window up, and they take longer than all the rest before the first box
    (laptop, 2026-12-31)."""
    def work():
        for name in ('hosted_sources', 'hosted_ahead', 'hosted_open_page', 'hosted_length', 'hosted_providers'):
            try:
                load(name)
            except Exception:      # noqa: BLE001 - it is loaded again where it is needed, and told there
                return
    import threading
    thread = threading.Thread(target=work, name='load ahead', daemon=True)
    thread.start()
    return thread


def prepared_hosted(values, begin, log=None):
    """The hosted files looked for while the episode before this one played (hosted_ahead) or while this title's page was open (hosted_open_page), or None: then `begin` searches now."""
    try:
        import hosted_ahead
        import own_pipeline
        import xbmcgui
        found = hosted_ahead.take(values, xbmcgui.Window(10000), begin)
        if found is not None:
            own_pipeline.line(log, 'hosted: the search made during the last episode is used')
            return found
        import hosted_open_page
        import own_prefetch
        home, key = xbmcgui.Window(10000), own_prefetch.key_of(values)
        if key and not values.get('reload'):
            import hosted_sources
            found = hosted_open_page.take(key, home, begin, getattr(begin, 'part', None), kept=lambda item: hosted_sources.remember(None, [item]))
        if found is not None:
            own_pipeline.line(log, 'hosted: the search made while the page was open is used')
        else:
            hosted_open_page.seen(home, key)      # this play asks the sites itself: its page does not ask them again for a while
        return found
    except Exception:      # noqa: BLE001 - nothing prepared
        return None


LOST_LOOK = 3      # seconds the lost file's own address may take to answer; then the search begins as it always did


def lost_file(retry, deps, cancel):
    """A lost hosted stream's first own try: the same file once more when its address still opens (the search for it took 17 s, laptop 2026-12-30). None: search as before.
    One that is lost again is not tried a third time: the next step takes another file."""
    file = (retry or {}).get('file')
    if not file or not file.get('url') or not file.get('size'):
        return None
    try:
        import hosted_ahead
        import own_pipeline
        own_pipeline.line(deps.get('log'), 'hosted: the other file is looked at once more' if retry.get('hosts') else 'hosted: the lost file is looked at first')
        found = hosted_play(hosted_ahead.Ready(None, '', files=[file], look=True, timeout=LOST_LOOK), own_pipeline.Result(own_pipeline.NONE, why='no_hosted'), deps, hold=LOST_LOOK + 1, check=cancel)
        return found if found.kind == own_pipeline.PLAY else None
    except Exception:      # noqa: BLE001 - the search follows
        return None


def with_length(scan, request, look=None):
    """The scan, with the length its title should have being asked for meanwhile (hosted_length: phones look at it before a file is played). `look(request)`: starts the same search once more
    (hosted_sources.second_look asks for the tapped quality alone)."""
    try:
        if scan is not None:
            scan.look = (lambda quality: look(dict(request, prefer=quality, only=quality, second=True))) if look else None
    except AttributeError:      # a stand-in
        pass
    if scan is not None and _os_name.name != 'nt':
        try:
            import hosted_length
            scan.known = hosted_length.Known(request)
        except Exception:      # noqa: BLE001 - unknown: no file is refused for it
            pass
    return scan


# What a debrid run that ended with nothing looks like (own_pipeline.Result.why): only these let the hosted files follow (board settings-19). A cancel, a play and an unknown answer never do.
DEBRID_ENDED = ('no_sources', 'only_uncached', 'slow_fetch', 'service_refused', 'vpn_blocked', 'search_error')


def debrid_ended(result):
    import own_pipeline
    why = str(getattr(result, 'why', '') or '')
    return result.kind in (own_pipeline.NONE, own_pipeline.FAILED, own_pipeline.NO_SERVICE) and (why in DEBRID_ENDED or why.startswith('tries='))


def no_hosted_asked(values):
    """The retry value `no_hosted` (a Try again after P2P was turned on, or another debrid service): the hosted scan was already made, so none runs, whatever came of it."""
    return str((values or {}).get('no_hosted') or '').lower() in ('1', 'true', 'yes')


def tried_services(values):
    """The debrid services a title was already tried with (retry value `tried`, words separated by commas): the next run leaves them out."""
    return [word.strip() for word in str((values or {}).get('tried') or '').lower().replace(';', ',').split(',') if word.strip()]


def late_who(full_pool, profile=None):
    """What the scan memory is filed under: the signed-in services and the P2P state. A change of either makes an old "nothing found" void."""
    try:
        import free_http
        state = free_http.p2p_state(profile)
    except Exception:      # noqa: BLE001
        state = 'unknown'
    return '%s|%s' % (','.join(sorted(str(getattr(s, 'name', '')) for s in full_pool)), state)


def start_late(deps, request, values, full_pool, cancel=None):
    """The hosted scan AFTER debrid has ended with nothing (never before: nothing of the sites is asked while debrid may still deliver). None when it must not run: the retry value
    `no_hosted` (a Try again after P2P was turned on, or another debrid service: the scan was already made, whatever came of it), a clean "nothing" remembered for this title in the last
    10 minutes, the pathway closed, or a scan that cannot start. Never raises."""
    import own_pipeline
    log = deps.get('log')
    try:
        if no_hosted_asked(values):
            own_pipeline.line(log, 'hosted: not searched again (asked not to)')
            return None
        import free_http
        import hosted_sources
        if free_http.after_debrid(debrid_on=bool(full_pool))[0] != free_http.OK:      # no folder, here and below: see start_hosted
            return None
        who = late_who(full_pool)
        if hosted_sources.recently_none(request, who):
            own_pipeline.line(log, 'hosted: not searched again (nothing a moment ago)')
            return None
        starter = deps.get('hosted_late') or deps.get('hosted')
        if starter is not None:
            return starter(request, cancel=cancel, log=log)
        if not hosted_sources.enabled(profile=profile_dir() or None):
            return None
        own_pipeline.line(log, 'hosted: debrid had nothing, looking for a hosted file')
        look = lambda req: hosted_sources.start(req, cancel=cancel, log=log, after_debrid=True)
        return with_length(hosted_sources.start(request, cancel=cancel, log=log, after_debrid=True, memory=who), request, look)
    except Exception:      # noqa: BLE001
        return None


def subtitle_urls(subs):
    """The http(s) subtitle files of a hosted file, at most 8; anything else (file:, a short or odd address) is dropped."""
    out = []
    for sub in subs or []:
        url = str((sub or {}).get('url') or '') if isinstance(sub, dict) else ''
        if url.startswith(('http://', 'https://')) and len(url) < 2048 and not any(c in url for c in '\r\n\x00|'):
            out.append(url)
    return out[:8]


def apply_subtitles(item, subs, log=None):
    """Hand a hosted file's subtitle files to the player (ListItem.setSubtitles). Never raises: a subtitle is a nicety."""
    urls = subtitle_urls(subs)
    if not urls:
        return
    import own_pipeline
    try:
        item.setSubtitles(urls)
        own_pipeline.line(log, 'subtitles: %d file(s) handed to the player' % len(urls))
    except Exception as error:      # noqa: BLE001
        own_pipeline.line(log, 'subtitles: not handed over (%s)' % type(error).__name__)


def late_wait():
    """How long the play waits for the scan that follows debrid: its own budget plus a little."""
    import hosted_sources
    return float(hosted_sources.LATE_SCAN_SECONDS)      # the hard end: the wait stops here whatever the scan still does (the card says up to 30 seconds)


def hosted_sources_wait():
    """How long the free route waits for its scan: all of the scan's own budget (nothing else is running beside it)."""
    import hosted_sources
    return float(hosted_sources.SCAN_SECONDS)      # the hard end, the same as the scan's own budget (a file that arrives after it is not played)


def kept_quality(values):
    """The quality kept for this episode's season (Keep my quality), or '': the hosted scan looks at its rows first."""
    try:
        import stream_quality
        if stream_quality.auto_on() or not stream_quality.keep_on():
            return ''
        return stream_quality.recall(profile_dir(), values)
    except Exception:      # noqa: BLE001
        return ''


def hosted_card(values, how, deps, request):
    """The quality card debrid and P2P use, for hosted files too (Sir 2026-12-29) -> hosted_sources.play_result's {ask, rank, failed}, or {} with no card on screen (the file
    then plays as before). `how['hosted']`: the chooser of a card opened only for the hosted search (no quality question is asked for peers there)."""
    choose, state = how.get('hosted') or (deps.get('choose'), how)
    if choose is None or state.get('sheet') is None:
        return {}
    import own_pipeline

    def ask(rows):
        wanted = state.get('picked')
        if wanted:      # tapped already, for a debrid service that then had nothing
            if any(row['quality'] == wanted and not row.get('doubt') for row in rows):
                return wanted
            getattr(state['sheet'], 'ask_again', lambda: None)()      # that quality is not there: asked again, never swapped
        answer = choose(rows)
        how['how'] = state['how']
        return answer
    return {'ask': ask, 'failed': tv_failed(values), 'again': getattr(choose, 'again', None),
            'rank': lambda items: own_pipeline.rank(items, episode=request.get('media_type') == 'episode', fit=deps.get('fit'), titles=own_pipeline.titles_of(request))}


def hosted_play(scan, result, deps, hold=None, check=None, card=None):
    """A verified hosted file replaces a no-service / no-sources result with a normal play result; anything else returns the result unchanged. Never raises.
    check: the play's own cancel while a card is open (Back / Cancel on it ends the wait and stops the scan)."""
    if scan is None:
        return result
    try:
        import hosted_sources
        return hosted_sources.play_result(scan, result, deps.get('log'), hold=hold if hold is not None else hosted_sources.HOLD_SECONDS, check=check, **dict(card or {}, **({'judge': deps['judge']} if deps.get('judge') else {})))
    except Exception:
        return result


HOSTED_LINE = 'Looking for a hosted file · may take up to 30 seconds'      # the card's line while the hosted scan runs (Sir 2026-12-25: debrid first, then this, no question)


def windows_on(deps):
    """Windows only (board settings-19 and the P2P cards): `windows` in deps is a test's own answer."""
    return (_os_name.name == 'nt') if deps.get('windows') is None else bool(deps['windows'])


def card_line(how, deps, text, canceled=None):
    """Say `text` under Finding sources on the open card. Nothing when there is no card or it was cancelled (the card's Back, or `canceled()`). Never raises."""
    try:
        sheet = how.get('sheet')
        if sheet is None or getattr(sheet, 'cancelled', lambda: False)() or (canceled is not None and canceled()):
            return
        note = getattr(sheet, 'note_line', None)
        if note is not None:
            note(t(text))
    except Exception as error:      # noqa: BLE001
        import own_pipeline
        own_pipeline.line(deps.get('log'), 'card line: not shown (%s)' % type(error).__name__)


def p2p_follows(route):
    """Windows, no debrid service on: would this play go to P2P when no hosted file is found?"""
    if route in ('hosted_first', 'free'):
        return route == 'hosted_first'
    try:
        import p2p_switch
        return p2p_switch.peers()
    except Exception:      # noqa: BLE001 - it cannot be told: then it is asked
        return True


def ask_p2p(values, how, deps, look, done, log=None):
    """Board p2p-ask-01: no hosted file, P2P on, and the person is asked before anything goes to P2P -> True to go on. The yes opens nothing: the search after it is still behind
    torrent_gate. No card to ask on: no."""
    import own_pipeline
    import p2p_cards
    import torrent_gate
    sheet = how.get('sheet')
    if sheet is None:
        own_pipeline.line(log, 'p2p question: no card to ask on, so nothing is sent')
        return False
    try:
        answer = p2p_cards.ask_stream(values, sheet, look.ready, deps.get('vpn_ask') or (lambda: torrent_gate.ask(stream=True, log=lambda text: own_pipeline.line(log, text))), ops=deps.get('last_ops'), done=done, shown=person_cancelled)
    except Exception as error:      # noqa: BLE001 - not asked is not a yes
        answer = 'failed:%s' % type(error).__name__
    own_pipeline.line(log, 'p2p question: %s' % answer)
    return answer in ('yes', 'always')


def open_own_card(deps, values, how):
    """Nobody is signed in and P2P is off: no quality card exists (peers_only), yet the hosted search takes up to 30 seconds, so a card of its own opens now (p2p_cards.Last().sheet,
    the one the last-resort message uses too). -> the sheet, or None when it could not open (the search then runs without a card, as before). Never raises."""
    try:
        import p2p_cards
        sheet = (deps.get('last_ops') or p2p_cards.Last()).sheet(values)
        sheet.open()
        how['sheet'] = sheet
        return sheet
    except Exception as error:      # noqa: BLE001
        import own_pipeline
        own_pipeline.line(deps.get('log'), 'card: not opened for the hosted search (%s)' % type(error).__name__)
        return None
def tv_failed(values):
    """The qualities of this title that did not play on the TV in this session (airplay_failed); empty when none or without Kodi."""
    try:
        import airplay_failed
        import xbmcgui
        return airplay_failed.failed_for(xbmcgui.Window(10000), values)
    except Exception:
        return set()


def default_kick(deps):
    """The fetch-ahead for an unstored title (own_pipeline.run kick): off when a test supplies its own resolve, since that has no service behind it."""
    if 'resolve' in deps or 'pool' in deps:
        return None
    import integrated_stream
    import own_pipeline
    return lambda item, request, token: integrated_stream.kick(item, request, token, log=lambda text: own_pipeline.line(deps.get('log'), text))


def default_probe(deps):
    """Asks the service which of the best rows it already holds (own_pipeline.run probe): off when a test supplies its own resolve, as with default_kick."""
    if 'resolve' in deps or 'pool' in deps:
        return None
    import integrated_stream
    return lambda item, request, token: integrated_stream.probe(item, request, token)


def default_scan(deps):
    """The peer check made before the quality sheet when nothing is stored (own_pipeline.run scan): off when a test supplies its own resolve, as with default_kick."""
    if 'resolve' in deps or 'pool' in deps:
        return None
    import swarm_scan
    return swarm_scan


def default_count(deps, how, cancel):
    """Windows, from peers: who can send is counted before the quality card offers anything (own_pipeline.run count, p2p_offer): off when a test supplies its own resolve, as with default_kick."""
    if 'resolve' in deps or 'pool' in deps or not windows_on(deps):
        return None
    import own_pipeline
    import p2p_offer
    return p2p_offer.for_play(log=lambda text: own_pipeline.line(deps.get('log'), text))      # the card keeps saying Through P2P meanwhile


def tell(text):
    if not text:
        return
    try:
        import xbmcgui
        xbmcgui.Dialog().notification(t('Kodi'), text, xbmcgui.NOTIFICATION_INFO, 6000)
    except Exception:
        pass


def _continue():
    """The Continue Watching store functions: (module, read, write), or None when the watch add-on is not there."""
    import importlib.util
    import xbmcaddon
    import xbmcvfs
    path = xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.kodi.ios.watch').getAddonInfo('path')) + '/resources/lib/ios_continue.py'
    spec = importlib.util.spec_from_file_location('ios_continue', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return (module,) + module.files(xbmcvfs)


ART_SECONDS = 4


def info_for(values, profile=None, key=None, get=None, cached_only=False):
    """What TMDb knows of the title by its id, cached with the Library's art (drive-library-art.json, so the next episode of a show costs nothing): {} when there is no id or
    key, or TMDb cannot be reached. Never raises."""
    try:
        import os
        import drivelibrary
        import source_match
        tmdb = str(values.get('tmdb') or '')
        profile = profile_dir() if profile is None else profile
        key = source_match.tmdb_key() if key is None else key
        if not tmdb or not key or not profile:
            return {}
        episode = values.get('type') == 'episode'
        path = os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap', 'drive-library-art.json')
        cache = drivelibrary.load_json(path, {})
        slot = ('show:' if episode else 'film:') + tmdb
        old = cache.get(slot) or {}
        if old and 'spoken' not in old and not cached_only:      # saved before the title's own language was kept (audio_language): asked once more, the old answer stays if that fails
            del cache[slot]
        had = slot in cache
        if get is None:
            def get(url):
                import urllib.request
                import web_name
                return web_name.urlopen(url, timeout=ART_SECONDS).read().decode('utf-8')
        found = (drivelibrary.show_details if episode else drivelibrary.movie_details)(tmdb, key, cache, get, cached_only) or old
        if found and not had and slot in cache:
            drivelibrary.save_json(path, cache)
        return found
    except Exception:
        return {}


def art_of(found, episode):
    """The poster, fanart and logo of `info_for`'s answer, named as ios_continue.record keeps them ('tvshow.' for an episode)."""
    prefix = 'tvshow.' if episode else ''
    return {prefix + name: found[name] for name in ('poster', 'fanart', 'clearlogo') if (found or {}).get(name)}


def art_for(values, profile=None, key=None, get=None):
    """The title's artwork for Continue Watching (see art_of)."""
    return art_of(info_for(values, profile, key, get), values.get('type') == 'episode')


def remember(values, log=None, keep=True, place=None):
    """Continue Watching entry for this title, with `own` as its player (so Continue and Next Episode come back here). -> saved resume seconds. Best effort: a failure is one log line.
    keep=False: only the seconds, nothing is written. `place` (a dict) gets the title's length."""
    import own_pipeline
    from types import SimpleNamespace
    try:
        module, read, write = _continue()
        if not keep:
            write, log = (lambda *a, **k: None), (lambda *a, **k: None)
        episode = values.get('type') == 'episode'
        info = {'title': values.get('title') or '', 'year': values.get('year') or ''}
        if episode:
            info['tvshowtitle'] = values.get('title') or ''
        art = art_for(values) if keep else {}
        own_pipeline.line(log, 'continue: art=%s' % (','.join(sorted(art)) or 'none'))
        player = SimpleNamespace(tmdb_type='tv' if episode else 'movie', tmdb_id=values.get('tmdb') or '', season=values.get('season') or '',
                                 episode=values.get('episode') or '', details=SimpleNamespace(infolabels=info, art=art))
        entry_key = module.record(player, read, write, choice='own')
        if not entry_key:
            own_pipeline.line(log, 'continue: skipped:no_tmdb_id')
            return 0
        saved = module.load(read)['items'].get(entry_key)
        if not saved:      # written but not found again: say so, never "recorded"
            own_pipeline.line(log, 'continue: not saved')
            return 0
        offset = own_pipeline.resume_offset(saved)
        import from_start
        if from_start.kodi_wants(entry_key):      # "Play from beginning"
            offset = 0
        if place is not None:
            place['total'] = saved.get('total') or 0
        own_pipeline.line(log, 'continue: recorded resume=%ds' % offset)
        return offset
    except Exception as error:
        own_pipeline.line(log, 'continue: skipped:%s' % type(error).__name__)
        return 0


def tv_details(exp):
    """TMDb's titles, country and absolute number for the episode (source_match.enrich); never raises."""
    import source_match
    return source_match.enrich(exp)


def season_offset(exp):
    """How many episodes come before this season (None when unknown): for packs that number episodes straight through."""
    import urllib.request
    import web_name
    import drivelibrary
    import source_match
    key = source_match.tmdb_key()
    if not key or not exp.get('tmdb'):
        return None
    counts = drivelibrary.season_counts(str(exp['tmdb']), key, {}, lambda url: web_name.urlopen(url, timeout=8).read())
    return drivelibrary.absolute_offset(counts, exp.get('season'))


def play_item(url, values, offset=0, total=0):
    import xbmcgui
    item = xbmcgui.ListItem(path=url)
    if str(url).startswith('http://127.0.0.1'):
        try:        # our own cache/engine: Kodi must not send it a HEAD "what type are you" first, which waits as long as the engine is busy
            item.setContentLookup(False)
            if '/film-index/' in str(url):
                item.setMimeType('video/mp4')
        except Exception:
            pass
    if _os_name.name == 'nt' and str(url).lower().startswith(('http://', 'https://')) and not str(url).startswith('http://127.0.0.1'):
        try:      # a direct link on Windows (owner-approved speed work, 2026-12-14): Kodi asks the host "what type are you" before it starts the player, about 1.1 s with a debrid host.
            # It skips that when the item has a video type and no lookup; application/octet-stream is thrown away and asked again, so a real one is set. The stream's own answer still wins
            # when it opens, so the demuxer is unchanged.
            item.setContentLookup(False)
            item.setMimeType('video/x-matroska')
        except Exception:
            pass
    tag = item.getVideoInfoTag()
    episode = values.get('type') == 'episode'
    tag.setMediaType('episode' if episode else 'movie')
    if episode:
        tag.setTvShowTitle(values.get('title') or '')
        for setter, field in ((tag.setSeason, 'season'), (tag.setEpisode, 'episode')):
            try:
                setter(int(values.get(field) or 0))
            except (TypeError, ValueError):
                pass
    else:
        tag.setTitle(values.get('title') or '')
    try:
        tag.setYear(int(values.get('year') or 0))
    except (TypeError, ValueError):
        pass
    if values.get('tmdb'):
        tag.setUniqueIDs({('tvshow.tmdb' if episode else 'tmdb'): str(values['tmdb'])}, 'tvshow.tmdb' if episode else 'tmdb')
    if values.get('imdb'):
        tag.setIMDBNumber(values['imdb'])
    if offset:
        item.setProperty('StartOffset', str(offset))      # for xbmc.Player().play; of an add-on's answer Kodi takes over the resume point only (it needs a length)
        tag.setResumePoint(offset, max(total, offset + 1))
    try:        # the title's own pictures (cached, never a wait here): the Up Next card at the end of an episode shows them
        found = info_for(values, cached_only=True)
        art = {name: found[name] for name in ('poster', 'fanart') if found.get(name)}
        if art:
            art['thumb'] = art.get('fanart') or art['poster']
            item.setArt(art)
    except Exception:
        pass
    return item


class Preparing(object):
    """The "Preparing" state: a progress box while a service fetches a torrent it did not have. Closed by `False`."""
    def __init__(self):
        self.box = None

    def __call__(self, on):
        import xbmcgui
        try:
            if on and self.box is None:
                import loading   # Windows: the corner note, kept out of the way of the quality sheet (board popups-03, ruling 1)
                self.box = loading.background(xbmcgui)
                self.box.create(t('Preparing'), t('Getting this ready'))
            elif not on and self.box is not None:
                self.box.close()
                self.box = None
        except Exception:
            self.box = None


def start_runtime_lookup(values):
    """-> (thread, box). Owner-approved recommendation work, 2026-12-14 (the phones too since 1.5): the film's or the episode's real length from TMDb, read beside the search (cached a week), so the
    bitrate test in the ranking no longer guesses 45 or 110 minutes. box['seconds'] is set when it was found."""
    box = {}
    if not values.get('tmdb'):
        return None, box

    def work():
        try:
            import source_match
            key = source_match.tmdb_key()
            if not key:
                return
            tmdb = urllib.parse.quote(str(values['tmdb']), safe='')
            if values.get('type') == 'episode':
                path = '/tv/%s/season/%d/episode/%d' % (tmdb, int(values.get('season') or 0), int(values.get('episode') or 0))
            else:
                path = '/movie/%s' % tmdb
            minutes = (source_match.tmdb_get(path, {}, key) or {}).get('runtime')
            if isinstance(minutes, (int, float)) and 5 <= minutes <= 600:
                box['seconds'] = int(minutes * 60)
        except Exception:
            pass
    import threading
    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    return thread, box


def start_show_lookup(values):
    """The show's IMDb id, which the hosted servers need, asked for beside the set-up and kept a week (source_match): it used to be asked for when they were due (1.4 s, laptop, 2026-12-31).
    A film's own page names it, and start_runtime_lookup asks for that page already. -> the thread, or None."""
    if values.get('type') != 'episode' or values.get('imdb') or not values.get('tmdb'):
        return None

    def work():
        try:
            import stremio_source
            stremio_source.imdb_from_tmdb({'media_type': 'episode', 'tmdb': values['tmdb']})
        except Exception:      # noqa: BLE001 - it is asked again when it is needed
            pass
    import threading
    thread = threading.Thread(target=work, daemon=True)
    thread.start()
    return thread


def only_hosted(signed_in=None):
    """True when this play can only come from hosted files, on every device: no streaming service signed in and P2P off. The torrent search, its saved lists and the services' tools are
    not loaded then: 0.8 s and more before the first server was asked (laptop, 2026-12-31). Anything unclear is a no: everything is made ready as before."""
    try:
        import debrid_pick
        import free_http
        return not (signed_in or debrid_pick.signed_in)() and free_http.route(has_debrid=False) == 'free'
    except Exception:      # noqa: BLE001
        return False


def display_hdr():
    """True / False: is the display in HDR mode (Kodi's System.HasHDR / System.SupportsHDR); None when Kodi cannot be asked. Windows only, read once per play."""
    if _os_name.name != 'nt':
        return None
    try:
        import xbmc
        return bool(xbmc.getCondVisibility('System.HasHDR') or xbmc.getCondVisibility('System.SupportsHDR'))
    except Exception:
        return None


def connection_fit(request, runtime=0, last=''):
    """What the ranking knows: how heavy a version may be for this connection (connection_speed, as the version page of Umbrella judged it), and the source-speed memory."""
    import own_pipeline
    limit, speed = 0.0, None
    try:
        import connection_speed
        speeds = connection_speed.open_speeds()
        key = connection_speed.current_key()
        limit = connection_speed.allowed(speeds.estimate(connection_speed.stream_key(key)), speeds.estimate(key))
    except Exception:
        pass
    try:
        import source_speed
        speed = source_speed.open_store()
    except Exception:
        pass
    fit = own_pipeline.make_fit(request, limit, speed, runtime=runtime)
    shown = display_hdr()
    if shown is not None:
        fit['hdr'] = shown
    if last:
        fit['last'] = last      # the release group that last played for this show (last_release)
    if _os_name.name == 'nt':
        try:      # gpu_probe's answer ('1' / '0' / '' while unknown): an unknown card counts as one without AV1 hardware decode
            import xbmcgui
            fit['av1'] = xbmcgui.Window(10000).getProperty('KodiIOS.GpuAv1') == '1'
        except Exception:
            pass
    return fit


def keeper(values):
    """-> a function that saves a found-and-checked source list for this title (own_prefetch's store), so a repeat play or a second tap within minutes skips the search."""
    def keep(rows, incomplete=False):
        import own_prefetch
        key = own_prefetch.key_of(values)
        if key and rows:
            own_prefetch.Store(profile_dir()).save(key, rows, incomplete)
    return keep


def profile_dir():
    try:
        import own_providers
        return own_providers.profile_dir()
    except Exception:
        return ''


POSTER_SECONDS = 8
POSTER_KEEP = 60


def local_poster(url, profile=None, fetch=None, download=True):
    """The poster saved as a file in the profile, so Kodi shows it without its own network call: build 1057's phone log had image.tmdb.org time out after 25 s while twenty sites were
    being searched, and the card kept a grey box. A saved poster also costs nothing the next time. `download` False only looks for a saved file. The url itself when it cannot be saved."""
    import hashlib
    import os
    profile = profile_dir() if profile is None else profile
    if not url or not profile or not str(url).startswith('http'):
        return url
    folder = os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap', 'quality-art')
    target = os.path.join(folder, hashlib.sha1(str(url).encode('utf-8')).hexdigest()[:20] + '.jpg')
    try:
        if os.path.getsize(target) > 2000:
            return target
    except OSError:
        pass
    if not download:
        return url
    try:
        if fetch is None:
            def fetch(address):
                import urllib.request
                import web_name
                return web_name.urlopen(address, timeout=POSTER_SECONDS).read()
        data = fetch(url)
        if len(data or b'') < 2000:
            return url
        os.makedirs(folder, exist_ok=True)
        with open(target + '.tmp', 'wb') as handle:
            handle.write(data)
        atomic_replace(target + '.tmp', target)
        names = sorted((os.path.join(folder, n) for n in os.listdir(folder) if n.endswith('.jpg')), key=os.path.getmtime)
        for old in names[:-POSTER_KEEP]:
            os.remove(old)
        return target
    except Exception:
        return url


def page_art(values, info=None, cached_only=False):
    """-> (art, meta) for the quality page: the title's own poster (DEC-102: the page behind the card shows it), fanart and logo (TMDb, by id; cached, so only a show's first page can wait, 4 s at most) and the line under the logo
    ('\u2605 8.1 \u00b7 2018 \u00b7 Crime / Drama'). The poster is a saved file when it could be saved (local_poster). ({}, '') when nothing is known: the page then shows the title as text on a plain top.
    `cached_only` never waits for the network (the card opens before the search is done, and fills the picture in when the thread that does wait is finished)."""
    import stream_quality
    info = info_for(values, cached_only=cached_only) if info is None else info
    art = {name: info.get(name, '') for name in ('poster', 'fanart', 'clearlogo')}
    art['poster'] = local_poster(art['poster'], download=not cached_only)
    return art, stream_quality.meta_line(info)


def art_later(sheet, values):
    """Fetch the title's picture beside an open card (it may wait for the network) and fill it in. A failed lookup leaves the card as it is."""
    import threading

    def fetch():
        try:
            found, line = page_art(values)
            if found.get('poster') and getattr(sheet, 'set_art', None):
                sheet.set_art(found, line)
        except Exception:
            pass
    threading.Thread(target=fetch, daemon=True).start()


def gated_search(search, stopped, log=None):
    """`search` for a play with nobody signed in (torrent_gate.py): the P2P or VPN card first when the gate is closed; `stopped` gets a mark when nothing may be searched."""
    import torrent_gate

    def run(request, **kwargs):
        cancel = kwargs.get('cancel')
        for _ in range(3):      # the VPN can go during a search and be confirmed again on the card: then it is searched once more
            if not torrent_gate.ask(stream=True, log=log):
                break
            found = search(request, **kwargs)
            if found[1] or (cancel and cancel()) or torrent_gate.may_search():      # a cancel never brings up a card
                return found
        stopped.append(True)
        return 'canceled', [], {}
    run.takes_early = getattr(search, 'takes_early', False)
    return run


def peers_only(profile=None, signed_in=None):
    """Windows: True when no streaming account (AllDebrid, TorBox) is signed in, so a stream can only come from peers and the quality card is not opened."""
    import os
    if os.name != 'nt':
        return False
    import p2p_switch
    if p2p_switch.peers(profile):
        return False      # P2P on: the person picks the quality on the card (board settings-14, screen 9)
    try:
        if signed_in is None:
            import debrid_pick
            signed_in = debrid_pick.signed_in
        # Owner 2026-12-21 (build 199): profile_dir() is special://profile, but the keys live in addon_data/service.kodi.ios.bootstrap/, so a signed-in
        # AllDebrid read as none and every title skipped the quality card. No folder lets each key store use its own (as service.py does).
        return not signed_in(profile)
    except Exception:
        return False


def make_chooser(values, fit, request, log=None, sheet_factory=None, visible=None, verb='play', keep=True, seeds=None, dht=None):
    """-> (choose, closer, how): the quality question for own_pipeline.run (DEC-096). Auto select on: no sheet, Best match plays (how 'auto'). An episode whose season already
    has a quality (Keep my quality for a season): that quality without a sheet when it was found, else Best match (how 'kept'). Otherwise the sheet (how 'picked').
    `closer()` closes the sheet once the play has started or failed."""
    import own_pipeline
    import stream_quality
    state = {'sheet': None, 'how': 'auto', 'begin': (lambda: None)}
    extra = {} if verb == 'play' else {'verb': verb, 'kind': str(values.get('type') or '')} if verb == 'download' else {'verb': verb}       # only the Download card asks for other words
    auto = stream_quality.auto_on(visible)
    if auto and verb != 'play':
        return None, (lambda: None), state
    profile = profile_dir()
    waited = str(values.get('wait_for') or '')      # Keep waiting on the card of board mobile-17: the quality that was chosen a moment ago
    only = str(values.get('lost_step') or '') in ('1', '2')      # a lost stream's own two tries (stream_recovery.by_itself): that quality or nothing, and no question
    earlier = '' if values.get('choose') else waited if waited in own_pipeline.BUCKETS else '' if auto else stream_quality.recall(profile, values) if keep and stream_quality.keep_on(visible) else ''      # keep=False: a whole season's download always asks (build 1081: a streamed episode's quality silently queued all ten)

    def opening():
        """The quality is settled (tapped, auto-picked or kept): the quality sheet stays on screen, its chosen row turning and saying Opening, until the picture (owner, 2026-12-14). Nothing may
        cover it: the get-it copy goes and the loading dialog is told to draw nothing and is closed (busy_hold.sheet_holds)."""
        try:
            import busy_hold
            import xbmc
            import xbmcgui
            if state['sheet'] is not None:
                home = xbmcgui.Window(10000)
                busy_hold.sheet_holds(home, lambda name: busy_hold.close_circle(xbmc, home, name))
        except Exception as error:
            own_pipeline.line(log, 'opening state: not shown (%s)' % type(error).__name__)

    def begin():
        """Open the card now, greyed and saying Searching…, before anything is found: the tap on Stream is answered at once (build 1057 left the page alone for ~8 s). The title's
        picture comes from the cache now, or from a thread that may wait for the network and fills it in."""
        if state['sheet'] is not None:      # also for Best match and a kept quality: the sheet is the one screen from Stream to the picture (owner, 2026-12-14)
            return
        state['how'] = 'kept' if earlier else 'auto' if auto else 'picked'
        art, meta = page_art(values, cached_only=True)
        sheet = (sheet_factory or stream_quality.Sheet)([], str(values.get('title') or ''), stream_quality.sub_line(values), art, meta=meta, **extra)
        sheet.open()
        state['sheet'] = sheet      # only a card that really opened counts as open
        art_later(sheet, values)

    def step(name):
        try:
            (state.get('mark') or (lambda name: None))(name)
        except Exception:
            pass

    def choose(ranked):
        state['failed'] = tv_failed(values)
        if (auto or earlier) and getattr(ranked, 'settle', None):      # nobody taps: the card picks only once the service has answered
            ranked.settle()
        cards = cards_of(ranked)
        step('ready')
        surely = lambda key: any(c['key'] == key and c['found'] and not c.get('doubt') for c in cards)
        unsure = bool(auto and not earlier and not only and next((row.get('doubt') for row in ranked), False))      # nothing is surely this show: the person decides, it never starts by itself
        if auto and not earlier and not unsure:       # board 1: the same card opens at once and says it is picking; Best match plays (no tap needed) and the best fit's box shows the spinner
            sheet = state['sheet']
            if sheet is None:
                art, meta = page_art(values, cached_only=True)
                sheet = (sheet_factory or stream_quality.Sheet)(cards, str(values.get('title') or ''), stream_quality.sub_line(values), art, meta=meta, **extra)
                state['sheet'] = sheet
                sheet.open()
            else:
                sheet.fill(cards, *page_art(values, cached_only=True))
            top = next((c['key'] for c in cards if c.get('top') and c['found']), '')
            if top and getattr(sheet, 'pick', None):
                sheet.pick(top)
            opening()
            first = next((own_pipeline.bucket_of(row.get('quality')) for row in ranked), '')
            return top if top and top != first and first not in state['failed'] else None      # all too heavy: the lightest has the mark, and what the card says is what plays
        if earlier:
            state['how'] = 'kept'
            own_pipeline.line(log, 'quality kept for the season' if not only else 'quality: the one that was lost')
            if only and getattr(ranked, 'pending', None):      # hosted files: this quality may still be on its way
                ranked.later(lambda rows: None)
                while earlier in ranked.pending() and not getattr(state['sheet'], 'cancelled', lambda: False)():
                    time.sleep(0.2)
                ranked.fill()
                cards = cards_of(ranked)
            kept = earlier if surely(earlier) else None
            if not kept and not only:      # a smaller one plays and the banner says so; only bigger ones: asked
                kept = next((k for k in own_pipeline.BUCKETS[own_pipeline.BUCKETS.index(earlier) + 1:] if surely(k)), None)
                state['instead'] = earlier if kept else ''
                unsure = not kept and any(c.get('doubt') for c in cards)
                if not kept and not unsure and any(c['found'] for c in cards):
                    return again(ranked, earlier)
        if earlier and not unsure:
            sheet = state['sheet']
            if sheet is not None:       # the card is open (begin): the kept quality's box, or Best match when it was not found, turns and says Opening
                art, meta = page_art(values, cached_only=True)
                sheet.fill(cards, art, meta)
                key = kept or next((c['key'] for c in cards if c.get('top') and c['found']), '')
                if key and getattr(sheet, 'pick', None):
                    sheet.pick(key)
            if only and not kept:
                return own_pipeline.CANCEL
            opening()
            state['chosen'] = kept
            return kept
        state['how'], state['file'] = 'picked', None
        sheet = state['sheet']
        if unsure:
            if sheet is None:
                state['sheet'] = sheet = (sheet_factory or stream_quality.Sheet)([], str(values.get('title') or ''), stream_quality.sub_line(values), page_art(values, cached_only=True)[0], **extra)
                sheet.open()
            if isinstance(getattr(sheet, 'state', None), dict):
                sheet.state['auto'] = False      # the card asks: no "Picking for you"
        if sheet is not None:       # opened early: the real boxes replace the greyed ones
            art, meta = page_art(values, cached_only=True)
            sheet.fill(cards, art, meta)
            follow_count(sheet, ranked)
            answer = sheet.wait()
        else:
            art, meta = page_art(values)
            sheet = (sheet_factory or stream_quality.Sheet)(cards, str(values.get('title') or ''), stream_quality.sub_line(values), art, meta=meta, **extra)
            state['sheet'] = sheet
            follow_count(sheet, ranked)
            answer = sheet.ask()
        step('pick')
        own_pipeline.line(log, 'quality sheet answer=%s' % (answer or 'cancel'))
        if answer in own_pipeline.BUCKETS:
            state['picked'] = answer      # hosted files after a service had nothing: the same quality when they have it
        if answer and answer != own_pipeline.NOBODY:
            state['chosen'], state['file'] = answer, getattr(sheet, 'state', {}).get('file')
            opening()
        return answer if answer else own_pipeline.CANCEL

    def again(rows, lost):
        """Nothing of `lost` starts: the card asks once more and says why. A tapped quality is never swapped without asking, for a smaller one neither (Sir, 2026-12-31); a kept one only for
        a smaller one."""
        state['how'], state['chosen'], state['file'] = 'picked', '', None
        cards = cards_of(rows)
        why = stream_quality.not_started(lost)
        sheet = state['sheet']
        if sheet is None:
            art, meta = page_art(values)
            sheet = (sheet_factory or stream_quality.Sheet)(cards, str(values.get('title') or ''), stream_quality.sub_line(values), art, meta=meta, **extra)
            state['sheet'] = sheet
            sheet.open()
        sheet.ask_again(why)
        sheet.fill(cards, *page_art(values, cached_only=True))
        answer = sheet.wait()
        own_pipeline.line(log, 'quality sheet asked again answer=%s' % (answer or 'cancel'))
        if answer not in own_pipeline.BUCKETS:
            return own_pipeline.CANCEL
        state['picked'] = state['chosen'] = answer
        state['file'] = getattr(sheet, 'state', {}).get('file')
        opening()
        return answer
    choose.file = lambda: state.get('file')      # which file stood in the tapped box; None when nobody tapped
    choose.tapped = lambda: state.get('how') == 'picked' and state.get('chosen') in own_pipeline.BUCKETS      # a person chose it: no kept quality, no Best match
    if not only:
        choose.again = again

    def cards_of(rows):
        """The boxes of `rows`, the first time and on every redraw. A quality that did not play on the TV (airplay_failed, for the session) is marked and never leads: the same
        one is not offered first again. `rows` itself is not changed: follow_count reads its `later`."""
        failed = state.get('failed') or set()
        pending = getattr(rows, 'pending', None)      # hosted files still being looked for (hosted_shelf.Rows): those boxes say Searching…, not Not found
        unmarked = getattr(rows, 'unmarked', None)    # the debrid service has not answered yet (own_pipeline.Marking): no box is shown as ready before it has
        if failed:
            try:
                import airplay_failed
                rows = airplay_failed.demote(rows, failed, own_pipeline.bucket_of)
            except Exception:
                pass
        cards = stream_quality.model(rows, fit() if callable(fit) else fit, episode=values.get('type') == 'episode', film=values, failed=failed, play=verb == 'play')
        waiting = pending() if pending else ()
        best = stream_quality.best_of(rows, values.get('type') == 'episode', values, verb == 'play') if unmarked else {}
        for card in cards:
            if not card['found'] and card['key'] in waiting:
                card['pending'] = True
            if card['found'] and card['key'] in best and unmarked(best[card['key']]):
                card['tag'] = card['kind'] = card['line'] = ''
        return cards

    def follow_count(sheet, ranked):
        """Rows that p2p_offer counted (Windows, from peers) have their numbers: only a count that was not ready in time still changes the card, and ends the question when it finds
        nobody at all. Every other list: seeders_later."""
        later = getattr(ranked, 'later', None)
        if later is None or getattr(ranked, 'seeders', False):
            seeders_later(sheet, ranked, lambda: cards_of(ranked))
        if later is None:
            return

        def counted(rows):
            if state.get('closed') or getattr(sheet, 'state', {}).get('tapped'):
                return
            if rows or (getattr(rows, 'pending', None) and rows.pending()):      # hosted: the one box there was is no file, the sources still look
                sheet.refresh(cards_of(rows))
            else:
                sheet.nobody()
        later(counted)

    def seeders_later(sheet, ranked, cards_fn):
        """The boxes of sources the service must fetch show their live seeders (owner mockup 2026-12-08). The counts come from the page's own scan when it has finished; else they are
        asked now in the background and the card is redrawn when they arrive (a few seconds at most). A box the trackers know nothing about is asked of the DHT, which names real peers
        ("12 peers"; owner iPhone 16 log fb1bd16c: the trackers answered nobody and the card said "0 seeders"). Never blocks the card; any trouble: no lines."""
        import threading
        if not getattr(sheet, 'refresh', None):
            return
        pending = [i for i in ranked if i.get('cache') != own_pipeline.CACHED and i.get('torrent_hash') and not i.get('live')]
        shown = {}
        for item in ranked:
            if item.get('cache') != own_pipeline.CACHED and item.get('torrent_hash'):
                shown.setdefault(own_pipeline.bucket_of(item.get('quality')), item)       # the box's own source: the best of its quality, as stream_quality.model picks it
        if not pending and not shown:
            return

        def work():
            try:
                changed = False
                if pending:
                    scan = seeds or __import__('swarm_scan')
                    if not scan.known(pending):
                        scan.scan(pending)
                        scan.known(pending)
                    changed = any(i.get('live') for i in pending)
                need = [i for i in shown.values() if not (i.get('live') and int(i['live'][0]) > 0) and not i.get('dht')]
                if need and not state.get('closed'):
                    look = dht or __import__('dht_peers').look
                    found = look([str(i['torrent_hash']).lower() for i in need])
                    for i in need:
                        n = int(found.get(str(i['torrent_hash']).lower(), 0) or 0)
                        if n:
                            i['dht'] = n
                            changed = True
                    own_pipeline.line(log, 'seeders: %d boxes had no tracker count, the DHT named people for %d' % (len(need), sum(1 for i in need if i.get('dht'))))
                if changed and not state.get('closed'):
                    sheet.refresh(cards_fn())
            except Exception as error:
                own_pipeline.line(log, 'seeders: not shown (%s)' % type(error).__name__)
        threading.Thread(target=work, daemon=True).start()

    def closer():
        state['closed'] = True
        if state['sheet'] is not None:
            state['sheet'].close()
            try:
                import busy_hold
                import xbmcgui
                busy_hold.sheet_free(xbmcgui.Window(10000))
            except Exception:
                pass
    state['begin'] = begin
    return choose, closer, state


def announce(values, result, how):
    """After a start: remember a tapped quality for the season and say which quality plays (short banner)."""
    import stream_quality
    try:   # which quality is on the screen: a failed send to a TV then knows which version it was (airplay_failed)
        import airplay_failed
        import xbmcgui
        import own_pipeline
        airplay_failed.note_played(xbmcgui.Window(10000), values, own_pipeline.bucket_of(result.quality))   # the bucket ('4k', '1080p'...): what the chooser's boxes are keyed by
    except Exception:
        pass
    try:
        import own_pipeline
        if how.get('how') == 'picked' and result.wanted and result.quality:
            item = (result.item or {}).get('checked') or result.item or {}      # a file in doubt that was tapped all the same is theirs from now on
            stream_quality.remember(profile_dir(), values, result.wanted, file=own_pipeline.file_id(item) if item.get('doubt') else '')      # what the person picked, not what had to play instead
        text = '' if own_pipeline.unknown_quality(result.item or {}) else stream_quality.banner(result.quality, how['instead'], 'picked') if how.get('instead') else stream_quality.banner(result.quality, result.wanted, how.get('how') or 'auto')
        if text:
            tell(text)
    except Exception:
        pass


GUARD = 'kodi_ios.own_play_started'
GUARD_SECONDS = 90
HELD = []       # this script's own mark, while it is up


def free():
    """This play was cancelled and may still be stuck in a network call (let_go.py): the next film must not be ignored for that. One call into Kodi, no more."""
    for window in HELD:
        window.setProperty(GUARD, '')


def hold(deps=None, clock=time.time, values=None):
    """-> (mine, release). A second tap while one play is still being prepared is ignored (build 1057's phone log: tapping again because nothing happened opened two pipelines and two quality cards for
    one title). The mark is a Kodi window property, so it goes with Kodi, and it expires after GUARD_SECONDS. Anything unexpected: not held, so a play is never blocked by this."""
    try:
        import xbmcgui
        window = xbmcgui.Window(10000)
        since = window.getProperty(GUARD)
        now = clock()
        if since and -1 < now - float(since.split()[0]) < GUARD_SECONDS and not since.endswith(' retry') and not (values or {}).get('lost_id'):      # a retry nobody pressed for gives way, and is no second tap itself
            return False, (lambda: None)
        mark = '%.3f%s' % (now, ' retry' if str((values or {}).get('lost_step') or '') in ('1', '2') else '')
        window.setProperty(GUARD, mark)
        HELD[:] = [window]

        def release():
            HELD[:] = []
            if window.getProperty(GUARD) == mark:
                window.setProperty(GUARD, '')
        return True, release
    except Exception:
        return True, (lambda: None)


def main(argv, deps=None):
    """The own-route play (see _main). Only one at a time: a repeat tap is answered "not playable" quietly while the first is still being prepared."""
    deps = dict(deps or {})
    values = params(argv)
    if 'search' in deps or values.get('action') not in ('own_play', 'play'):
        return _main(argv, deps)
    mine, release = hold(deps, values=values)
    if not mine:
        import own_pipeline
        import xbmcgui
        import xbmcplugin
        own_pipeline.line(deps.get('log'), 'play ignored: one is already being prepared')
        handle = int(argv[1]) if len(argv) > 1 else -1
        if handle >= 0:
            xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem())
        return None
    try:
        import tv_busy
        busy = tv_busy.blocks(values.get('title'))      # Windows: a film is on the TV; the card says so and nothing starts here
    except Exception:
        busy = False
    if busy:
        import xbmcgui
        import xbmcplugin
        release()
        handle = int(argv[1]) if len(argv) > 1 else -1
        if handle >= 0:
            xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem())
        return None
    try:
        import flow_trace
        flow_trace.begin('open', action=values.get('action'), type=values.get('type'), tmdb=values.get('tmdb'), season=values.get('season') or '-', episode=values.get('episode') or '-')
    except Exception:
        pass
    result, circle = None, ''
    try:
        import busy_hold
        import xbmcgui
        circle = xbmcgui.Window(10000).getProperty(busy_hold.KEY)
    except Exception:
        pass
    try:
        result = _main(argv, deps)
        return result
    finally:
        try:
            import flow_trace
            flow_trace.mark('open', 'own_play finished')
        except Exception:
            pass
        try:
            import open_trace
            import xbmcgui
            open_trace.rows_may_load(xbmcgui.Window(10000))
        except Exception:
            pass
        release()
        try:   # the loading circle held since the Stream pick (ios_watch_dialog) is let go, and closed when nothing plays
            import busy_hold
            import xbmc
            import xbmcgui
            if getattr(result, 'kind', None) != 'play':
                home = xbmcgui.Window(10000)
                busy_hold.lower(home, circle, lambda name: busy_hold.close_circle(xbmc, home, name))
        except Exception:
            pass
        try:
            import busy_hold
            import xbmcgui
            busy_hold.release(xbmcgui.Window(10000))
        except Exception:
            pass


# ISSUE-650: ON (owner, 2026-12-06: "why doesn't our route use it, don't skip it"). Any failure hands Kodi the raw link as before. The first phone log should show `own: hand-over: cache` and `route=cache`.
# Measurements behind the caution: Measured on the host with a local server at 0.7 MB/s per connection: one connection needs 18.3 s for the
# first 12 MB, the cache 5.4 s with 6 connections but 12.6 s with the 2 serial connections debrid.it gets (remote_media.SERIAL_FAMILIES, build 653), and build 1069's own opens
# read the link in 1.9-2.4 s, so there is little to win and the address Kodi would open is guessed as Matroska when the link has no ending.
CACHE_ROUTE = True


def cached(url, log=None, route=None):
    """ISSUE-649: the address Kodi opens for a debrid link. Kodi reading one over a single connection took 20-29 s to start (ISSUE-300); the service's stream cache
    reads the start with several connections at once (rig: 29 s -> 7.3 s). The raw link was handed over since Umbrella left; this asks the cache again, as Continue does,
    and anything that goes wrong gives the link back untouched. `route(url, home, bare=True)` is for tests."""
    import own_pipeline
    if route is None and not CACHE_ROUTE:
        return url
    if route is None and _os_name.name == 'nt':
        # Windows only (item H, PC log 2026-12-14: "hand-over: direct in 0.6 s (file .none, cache service up, route says nothing)" on both opens): the cache never took a link on the PC,
        # so asking cost 0.6 to 0.7 s of every stream open for nothing. Kodi gets the raw link at once.
        own_pipeline.line(log, 'hand-over: direct (Windows, no cache route)')
        return url
    began = time.monotonic()
    try:
        if route is None:
            import remote_media
            import xbmcgui
            route = remote_media.for_kodi
            home = xbmcgui.Window(10000)
        else:
            home = None
        local = route(url, home, bare=True)
    except Exception as error:
        own_pipeline.line(log, 'hand-over: direct (%s)' % type(error).__name__)
        return url
    why = ''
    if local == url:        # the open record says nothing about why the cache was not used: name the file type and whether the cache service answers
        try:
            import os
            import urllib.parse
            import xbmcgui
            ext = os.path.splitext(urllib.parse.urlsplit(url.partition('|')[0]).path.lower())[1].lstrip('.')[:6] or 'none'
            home = xbmcgui.Window(10000)
            why = ' (file .%s, cache service %s, route says %s)' % (ext, 'up' if home.getProperty('KodiIOS.RemoteMedia') else 'not running', home.getProperty('KodiIOS.OpenRoute') or 'nothing')
        except Exception:
            why = ''
    own_pipeline.line(log, 'hand-over: %s in %.1f s%s' % ('cache' if local != url else 'direct', time.monotonic() - began, why))
    return local


HOSTED_TRIES = 4      # looks at the files of one play, the one after a short pause included
SHORT_PAUSE = 10      # seconds a server may ask for that are waited out once (nothing is asked meanwhile); longer: the next file


def open_hosted(result, log=None, route=None, cancel=lambda: False, length=None):
    """Phones: the hosted file Kodi can open now -> its address, or None when none opens. The next file is only taken when this one does not answer; a server that asked for a pause is left
    alone, so its other files are passed over too. Windows hands the checked address to Kodi at once, as before."""
    import own_pipeline
    item = result.item if isinstance(result.item, dict) else {}
    give, url, limited, waited = item.pop('next_file', None), result.url, [], False
    known = item.pop('known', None)
    if route is None and (_os_name.name == 'nt' or not CACHE_ROUTE):
        import film_index
        local = film_index.begin(item.get('checked')) if (item.get('checked') or {}).get('url') == url.partition('|')[0] else ''
        if local:
            own_pipeline.line(log, 'hand-over: the index at the %s of the file is fetched ahead' % ('end' if item['checked'].get('index_at') else 'front'))
        return local or cached(url, log)
    if route is None:
        import remote_media
        import xbmcgui
        home = xbmcgui.Window(10000)
        route = lambda address: remote_media.for_hosted(address, home)
        length = lambda address: remote_media.film_seconds(address, home)
    for turn in range(HOSTED_TRIES):
        began = time.monotonic()
        try:
            address, why, seconds = route(url)
        except Exception as error:      # noqa: BLE001 - the look failed, not the file
            address, why, seconds = url, 'error ' + type(error).__name__, 0
        if address and address != url and known is not None and length is not None:      # its first bytes are in the cache already
            import hosted_length
            real, expected = length(address), known.seconds()
            off = hosted_length.wrong(real, expected, known.kind)
            own_pipeline.line(log, 'hosted: length %s, expected %s%s' % ('%d min' % (real / 60) if real else 'unknown', '%d min' % (expected / 60) if expected else 'unknown',
                                                                        ': too %s, not this title' % off if off else ''))
            if off:
                address, why, seconds = '', 'another video by its length', 0
        if not address:
            item.setdefault('stopped', []).append((why, seconds))      # what why_not.of_file reads
        if address:
            own_pipeline.line(log, 'hosted hand-over: %s in %.1f s%s' % ('direct' if address == url else 'cache', time.monotonic() - began, ' (%s)' % why if why else ''))
            return address
        own_pipeline.line(log, 'hosted: the file does not open (%s%s)' % (why, ', %d s' % seconds if seconds else ''))
        if why == 'limited' and seconds <= SHORT_PAUSE and not waited and turn + 1 < HOSTED_TRIES:
            waited, end = True, time.monotonic() + seconds + 1
            while time.monotonic() < end and not cancel():
                time.sleep(0.2)
            if cancel():
                return None
            continue
        if why == 'limited':
            limited.append(url.partition('|')[0])
        following = give(limited) if give and turn + 1 < HOSTED_TRIES and not cancel() else None
        if not following:
            return None
        own_pipeline.line(log, 'hosted: trying the next file')
        url = result.url = following['url']
        item.update(quality=following['quality'], size=following['size'], subtitles=following['subtitles'], checked=following.get('checked'))
        result.quality = following['quality']
    return None


LINGER_SECONDS = 20
OPENING_SECONDS = 90      # the longest in all, while Kodi is still opening the film
TICKS = 4      # a film that is not full screen: so many changes of its clock say that it really plays (the jump to where it was left is one of them)


def linger(how, close_sheet, log=None, seconds=LINGER_SECONDS, sleep=None, visible=None, clock=time.time, longest=OPENING_SECONDS):
    """After setResolvedUrl: hold the quality card (Opening…) until the video has a picture, so the page behind never shows. Back on the card stops the start. Always closes the card at the end.
    A film from a slow server needs longer than `seconds` (28 s, laptop, 2026-12-31): the card went, nothing said that it was still opening, and Back only left the list. So it stays up to `longest`
    while Kodi has the film in hand and shows no message.
    The picture is there when Kodi goes to full screen, which it also does under the card. Until 2027 the card went as soon as Kodi knew that the file has a video: a film that goes on where it was
    left jumps there and fills its buffer only then, and the page stood there for 1.3 s (laptop, 2027-01-01), up to 5.5 s on other films. A film that plays without full screen: TICKS."""
    try:
        import xbmc
        ticks, last, known = 0, None, False

        def film_time():
            try:
                text = xbmc.getInfoLabel('Player.Time')
                return text if isinstance(text, str) else None
            except Exception:
                return None
        sleep = sleep or xbmc.sleep
        visible = visible or xbmc.getCondVisibility
        sheet = how.get('sheet')
        if sheet is None:
            return
        began = clock()

        def waits():
            passed = clock() - began
            return passed < seconds or passed < longest and visible('Player.HasMedia') and not visible('Window.IsActive(okdialog)')
        while waits():
            if getattr(sheet, 'cancelled', lambda: False)():
                (how.get('left') or (lambda: None))()
                __import__('p2p_leave').stop(xbmc)      # Kodi may still be opening it
                break
            if visible('Window.IsActive(fullscreenvideo)'):
                break
            known = known or bool(visible('Player.HasVideo'))
            if known and (not visible('Player.HasMedia') or visible('Window.IsActive(okdialog)') or visible('Player.Paused')):
                break       # stopped, given up by Kodi, or on hold because a TV plays it (only a send to a TV pauses a film here): the card does not stand over the page
            if visible('Player.HasVideo + !Player.Caching + !Player.Paused'):
                seen = film_time()
                ticks, last = ticks + (last is not None and seen != last), seen
                if seen is None or ticks >= TICKS:
                    break
            try:      # Kodi raises its loading dialog again when the player opens: it must not cover the sheet
                if xbmc.getCondVisibility('Window.IsVisible(busydialognocancel) | Window.IsVisible(busydialog)'):
                    import busy_hold
                    import xbmcgui
                    for name in busy_hold.NAMES:
                        busy_hold.close_circle(xbmc, xbmcgui.Window(10000), name)
            except Exception:
                pass
            sleep(150)
    except Exception as error:
        own_line = __import__('own_pipeline').line
        own_line(log, 'linger: ended early (%s)' % type(error).__name__)
    finally:
        try:
            close_sheet()
        except Exception:
            pass


TOLD = []      # one entry per person_cancelled(): a Cancel on the P2P card is told at the press, and Kodi may only be answered after a long engine cleanup


def say_why(values, result, how, deps, done, close_sheet, only='', said=(), scans=()):
    """Boards mobile-17 and windows-17: the card says why nothing plays, when that is known for sure -> True when it did (Kodi was answered and the card is closed). only: 'offline' looks at the
    connection alone, 'unknown' says that it did not start. Never raises: the cards that were there before follow then."""
    import own_pipeline
    log = deps.get('log')
    try:
        import p2p_cards
        import why_not
        ops, others = deps.get('last_ops') or p2p_cards.Last(), []
        if only == 'offline':
            key, facts = ('offline' if (deps.get('offline') or why_not.offline)() else ''), {}
        elif only:
            key, facts = only, {}
        else:
            item = result.item if isinstance(result.item, dict) else {}
            facts, others = why_not.of_play(result, said, item.get('stopped'), scans, ops, tried_services(values))
            facts['quality'] = str(how.get('chosen') or '')
            key = why_not.first(facts)
        if not key:
            return False
        own_pipeline.line(log, 'why: %s' % key)
        why_not.say(key, facts, values, None if result.why == 'error' else how.get('sheet'), ops, done, person_cancelled, others)
        close_sheet()
        return True
    except Exception as error:      # noqa: BLE001
        own_pipeline.line(log, 'why card failed:%s' % type(error).__name__)
        return False


def person_cancelled():
    """Tell held_back.py the person ended this start, or a card of ours answers them: it closes Kodi's "Playback failed" box if one follows (Kodi shows it when a start that ended
    with nothing took over 20 s). A failure with no card of ours must not call this: that box is then all the person sees."""
    TOLD.append(1)
    if __import__('let_go').ended()():      # held_back.py knows, it was asked by it; by now the next film may be opening
        return
    try:
        import xbmcgui
        xbmcgui.Window(10000).setProperty('kr.cancelled', '%.3f' % time.time())
    except Exception as error:
        __import__('quiet').note('cancel flag', error)


def _main(argv, deps=None):
    """-> the pipeline Result (None when the URL is not one this handles). `deps`: search, pool, token, resolve, peers, monitor_abort, preparing."""
    import xbmc
    import xbmcgui
    import xbmcplugin
    import own_pipeline
    deps = dict(deps or {})
    handle = int(argv[1]) if len(argv) > 1 else -1
    values = params(argv)
    given_up = __import__('let_go').ended()      # Back: Kodi has its answer, and the next film may be opening
    retry = {}
    try:      # a lost stream's second or third try (stream_recovery.py): what to prefer and what to leave out
        import stream_recovery
        retry = stream_recovery.take_retry(xbmcgui.Window(10000), values)
    except Exception:
        pass
    if retry is None:      # another film was chosen since, or the retry was given up: nothing is searched, shown or said
        own_pipeline.line(deps.get('log'), 'retry: not wanted any more')
        person_cancelled()
        if handle >= 0:
            xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem())
        return None
    by_itself = bool(retry) and stream_recovery.by_itself(values)      # a try nobody pressed for: the same quality or nothing, no question and no card

    def outdated():
        try:
            return bool(retry) and not stream_recovery.wanted(xbmcgui.Window(10000), values)
        except Exception:
            return False

    def left():      # Back or Cancel: a lost stream is not tried again
        try:
            stream_recovery.canceled(xbmcgui.Window(10000), values)
        except Exception:
            pass

    def _trace(name):       # ISSUE-695: the open summary the service logs at the first frame
        try:
            import open_trace
            home = xbmcgui.Window(10000)
            open_trace.begin(home) if name == 'tap' else open_trace.mark(home, name)
        except Exception:
            pass
    _trace('tap')
    try:
        import open_trace
        steps = open_trace.Steps('the search')
    except Exception:
        steps = None
    at = lambda name: steps.at(name) if steps else None
    may_ask = False
    if windows_on(deps) and values.get('action') in ('own_play', 'play'):
        import p2p_ask
        may_ask = p2p_ask.first(values)

    place = {}

    def item_for(url, offset):
        try:
            item = play_item(url, values, offset, place.get('total') or 0)
        except Exception as error:      # tags are a nicety (TMDb Helper, Trakt): never lose a link that was found
            own_pipeline.line(deps.get('log'), 'play item: plain (%s)' % type(error).__name__)
            item = xbmcgui.ListItem(path=url)
        apply_subtitles(item, how.get('subs'), deps.get('log'))
        return item

    result = None
    told = len(TOLD)
    answered = []      # the handle is answered once: the last-resort card answers it (False) before it opens, and a card that then fails must not make the end of the play answer it again

    def done(url=None, offset=0, ready=''):
        if not url and answered:
            own_pipeline.line(deps.get('log'), 'done: the handle was answered already')
            return
        answered.append(1)
        if url and (given_up() or outdated()):      # another film was chosen while this link was looked for
            url = None
            person_cancelled()
        if url:
            _trace('link')
            if _os_name.name == 'nt':      # a film that still plays is closed first: Kodi would wait for its server, up to a minute when that is silent, before it opens this one (p2p_leave)
                __import__('p2p_leave').first(xbmc, own=True)
            import flow_trace
            flow_trace.mark('open', 'link ready, asking the cache for the hand-over')
            url = ready or cached(url, deps.get('log'))
            if getattr(result, 'kind', None) == own_pipeline.PLAY and (deps.get('pool') or (result.item or {}).get('source') == 'hosted'):
                try:      # debrid or a hosted file: the service watches that it does not stop half way
                    import stream_recovery
                    stream_recovery.note_link(xbmcgui.Window(10000), url, values, result.item, result.quality, result.url, retry)
                except Exception:
                    pass
            flow_trace.mark('open', 'hand-over decided', via='cache' if str(url).startswith('http://127.0.0.1') else 'raw link')
            _trace('handover')
        own_pipeline.line(deps.get('log'), 'done: handle=%s resolved=%s' % ('yes' if handle >= 0 else 'no', 'yes' if url else 'no'))   # a log shows whether Kodi ran this route again after a False answer
        flow_trace_end = __import__('flow_trace')
        flow_trace_end.mark('open', 'telling Kodi to open', resolved=bool(url), handle=handle)
        if url and handle < 0:
            __import__('p2p_leave').first(xbmc)
            xbmc.Player().play(url, item_for(url, offset))      # started from a script (the rig, a shortcut): no plugin handle to resolve
        elif handle >= 0:
            if url:
                __import__('p2p_leave').leaving(xbmc)
                xbmcplugin.setResolvedUrl(handle, True, item_for(url, offset))
            else:
                if cancel() or getattr(result, 'kind', None) == own_pipeline.CANCELED or len(TOLD) > told:      # never for a real failure: that box stays
                    person_cancelled()
                xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem())
    # The quality card opens before anything else is looked up (the TMDb details, the sources): the tap on Stream is answered at once.
    close_sheet, how, early_card = (lambda: None), {'how': 'picked', 'sheet': None}, False
    cancel = lambda: False      # until the real one is bound below: the checks at the end of the play may be reached by an early failure
    if 'choose' not in deps and values.get('action') in ('own_play', 'play') and not ({'pool', 'token', 'resolve'} & set(deps)) and peers_only():
        # Owner 2026-12-20 (PC): with no streaming account the sources can only go to the peers route, so the quality card only flashed before the peer card.
        own_pipeline.line(deps.get('log'), 'quality card: not opened (no streaming account on this PC, peers only)')
        deps['choose'] = None       # no quality question: with no service the sources go straight to the peers route (own_pipeline.run)
        early_card = not retry and not no_hosted_asked(values) and not (given_up() or outdated()) and only_hosted()
    elif 'choose' not in deps and values.get('action') in ('own_play', 'play'):
        try:
            deps['choose'], close_sheet, how = make_chooser(values, lambda: deps.get('fit'), None, deps.get('log'))
            how['mark'] = _trace
            how['begin']()
            _trace('card')
        except Exception as error:
            own_pipeline.line(deps.get('log'), 'quality card: not opened early (%s)' % type(error).__name__)
    how['left'] = left

    def free_card():
        """A hosted search with no card yet: it gets one of its own, now."""
        nonlocal close_sheet
        own_sheet = open_own_card(deps, values, how)
        if own_sheet is None:
            return
        first_close, own_close = close_sheet, own_sheet.close
        if deps.get('choose') is None:      # the boxes for hosted files on this card; peers are still not asked about quality
            try:
                choose_, closer_, state_ = make_chooser(values, lambda: deps.get('fit'), None, deps.get('log'))
                if choose_ is not None:
                    state_['sheet'], own_close = own_sheet, closer_
                    how['hosted'] = (choose_, state_)
            except Exception as error:      # noqa: BLE001 - no boxes: the file plays as before
                own_pipeline.line(deps.get('log'), 'quality card: no boxes for hosted files (%s)' % type(error).__name__)

        def close_both():
            first_close()
            try:
                own_close()
            except Exception:      # noqa: BLE001
                pass
        close_sheet = close_both
    if early_card:      # nobody is signed in and P2P is off: hosted files are all there is, so their card opens before the search is made ready (0.3 s later until 2026-12-31)
        load_ahead()
        free_card()
        _trace('card')
    at('card')
    try:
        runtime_thread, runtime_box = start_runtime_lookup(values) if values.get('action') in ('own_play', 'play') else (None, {})
        start_show_lookup(values)
        request = (own_pipeline.request_from_params(values, enrich=deps.get('enrich', tv_details if values.get('type') == 'episode' else None),
                                                    offset=deps.get('offset', season_offset))
                   if values.get('action') in ('own_play', 'play') else None)
    except Exception as error:      # a title the matcher cannot read: the same "cannot be played this way" answer, never a traceback
        own_pipeline.line(deps.get('log'), 'request: failed:%s' % type(error).__name__)
        request = None
    if request is None:
        own_pipeline.line(None, 'play result=unsupported type=%s' % own_pipeline._word(values.get('type')))
        close_sheet()
        tell(t('This title cannot be played this way yet'))
        done()
        return None
    at('request')
    if values.get('type') == 'episode':
        try:
            import stream_quality
            request['hand'] = stream_quality.taken(profile_dir(), values)
            if (request.get('expected') or {}).get('rivals'):
                deps['judge'] = lambda item: bool(own_pipeline.doubts_marked([dict(item)], request)[0].get('doubt'))      # the same look for hosted files
        except Exception:      # noqa: BLE001 - nothing known
            pass
    free_route = False
    real_search = 'search' not in deps
    said, late, scanned = list(deps.get('said') or []), None, None
    try:
        light = real_search and not ({'pool', 'resolve', 'kick', 'count'} & set(deps)) and only_hosted()
        if 'search' not in deps:
            def search(request, cancel=None, timeout=0, on_early=None):
                import independent_sites      # half a second to load: only when it is really asked
                return independent_sites.search_all(request, cancel=cancel, timeout=timeout, on_early=on_early)
            deps['search'] = search
            deps['search'].takes_early = True      # the cache check starts on the first candidates (own_pipeline.EarlyCheck)
            if 'saved' not in deps and not retry and not light:      # a retry looks again: the saved link is the one that stopped
                try:        # the search made when the title's page opened (own_prefetch), or the one still running for it
                    import own_prefetch
                    deps['saved'] = own_prefetch.take(values, own_prefetch.Store(profile_dir()), cancel=lambda stop=xbmc.Monitor().abortRequested: stop() or given_up(), log=deps.get('log'), request=request)
                except Exception as error:
                    own_pipeline.line(deps.get('log'), 'find: saved search not read (%s)' % type(error).__name__)
        at('saved search')
        if 'kick' not in deps and not light:
            deps['kick'] = default_kick(deps)
            deps['probe'] = default_probe(deps)
            deps['scan'] = default_scan(deps)
        if 'count' not in deps and not light:
            deps['count'] = default_count(deps, how, lambda: cancel())
        if 'resolve' not in deps:
            def resolve_once(item, request_, token_, cancel=None, timeout=0):
                import integrated_stream
                try:       # the page's own unlock of this very source, when it is done or nearly done (own_prefetch.wait_link): no second unlock
                    import own_prefetch
                    link = '' if retry else own_prefetch.wait_link(values, own_prefetch.Store(profile_dir()), item, cancel=cancel or (lambda: False))
                    if link:
                        own_pipeline.line(deps.get('log'), 'resolve: used the link the page already unlocked')
                        return link
                except Exception as error:
                    own_pipeline.line(deps.get('log'), 'resolve: saved link not read (%s)' % type(error).__name__)
                try:
                    return integrated_stream.resolve(item, request_, token_, cancel=cancel, timeout=timeout, log=lambda text: own_pipeline.line(deps.get('log'), text))
                except Exception as error:
                    said.append(error)      # what the service answered: why_not reads its code at the end
                    raise
            deps['resolve'] = resolve_once
        at('tools')
        if 'pool' not in deps:
            import debrid_pick
            import debrid_token
            deps['token'] = debrid_token.get()
            deps['pool'] = debrid_pick.services(alldebrid_token=deps['token'])
        full_pool = list(deps.get('pool') or [])
        debrid_on = bool(full_pool)      # a service signed in and switched on: what the free pathway's gates ask, even after the services already tried are left out below
        tried = tried_services(values)
        if tried:
            deps['pool'] = [s for s in full_pool if str(getattr(s, 'name', '')).lower() not in tried]
            own_pipeline.line(deps.get('log'), 'retry: %d service(s) already tried are left out' % (len(full_pool) - len(deps['pool'])))
        aborted = deps.get('cancel') or xbmc.Monitor().abortRequested
        cancel = lambda: bool(aborted() or given_up() or outdated())
        def fit_now():      # the connection's limit and the title's length, for the ranking. Asked for after the search (fast start, Sir 2026-12-30: it used to hold the search back)
            if 'fit' not in deps:
                if runtime_thread is not None:
                    runtime_thread.join(1.5)      # the lookup ran beside the search; a slow TMDb only costs the guess
                last = ''
                if values.get('type') == 'episode':
                    try:
                        import last_release
                        last = last_release.get(profile_dir(), values.get('tmdb'))
                    except Exception:
                        last = ''
                deps['fit'] = connection_fit(request, runtime=runtime_box.get('seconds', 0), last=last)
            return deps['fit']
        _trace('setup')
        at('services')
        slow = steps.line(least=2.0) if steps else ''
        if slow:
            xbmc.log(slow, xbmc.LOGINFO)
        stop = cancel

        def cancel():       # the picture is not wanted any more: Kodi is quitting, or Back / Cancel on the quality sheet while a source is being found
            sheet = how.get('sheet')
            if sheet is not None:
                try:
                    xbmc.sleep(1)       # Kodi hands a tap on the sheet to this thread only inside xbmc.sleep; the waits here use time.sleep, so Cancel did nothing (log 2361bd8d)
                except Exception:
                    pass
                if getattr(result, 'kind', None) != own_pipeline.PLAY:
                    getattr(sheet, 'stay_up', lambda: None)()
            return bool(stop() or (sheet is not None and getattr(sheet, 'cancelled', lambda: False)()))
        result = None
        vpn_stop = []
        asked_not = no_hosted_asked(values)
        if asked_not:
            own_pipeline.line(deps.get('log'), 'hosted: not searched (asked not to)')
        kept = kept_quality(values)
        if kept:
            request = dict(request, prefer=kept)
        if retry:
            request = dict(request, lost=retry, leave_hosts=list(retry.get('hosts') or []))
        try:      # a host that held a film back a moment ago comes last
            import stream_spare
            held = stream_spare.slow(xbmcgui.Window(10000))
            if held:
                request = dict(request, slow_hosts=held)
        except Exception:      # noqa: BLE001
            pass
        early = lost_file(retry, deps, cancel) if by_itself else None
        hosted = None if asked_not or early is not None else start_hosted(deps, request, stop, debrid_on=debrid_on, ready=None if retry else lambda begin: prepared_hosted(values, begin, deps.get('log')))      # free hosted files, only with no streaming service signed in (hosted_sources.py)
        import hosted_providers
        every_off = hosted is None and hosted_providers.all_off()      # all four switched off: the route stays what it was, with no hosted scan
        route_name = ''
        if hosted is not None or asked_not or every_off:      # asked not to search: the route is still the same one, only without the scan (free: nothing found; P2P on: straight to the peers route)
            try:
                import free_http
                route_name = free_http.route(has_debrid=debrid_on)
            except Exception:      # noqa: BLE001
                route_name = 'free'
        free_route = route_name == 'free'      # no streaming service signed in AND P2P off: the free HTTP pathway alone, no torrent search, card or prompt
        ask_first = may_ask and not by_itself and not debrid_on and p2p_follows(route_name) and p2p_ask.asking()      # board p2p-ask-01: nothing torrent before the yes
        if (hosted is not None or ask_first) and how.get('sheet') is None and not cancel():      # a scan really started and nothing is on screen: the card opens now
            free_card()
        elif early_card and hosted is None and not ask_first and how.get('sheet') is not None:      # switched off after all: as if it had never opened
            close_sheet()
            how['sheet'] = None
            how.pop('hosted', None)
        ahead = None
        scanned = hosted      # kept: what it learnt on the way is read at the end
        look = None
        if ask_first:      # the VPN is looked at quietly meanwhile: "P2P is ready" is only said when it is confirmed
            import torrent_gate
            look = p2p_ask.Look(deps.get('vpn_now') or torrent_gate.may_search)
        if route_name == 'hosted_first' and hosted is not None:       # P2P on, nobody signed in: hosted files first, the P2P route follows by itself when there is none
            own_pipeline.line(deps.get('log'), 'hosted first: trying hosted files before the P2P route')
            card_line(how, deps, HOSTED_LINE, cancel)
            if windows_on(deps) and not deps.get('pool') and deps.get('search') and not ask_first:      # the site search begins beside it, behind a VPN look (site_ahead.py)
                try:
                    import site_ahead
                    import torrent_gate
                    ahead = site_ahead.Ahead(request, deps['search'], deps.get('vpn_now') or torrent_gate.may_search, cancel, own_pipeline.SEARCH_SECONDS)      # silent: no card from beside
                except Exception:      # noqa: BLE001 - no thread: the search runs where it always did
                    ahead = None
            early = hosted_play(hosted, own_pipeline.Result(own_pipeline.NONE, why='no_hosted'), deps, hold=hosted_sources_wait(), check=cancel if how.get('sheet') is not None else None,
                                card=hosted_card(values, how, deps, request))
            hosted = None      # played or not found: the scan is finished with either way
            if ahead is not None and ((early is not None and early.kind in (own_pipeline.PLAY, own_pipeline.CANCELED)) or cancel()):
                ahead.stop()      # a hosted file wins, and a cancel ends everything
        try:
            if early is not None and early.kind == own_pipeline.PLAY:
                result = early
            elif early is not None and (early.kind == own_pipeline.CANCELED or cancel()):
                result = own_pipeline.Result(own_pipeline.CANCELED, why='cancel')
            elif debrid_on and not deps.get('pool'):      # every service on was left out (retry value `tried`): nothing to ask, so nothing found (never "nobody is signed in" towards the peers route)
                own_pipeline.line(deps.get('log'), 'retry: every service on was already tried')
                result = own_pipeline.Result(own_pipeline.NONE, why='no_sources')
            elif free_route or (by_itself and not debrid_on):
                own_pipeline.line(deps.get('log'), 'free route: hosted files only, no torrent search')
                result = own_pipeline.Result(own_pipeline.NONE, why='no_hosted')       # what the wait below turns into a file, or leaves as "no source found"
            elif look is not None and not ask_p2p(values, how, deps, look, done, deps.get('log')):
                person_cancelled()
                result = own_pipeline.Result(own_pipeline.CANCELED, why='not_asked_for')
            else:
                if windows_on(deps) and not debrid_on and p2p_follows(route_name):
                    card_line(how, deps, 'Through P2P', cancel)
                search_due = ahead.search if ahead is not None else deps['search']
                if real_search and not debrid_on:      # the torrent search is behind the gate (torrent_gate.py): now that it is due, a closed gate shows the card
                    search_due = gated_search(search_due, vpn_stop, lambda text: own_pipeline.line(deps.get('log'), text))
                result = own_pipeline.run(request, search_due, deps['pool'], deps.get('token', ''), deps['resolve'], cancel=cancel,
                                          log=deps.get('log'), preparing=deps.get('preparing') or Preparing(), fit=fit_now, choose=deps['choose'], saved=deps.get('saved'), keep=deps.get('keep') or keeper(values),
                                          kick=deps.get('kick'), scan=deps.get('scan'), probe=deps.get('probe'), count=deps.get('count'), avoid=tv_failed(values), mark=_trace)
                if vpn_stop:      # nothing was searched: never "no sources found", and nothing further is offered or asked
                    if ahead is not None:
                        ahead.stop()      # a look still going must not begin a search after this
                    person_cancelled()
                    result = own_pipeline.Result(own_pipeline.CANCELED, why='vpn')
        except BaseException:
            if hosted is not None:
                hosted.stop()
            close_sheet()
            raise
        finally:
            if look is not None:
                look.stop()
        fit_now()      # a way that never reached the ranking: the hosted card below ranks with it too
        if debrid_on and hosted is None and result is not None and debrid_ended(result) and not cancel():
            late = start_late(deps, request, values, full_pool, stop)      # debrid has really ended with nothing: only now are the hosted files asked (about 30 s at most)
            if late is not None:
                card_line(how, deps, HOSTED_LINE, cancel)
                result = hosted_play(late, result, deps, hold=late_wait(), check=cancel if how.get('sheet') is not None else None,
                                     card=hosted_card(values, how, deps, request))
        if hosted is not None and result is not None and result.kind in (own_pipeline.NO_SERVICE, own_pipeline.NONE, own_pipeline.FAILED):
            card_line(how, deps, HOSTED_LINE, cancel)
        result = hosted_play(hosted, result, deps, hold=(hosted_sources_wait() if free_route else None), check=cancel if how.get('sheet') is not None else None,
                             card=hosted_card(values, how, deps, request) if hosted is not None else None)      # a verified hosted file plays like any other source; otherwise the answer is unchanged
        if result.kind == own_pipeline.PLAY and isinstance(result.item, dict) and result.item.get('source') == 'hosted' and cancel():
            own_pipeline.line(deps.get('log'), 'canceled: the hosted file is not played')      # a cancel that came in as the scan finished: nothing starts after it
            result = own_pipeline.Result(own_pipeline.CANCELED, why='cancel')
        if result.kind != own_pipeline.PLAY and cancel():
            own_pipeline.line(deps.get('log'), 'canceled: ending here (no prompt, no other source, no fallback)')
            result = own_pipeline.Result(own_pipeline.CANCELED, why='cancel')      # a cancel ends the play: never a peers offer, a fallback sheet or a notice
        keep_card = how.get('sheet') is not None and result.kind in (own_pipeline.NONE, own_pipeline.FAILED, own_pipeline.NO_SERVICE)
        if result.kind != own_pipeline.PLAY and not keep_card:
            close_sheet()       # a card that has to say "No sources found" stays open until the end below, and on Windows one that goes on to the peers route (Back on it must still cancel); a played one lingers (see below)
    except Exception as error:      # nothing may escape to Kodi: an unanswered handle is a dead spinner or a blank player
        own_pipeline.line(deps.get('log'), 'play result=failed why=error:%s' % type(error).__name__)
        close_sheet()
        result = own_pipeline.Result(own_pipeline.FAILED, why='error')
    ready = ''
    if result.kind == own_pipeline.PLAY and isinstance(result.item, dict) and result.item.get('source') == 'hosted':
        card_line(how, deps, 'Opening…', cancel)
        try:
            ready = (deps.get('open_hosted') or open_hosted)(result, deps.get('log'), cancel=cancel)
        except Exception as error:      # noqa: BLE001 - as before this look existed
            own_pipeline.line(deps.get('log'), 'hosted hand-over failed:%s' % type(error).__name__)
            ready = result.url
        if cancel():
            result = own_pipeline.Result(own_pipeline.CANCELED, why='cancel')
        elif not ready:
            result = own_pipeline.Result(own_pipeline.FAILED, item=result.item, why='hosted')      # said on the card at once ("None of the sources would start"), never handed to a player that then waits half a minute
    if by_itself and result.kind == own_pipeline.PLAY and own_pipeline.bucket_of(result.quality) != str(values.get('wait_for')):
        result = own_pipeline.Result(own_pipeline.FAILED, why='quality')      # never another quality without asking
    if result.kind != own_pipeline.PLAY and cancel():
        left()
    elif by_itself and result.kind != own_pipeline.PLAY:      # stream_recovery goes on: the next file, or its one card
        own_pipeline.line(deps.get('log'), 'retry: nothing in this quality')
        close_sheet()
        person_cancelled()
        done()
        stream_recovery.failed(xbmcgui.Window(10000), values)
        return result
    if result.kind == own_pipeline.PLAY:
        how['subs'] = (result.item or {}).get('subtitles') or [] if isinstance(result.item, dict) else []      # a hosted file's own subtitle files (archive_sources.py)
        announce(values, result, how)
        if values.get('type') == 'episode' and result.item:
            try:      # the release group that plays now is preferred for the next episode of this show (last_release)
                import last_release
                last_release.put(profile_dir(), values.get('tmdb'), result.item.get('name'))
            except Exception:
                pass
        try:      # for the start line (open_trace): which way and which quality, never what
            item = result.item if isinstance(result.item, dict) else {}
            import release_kind
            name, names = '%s %s' % (item.get('name') or '', item.get('file_name') or ''), [values.get('title')]
            own_pipeline.line(deps.get('log'), 'release: %s' % release_kind.kind(name, names))      # what kind of file, never what it is called
            if release_kind.stereo(item, names):
                release_kind.one_picture(xbmc)
            way = 'hosted' if item.get('source') == 'hosted' else 'debrid' if deps.get('pool') else 'other'
            xbmcgui.Window(10000).setProperty('KodiIOS.OpenKind', '%s %s' % (way, own_pipeline.bucket_of(item.get('quality')) or '?'))
        except Exception:
            pass
        done(result.url, remember(values, deps.get('log'), place=place), ready)
        (deps.get('linger') or linger)(how, close_sheet, deps.get('log'))      # the card keeps saying Opening… until the picture is up (owner, build 1098: it jumped back to the show page)
        return result
    say_it = values.get('action') in ('own_play', 'play') and result.kind != own_pipeline.CANCELED and not cancel()      # boards mobile-17 and windows-17
    peers_next = windows_on(deps) and result.kind == own_pipeline.NO_SERVICE and not deps.get('pool')      # a PC goes on to P2P with these sources: only "no internet" stops it
    if say_it and (real_search or 'offline' in deps) and say_why(values, result, how, deps, done, close_sheet, only='offline'):
        return result
    if result.kind == own_pipeline.NONE and not cancel() and (getattr(scanned, 'vpn_refused', False) or values.get('vpn_off')):
        try:      # board popups-08: a free source refused the VPN and nothing else turned up; after its Try again, nothing is the approved No sources found card
            import hosted_vpn
            import p2p_cards
            if getattr(scanned, 'vpn_refused', False):
                done()
                person_cancelled()      # our card is the answer: Kodi's own box is closed
                on_pc = windows_on(deps)
                if on_pc:
                    close_sheet()      # the PC's VPN card is a window of its own; a phone says it on the quality card
                hosted_vpn.show(values, deps.get('vpn_card_ops') or hosted_vpn.Ops(lambda text: own_pipeline.line(deps.get('log'), text), sheet=None if on_pc else how.get('sheet'), phone=not on_pc))
                close_sheet()
                return result
            if p2p_cards.nothing_found(values, how.get('sheet'), done, deps.get('last_ops') or p2p_cards.Last(), person_cancelled):
                close_sheet()
                return result
        except Exception as error:      # noqa: BLE001 - the usual answer then
            own_pipeline.line(deps.get('log'), 'vpn card failed:%s' % type(error).__name__)
    if say_it and not peers_next and say_why(values, result, how, deps, done, close_sheet, said=said, scans=[s for s in (scanned, late) if s is not None]):
        return result
    if result.kind != own_pipeline.CANCELED and result.why != 'hosted' and not cancel():      # (a hosted file that was found but does not open is no "nothing found")
        # board settings-19 (phones: mobile-02): debrid and the hosted files ended with nothing: the card says what can be done next, the app never turns to P2P by itself. Never after a cancel
        try:
            import p2p_cards
            if p2p_cards.last_resort(values, result, sheet=how.get('sheet'), done=done, ops=deps.get('last_ops'), debrid_only=False, shown=person_cancelled):
                close_sheet()
                return result
        except Exception as error:
            own_pipeline.line(deps.get('log'), 'last resort card failed:%s' % type(error).__name__)
    if result.kind not in (own_pipeline.PLAY, own_pipeline.CANCELED) and cancel():
        own_pipeline.line(deps.get('log'), 'canceled: ending here (nothing is offered or asked after a cancel)')      # also a cancel that came in during the last-resort check: no peers offer, no card, no fallback
        result = own_pipeline.Result(own_pipeline.CANCELED, why='cancel')
    if result.kind == own_pipeline.NO_SERVICE:
        try:
            import cache_tune
            import vpn_hint
            state = vpn_hint.current(cache_tune.local_address, cache_tune.interfaces)['state']
        except Exception:
            state = 'unknown'
        no_service_notice(getattr(result, 'why', ''), state, bool(deps.get('token')), windows=windows_on(deps))
        if not windows_on(deps) and deps.get('peers') is None:      # a phone has no peers route (none is ever handed in there): the card (or the usual sheet) says there is nothing
            sheet = how.get('sheet')
            if sheet is not None:
                try:
                    if not getattr(sheet, 'cancelled', lambda: False)():
                        sheet.end('none')
                        sheet.wait_closed()
                        person_cancelled()      # our card said it
                finally:
                    close_sheet()
            else:
                close_sheet()
            done()
            return result
        peers = deps.get('peers')
        if peers is None:
            import provider_fallback_hooks
            peers = provider_fallback_hooks.direct
        own_pipeline.line(deps.get('log'), 'peers: offered (behind the torrent prompt)')
        closed_by_us = []

        def close_card():      # the P2P side calls this when its own card or a question window is up; closing the card ourselves is never a cancel (only Back / Cancel on it are)
            if not closed_by_us:
                closed_by_us.append(1)
                close_sheet()
        try:
            answer = peers({'candidate': result.item, 'candidates': list(getattr(result, 'candidates', None) or [result.item]), 'request': request, 'close_card': close_card}, request, cancel)
        finally:
            close_card()      # every exit
        done()
        if answer == 'another':      # every swarm failed and the person chose Try another stream on the card (ISSUE-699): the usual choose-how-to-watch sheet opens for this title
            opened = (deps.get('fallback') or fallback)(values)
            own_pipeline.line(deps.get('log'), 'fallback: choose-source sheet %s' % ('opened' if opened is not False else 'not opened (no TMDb id)'))
        return result
    if say_it and result.kind == own_pipeline.FAILED and say_why(values, result, how, deps, done, close_sheet, only='unknown'):
        return result
    sheet = how.get('sheet')
    if sheet is not None and result.kind in (own_pipeline.NONE, own_pipeline.FAILED):
        # The card is open: it says what happened and stays until Close (build 1062's phone log: after "no sources" the app hopped back to the Stream/Download question, which led here again).
        own_pipeline.line(deps.get('log'), 'card: %s' % ('no sources' if result.kind == own_pipeline.NONE else 'none would start'))
        try:
            if not getattr(sheet, 'cancelled', lambda: False)():
                sheet.end('none' if result.kind == own_pipeline.NONE else 'failed')
                sheet.wait_closed()
                person_cancelled()      # our card said it
        finally:
            close_sheet()
        done()
        return result
    close_sheet()
    tell({own_pipeline.NONE: t('Nobody is sharing this title right now') if result.why == 'no_peers' else t('No source found for this title'),
          own_pipeline.FAILED: t('None of the sources would start')}.get(result.kind, ''))
    done()
    if result.kind in (own_pipeline.NONE, own_pipeline.FAILED) and not free_route:      # the free route never opens the source sheet: that one searches torrents
        # Never a dead end: the usual "choose how to watch" sheet opens for this title (the same link Choose source uses).
        opened = (deps.get('fallback') or fallback)(values)
        own_pipeline.line(deps.get('log'), 'fallback: choose-source sheet %s' % ('opened' if opened is not False else 'not opened (no TMDb id)'))
    return result
