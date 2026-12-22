"""Kodi side of the own movie pipeline: read the plugin URL, run own_pipeline, hand the link to Kodi, so TMDb Helper, Trakt and Continue Watching see a normal play.
Words shown to the person never name a source. `deps` lets the desktop rig replace the network pieces (search, services, resolver, peer stream) and nothing else."""
from file_lock import replace as atomic_replace
import os as _os_name
import time
import urllib.parse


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


def no_service_text(why, vpn, has_key):
    """The notification when no streaming service can play the title and peers are offered. Owner log 3666521a: "a VPN is needed" showed with a VPN on, because the text ignored the VPN check
    the torrent prompt uses (ISSUE-698). `vpn` is vpn_hint's state: tunnel, direct or unknown."""
    if why == 'vpn_blocked':      # AllDebrid NO_SERVER on every try (own_pipeline.refusal): the VPN, not the account or the title
        return 'AllDebrid blocks this VPN. Allow it at alldebrid.com/vpn, or turn the VPN off to stream through AllDebrid.'
    head = ('Your streaming service is still fetching this' if why == 'slow_fetch' else
            'Your streaming service said no' if why == 'service_refused' else
            ('No streaming service is signed in' if not has_key else 'No streaming service could play this'))
    if vpn == 'tunnel':
        return head + '. Trying peers'
    if vpn == 'direct':
        return head + '. A VPN is needed to stream from peers'
    return head + '. Use a VPN to stream from peers'


def no_service_notice(why, vpn, has_key, windows=None, say=None):
    """The "no streaming service ... peers" notification. Windows (owner, 2026-12-19): not shown, the peer card and the VPN card that follow say what is happening (the toast was a plain Kodi
    banner over the tab bar, cut off, and its VPN advice read the phone's hint, which cannot tell on a PC). The one about AllDebrid blocking the VPN is different advice and stays."""
    on_pc = (_os_name.name == 'nt') if windows is None else windows
    if on_pc and why != 'vpn_blocked':
        return False
    (say or tell)(no_service_text(why, vpn, has_key))
    return True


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


def tell(text):
    if not text:
        return
    try:
        import xbmcgui
        xbmcgui.Dialog().notification('Kodi', text, xbmcgui.NOTIFICATION_INFO, 6000)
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

    def read(location):
        source = xbmcvfs.File(location)
        try:
            return source.read()
        finally:
            source.close()

    def write(location, text):
        folder = location.rsplit('/', 1)[0] + '/'
        if not xbmcvfs.exists(folder):      # xbmcvfs.File(..., 'w') does not make the folder: on a profile that never ran the watch add-on the entry was lost without a sound
            xbmcvfs.mkdirs(folder)
        target = xbmcvfs.File(location, 'w')
        try:
            target.write(text)
        finally:
            target.close()
    return module, read, write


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
        had = ('show:' if episode else 'film:') + tmdb in cache
        if get is None:
            def get(url):
                import urllib.request
                return urllib.request.urlopen(url, timeout=ART_SECONDS).read().decode('utf-8')
        found = (drivelibrary.show_details if episode else drivelibrary.movie_details)(tmdb, key, cache, get, cached_only) or {}
        if found and not had:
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


def remember(values, log=None):
    """Continue Watching entry for this title, with `own` as its player (so Continue and Next Episode come back here). -> saved resume seconds. Best effort: a failure is one log line."""
    import own_pipeline
    from types import SimpleNamespace
    try:
        module, read, write = _continue()
        episode = values.get('type') == 'episode'
        info = {'title': values.get('title') or '', 'year': values.get('year') or ''}
        if episode:
            info['tvshowtitle'] = values.get('title') or ''
        art = art_for(values)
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
    import json
    import urllib.request
    import drivelibrary
    import source_match
    key = source_match.tmdb_key()
    if not key or not exp.get('tmdb'):
        return None
    counts = drivelibrary.season_counts(str(exp['tmdb']), key, {}, lambda url: urllib.request.urlopen(url, timeout=8).read())
    return drivelibrary.absolute_offset(counts, exp.get('season'))


