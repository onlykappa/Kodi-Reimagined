"""Library › TV Shows / Movies: the file manager (DEC-043 board A; portrait/IOSLibraryFiles.xml, library_files_page.py).

Fills the page from what is saved on the phone only (the Drive listing the service keeps fresh, the preparation queue,
AllDebrid copies, AI copies, the artwork cache), so it opens at once with no network wait. The model is library_files;
fill() is pure so host tests can check every property the page reads.
"""
import json
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
import library_files as lf  # noqa: E402
import wide_page
from reimagined_words import t

SORTS = (('recent', 'Recent'), ('name', 'Name'), ('size', 'Size'))
POS = lambda n, total: 'only' if total == 1 else 'first' if n == 0 else 'last' if n == total - 1 else 'mid'


def cached(state_dir, slot):
    """A saved Drive listing (drivelibrary.listing's cache), never the network: (entries, driveid)."""
    import drivelibrary
    hit = drivelibrary.load_json(os.path.join(state_dir, 'drive-library.json'), {}).get(slot) or {}
    return hit.get('entries') or [], hit.get('driveid')


def model(profile):
    """Everything board A needs, from saved state."""
    import drivelibrary
    import prepare_downloads
    import debrid_drive
    import upscale_queue
    state_dir = os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap')
    shows, tv_drive = cached(state_dir, 'tv:')
    movies, movie_drive = cached(state_dir, 'movie:')
    episodes = {s['id']: cached(state_dir, 'tv:%s' % s['id'])[0] for s in shows}
    # ISSUE-227: what the owner just asked for (Repair, Try Again, Keep) shows at once, as on Library status; the service
    # applies it at its next pass.
    prep = prepare_downloads.apply_to(prepare_downloads.load(profile), prepare_downloads.pending_requests(profile), time.time())
    debrid, ups = debrid_drive.load(profile), upscale_queue.load(profile)
    art = drivelibrary.load_json(os.path.join(state_dir, 'drive-library-art.json'), {})
    poster = lambda kind, e: (drivelibrary.artwork(kind, e.get('title') or '', e.get('year'), None, art, None, cached_only=True) or {}).get('poster', '')
    # ISSUE-197: what was watched to the end (Continue Watching keeps it: Drive file ids and phone paths).
    try:
        with open(os.path.join(str(profile), 'addon_data', 'plugin.video.kodi.ios.watch', 'continue.json'), encoding='utf-8') as f:
            watched = set((json.load(f) or {}).get('watched') or {})
    except (OSError, ValueError, AttributeError):
        watched = set()
    show_rows = lf.show_rows(shows, episodes, prep, debrid, ups, watched)
    for row, show in zip(show_rows, shows):
        row['art'] = poster('tv', show)
    movie_rows = lf.movie_rows(movies, prep, ups, watched)
    for row, movie in zip(movie_rows, movies):
        row['art'] = poster('movie', movie)
    fanart = {s['id']: (drivelibrary.artwork('tv', s.get('title') or '', s.get('year'), None, art, None, cached_only=True) or {}).get('fanart', '')
              for s in shows}
    tmdb = {s['id']: (drivelibrary.artwork('tv', s.get('title') or '', s.get('year'), None, art, None, cached_only=True) or {}).get('tmdb_id', '')
            for s in shows}
    # DEC-052 / ISSUE-276 (PR #27): which videos exist and what state each is in come from the one Library index, so
    # Library › TV Shows, the show page, Library status and Download problems agree; the saved Drive listing only gives
    # posters, years and TMDb ids (matched by show name). A season still copying appears in its show and grows.
    import library_index
    index = library_index.load(profile)
    if not index.get('videos'):
        try:
            index = library_index.refresh(profile)
        except Exception:
            index = {'videos': []}
    if index.get('videos'):
        import debrid_drive
        meta = {debrid_drive.show_match(s.get('title') or ''): s for s in shows}
        show_rows = library_index.show_rows(index, watched)
        for row in show_rows:
            old = meta.get(row['id']) or {}
            row['year'] = old.get('year') or row['year']
            row['art'] = poster('tv', {'title': old.get('title') or row['title'], 'year': row['year']})
            fanart[row['id']] = fanart.get(old.get('id'), '') if old else ''
            tmdb[row['id']] = row.get('tmdb') or (tmdb.get(old.get('id'), '') if old else '')
        movie_rows = library_index.movie_rows(index, watched)
        for row in movie_rows:
            row['art'] = poster('movie', {'title': row['title'], 'year': row.get('year')})
    return {'shows': show_rows, 'movies': movie_rows, 'storage': lf.storage(show_rows, movie_rows, ups, _room(state_dir)), 'index': index,
            'episodes': episodes, 'prep': prep, 'debrid': debrid, 'upscale': ups, 'fanart': fanart, 'watched': watched,
            'no_drive': _no_drive(profile), 'driveid': tv_drive or movie_drive, 'tmdb': tmdb, 'syncing': syncing(state_dir, (index or {}).get('checked'))}


def _no_drive(profile):
    """True only when the Google Drive add-on certainly holds no account (drivelibrary.no_account: a look at its small store, never the network)."""
    import drivelibrary
    return drivelibrary.no_account(os.path.join(str(profile), 'addon_data', 'plugin.googledrive'))


def _room(state_dir):
    """The saved storage figures of the downloads account (drive_storage.py), or None."""
    try:
        import drive_storage
        held = drive_storage.held(state_dir)
        return held or None
    except Exception:
        return None


def _size(n):
    """lf.size_text, dropping a needless ".0" and counting in TB from 1024 GB (a 5 TB account read "5120 GB")."""
    if int(n or 0) >= 1024 ** 4:
        return ('%.1f' % (n / 1024 ** 4)).rstrip('0').rstrip('.') + ' TB'
    return (lf.size_text(n) or '').replace('.0 ', ' ')


SYNC_MARK = 'drive-syncing.json'
SYNC_MAX = 120


def mark_syncing(state_dir, now=None):
    """drive_target.rescan: the account just changed; the pages wait (a loader) until the new account's scan has finished."""
    try:
        with open(os.path.join(state_dir, SYNC_MARK), 'w', encoding='utf-8') as handle:
            json.dump({'time': time.time() if now is None else now}, handle)
    except OSError:
        pass


def syncing(state_dir, checked, now=None):
    """True while the account was changed less than SYNC_MAX seconds ago and the scan has not finished since (checked: when the last scan ended)."""
    now = time.time() if now is None else now
    try:
        with open(os.path.join(state_dir, SYNC_MARK), encoding='utf-8') as handle:
            began = float((json.load(handle) or {}).get('time') or 0)
    except (OSError, ValueError, TypeError):
        return False
    if now - began > SYNC_MAX or float(checked or 0) >= began:
        try:
            os.remove(os.path.join(state_dir, SYNC_MARK))
        except OSError:
            pass
        return False
    return True


def room_props(store):
    """The storage card's properties when Google gave the account's storage: title, legend, free line, the two bars. Without it only the keys below are blanked."""
    import drive_storage
    out = {'store.quota': '', 'store.low': '', 'store.free': t('Space left is not available right now.'), 'store.pct2': 0}
    limit, used = int(store.get('limit') or 0), int(store.get('used') or 0)
    if limit <= 0:
        return out
    ours = int(store['total'])
    other = max(0, used - ours)
    free = max(0, limit - used)
    name = '' if wide_page.wide() else str(store.get('name') or '')   # the PC page has no room for the account name and does not need it (owner 2026-12-13)
    out.update({'store.quota': '1', 'store.low': '1' if free < drive_storage.LOW else '',
                'store.line': t('%s of %s') % (_size(ours) or '0 MB', _size(limit)),
                'store.legend': t('Kodi %s · Other files %s') % (_size(ours) or '0 MB', _size(other) or '0 MB'),
                'store.free': t('%s free%s') % (_size(free) or '0 MB', ' · ' + name if name and not free < drive_storage.LOW else t(' · switch account in Settings') if free < drive_storage.LOW else ''),
                'store.pct': max(1, int(100 * ours / limit)) if ours else 0, 'store.pct2': min(100, max(int(100 * used / limit), 1 if ours else 0))})
    return out


