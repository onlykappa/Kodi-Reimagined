"""Windows: the download path's pick cards (boards download-1, 3, 5) wired to the data download.py and season_sources.py already have.

Pure helpers (testable without Kodi) plus three thin callers. Each caller returns None when the card cannot be used, so the old flow runs unchanged on any other system; a cancelled
card is a real answer ('' for a season, [] never: episodes return None only on failure and 'cancel' on Close).
Plain Python 3.8.
"""
import datetime
import json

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
        rows.append({'lead': str(number), 'label': name, 'detail': 'Downloaded' if have else '', 'kind': 'done' if have else '', 'owned': bool(have)})
    return rows


def pick_season(xbmc, title, tmdb, poster, owned_count):
    """Board 1. -> the season number as a string, CANCEL, or None when the card or the list is unavailable (the caller then falls back)."""
    import os
    if os.name != 'nt':
        return None
    try:
        import win_pick
        seasons = list_seasons(xbmc.executeJSONRPC, tmdb)
        if not seasons:
            return None
        rows = win_pick.season_rows([(n, total, owned_count(n, total) if aired else 0, aired) for n, total, aired in seasons])
        index = win_pick.season(title + ('' if len(seasons) < 13 else ' \u00b7 %d seasons' % len(seasons)), rows, poster)
        return CANCEL if index < 0 else str(seasons[index][0])
    except Exception as error:
        xbmc.log('Kodi iOS download: season card unavailable (%s: %s)' % (type(error).__name__, error), xbmc.LOGWARNING)
        return None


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
        xbmc.log('Kodi iOS download: episode card unavailable (%s: %s)' % (type(error).__name__, error), xbmc.LOGWARNING)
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
        xbmc.log('Kodi iOS download: versions card unavailable (%s: %s)' % (type(error).__name__, error), xbmc.LOGWARNING)
        return None
