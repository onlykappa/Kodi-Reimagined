"""Library file manager L5 (DEC-043 board C3): automatic Repair of an episode that never arrived.

Owner, round 2: "a way for me to repair issues … make it hidden like in a menu"; board C3: "Repair looks this episode
up again in 1080p, takes the best version with seeds and adds it to your downloads. Nothing else changes."
It uses Build Season's automatic pick (season_sources.request, purpose 'queue'): no version question. The quality the
show's other episodes have is tried first, then any quality. library_repair_page.py runs it in its own script, so the
Library pages stay usable while it searches.
"""
import collections
from reimagined_words import t

KEYS = {'4k': '4k', '2160p': '4k', 'uhd': '4k', '1440p': '1440p', '1080p': '1080p', '720p': '720p', '480p': '480p', 'sd': 'sd'}


def quality_key(text):
    """'1080p HDR' / '2160p' / '4K' -> season_sources' key ('1080p', '4k'); '' when unknown."""
    for word in str(text or '').lower().replace('·', ' ').split():
        if word in KEYS:
            return KEYS[word]
    return ''


def qualities(rows):
    """What to try, in order: the show's most common quality among its ready episodes, then any (None)."""
    seen = collections.Counter(quality_key(r.get('quality')) for r in rows or () if r.get('id') and quality_key(r.get('quality')))
    first = [seen.most_common(1)[0][0]] if seen else []
    return first + [None]


def chosen(profile, tmdb, rows):
    """The quality to repair with (ISSUE-237, owner log f63389f1: Repair took "..._2.25x_1920x1080_alq-10", an uploader's
    upscale, because the show's ready episodes were 480p and the search ran at "any quality"). The quality the owner chose
    for the show (Build Season / Download All: episode_watch's planned episodes, then the show's strict preference) comes
    first; the show's ready episodes only when nothing was chosen. With a chosen quality the automatic pick takes a real one,
    or the best that exists as a fallback with one notice, so no "any quality" search follows it."""
    try:
        import episode_watch
        show = (episode_watch.load(profile).get('shows') or {}).get(str(tmdb)) or {}
    except Exception:
        show = {}
    planned = collections.Counter(quality_key(p.get('quality')) for p in (show.get('planned') or {}).values()
                                  if isinstance(p, dict) and quality_key(p.get('quality')))
    if planned:
        return planned.most_common(1)[0][0]
    preference = show.get('preference') or {}
    if preference.get('strict_quality') and quality_key(preference.get('quality')):
        return quality_key(preference.get('quality'))
    return qualities(rows)[0]


def tries_for(quality):
    """A chosen quality alone (its pick already falls back to the best available); nothing chosen: any quality."""
    return [quality] if quality else [None]


def repair(request, home, tmdb, title, season, episode, tries, log=lambda text: None):
    """Look the episode up again and queue the best version. Returns ('queued', quality or 'any') or ('none', why)."""
    why = t('No version with seeds was found for it.')
    for quality in tries:
        try:
            result = request(home, tmdb, season, episode, 'queue', quality, title=title)
        except RuntimeError as error:   # another search holds the lane: say so rather than wait
            return 'none', str(error)
        except Exception as error:
            log('Kodi iOS repair: S%02dE%02d %s failed (%s)' % (season, episode, quality or 'any', type(error).__name__))
            why = t('The search did not finish. Try again in a moment.')
            continue
        if result.get('queued'):
            log('Kodi iOS repair: S%02dE%02d queued (%s)' % (season, episode, quality or 'any quality'))
            return 'queued', quality or 'any'
        if result.get('held'):   # DEC-049: no real version of the chosen quality; the season asks the owner once
            log('Kodi iOS repair: S%02dE%02d waits for the quality choice' % (season, episode))
            return 'held', t('Waiting for your choice')
        log('Kodi iOS repair: S%02dE%02d nothing at %s' % (season, episode, quality or 'any quality'))
    return 'none', why


SEARCHING, CANCEL = 'KodiIOS.Repairing', 'KodiIOS.RepairCancel'


def mark_searching(home, keys, add=True):
    """DEC-047 B2: Window(Home).Property(KodiIOS.Repairing) lists 'tmdb:season:episode' of the episodes Repair is looking
    up (the show page reads it every 2 s)."""
    now = [k for k in str(home.getProperty(SEARCHING) or '').split(';') if k]
    now = (now + [k for k in keys if k not in now]) if add else [k for k in now if k not in keys]
    home.setProperty(SEARCHING, ';'.join(now))


def cancelled(home, key):
    """The ✕ on the show page asked this episode's search to stop."""
    return key in str(home.getProperty(CANCEL) or '').split(';')


def clear_cancel(home, keys):
    left = [k for k in str(home.getProperty(CANCEL) or '').split(';') if k and k not in keys]
    home.setProperty(CANCEL, ';'.join(left))


def script_args(tmdb, title, rows, quality):
    """RunScript arguments for library_repair_page: one season's episodes, 'episodes=1;5;9'."""
    clean = lambda text: str(text).replace(',', ' ')
    pairs = sorted({(int(r['season']), int(r['episode'])) for r in rows})
    return ['tmdb=%s' % clean(tmdb), 'title=%s' % clean(title), 'quality=%s' % (quality or ''),
            'episodes=%s' % ';'.join('%d:%d' % pair for pair in pairs)]


def episodes_arg(text):
    """'1:5;1:9' -> [(1, 5), (1, 9)]."""
    out = []
    for part in str(text or '').split(';'):
        season, _, episode = part.partition(':')
        if season.isdigit() and episode.isdigit():
            out.append((int(season), int(episode)))
    return out


def args(text):
    """RunScript arguments 'key=value' -> dict."""
    out = {}
    for item in text:
        key, _, value = str(item).partition('=')
        out[key] = value
    return out
