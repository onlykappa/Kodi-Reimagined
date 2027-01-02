"""What a hand download (Download > Choose episodes) is for, told to the cloud route (owner, 2026-11-30: a Naruto episode copied to Drive twice, once under Movies).

The torrent Elementum returns for an episode often has no S01E01 in its name ("[Erai-raws] Naruto - 001 [480p]"), so the route took it for a movie. download.py now says
which show, season and episode it asked for; the route uses that only for a torrent whose name holds the show's title and only for five minutes.
"""
import json
import re
import time

KEY = 'KodiIOS.DownloadFor'
LIFETIME = 300


def say(window, title, tmdb, season, episode, now=None):
    window.setProperty(KEY, json.dumps({'title': str(title), 'tmdb': str(tmdb), 'season': str(season), 'episode': str(episode), 'time': time.time() if now is None else now}))


def clear(window):
    window.clearProperty(KEY)


def _words(text):
    return re.sub(r'[^a-z0-9]+', ' ', str(text).lower()).split()


def asked(window, name, now=None):
    """{'title','tmdb','season','episode'} when a recent hand download for a show whose title is in the torrent's name is waiting, else {}."""
    now = time.time() if now is None else now
    try:
        said = json.loads(window.getProperty(KEY) or '{}')
        if not 0 <= now - float(said.get('time') or 0) < LIFETIME or not said.get('tmdb') or not said.get('episode'):
            return {}
    except (ValueError, TypeError, AttributeError):
        return {}
    wanted = _words(said.get('title'))
    have = ' ' + ' '.join(_words(name)) + ' '
    if not wanted or (' ' + ' '.join(wanted) + ' ') not in have:
        return {}
    return {'title': said['title'], 'tmdb': said['tmdb'], 'season': said['season'], 'episode': said['episode']}