def play_item(url, values, offset=0):
    import xbmcgui
    item = xbmcgui.ListItem(path=url)
    if str(url).startswith('http://127.0.0.1'):
        try:        # our own cache/engine: Kodi must not send it a HEAD "what type are you" first, which waits as long as the engine is busy
            item.setContentLookup(False)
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
        item.setProperty('StartOffset', str(offset))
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
                self.box = xbmcgui.DialogProgressBG()
                self.box.create('Preparing', 'Getting this ready')
            elif not on and self.box is not None:
                self.box.close()
                self.box = None
        except Exception:
            self.box = None


def start_runtime_lookup(values):
    """-> (thread, box). Windows (owner-approved recommendation work, 2026-12-14): the film's or the episode's real length from TMDb, read beside the search (cached a week), so the
    bitrate test in the ranking no longer guesses 45 or 110 minutes. box['seconds'] is set when it was found. Other systems: nothing started, the ranking keeps its guess."""
    box = {}
    if _os_name.name != 'nt' or not values.get('tmdb'):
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
    if last and _os_name.name == 'nt':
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
    def keep(rows):
        import own_prefetch
        key = own_prefetch.key_of(values)
        if key and rows:
            store = own_prefetch.Store(profile_dir())
            store.merge(key, state='done', time=store.clock(), found=rows)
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
                return urllib.request.urlopen(address, timeout=POSTER_SECONDS).read()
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


def peers_only(profile=None, signed_in=None):
    """Windows: True when no streaming account (AllDebrid, TorBox) is signed in, so a stream can only come from peers and the quality card is not opened."""
    import os
    if os.name != 'nt':
        return False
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
    earlier = '' if auto else stream_quality.recall(profile, values) if keep and stream_quality.keep_on(visible) else ''      # keep=False: a whole season's download always asks (build 1081: a streamed episode's quality silently queued all ten)

    def opening():
        """The quality is settled (tapped, auto-picked or kept): the quality sheet stays on screen, its chosen row turning and saying Opening, until the picture (owner, 2026-12-14). Nothing may
        cover it: the get-it copy goes and the loading dialog is told to draw nothing and is closed (busy_hold.sheet_holds)."""
        try:
            import busy_hold
            import xbmc
            import xbmcgui
            if state['sheet'] is not None:
                busy_hold.sheet_holds(xbmcgui.Window(10000), lambda name: xbmc.executebuiltin('Dialog.Close(%s,true)' % name))
        except Exception as error:
            own_pipeline.line(log, 'opening state: not shown (%s)' % type(error).__name__)

    def begin():
        """Open the card now, greyed and saying Searching…, before anything is found: the tap on Stream is answered at once (build 1057 left the page alone for ~8 s). The title's
        picture comes from the cache now, or from a thread that may wait for the network and fills it in."""
        if state['sheet'] is not None:      # also for Best match and a kept quality: the sheet is the one screen from Stream to the picture (owner, 2026-12-14)
            return
        import threading
        state['how'] = 'auto' if auto else 'kept' if earlier else 'picked'
        art, meta = page_art(values, cached_only=True)
        sheet = (sheet_factory or stream_quality.Sheet)([], str(values.get('title') or ''), stream_quality.sub_line(values), art, meta=meta, **extra)
        sheet.open()
        state['sheet'] = sheet      # only a card that really opened counts as open

        def fetch():
            try:
                found, line = page_art(values)
                if found.get('poster') and getattr(sheet, 'set_art', None):
                    sheet.set_art(found, line)
            except Exception:
                pass
        threading.Thread(target=fetch, daemon=True).start()

    def choose(ranked):
        cards = stream_quality.model(ranked, fit() if callable(fit) else fit)
        if auto:       # board 1: the same card opens at once and says it is picking; Best match plays (no tap needed) and the best fit's box shows the spinner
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
            return None
        if earlier:
            state['how'] = 'kept'
            own_pipeline.line(log, 'quality kept for the season')
            kept = earlier if any(c['key'] == earlier and c['found'] for c in cards) else None
            sheet = state['sheet']
            if sheet is not None:       # the card is open (begin): the kept quality's box, or Best match when it was not found, turns and says Opening
                art, meta = page_art(values, cached_only=True)
                sheet.fill(cards, art, meta)
                key = kept or next((c['key'] for c in cards if c.get('top') and c['found']), '')
                if key and getattr(sheet, 'pick', None):
                    sheet.pick(key)
            opening()
            return kept
        state['how'] = 'picked'
        sheet = state['sheet']
        if sheet is not None:       # opened early: the real boxes replace the greyed ones
            art, meta = page_art(values, cached_only=True)
            sheet.fill(cards, art, meta)
            seeders_later(sheet, ranked, lambda: stream_quality.model(ranked, fit() if callable(fit) else fit))
            answer = sheet.wait()
        else:
            art, meta = page_art(values)
            sheet = (sheet_factory or stream_quality.Sheet)(cards, str(values.get('title') or ''), stream_quality.sub_line(values), art, meta=meta, **extra)
            state['sheet'] = sheet
            seeders_later(sheet, ranked, lambda: stream_quality.model(ranked, fit() if callable(fit) else fit))
            answer = sheet.ask()
        own_pipeline.line(log, 'quality sheet answer=%s' % (answer or 'cancel'))
        if answer:
            opening()
        return answer if answer else own_pipeline.CANCEL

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
    try:
        if how.get('how') == 'picked' and result.wanted and result.quality:
            stream_quality.remember(profile_dir(), values, result.quality)
        text = stream_quality.banner(result.quality, result.wanted, how.get('how') or 'auto')
        if text:
            tell(text)
    except Exception:
        pass