def fill(data, tab='tv', sort='recent', search='', slots=30, view='list'):
    """{property: value} for the page: title, storage card, sort label, rows (title, sub, art, chips, pos), empty."""
    props = {'tab': tab, 'title': t('TV Shows') if tab == 'tv' else t('Movies'), 'search': search, 'view': view,
             'sort.label': t(dict(SORTS)[sort])}
    store = data['storage']
    ours = store['total']
    props.update(room_props(store))
    if 'limit' in store and store['limit'] > 0:   # "185 MB of 15 GB" (docs/design/drive-storage-mockups.html, approved)
        pass
    else:
        props['store.line'] = t('%s on Google Drive') % (lf.size_text(ours) or '0 MB')
        legend = [t('Shows %s') % (lf.size_text(store['shows']) or '0 MB'), t('Movies %s') % (lf.size_text(store['movies']) or '0 MB')]
        if store['ai']:
            legend.append(t('AI copies %s') % lf.size_text(store['ai']))
        props['store.legend'] = ' · '.join(legend)
        props['store.pct'] = int(100 * store['shows'] / store['total']) if store['total'] else 0
        if data.get('no_drive') and not ours:      # "0 MB on Google Drive" to somebody without Drive (HOME PC, 2026-12-31)
            props.update({'store.line': t('Google Drive'), 'store.legend': '', 'store.free': t('Not signed in')})
    if tab == 'tv':
        rows = lf.sort_shows(lf.search(data['shows'], search), sort)
    else:
        rows = lf.search(data['movies'], search)
        rows = sorted(rows, key=lambda r: -r['size']) if sort == 'size' else sorted(rows, key=lambda r: str(r['title']).casefold()) if sort == 'name' else rows
    rows = rows[:slots]
    for n in range(slots):
        for key in ('title', 'sub', 'art', 'pos') + tuple('chip%d' % c for c in range(3)) + tuple('chip%dc' % c for c in range(3)):
            props['row.%d.%s' % (n, key)] = ''
        for key in ('title', 'sub', 'art', 'badge', 'badgec'):
            props['mov.%d.%s' % (n, key)] = ''
    if view == 'grid':
        # L7 (board E): posters in a three-column grid, the size under each title; the badge only says the state.
        # Owner (build 356): TV Shows too: the episode count and size under the show, its first chip as the badge.
        for n, r in enumerate(rows):
            k = 'mov.%d.' % n
            props[k + 'title'], props[k + 'art'] = r['title'], r.get('art', '')
            if tab == 'tv':
                props[k + 'sub'] = ' · '.join(x for x in (t('%d ep') % r['episodes'], lf.size_text(r['size'])) if x)
                first = (r.get('chips') or [('', '')])[0]
                props[k + 'badge'], props[k + 'badgec'] = first[0], first[1] if first[0] else ''
                continue
            props[k + 'sub'] = ' · '.join(x for x in (lf.size_text(r['size']), r.get('quality') or '') if x)
            props[k + 'badge'] = r['badge']
            props[k + 'badgec'] = {t('Ready'): 'green', t('Converting'): 'orange', t('Problem'): 'red', t('Copying'): 'blue'}.get(
                r['badge'], 'orange' if str(r['badge']).endswith('%') else 'purple')
        props['empty'] = '' if rows else (t('Nothing matches “%s”.') % search if search else
                                          t('No downloaded %s yet. Downloads appear here once they are on Google Drive.') % ('shows' if tab == 'tv' else 'movies'))
        return props, rows
    for n, r in enumerate(rows):
        k = 'row.%d.' % n
        props[k + 'title'] = r['title']
        props[k + 'art'] = r.get('art', '')
        props[k + 'pos'] = POS(n, len(rows))
        if tab == 'tv':
            seasons = r['seasons']
            what = (t('Season %d') % seasons[0]) if len(seasons) == 1 else (t('Seasons %d–%d') % (seasons[0], seasons[-1]) if seasons else '')
            props[k + 'sub'] = ' · '.join(x for x in (what, (t('%d episode') if r['episodes'] == 1 else t('%d episodes')) % r['episodes'],
                                                         lf.size_text(r['size'])) if x)
            chips = r['chips']
        else:
            props[k + 'sub'] = ' · '.join(x for x in (str(r['year'] or ''), lf.size_text(r['size']), r.get('quality') or '') if x)
            tone = {t('Ready'): 'green', t('Converting'): 'orange', t('Problem'): 'red', t('Copying'): 'blue'}.get(r['badge'], 'purple')
            chips = [(r['badge'], tone)]
        for c, (label, tone) in enumerate(chips[:3]):
            props[k + 'chip%d' % c], props[k + 'chip%dc' % c] = label, tone
    props['empty'] = '' if rows else (t('Nothing matches “%s”.') % search if search else
                                      t('No downloaded %s yet. Downloads appear here once they are on Google Drive.') % ('shows' if tab == 'tv' else 'movies'))
    return props, rows


VIEW_FILE = 'library-view.json'


