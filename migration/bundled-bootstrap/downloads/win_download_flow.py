"""Windows: the download path's pick cards (boards download-1, 3, 5) wired to the data download.py and season_sources.py already have.

Pure helpers (testable without Kodi) plus three thin callers. Each caller returns None when the card cannot be used, so the old flow runs unchanged on any other system; a cancelled
card is a real answer ('' for a season, [] never: episodes return None only on failure and 'cancel' on Close).
Plain Python 3.8.
"""
import datetime
import json
import diagnostics
from reimagined_words import t
import diagnostics

CANCEL = 'cancel'


def seasons_from(files, today=None):
    """[(season number, episodes, aired?)] from a TMDb Helper `info=seasons` listing (a Files.GetDirectory result), in season order; specials (season 0) skipped."""
    today = today or datetime.date.today()
    out = {}
    for row in files or []:
        try:
            number = int(row.get('season') or 0)
        except (TypeError, ValueError):
            continue
        if number <= 0:
            continue
        try:
            total = int(row.get('episode') or 0)
        except (TypeError, ValueError):
            total = 0
        stamp = str(row.get('premiered') or row.get('firstaired') or row.get('aired') or '')[:10]
        aired = True
        if stamp:
            try:
                aired = datetime.date(*[int(x) for x in stamp.split('-')]) <= today
            except (TypeError, ValueError):
                aired = True
        out[number] = (number, total, aired)
    return [out[k] for k in sorted(out)]


def season_listing_path(tmdb):
    return 'plugin://plugin.video.themoviedb.helper/?info=seasons&tmdb_id=%s&tmdb_type=tv' % tmdb


def list_seasons(rpc, tmdb):
    """Ask TMDb Helper for the show's seasons. rpc: callable taking a JSON string and returning one (xbmc.executeJSONRPC)."""
    answer = json.loads(rpc(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory', 'params': {
        'directory': season_listing_path(tmdb), 'media': 'video', 'properties': ['season', 'episode', 'premiered', 'title']}})))
    return seasons_from(answer.get('result', {}).get('files'))


def episode_rows(choices, owned):
    """choices [(number, label)], owned [bool] -> rows for the select-episodes card (board 3)."""
    rows = []
    for (number, label), have in zip(choices, owned):
        name = label.split('. ', 1)[1] if label.startswith('%d. ' % number) else label
        rows.append({'lead': str(number), 'label': name, 'detail': t('Downloaded') if have else '', 'kind': 'done' if have else '', 'owned': bool(have)})
    return rows


def _page_is(xbmc, tmdb, title):
    """True when the focused item is the one being downloaded (same TMDb id or same name). A download started from elsewhere (Home's hero, a search) must not borrow whatever is focused."""
    if not title and not tmdb:
        return True
    try:
        for label in ('ListItem.UniqueID(tmdb)', 'ListItem.Property(tvshow.tmdb_id)', 'ListItem.Property(tmdb_id)'):
            if tmdb and str(xbmc.getInfoLabel(label) or '') == str(tmdb):
                return True
        mine = str(title or '').strip().lower()
        return bool(mine) and mine in [str(xbmc.getInfoLabel(l) or '').strip().lower() for l in ('ListItem.TVShowTitle', 'ListItem.Title', 'ListItem.Label')]
    except Exception:
        return False


def poster_for(xbmc, tmdb, title=''):
    """The show's poster for the pick cards: the page's own picture when the focused item is this show, else TMDb's by id (saved as a file; cached after the first time). '' when unknown."""
    for label in () if not _page_is(xbmc, tmdb, title) else ('ListItem.Art(tvshow.poster)', 'ListItem.Art(poster)', 'Container(50).ListItem.Art(tvshow.poster)'):
        try:
            value = xbmc.getInfoLabel(label)
        except Exception:
            value = ''
        if value:
            return value
    try:
        import own_play
        return str((own_play.page_art({'tmdb': str(tmdb or ''), 'type': 'episode'})[0] or {}).get('poster') or '')      # a show's id: asked as a show (a film with the same number is another picture)
    except Exception:
        return ''


def pick_season(xbmc, title, tmdb, poster, owned_count):
    """Board 1, with its loading and failed screens. -> the season number as a string, CANCEL, or None when the card cannot open (the caller then shows the notice card)."""
    import os
    if os.name != 'nt':
        return None
    try:
        import win_pick
        box = {}

        def load():
            seasons = list_seasons(xbmc.executeJSONRPC, tmdb)
            if not seasons:
                raise ValueError('no seasons')
            box['seasons'] = seasons
            return win_pick.season_rows([(n, total, owned_count(n, total) if aired else 0, aired) for n, total, aired in seasons])
        index, _ = win_pick.season_loading(title, load, poster)
        if index < 0 or 'seasons' not in box:
            return CANCEL
        return str(box['seasons'][index][0])
    except Exception as error:
        xbmc.log('Kodi iOS download: season card unavailable (%s: %s)' % (type(error).__name__, diagnostics.error_text(error)), xbmc.LOGWARNING)
        return None


def pick_episodes_loading(xbmc, title, season, choices, quick, poster):
    """Board 3, with its loading and failed screens; the ownership marks are worked out while the card says Loading. -> (ticked indexes, CANCEL or None when the card cannot open, owned list)."""
    import os
    if os.name != 'nt':
        return None, None
    box = {}
    try:
        import win_pick

        def load():
            box['owned'] = [bool(quick(n)) for n, label in choices]
            return episode_rows(choices, box['owned'])
        answer, _ = win_pick.episodes_loading(title, season, load, poster)
        return (CANCEL if answer is None else answer), box.get('owned')
    except Exception as error:
        xbmc.log('Kodi iOS download: episode card unavailable (%s: %s)' % (type(error).__name__, diagnostics.error_text(error)), xbmc.LOGWARNING)
        return None, box.get('owned')


def pick_episodes(xbmc, title, season, choices, owned, poster):
    """Board 3. -> list of ticked indexes, CANCEL, or None when the card is unavailable."""
    import os
    if os.name != 'nt':
        return None
    try:
        import win_pick
        answer = win_pick.episodes(title, season, episode_rows(choices, owned), poster)
        return CANCEL if answer is None else answer
    except Exception as error:
        xbmc.log('Kodi iOS download: episode card unavailable (%s: %s)' % (type(error).__name__, diagnostics.error_text(error)), xbmc.LOGWARNING)
        return None


def pick_versions(xbmc, title, season, rows, poster):
    """Board 5. rows from season_sources.window_rows. -> the chosen row index, CANCEL, or None when the card is unavailable."""
    import os
    if os.name != 'nt':
        return None
    try:
        import win_pick
        index = win_pick.versions(title, season, rows, poster)
        return CANCEL if index < 0 else index
    except Exception as error:
        xbmc.log('Kodi iOS download: versions card unavailable (%s: %s)' % (type(error).__name__, diagnostics.error_text(error)), xbmc.LOGWARNING)
        return None