GUARD = 'kodi_ios.own_play_started'
GUARD_SECONDS = 90


def hold(deps=None, clock=time.time):
    """-> (mine, release). A second tap while one play is still being prepared is ignored (build 1057's phone log: tapping again because nothing happened opened two pipelines and two quality cards for
    one title). The mark is a Kodi window property, so it goes with Kodi, and it expires after GUARD_SECONDS. Anything unexpected: not held, so a play is never blocked by this."""
    try:
        import xbmcgui
        window = xbmcgui.Window(10000)
        since = window.getProperty(GUARD)
        now = clock()
        if since and 0 <= now - float(since) < GUARD_SECONDS:
            return False, (lambda: None)
        window.setProperty(GUARD, '%.3f' % now)
        return True, (lambda: window.setProperty(GUARD, ''))
    except Exception:
        return True, (lambda: None)


def main(argv, deps=None):
    """The own-route play (see _main). Only one at a time: a repeat tap is answered "not playable" quietly while the first is still being prepared."""
    deps = dict(deps or {})
    values = params(argv)
    if 'search' in deps or values.get('action') not in ('own_play', 'play'):
        return _main(argv, deps)
    mine, release = hold(deps)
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
        import flow_trace
        flow_trace.begin('open', action=values.get('action'), type=values.get('type'), tmdb=values.get('tmdb'), season=values.get('season') or '-', episode=values.get('episode') or '-')
    except Exception:
        pass
    try:
        return _main(argv, deps)
    finally:
        try:
            import flow_trace
            flow_trace.mark('open', 'own_play finished')
        except Exception:
            pass
        release()
        try:   # the loading circle held since the Stream pick (ios_watch_dialog) is let go: Kodi's own close or the watchdog takes it from here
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


LINGER_SECONDS = 20