def _views(state_dir):
    import json
    try:
        with open(os.path.join(state_dir, VIEW_FILE), encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def load_view(state_dir, tab='movie'):
    """The view the owner chose last for a side ('movie' or 'tv'): 'list' (the default, owner's choice) or 'grid'."""
    if wide_page.wide():   # the Windows page draws the poster grid only (docs/design/windows-library-transfers-mockups.html, Board C)
        return 'grid'
    view = _views(state_dir).get('movies' if tab == 'movie' else 'tv')
    return view if view in ('list', 'grid') else 'list'


def save_view(state_dir, view, tab='movie'):
    import json
    data = _views(state_dir)
    data['movies' if tab == 'movie' else 'tv'] = view
    try:
        os.makedirs(state_dir, exist_ok=True)
        with open(os.path.join(state_dir, VIEW_FILE), 'w', encoding='utf-8') as f:
            json.dump(data, f)
    except OSError:
        pass


def episode_meta(art, tmdb, seasons, fetch=None):
    """DEC-047 board B: {(season, episode): {'title', 'thumb'}} from TMDb's season data in the Library's art cache
    (drivelibrary.season). fetch(season) -> {episode: {...}} fills a season that is not cached yet (the page's thread)."""
    import drivelibrary
    out = {}
    if not tmdb:
        return out
    for season in seasons:
        found = drivelibrary.season(tmdb, season, None, art, None, cached_only=True) if fetch is None else fetch(season)
        for number, ep in (found or {}).items():
            try:
                out[(int(season), int(number))] = {'title': ep.get('title') or '', 'thumb': ep.get('thumb') or ''}
            except (TypeError, ValueError):
                pass
    return out


def searching_keys(text):
    """The episodes Repair is looking up now (library_repair_page sets Window(Home).Property(KodiIOS.Repairing)):
    {(tmdb, season, episode)}."""
    out = set()
    for part in str(text or '').split(';'):
        bits = part.split(':')
        if len(bits) == 3 and bits[1].isdigit() and bits[2].isdigit():
            out.add((bits[0], int(bits[1]), int(bits[2])))
    return out


def episodes_of(data, show, names=None):
    """A show's episode rows: from the Library index (DEC-052) when the page has it, else the older per-page reading."""
    if (data.get('index') or {}).get('videos'):
        import library_index
        return library_index.episode_rows(data['index'], show['id'], names, data.get('watched') or ())
    return lf.episode_rows(show, data.get('episodes', {}).get(show['id']) or [], data.get('prep'), data.get('debrid'),
                           data.get('upscale'), data.get('watched') or (), names)


def fill_show(data, show, season=None, slots=60, seasons_max=8, meta=None, searching=(), quality='', choices=None):
    """Board B: {property: value} for one show and the season shown (default: its first), and the episode rows.
    DEC-047: each row has the episode's still and TMDb title (meta), its number on the still, the title on one or two lines,
    and while Repair looks a missing episode up (searching) it says so at once."""
    meta = meta or {}
    names = {key: m['title'] for key, m in meta.items() if m.get('title')}
    rows = episodes_of(data, show, names)
    seasons = sorted({r['season'] for r in rows}) or [0]
    season = season if season in seasons else seasons[0]
    shown = [r for r in rows if r['season'] == season]
    ready = sum(1 for r in rows if r['state'] in (lf.READY, lf.UNKNOWN))
    problems = [r for r in rows if r.get('repair')]
    if (data.get('index') or {}).get('videos'):
        # DEC-052: the show page's numbers are the index's counts, the same ones TV Shows and Library status show.
        import library_index
        c = library_index.counts(data['index'], ('show', show['id']))
        ready = c['ready'] + c['kept']
    tmdb = str((data.get('tmdb') or {}).get(show['id'], '') or '')
    props = {'title': show['title'], 'fanart': (data.get('fanart') or {}).get(show['id'], ''),
             'sub': ' \u00b7 '.join(x for x in (str(show.get('year') or ''), t('Google Drive \u203a TV Shows')) if x),
             'n.episodes': str(len(rows)), 'n.episodes.label': t('episodes'), 'n.episodes.tint': 'FFFFFFFF',
             'n.size': lf.size_text(sum(r['size'] for r in rows)) or '0 MB', 'n.size.label': t('on Drive'), 'n.size.tint': 'FFFFFFFF',
             'n.ready': str(len(problems) if problems else ready),
             'n.ready.label': (t('not added') if all(not r.get('id') for r in problems) else t('need you')) if problems else t('ready for TV'),
             'n.ready.tint': 'FFFF453A' if problems else 'FFFFFFFF',
             'season.on': str(seasons.index(season))}
    for n in range(seasons_max):
        props['season.%d' % n] = (t('Season %d') % seasons[n] if seasons[n] else t('Specials')) if n < len(seasons) else ''
        chosen = n < len(seasons) and seasons[n] == season
        props['season.%d.tint' % n] = 'FFFFFFFF' if chosen else 'FF1C1C1E'
        props['season.%d.text' % n] = 'FF000000' if chosen else '99EBEBF5'
    for n in range(slots):
        for key in ('title', 'line', 'state', 'bar', 'repair', 'pos', 'num', 'thumb', 'two', 'searching'):
            props['ep.%d.%s' % (n, key)] = ''
    shown = shown[:slots]
    for n, r in enumerate(shown):
        k = 'ep.%d.' % n
        m = meta.get((r['season'], r['episode'])) or {}
        name = r['name'] if r.get('name') and str(r['name']).casefold() != str(show['title']).casefold() else ''
        title = m.get('title') or name or t('Episode %d') % r['episode']
        props[k + 'title'] = title
        props[k + 'num'] = 'E%d' % r['episode']
        props[k + 'thumb'] = m.get('thumb', '') if r.get('id') else ''
        # Rig render (DEC-047): about 28 characters fit on one line, about 20 beside the round Repair.
        props[k + 'two'] = 'true' if len(title) > (TWO_LINES_BESIDE_REPAIR if (r['repair'] or not r.get('id')) else TWO_LINES) else ''
        props[k + 'line'] = r['line']
        props[k + 'state'] = r['state']
        props[k + 'bar'] = 'true' if r['state'] in (lf.CONVERTING, lf.COPYING) and r.get('progress') is not None else ''
        props[k + 'repair'] = 'true' if r['repair'] else ''
        if not r.get('id') and (tmdb, r['season'], r['episode']) in set(searching):
            props[k + 'searching'] = 'true'
            props[k + 'state'] = lf.COPYING
            props[k + 'line'] = t('Looking for %s\u2026') % (quality or 'a version')
        props[k + 'pos'] = POS(n, len(shown))
    props['empty'] = '' if shown else t('No episodes of this show on Google Drive yet.')
    # DEC-049 board D: the shown season waits for the owner's quality choice (quality_choice.waiting).
    waiting = (choices or {}).get(season)
    props['choice.line'] = ''
    if waiting:
        import quality_choice
        n = len(waiting.get('episodes') or [])
        best = (waiting.get('best') or {}).get('quality')
        props['choice.line'] = ' \u00b7 '.join(x for x in (t('No real %s') % quality_choice.word(waiting.get('quality')),
                                                           t('best is %s') % quality_choice.word(best) if best else '',
                                                           (t('%d episode') if n == 1 else t('%d episodes')) % n if n else '') if x)
        for n_, r in enumerate(shown):   # its missing episodes say so instead of "Looking for 1080p…"
            if not r.get('id') and r['episode'] in (waiting.get('episodes') or []):
                props['ep.%d.searching' % n_] = ''
                props['ep.%d.line' % n_] = t('Waiting for your choice')
    return props, shown, seasons


TWO_LINES, TWO_LINES_BESIDE_REPAIR = 28, 20   # library_show_page.TWO_LINES: a longer title wraps to a second line


def fill_item(row, show=None, kind='episode'):
    """Board C: {property: value} for one episode (row from fill_show) or movie (row from movie_rows), and its actions:
    ('play'|'repair'|'retry', 'tv'|'choose'|'', 'delete')."""
    s = row['state']
    probe = row.get('probe') or {}
    title = ('%d \u00b7 %s' % (row['episode'], row.get('name') or t('Episode %d') % row['episode'])) if kind == 'episode' else row.get('title') or ''
    sub = (' \u00b7 '.join(x for x in ((show or {}).get('title'), t('Season %d') % row['season'] if row.get('season') else '') if x)
           if kind == 'episode' else ' \u00b7 '.join(x for x in (t('Movie'), str(row.get('year') or '')) if x))
    props = {'title': title, 'sub': sub}
    steps = []
    if s == lf.COPYING:
        steps.append(('run', t('Copying to Google Drive'), t('From AllDebrid') + (' \u00b7 %d %%' % row['progress'] if row.get('progress') is not None else '')))
    elif s == lf.PROBLEM and not row.get('id'):
        steps.append(('bad', t('Not added'), t('Its lookup came back without a version that could be added.')))
    else:
        steps.append(('ok', t('On Google Drive'), ' \u00b7 '.join(x for x in (lf.size_text(row.get('size') or 0), row.get('quality') or '') if x)))
    if s == lf.PROBLEM and row.get('id'):
        steps.append(('bad', t('Not ready for Kodi and AirPlay'), (row.get('problem') or t('Preparation stopped'))[:90]))
    elif s == lf.CONVERTING:
        steps.append(('run', t('Converting for TV'), t('Made ready for Kodi and AirPlay in the background')))
    elif s in (lf.READY, lf.UNKNOWN):
        steps.append(('ok', t('Ready for Kodi and AirPlay'), t('Plays at once, seeks without waiting')))
    else:
        steps.append(('off', t('Ready for Kodi and AirPlay'), t('After it is on Google Drive')))
    if row.get('ai'):
        steps.append(('ok', t('AI Upscale \u00b7 %s') % (row.get('ai_label') or '4K UHD'),
                      ' \u00b7 '.join(x for x in (lf.size_text(row.get('ai_size') or 0), t('the TV gets this copy')) if x)))
    else:
        steps.append(('off', t('AI Upscale'), t('Off \u00b7 Settings \u203a AI Upscale')))
    tracks = probe.get('subtitle_tracks')
    steps.append(('ok' if tracks else 'off', t('Subtitles'), t('%d in the file') % tracks if tracks else t('None in the file \u00b7 search while it plays')))
    for n in range(4):
        st = steps[n] if n < len(steps) else ('', '', '')
        props['step.%d.state' % n], props['step.%d.title' % n], props['step.%d.detail' % n] = st
        props['step.%d.pct' % n] = str(row['progress']) if st[0] == 'run' and row.get('progress') is not None else ''
    picture = ' \u00b7 '.join(x for x in ('%s\u00d7%s' % (probe['width'], probe['height']) if probe.get('width') else '',
                                          str(probe.get('codec') or '').upper()) if x)
    facts = [(t('Picture'), picture or '\u2014'), (t('Sound'), t('%s track' if probe['audio_tracks'] == 1 else '%s tracks') % probe['audio_tracks']
              if probe.get('audio_tracks') else '\u2014'),
             (t('Size'), lf.size_text(row.get('size') or 0) or '\u2014'), (t('File'), (row.get('file') or '\u2014')[:60])]
    for n, (k, v) in enumerate(facts):
        props['fact.%d.k' % n], props['fact.%d.v' % n] = k, v
    if s == lf.PROBLEM:
        primary = 'repair' if not row.get('id') else 'retry'
        props.update(primary=t('Repair'), secondary=t('Choose a Version') if not row.get('id') else '',
                     delete=t('Remove from Library\u2026') if not row.get('id') else t('Delete %s\u2026') % (t('Episode') if kind == 'episode' else t('Movie')))
        actions = (primary, 'choose' if not row.get('id') else '', 'delete' if row.get('id') else 'remove')
    elif s == lf.COPYING:
        # ISSUE-286: a copy not on Drive yet can be stopped and removed from here too.
        props.update(primary=t('Close'), secondary='', delete='' if row.get('id') else t('Stop and Remove\u2026'))
        actions = ('close', '', '' if row.get('id') else 'remove')
    else:
        props.update(primary=t('Play'), secondary=t('Play on TV'), delete=t('Delete %s\u2026') % (t('Episode') if kind == 'episode' else t('Movie')))
        actions = ('play', 'tv', 'delete')
    return props, actions


def repair_words(rows, why):
    """P6: what Repair says when trying again can't help: what stops it, that it still plays, and what to do."""
    many = len(rows) > 1
    if many:
        return t('%d videos can\'t be made ready for AirPlay yet: %s.\nThey still play in Kodi as they are.\nFind Another Version (the show\'s '
                 '\u2022\u2022\u2022 \u203a Pick Better Versions) gets one that needs nothing.') % (len(rows), why)
    return t('This video can\'t be made ready for AirPlay yet: %s.\nIt still plays in Kodi as it is.\nFind Another Version (the show\'s '
             '\u2022\u2022\u2022 \u203a Pick Better Versions) gets one that needs nothing.') % why


def run():
    import xbmc
    import xbmcgui
    import xbmcvfs
    import library_files_page as page
    profile = xbmcvfs.translatePath('special://profile/')

    class Files(xbmcgui.WindowXML):
        def onInit(self):
            self.tab = 'movie' if 'movie' in sys.argv[1:] else 'tv'
            self.sort, self.search, self.rows = 'recent', '', []
            self.state_dir = os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap')
            self.view = load_view(self.state_dir, self.tab)
            try:
                self.data = model(profile)
            except Exception as error:
                xbmc.log('Kodi iOS library files: could not read saved state (%s)' % type(error).__name__, xbmc.LOGWARNING)
                self.data = {'shows': [], 'movies': [], 'storage': lf.storage([], [])}
            self.draw()
            if self.data.get('syncing'):   # the account just changed: the white loader stays until the new account's list is in (not "0 episodes" for a minute)
                xbmc.executebuiltin('ActivateWindow(busydialognocancel)')
                threading.Thread(target=self.wait_for_sync, daemon=True).start()

        def wait_for_sync(self):
            end = time.time() + SYNC_MAX
            try:
                while time.time() < end and not xbmc.Monitor().abortRequested():
                    xbmc.sleep(1500)
                    try:
                        self.data = model(profile)
                    except Exception:
                        break
                    if not self.data.get('syncing'):
                        break
            finally:
                xbmc.executebuiltin('Dialog.Close(busydialognocancel)')
                try:
                    self.draw()
                except Exception:
                    pass

        def draw(self):
            props, self.rows = fill(self.data, self.tab, self.sort, self.search, page.SLOTS, self.view)
            for key, value in props.items():
                self.setProperty(key, str(value))
            try:
                self.getControl(page.STORE_BAR).setPercent(float(props['store.pct']))
                self.getControl(page.STORE_OURS).setPercent(float(props['store.pct']))
                self.getControl(page.STORE_USED).setPercent(float(props['store.pct2']))
            except Exception:
                pass

        def onClick(self, control):
            if control == page.TAB_SHOWS:
                self.tab = 'tv';self.view = load_view(self.state_dir, self.tab)
            elif control == page.TAB_MOVIES:
                self.tab = 'movie';self.view = load_view(self.state_dir, self.tab)
            elif control in (page.VIEW, page.VIEW + 1):
                self.view = 'list' if self.view == 'grid' else 'grid'
                save_view(self.state_dir, self.view, self.tab)
                self.setFocusId(page.VIEW + (1 if self.view == 'grid' else 0))
            elif control == page.STORE:
                if open_freeup(self.data):
                    self.data = model(profile)
            elif control == page.SEARCH:
                self.search = xbmcgui.Dialog().input(t('Search downloads'), self.search) or ''
            elif control == page.SORT:
                import pick_list   # Windows: our card with a tick on the one in use (board popups-02); the phone: Kodi's box as before
                keys = [key for key, _ in SORTS]
                pick = pick_list.select(t('Sort by'), [t(label) for _, label in SORTS], preselect=keys.index(self.sort) if self.sort in keys else -1,
                                        fallback=lambda: xbmcgui.Dialog().select(t('Sort by'), [t(label) for _, label in SORTS]))
                if pick >= 0:
                    self.sort = SORTS[pick][0]
            elif page.MOVIE <= control < page.MOVIE + page.SLOTS and control - page.MOVIE < len(self.rows) and self.view == 'grid':
                row = self.rows[control - page.MOVIE]
                if self.tab == 'tv':
                    show = Show(show_page.WINDOW, HERE, 'Default', '1080i')
                    show.data, show.show = self.data, row
                    show.doModal()
                    del show
                elif open_item(self.data, row, None, 'movie'):
                    self.close()
                return
            elif page.ROW <= control < page.ROW + page.SLOTS and control - page.ROW < len(self.rows):
                row = self.rows[control - page.ROW]
                if self.tab == 'tv':
                    show = Show(show_page.WINDOW, HERE, 'Default', '1080i')
                    show.data, show.show = self.data, row
                    show.doModal()
                    del show
                elif open_item(self.data, row, None, 'movie'):
                    self.close()
                return
            else:
                return
            self.draw()

    import library_show_page as show_page
    import library_item_page as item_page
    import urllib.parse

    def repair_rows(rows, data, show, episodes=None):
        """L5 (board C3): Build Season's automatic pick, no question; the show's own quality first, then any. One
        script repairs the episodes one after another (the search lane takes one at a time)."""
        import library_repair
        tmdb = (data.get('tmdb') or {}).get((show or {}).get('id'), '')
        if not tmdb or not rows:
            return False
        xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,library_repair_page,%s)' % ','.join(
            library_repair.script_args(tmdb, (show or {}).get('title', ''), rows, library_repair.chosen(profile, tmdb, episodes or rows))))
        return True

    def act(action, row, data, show=None, kind='episode', episodes=None):
        """Board C's actions. Returns True when the pages should close (playback started)."""
        import drivelibrary
        if action == 'play' or action == 'tv':
            url = drivelibrary.play_url(data.get('driveid'), row['id'])
            xbmc.executebuiltin('Dialog.Close(all,true)')
            player = xbmc.Player()
            __import__('p2p_leave').first(xbmc)
            player.play(url)
            if action == 'tv':
                monitor = xbmc.Monitor()
                for _ in range(60):   # Play on TV works on the video that is playing
                    if player.isPlayingVideo() or monitor.waitForAbort(0.5):
                        break
                xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,cast)')
            return True
        if action == 'retry':
            import prepare_downloads
            # ISSUE-226 / P6: a video the converter can't keep the tracks of is not tried again for nothing; say why.
            why = prepare_downloads.cannot_prepare(row.get('problem'), prepare_downloads.capabilities(profile))
            if why:
                if xbmcgui.Dialog().yesno(t('Can\'t be prepared yet'), repair_words([row], why), nolabel='OK', yeslabel=t('Find Another Version')):
                    act('choose', row, data, show, kind, episodes)
                return False
            prepare_downloads.request(profile, 'retry', row.get('job_id') or row['id'])
            xbmcgui.Dialog().notification(t('Repair'), t('Preparing it again'), xbmcgui.NOTIFICATION_INFO, 3000)
            return False
        if action in ('repair', 'choose'):
            tmdb = (data.get('tmdb') or {}).get((show or {}).get('id'), '')
            if not tmdb:
                __import__('win_dialogs').wrap(xbmcgui.Dialog()).ok(t('Repair'), t('This show has no TMDb match yet, so its episodes cannot be looked up again.'))
                return False
            if action == 'repair':
                repair_rows([row], data, show, episodes)
                return False
            # Choose a Version: the episode's download step, which searches it again and lets the owner pick.
            args = ['kind=episode', 'tmdb=%s' % tmdb, 'tvshow.tmdb_id=%s' % tmdb, 'season=%d' % row['season'],
                    'episode=%d' % row['episode'], 'title=%s' % (show or {}).get('title', '')]
            xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,download,%s)' % ','.join(a.replace(',', ' ') for a in args))
            return False
        if action == 'remove':
            remove_rows([row], kind)
            return False
        if action == 'delete':
            query = urllib.parse.urlencode({'action': 'library_remove', 'kind': 'movie' if kind == 'movie' else 'tv',
                                            'name': row.get('title') if kind == 'movie' else '%s S%02dE%02d' % ((show or {}).get('title', ''), row['season'], row['episode']),
                                            'drive': row['id']})
            xbmc.executebuiltin('RunPlugin(plugin://plugin.video.kodi.ios.watch/?%s)' % query, True)
            return False
        return action == 'close'

    def remove_rows(rows, kind='episode', ask=True):
        """ISSUE-286: videos not on Google Drive (a copy that ended, or one still copying) leave the library through
        library_index.remove. Returns how many."""
        rows = [r for r in rows if not r.get('id') and r.get('key')]
        if not rows:
            return 0
        if ask:
            copying = any(r['state'] == lf.COPYING for r in rows)
            if not __import__('win_dialogs').wrap(xbmcgui.Dialog()).yesno(t('Remove from Library'), (
                    t('%d items stop copying and leave the library. Nothing on Google Drive changes.') % len(rows) if len(rows) > 1 else t('It stops copying and leaves the library. Nothing on Google Drive changes.')) if copying else (
                    t('%d items leave the library and Download problems. Nothing on Google Drive changes.') % len(rows) if len(rows) > 1 else t('It leaves the library and Download problems. Nothing on Google Drive changes.')),
                    nolabel=t('Cancel'), yeslabel=t('Remove')):
                return 0
        try:
            import library_index
            n = library_index.remove(profile, [r['key'] for r in rows])
        except Exception as error:
            import diagnostics
            xbmc.log('Kodi iOS remove: %s: %s' % (type(error).__name__, diagnostics.error_text(error)[:160]), xbmc.LOGWARNING)
            n = 0
        xbmcgui.Dialog().notification(t('Remove from Library'), t('Removed') if n else t('Already gone'), xbmcgui.NOTIFICATION_INFO, 2500)
        return n

    class Item(xbmcgui.WindowXMLDialog):
        """Board C: one episode or movie."""
        def onInit(self):
            props, self.actions = fill_item(self.row, self.show, self.kind)
            for key, value in props.items():
                self.setProperty(key, str(value))
            for n in range(item_page.STEPS):
                if props.get('step.%d.pct' % n):
                    try:
                        self.getControl(item_page.STEP_BAR + n).setPercent(float(props['step.%d.pct' % n]))
                    except Exception:
                        pass

        def onClick(self, control):
            index = {item_page.PRIMARY: 0, item_page.SECONDARY: 1, item_page.DELETE: 2}.get(control)
            if control == item_page.CLOSE:
                self.close()
                return
            if index is None or not self.actions[index]:
                return
            self.close()
            self.playing = act(self.actions[index], self.row, self.data, self.show, self.kind, self.episodes)

    def open_item(data, row, show=None, kind='episode', episodes=None):
        sheet = Item(item_page.WINDOW, HERE, 'Default', '1080i')
        sheet.data, sheet.row, sheet.show, sheet.kind, sheet.playing, sheet.episodes = data, row, show, kind, False, episodes
        sheet.doModal()
        playing = sheet.playing
        del sheet
        return playing

    import library_select_page as select_page

    class Select(xbmcgui.WindowXMLDialog):
        """Board D: tick several, see the space, delete to Drive's Trash after one alert. DEC-047: a show's episodes get
        their stills, season chips and a toolbar (Better Version, Prepare Again, Delete)."""
        def onInit(self):
            self.tools = bool(self.items) and all(i.get('num') for i in self.items)
            self.seasons = sorted({i.get('season') or 0 for i in self.items}) if self.tools else []
            self.season = self.seasons[0] if self.seasons else None
            self.draw()

        def shown(self):
            if self.season is None:
                return self.items[:select_page.SLOTS]
            return [i for i in self.items if (i.get('season') or 0) == self.season][:select_page.SLOTS]

        def draw(self):
            import library_delete as ld
            count, size = ld.totals(self.items, self.picked)
            shown = self.shown()
            in_view = {i['id'] for i in shown}
            props = {'title': self.heading if self.tools else (t('%d selected') % count if count else self.heading),
                     'count': (' \u00b7 '.join(x for x in (t('%d selected') % count, lf.size_text(size) or '0 MB',
                                                          (t('Season %d') % self.season if self.season else t('Specials')) if self.season is not None and len(self.seasons) > 1 else '') if x)
                               if count else t('Choose episodes')) if self.tools else '',
                     'all.label': t('Deselect All') if in_view and in_view <= self.picked else t('Select All'),
                     'watched.label': t('Watched (%d)') % len(self.watched) if self.watched else '',
                     'delete.label': ld.bar_label(count, size), 'tools': 'true' if self.tools else '', 'any': 'true' if count else ''}
            for n in range(select_page.SEASONS):
                chosen = n < len(self.seasons) and self.seasons[n] == self.season
                props['season.%d' % n] = ((t('Season %d') % self.seasons[n]) if self.seasons[n] else t('Specials')) if n < len(self.seasons) and len(self.seasons) > 1 else ''
                props['season.%d.tint' % n] = 'FFFFFFFF' if chosen else 'FF1C1C1E'
                props['season.%d.text' % n] = 'FF000000' if chosen else '99EBEBF5'
            for n in range(select_page.SLOTS):
                it = shown[n] if n < len(shown) else {}
                props['it.%d.title' % n] = it.get('title', '')
                props['it.%d.line' % n] = it.get('line', '')
                props['it.%d.on' % n] = 'true' if it and it['id'] in self.picked else ''
                props['it.%d.pos' % n] = POS(n, len(shown)) if it else ''
                props['it.%d.num' % n] = it.get('num', '') if it else ''
                props['it.%d.thumb' % n] = it.get('thumb', '') if it else ''
                props['it.%d.two' % n] = 'true' if it and it.get('num') and len(it.get('title', '')) > 30 else ''
            for key, value in props.items():
                self.setProperty(key, str(value))

        def onAction(self, action):
            # The phone sends a long press on a row as action 10 too (build 347): only a real Back closes the sheet.
            if action.getId() in (9, 10, 92, 110) and not (action.getId() == 10 and os.name != 'nt' and select_page.ROW <= self.getFocusId() < select_page.ROW + select_page.SLOTS):
                self.close()

        def onClick(self, control):
            shown = self.shown()
            if control == select_page.DONE:
                self.close()
                return
            if control == select_page.ALL:
                ids = {i['id'] for i in shown}
                self.picked = (self.picked - ids) if ids and ids <= self.picked else (self.picked | ids)
            elif control == select_page.WATCHED:
                self.picked = set(self.watched)
            elif select_page.SEASON <= control < select_page.SEASON + select_page.SEASONS and control - select_page.SEASON < len(self.seasons):
                self.season = self.seasons[control - select_page.SEASON]
            elif select_page.ROW <= control < select_page.ROW + select_page.SLOTS and control - select_page.ROW < len(shown):
                self.picked ^= {shown[control - select_page.ROW]['id']}
            elif control in (select_page.DELETE, select_page.TOOL_DELETE) and self.picked:
                if self.delete():
                    self.close()
                    return
            elif control == select_page.PREPARE and self.picked:
                self.prepare_again()
            elif control == select_page.BETTER and self.picked:
                if self.better():
                    self.close()
                    return
            self.draw()

        def prepare_again(self):
            """DEC-047 D1: the chosen episodes are made ready for AirPlay again (the Repair request: kept ones too)."""
            import prepare_downloads
            chosen = [i for i in self.items if i['id'] in self.picked]
            if not xbmcgui.Dialog().yesno(t('Prepare Again'), t('%d episode is made ready for Kodi and AirPlay again, from the file on Google Drive.' if len(chosen) == 1 else
                                            '%d episodes are made ready for Kodi and AirPlay again, one after another, from the files on Google Drive.') % len(chosen),
                                          nolabel=t('Cancel'), yeslabel=t('Prepare Again')):
                return
            for item in chosen:
                prepare_downloads.request(profile, 'retry', item['id'])
            xbmcgui.Dialog().notification(t('Prepare Again'), t('%d in the queue') % len(chosen), xbmcgui.NOTIFICATION_INFO, 3000)
            self.picked = set()

        def better(self):
            """DEC-047 D1: look the chosen episodes up again at the show's quality; each old file goes to Drive's Trash once its
            new copy is saved (better_version). Returns True when the lookups started."""
            import better_version
            import library_repair
            import season_sources
            chosen = [i for i in self.items if i['id'] in self.picked and i.get('season') is not None and i.get('episode')]
            tmdb = getattr(self, 'tmdb', '')
            if not chosen or not tmdb:
                __import__('win_dialogs').wrap(xbmcgui.Dialog()).ok(t('Better Version'), t('This show has no TMDb match yet, so its episodes cannot be looked up again.'))
                return False
            quality = library_repair.chosen(profile, tmdb, self.items)
            name = season_sources.QUALITY_NAMES.get(quality, quality or t('your quality'))
            if not __import__('win_dialogs').wrap(xbmcgui.Dialog()).yesno(t('Better Version'), t('Look %d episode%s up again at %s? When a better copy is saved on Google '
                                          'Drive, the old one goes to the Trash (kept there for 30 days).') % (
                                              len(chosen), '' if len(chosen) == 1 else 's', name),
                                          nolabel=t('Cancel'), yeslabel=t('Look Again')):
                return False
            better_version.remember(profile, [(tmdb, i['season'], i['episode'], i['id'], i.get('name')) for i in chosen])
            xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,library_repair_page,%s)' % ','.join(
                library_repair.script_args(tmdb, self.heading, chosen, quality)))
            return True

        def delete(self):
            removed = delete_items(self.items, self.picked, self.noun)
            if removed is None:
                return False
            self.removed = removed
            return True

    def delete_items(items, picked=None, noun='episode', ask=True):
        """Board D's delete (and DEC-047 C2's Delete Season, which has asked already): the picked items go to Drive's Trash,
        leave the preparation queue, and their AI copies too when the owner says so. Returns the ids removed, or None when
        nothing was done."""
        import library_delete as ld
        import drivelibrary
        picked = set(picked if picked is not None else (i['id'] for i in items))
        count, _ = ld.totals(items, picked)
        dialog = __import__('win_dialogs').wrap(xbmcgui.Dialog())   # Windows: yes/no and OK on the approved card (board download-4)
        if ask:
            heading, text, yes = ld.alert(count, noun)
            if not dialog.yesno(heading, text, nolabel=t('Cancel'), yeslabel=yes):
                return None
        extra = ld.ai_bytes(items, picked)
        with_ai = bool(extra) and dialog.yesno(t('AI Upscale copies'), t('Also delete their AI copies (%s)?') % lf.size_text(extra),
                                               nolabel=t('Keep Them'), yeslabel=t('Delete Them'))
        drive, _ = drivelibrary.client()
        if not drive:
            dialog.ok(t('Delete'), t('Sign in to Google Drive first (Settings › Google Drive).'))
            return None
        try:   # DEC-052: "Deleting…" on every page at once, wherever Delete was pressed
            import library_index
            library_index.intend_for(profile, 'delete', drive_ids=[i['id'] for i in items if i['id'] in picked])
        except Exception:
            pass
        import upscale_queue
        ups = upscale_queue.load(profile)
        state_dir = os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap')
        removed, failed = ld.delete(items, picked, with_ai, lambda i: drivelibrary.trash(drive, i), state_dir, ups,
                                    log=lambda t: xbmc.log(t, xbmc.LOGWARNING))
        upscale_queue.save(profile, ups)
        try:   # ISSUE-233: deleted videos leave the preparation queue (a conversion of one stops)
            import prepare_downloads
            prepare_downloads.forget(profile, removed)
        except Exception as error:
            xbmc.log('Kodi iOS delete: preparation queue not updated (%s)' % type(error).__name__, xbmc.LOGWARNING)
        if failed:
            dialog.ok(t('Could not delete everything'), t('%d could not be moved to the Trash: %s. Try again in a moment.') % (
                len(failed), ', '.join(failed[:3])))
        else:
            dialog.notification(t('Deleted'), t("%d moved to Google Drive's Trash") % len(removed), xbmcgui.NOTIFICATION_INFO, 3000)
        return removed

    def open_select(items, heading, noun='episode', picked=(), watched=(), tmdb=''):
        """Board D (and Free Up Space's Review): returns the ids deleted."""
        try:
            sheet = Select(select_page.WINDOW, HERE, 'Default', '1080i')
        except RuntimeError:
            import xbmcvfs as _v
            _v.listdir(os.path.join(_v.translatePath('special://skin/'), 'portrait') + '/')
            sheet = Select(select_page.WINDOW, HERE, 'Default', '1080i')
        sheet.items, sheet.heading, sheet.noun = items, heading, noun
        sheet.picked, sheet.watched, sheet.removed, sheet.tmdb = set(picked), set(watched), [], tmdb
        sheet.doModal()
        removed = sheet.removed
        del sheet
        return removed

    import library_freeup_page as freeup_page

    class FreeUp(xbmcgui.WindowXMLDialog):
        """Board F: suggestions, biggest first; Review opens board D already ticked."""
        def onInit(self):
            self.draw()

        def draw(self):
            import library_delete as ld
            self.groups = ld.free_up_groups(self.data['shows'], self.data.get('episodes', {}), self.data['movies'], self.data.get('upscale'),
                                            self.data.get('watched') or ())
            store = self.data['storage']
            props = {'store.line': t('%s on Google Drive') % (lf.size_text(store['total']) or '0 MB'),
                     'store.sub': ' · '.join(x for x in (t('Shows %s') % (lf.size_text(store['shows']) or '0 MB'),
                                                         t('Movies %s') % (lf.size_text(store['movies']) or '0 MB'),
                                                         t('AI copies %s') % lf.size_text(store['ai']) if store['ai'] else '') if x),
                     'empty': '' if self.groups else t('Nothing to suggest right now.')}
            for n in range(freeup_page.SLOTS):
                g = self.groups[n] if n < len(self.groups) else {}
                props['g.%d.title' % n] = g.get('title', '')
                props['g.%d.sub' % n] = g.get('sub', '')
                props['g.%d.pos' % n] = POS(n, len(self.groups)) if g else ''
            for key, value in props.items():
                self.setProperty(key, str(value))

        def onAction(self, action):
            # The phone sends a long press on a row as action 10 too (build 347): only a real Back closes the sheet.
            if action.getId() in (9, 10, 92, 110) and not (action.getId() == 10 and os.name != 'nt' and freeup_page.ROW <= self.getFocusId() < freeup_page.ROW + freeup_page.SLOTS):
                self.close()

        def onClick(self, control):
            if control == freeup_page.BACK:
                self.close()
            elif freeup_page.ROW <= control < freeup_page.ROW + freeup_page.SLOTS and control - freeup_page.ROW < len(self.groups):
                g = self.groups[control - freeup_page.ROW]
                if open_select(g['items'], g['title'], g['noun'], picked=[i['id'] for i in g['items']]):
                    self.changed = True
                    self.data = model(profile)
                    self.draw()

    def open_freeup(data):
        """Board F. Returns True when something was deleted (the caller reloads)."""
        try:
            sheet = FreeUp(freeup_page.WINDOW, HERE, 'Default', '1080i')
        except RuntimeError:
            import xbmcvfs as _v
            _v.listdir(os.path.join(_v.translatePath('special://skin/'), 'portrait') + '/')
            sheet = FreeUp(freeup_page.WINDOW, HERE, 'Default', '1080i')
        sheet.data, sheet.changed = data, False
        sheet.doModal()
        changed = sheet.changed
        del sheet
        return changed

    def more_entries(rows, repick=0, season=None):
        """DEC-047 board C: (key, label, grey line, icon, red) for the ••• menu. Repair only when something needs it, Pick
        Better Versions when episodes wait with a version not started yet (owner, build 328); Delete last, red."""
        problems = [r for r in rows if r.get('repair')]
        out = []
        if problems:
            out.append(('repair_all', t('Repair %d Episode' if len(problems) == 1 else 'Repair %d Episodes') % len(problems),
                        t('Look them up again at your quality'), 'arrow-rotate-right.png', False))
        out.append(('find', t('Find Missing Episodes'), t('Search every episode not on Drive'), 'magnifying-glass.png', False))
        if repick:
            out.append(('repick', t('Pick Better Versions'), t('For %d episode still waiting' if repick == 1 else 'For %d episodes still waiting') % repick,
                        'arrows-rotate.png', False))
        out.append(('select', t('Select Episodes'), '', 'check.png', False))
        out.append(('delete', t('Delete %s\u2026') % (t('Season %d') % season if season else t('Specials')), '', 'trash.png', True))
        return out

    class Show(xbmcgui.WindowXMLDialog):
        """Board B: one show (DEC-047: a dialog, with its own ••• menu). Season chips switch the episodes."""
        def onInit(self):
            import threading
            self.season = None
            self.entries, self.stop = [], threading.Event()
            self.meta = {}
            self.load_meta(fetch=False)
            self.draw()
            threading.Thread(target=self.loop, daemon=True).start()

        def tmdb(self):
            return str((self.data.get('tmdb') or {}).get(self.show['id'], '') or '')

        def load_meta(self, fetch):
            """Episode titles and stills from the Library's TMDb cache; with fetch, seasons not cached yet are read once."""
            import drivelibrary
            state_dir = os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap')
            path = os.path.join(state_dir, 'drive-library-art.json')
            art = drivelibrary.load_json(path, {})
            rows = episodes_of(self.data, self.show)
            seasons = sorted({r['season'] for r in rows if r['season']})
            getter = None
            if fetch:
                import urllib.request
                import web_name
                try:
                    import xbmcaddon
                    key = drivelibrary.tmdb_key(xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.themoviedb.helper').getAddonInfo('path')))
                except Exception:
                    key = ''
                if not key:
                    return False

                def get(url):
                    with web_name.urlopen(url, timeout=10) as response:
                        return response.read()
                before = len(art)
                getter = lambda season: drivelibrary.season(self.tmdb(), season, key, art, get)
            self.meta = episode_meta(art, self.tmdb(), seasons, getter)
            if fetch and len(art) != before:
                drivelibrary.save_json(path, art)
            return True

        def searching(self):
            return searching_keys(xbmcgui.Window(10000).getProperty('KodiIOS.Repairing'))

        def draw(self):
            import library_repair
            import season_sources
            quality = library_repair.chosen(profile, self.tmdb(), (self.data.get('episodes') or {}).get(self.show['id']) or [])
            try:
                import quality_choice
                choices = quality_choice.waiting(profile, self.tmdb())
            except Exception:
                choices = {}
            props, self.episodes, self.seasons = fill_show(self.data, self.show, self.season, show_page.SLOTS, show_page.SEASONS,
                                                           self.meta, self.searching(), season_sources.QUALITY_NAMES.get(quality, quality or ''),
                                                           choices)
            self.choice_season = (self.season if self.season is not None else (self.seasons[0] if self.seasons else 0)) if props.get('choice.line') else None
            for key, value in props.items():
                self.setProperty(key, str(value))
            for n, r in enumerate(self.episodes):
                if r.get('progress') is not None:
                    try:
                        self.getControl(show_page.BAR + n).setPercent(float(r['progress']))
                    except Exception:
                        pass

        def loop(self):
            """Stills for seasons not cached yet (once), then a fresh look every 2 s while something moves or Repair searches
            (DEC-047 B2: the row changes at once)."""
            monitor = xbmc.Monitor()
            missing = any(not (self.meta.get((r['season'], r['episode'])) or {}).get('title') for r in self.episodes)
            if missing and not self.stop.is_set():
                try:
                    if self.load_meta(fetch=True) and not self.stop.is_set():
                        self.draw()
                except Exception:
                    pass
            import page_wait
            while not page_wait.idle(self.stop, monitor, 2):   # wakes at once when the page closes
                busy = self.searching() or any(r['state'] in (lf.CONVERTING, lf.COPYING) for r in self.episodes)
                if busy and not self.getProperty('menu'):
                    try:
                        self.data = model(profile)
                        self.draw()
                    except Exception:
                        pass

        def finish(self):
            self.stop.set()
            self.close()

        def open_menu(self):
            import debrid_drive
            hashes, waiting = debrid_drive.repick_plan(debrid_drive.load(profile), self.show['title'], self.tmdb())
            self.repick = (hashes, waiting)
            self.entries = more_entries(self.episodes, len(waiting), self.season if self.season is not None else (self.seasons[0] if self.seasons else 1))
            for n in range(show_page.MENU_ITEMS):
                e = self.entries[n] if n < len(self.entries) else None
                k = 'menu.%d.' % n
                self.setProperty(k + 'label', e[1] if e else '')
                self.setProperty(k + 'sub', e[2] if e else '')
                self.setProperty(k + 'icon', 'special://skin/extras/icons/' + e[3] if e else '')
                self.setProperty(k + 'red', 'true' if e and e[4] else '')
                self.setProperty(k + 'tint', 'FFFF453A' if e and e[4] else 'FFFFFFFF')
                self.setProperty(k + 'pos', POS(n, min(len(self.entries), show_page.MENU_ITEMS)) if e else '')
            self.setProperty('menu', 'true')
            try:
                self.setFocusId(show_page.MENU)
            except Exception:
                pass

        def close_menu(self):
            self.setProperty('menu', '')
            try:
                self.setFocusId(show_page.MORE)
            except Exception:
                pass

        def run_entry(self, what):
            tmdb = self.tmdb()
            hashes, waiting = getattr(self, 'repick', ([], []))
            season = self.season if self.season is not None else (self.seasons[0] if self.seasons else 1)
            if what == 'find':
                if not tmdb:
                    __import__('win_dialogs').wrap(xbmcgui.Dialog()).ok(t('Find Missing Episodes'), t('This show has no TMDb match yet, so its season cannot be looked up.'))
                    return
                # Build Season looks the season up and adds only what is not on Drive or queued already.
                xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,download,kind=season,tmdb=%s,tvshow.tmdb_id=%s,season=%d,title=%s)' % (
                    tmdb, tmdb, season or 1, self.show['title'].replace(',', ' ')))
            elif what == 'repick':
                if not tmdb:
                    __import__('win_dialogs').wrap(xbmcgui.Dialog()).ok(t('Pick Better Versions'), t('This show has no TMDb match yet, so its episodes cannot be looked up again.'))
                    return
                if not __import__('win_dialogs').wrap(xbmcgui.Dialog()).yesno(t('Pick Better Versions'), t('%d waiting episodes are looked up again and the best version for your quality and a sensible size is queued instead. Episodes already copying are not touched.') % len(waiting), nolabel=t('Cancel'), yeslabel=t('Pick Again')):
                    return
                import library_repair
                rows = [{'season': s_, 'episode': e_} for s_, e_ in waiting]
                xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,library_repair_page,%s)' % ','.join(
                    library_repair.script_args(tmdb, self.show['title'], rows, library_repair.chosen(profile, tmdb, self.episodes)) +
                    ['cancel=%s' % ';'.join(hashes)]))
            elif what == 'repair_all':
                problems = [r for r in self.episodes if r.get('repair')]
                import prepare_downloads
                caps = prepare_downloads.capabilities(profile)
                stuck = [r for r in problems if r.get('id') and prepare_downloads.cannot_prepare(r.get('problem'), caps)]
                for row in [r for r in problems if r.get('id') and r not in stuck]:   # a preparation problem: prepared again
                    act('retry', row, self.data, self.show)
                if stuck:   # one message for all of them, not one per episode (ISSUE-226 / P6)
                    xbmcgui.Dialog().ok(t('Can\'t be prepared yet'), repair_words(stuck, prepare_downloads.cannot_prepare(stuck[0].get('problem'), caps)))
                repair_rows([r for r in problems if not r.get('id')], self.data, self.show, self.episodes)
                self.data = model(profile)
                self.draw()
            elif what == 'select':
                self.select()
            elif what == 'delete':
                self.delete_season(season)

        def delete_season(self, season):
            """DEC-047 C2: asks first, then the same delete as Library › Select › Delete."""
            import library_delete as ld
            every = [r for r in episodes_of(self.data, self.show) if r['season'] == season]
            rows = [r for r in every if r.get('id')]
            loose = [r for r in every if not r.get('id')]   # ISSUE-286: copies and problems not on Drive
            if not rows:
                if loose and remove_rows(loose):
                    self.data = model(profile)
                    self.draw()
                elif not loose:
                    xbmcgui.Dialog().notification(t('Delete'), t('Nothing of this season is on Google Drive'), xbmcgui.NOTIFICATION_INFO, 3000)
                return
            label = t('Season %d') % season if season else t('Specials')
            size = lf.size_text(sum(r['size'] for r in rows))
            if not __import__('win_dialogs').wrap(xbmcgui.Dialog()).yesno(t('Delete %s?') % label, t("%d episode (%s) goes to Google Drive's Trash for 30 days. Anything still copying or being prepared stops." if len(rows) == 1 else
                                            "%d episodes (%s) go to Google Drive's Trash for 30 days. Anything still copying or being prepared stops.") % (len(rows), size),
                                          nolabel=t('Cancel'), yeslabel=t('Delete %s') % label):
                return
            items = ld.items_from_rows(rows, self.data.get('upscale'))
            if delete_items(items, ask=False) is not None:
                if loose:
                    remove_rows(loose, ask=False)
                self.data = model(profile)
                self.draw()

        def select(self):
            # Board D: every episode of the show on Drive, ticked one by one (or Select All / Watched).
            import library_delete as ld
            rows = episodes_of(self.data, self.show)
            items = ld.items_from_rows(rows, self.data.get('upscale'),
                                       title=lambda r: (self.meta.get((r['season'], r['episode'])) or {}).get('title') or
                                       (r['name'] if r['name'] and r['name'].casefold() != self.show['title'].casefold() else t('Episode %d') % r['episode']))
            for item, r in zip(items, [r for r in rows if r.get('id')]):
                item.setdefault('thumb', (self.meta.get((r['season'], r['episode'])) or {}).get('thumb', ''))
                item.setdefault('num', 'E%d' % r['episode'])
                item.setdefault('season', r['season'])
                item.setdefault('episode', r['episode'])
            if not items:
                xbmcgui.Dialog().notification(t('Select'), t('Nothing of this show is on Google Drive yet'), xbmcgui.NOTIFICATION_INFO, 3000)
                return
            if open_select(items, self.show['title'], 'episode', watched=[i['id'] for i in items if i.get('watched')], tmdb=self.tmdb()):
                self.data = model(profile)
                self.draw()

        def onAction(self, action):
            code = action.getId()
            if code in (9, 10, 92, 110):
                # A long press is action 10 too (build 347): it never closes the page from a row.
                focus = self.getFocusId()
                if self.getProperty('menu'):
                    self.close_menu()
                elif code == 10 and os.name != 'nt' and (show_page.EP <= focus < show_page.EP + show_page.SLOTS or show_page.REPAIR <= focus < show_page.REPAIR + show_page.SLOTS):
                    return
                else:
                    self.finish()

        def onClick(self, control):
            if self.getProperty('menu'):
                # DEC-047 board C: while the menu is open only its rows (or the dimmed page, which closes it) answer.
                if show_page.MENU <= control < show_page.MENU + show_page.MENU_ITEMS and control - show_page.MENU < len(self.entries):
                    what = self.entries[control - show_page.MENU][0]
                    self.close_menu()
                    self.run_entry(what)
                else:
                    self.close_menu()
                return
            if control == show_page.BACK:
                # Build 347: the round back button had no action, so it took a swipe to leave a show.
                self.finish()
            elif show_page.SEASON <= control < show_page.SEASON + show_page.SEASONS and control - show_page.SEASON < len(self.seasons):
                self.season = self.seasons[control - show_page.SEASON]
                self.draw()
            elif show_page.EP <= control < show_page.EP + show_page.SLOTS and control - show_page.EP < len(self.episodes):
                if open_item(self.data, self.episodes[control - show_page.EP], self.show, episodes=self.episodes):
                    self.finish()
            elif control == show_page.SELECT:
                self.select()
            elif control == show_page.CHOOSE and getattr(self, 'choice_season', None):
                # DEC-049 board D -> board B for this season; the page shows the answer when it is back.
                xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,quality_choice,tmdb=%s,season=%d)' % (self.tmdb(), self.choice_season), True)
                self.data = model(profile)
                self.draw()
            elif control == show_page.MORE:
                self.open_menu()
            elif show_page.REPAIR <= control < show_page.REPAIR + show_page.SLOTS and control - show_page.REPAIR < len(self.episodes):
                row = self.episodes[control - show_page.REPAIR]
                if (self.tmdb(), row['season'], row['episode']) in self.searching():
                    # DEC-047 B2: ✕ stops this episode's search (library_repair_page checks before and during each lookup).
                    xbmcgui.Window(10000).setProperty('KodiIOS.RepairCancel', '%s:%d:%d' % (self.tmdb(), row['season'], row['episode']))
                    return
                act('repair' if not row.get('id') else 'retry', row, self.data, self.show, episodes=self.episodes)
                self.data = model(profile)
                self.draw()

    if 'freeup' in sys.argv[1:]:
        # Settings › AI Upscale › AI copies on Google Drive (DEC-044 board A2): straight to Free Up Space.
        open_freeup(model(profile))
        return
    if 'check' in sys.argv[1:]:
        # Settings › Library › Check Drive for problems: what older builds left, ticked, behind board D's alert.
        import library_delete as ld
        import drivelibrary
        state_dir = os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap')
        found = ld.drive_problems(drivelibrary.load_json(os.path.join(state_dir, 'drive-library.json'), {}))
        if not found:
            __import__('win_dialogs').wrap(xbmcgui.Dialog()).ok(t('Check Drive for problems'), t('Nothing to fix: no films saved as episodes, no episode twice, no empty '
                                'download folders. (This reads the Library\'s last look at Drive; Refresh Library first for the latest.)'))
            return
        open_select(found, t('Problems on Drive'), 'file', picked=[i['id'] for i in found])
        return
    window = Files(page.WINDOW, HERE, 'Default', '1080i')
    window.doModal()
    del window


if __name__ == '__main__':
    run()