def linger(how, close_sheet, log=None, seconds=LINGER_SECONDS, sleep=None, visible=None, clock=time.time):
    """After setResolvedUrl: hold the quality card (Opening…) until the video has a picture, so the page behind never shows. Back on the card stops the start. Always closes the card at the end."""
    try:
        import xbmc
        sleep = sleep or xbmc.sleep
        visible = visible or xbmc.getCondVisibility
        sheet = how.get('sheet')
        if sheet is None:
            return
        end = clock() + seconds
        while clock() < end:
            if getattr(sheet, 'cancelled', lambda: False)():
                xbmc.Player().stop()
                break
            if visible('Player.HasVideo + !Player.Caching + !Player.Paused') or visible('Window.IsActive(fullscreenvideo)'):
                break
            try:      # Kodi raises its loading dialog again when the player opens: it must not cover the sheet
                if xbmc.getCondVisibility('Window.IsVisible(busydialognocancel) | Window.IsVisible(busydialog)'):
                    for name in ('busydialognocancel', 'busydialog'):
                        xbmc.executebuiltin('Dialog.Close(%s,true)' % name)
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


def _main(argv, deps=None):
    """-> the pipeline Result (None when the URL is not one this handles). `deps`: search, pool, token, resolve, peers, monitor_abort, preparing."""
    import xbmc
    import xbmcgui
    import xbmcplugin
    import own_pipeline
    deps = dict(deps or {})
    handle = int(argv[1]) if len(argv) > 1 else -1
    values = params(argv)

    def _trace(name):       # ISSUE-695: the open summary the service logs at the first frame
        try:
            import open_trace
            home = xbmcgui.Window(10000)
            open_trace.begin(home) if name == 'tap' else open_trace.mark(home, name)
        except Exception:
            pass
    _trace('tap')

    def item_for(url, offset):
        try:
            return play_item(url, values, offset)
        except Exception as error:      # tags are a nicety (TMDb Helper, Trakt): never lose a link that was found
            own_pipeline.line(deps.get('log'), 'play item: plain (%s)' % type(error).__name__)
            return xbmcgui.ListItem(path=url)

    def done(url=None, offset=0):
        if url:
            _trace('link')
            import flow_trace
            flow_trace.mark('open', 'link ready, asking the cache for the hand-over')
            url = cached(url, deps.get('log'))
            flow_trace.mark('open', 'hand-over decided', via='cache' if str(url).startswith('http://127.0.0.1') else 'raw link')
            _trace('handover')
        own_pipeline.line(deps.get('log'), 'done: handle=%s resolved=%s' % ('yes' if handle >= 0 else 'no', 'yes' if url else 'no'))   # a log shows whether Kodi ran this route again after a False answer
        flow_trace_end = __import__('flow_trace')
        flow_trace_end.mark('open', 'telling Kodi to open', resolved=bool(url), handle=handle)
        if url and handle < 0:
            xbmc.Player().play(url, item_for(url, offset))      # started from a script (the rig, a shortcut): no plugin handle to resolve
        elif handle >= 0:
            if url:
                xbmcplugin.setResolvedUrl(handle, True, item_for(url, offset))
            else:
                xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem())
    # The quality card opens before anything else is looked up (the TMDb details, the sources): the tap on Stream is answered at once.
    close_sheet, how = (lambda: None), {'how': 'picked', 'sheet': None}
    if 'choose' not in deps and values.get('action') in ('own_play', 'play') and not ({'pool', 'token', 'resolve'} & set(deps)) and peers_only():
        # Owner 2026-12-20 (PC): with no streaming account the sources can only go to the peers route, so the quality card only flashed before the peer card.
        own_pipeline.line(deps.get('log'), 'quality card: not opened (no streaming account on this PC, peers only)')
        deps['choose'] = None       # no quality question: with no service the sources go straight to the peers route (own_pipeline.run)
    elif 'choose' not in deps and values.get('action') in ('own_play', 'play'):
        try:
            deps['choose'], close_sheet, how = make_chooser(values, lambda: deps.get('fit'), None, deps.get('log'))
            how['begin']()
        except Exception as error:
            own_pipeline.line(deps.get('log'), 'quality card: not opened early (%s)' % type(error).__name__)
    try:
        runtime_thread, runtime_box = start_runtime_lookup(values) if values.get('action') in ('own_play', 'play') else (None, {})
        request = (own_pipeline.request_from_params(values, enrich=deps.get('enrich', tv_details if values.get('type') == 'episode' else None),
                                                    offset=deps.get('offset', season_offset))
                   if values.get('action') in ('own_play', 'play') else None)
    except Exception as error:      # a title the matcher cannot read: the same "cannot be played this way" answer, never a traceback
        own_pipeline.line(deps.get('log'), 'request: failed:%s' % type(error).__name__)
        request = None
    if request is None:
        own_pipeline.line(None, 'play result=unsupported type=%s' % own_pipeline._word(values.get('type')))
        close_sheet()
        tell('This title cannot be played this way yet')
        done()
        return None
    try:
        if 'search' not in deps:
            import independent_sites
            deps['search'] = lambda request, cancel=None, timeout=0, on_early=None: independent_sites.search_all(request, cancel=cancel, timeout=timeout, on_early=on_early)
            deps['search'].takes_early = True      # the cache check starts on the first candidates (own_pipeline.EarlyCheck)
            if 'saved' not in deps:
                try:        # the search made when the title's page opened (own_prefetch), or the one still running for it
                    import own_prefetch
                    deps['saved'] = own_prefetch.take(values, own_prefetch.Store(profile_dir()), cancel=xbmc.Monitor().abortRequested, log=deps.get('log'))
                except Exception as error:
                    own_pipeline.line(deps.get('log'), 'find: saved search not read (%s)' % type(error).__name__)
        if 'kick' not in deps:
            deps['kick'] = default_kick(deps)
            deps['probe'] = default_probe(deps)
            deps['scan'] = default_scan(deps)
        if 'resolve' not in deps:
            import integrated_stream

            def resolve_once(item, request_, token_, cancel=None, timeout=0, _base=integrated_stream.resolve):
                try:       # the page's own unlock of this very source, when it is done or nearly done (own_prefetch.wait_link): no second unlock
                    import own_prefetch
                    link = own_prefetch.wait_link(values, own_prefetch.Store(profile_dir()), item, cancel=cancel or (lambda: False))
                    if link:
                        own_pipeline.line(deps.get('log'), 'resolve: used the link the page already unlocked')
                        return link
                except Exception as error:
                    own_pipeline.line(deps.get('log'), 'resolve: saved link not read (%s)' % type(error).__name__)
                return _base(item, request_, token_, cancel=cancel, timeout=timeout, log=lambda text: own_pipeline.line(deps.get('log'), text))
            deps['resolve'] = resolve_once
        if 'pool' not in deps:
            import debrid_pick
            import debrid_token
            deps['token'] = debrid_token.get()
            deps['pool'] = debrid_pick.services(alldebrid_token=deps['token'])
        cancel = deps.get('cancel') or xbmc.Monitor().abortRequested
        if 'fit' not in deps:
            if runtime_thread is not None:
                runtime_thread.join(1.5)      # the lookup ran beside the search; a slow TMDb only costs the guess
            last = ''
            if _os_name.name == 'nt' and values.get('type') == 'episode':
                try:
                    import last_release
                    last = last_release.get(profile_dir(), values.get('tmdb'))
                except Exception:
                    last = ''
            deps['fit'] = connection_fit(request, runtime=runtime_box.get('seconds', 0), last=last)
        stop = cancel

        def cancel():       # the picture is not wanted any more: Kodi is quitting, or Back / Cancel on the quality sheet while a source is being found
            sheet = how.get('sheet')
            if sheet is not None:
                try:
                    xbmc.sleep(1)       # Kodi hands a tap on the sheet to this thread only inside xbmc.sleep; the waits here use time.sleep, so Cancel did nothing (log 2361bd8d)
                except Exception:
                    pass
            return bool(stop() or (sheet is not None and getattr(sheet, 'cancelled', lambda: False)()))
        result = None
        try:
            result = own_pipeline.run(request, deps['search'], deps['pool'], deps.get('token', ''), deps['resolve'], cancel=cancel,
                                      log=deps.get('log'), preparing=deps.get('preparing') or Preparing(), fit=deps['fit'], choose=deps['choose'], saved=deps.get('saved'), keep=deps.get('keep') or keeper(values),
                                      kick=deps.get('kick'), scan=deps.get('scan'), probe=deps.get('probe'))
        except BaseException:
            close_sheet()
            raise
        if result.kind != own_pipeline.PLAY and not (result.kind in (own_pipeline.NONE, own_pipeline.FAILED) and how.get('sheet') is not None):
            close_sheet()       # a card that has to say "No sources found" stays open until the end below; a played one lingers (see below)
    except Exception as error:      # nothing may escape to Kodi: an unanswered handle is a dead spinner or a blank player
        own_pipeline.line(deps.get('log'), 'play result=failed why=error:%s' % type(error).__name__)
        close_sheet()
        result = own_pipeline.Result(own_pipeline.FAILED, why='error')
    if result.kind == own_pipeline.PLAY:
        announce(values, result, how)
        if _os_name.name == 'nt' and values.get('type') == 'episode' and result.item:
            try:      # the release group that plays now is preferred for the next episode of this show (last_release)
                import last_release
                last_release.put(profile_dir(), values.get('tmdb'), result.item.get('name'))
            except Exception:
                pass
        done(result.url, remember(values, deps.get('log')))
        (deps.get('linger') or linger)(how, close_sheet, deps.get('log'))      # the card keeps saying Opening… until the picture is up (owner, build 1098: it jumped back to the show page)
        return result
    if result.kind == own_pipeline.NO_SERVICE:
        try:
            import cache_tune
            import vpn_hint
            state = vpn_hint.current(cache_tune.local_address, cache_tune.interfaces)['state']
        except Exception:
            state = 'unknown'
        no_service_notice(getattr(result, 'why', ''), state, bool(deps.get('token')))
        peers = deps.get('peers')
        if peers is None:
            import provider_fallback_hooks
            peers = provider_fallback_hooks.direct
        own_pipeline.line(deps.get('log'), 'peers: offered (behind the torrent prompt)')
        answer = peers({'candidate': result.item, 'candidates': list(getattr(result, 'candidates', None) or [result.item]), 'request': request}, request, cancel)
        done()
        if answer == 'another':      # every swarm failed and the person chose Try another stream on the card (ISSUE-699): the usual choose-how-to-watch sheet opens for this title
            opened = (deps.get('fallback') or fallback)(values)
            own_pipeline.line(deps.get('log'), 'fallback: choose-source sheet %s' % ('opened' if opened is not False else 'not opened (no TMDb id)'))
        return result
    sheet = how.get('sheet')
    if sheet is not None and result.kind in (own_pipeline.NONE, own_pipeline.FAILED):
        # The card is open: it says what happened and stays until Close (build 1062's phone log: after "no sources" the app hopped back to the Stream/Download question, which led here again).
        own_pipeline.line(deps.get('log'), 'card: %s' % ('no sources' if result.kind == own_pipeline.NONE else 'none would start'))
        try:
            if not getattr(sheet, 'cancelled', lambda: False)():
                sheet.end('none' if result.kind == own_pipeline.NONE else 'failed')
                sheet.wait_closed()
        finally:
            close_sheet()
        done()
        return result
    close_sheet()
    tell({own_pipeline.NONE: 'Nobody is sharing this title right now' if result.why == 'no_peers' else 'No source found for this title',
          own_pipeline.FAILED: 'None of the sources would start'}.get(result.kind, ''))
    done()
    if result.kind in (own_pipeline.NONE, own_pipeline.FAILED):
        # Never a dead end: the usual "choose how to watch" sheet opens for this title (the same link Choose source uses).
        opened = (deps.get('fallback') or fallback)(values)
        own_pipeline.line(deps.get('log'), 'fallback: choose-source sheet %s' % ('opened' if opened is not False else 'not opened (no TMDb id)'))
    return result
