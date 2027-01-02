"""Which titles a check asks for (repair system part 8, 1.4). Python 3.8, no Kodi.

In this order: the title that worked last on this site; one that is popular this week (TMDb's trending list, the home rows' "Trending"), not asked there lately;
then the fixed ones. A title the site did not have is not asked again soon. The check still asks for at most three, the next only when the one before had nothing.
A small file in the app's data folder keeps the name and year of the titles that were used, never anything the person searched for."""
import json
import os
import time

import title_log

FILE = 'provider-test-titles.json'
KEEP = 200
SOON = 7 * 86400          # "lately"


def path(folder):
    return os.path.join(str(folder), FILE)


def known(folder):
    """{'movie:949': the title's values}."""
    try:
        with open(path(folder), encoding='utf-8') as handle:
            data = json.loads(handle.read(131072))
        return {k: v for k, v in data.items() if isinstance(v, dict) and v.get('title') and v.get('tmdb')}
    except (OSError, ValueError, AttributeError):
        return {}


def remember(folder, label, values):
    """Keep the names of titles that were asked. Never raises."""
    from file_lock import replace
    if not (folder and values):
        return
    try:
        data = known(folder)
        for one in values:
            key = '%s:%s' % (label, one.get('tmdb'))
            data.pop(key, None)
            data[key] = dict(one)
        os.makedirs(str(folder), exist_ok=True)
        with open(path(folder) + '.tmp', 'w', encoding='utf-8') as handle:
            json.dump(dict(list(data.items())[-KEEP:]), handle, separators=(',', ':'))
        replace(path(folder) + '.tmp', path(folder))
    except OSError:
        pass


def popular(label, get=None, key=None):
    """This week's trending titles of the kind, as the check's values; [] when TMDb cannot be reached."""
    import source_match
    key = source_match.tmdb_key() if key is None else key
    movie = label == 'movie'
    data = source_match.tmdb_get('/trending/%s/week' % ('movie' if movie else 'tv'), {}, key, get) or {}
    out = []
    for item in data.get('results') or []:
        if not isinstance(item, dict):
            continue
        anime = item.get('original_language') == 'ja' and 16 in (item.get('genre_ids') or [])
        title, date = item.get('title' if movie else 'name'), str(item.get('release_date' if movie else 'first_air_date') or '')
        if not (title and item.get('id') and date[:4].isdigit()) or (label == 'anime') != anime:
            continue
        values = {'type': 'movie' if movie else 'episode', 'title': title, 'year': date[:4], 'tmdb': str(item['id'])}
        if not movie:
            values.update(season='1', episode='1')
        if anime:
            values['anime'] = '1'
        out.append(values)
    return out


def with_imdb(values, get=None, key=None):
    """Some sites take an IMDb id only: TMDb's own, never a made-up one."""
    import source_match
    key = source_match.tmdb_key() if key is None else key
    kind = 'movie' if values['type'] == 'movie' else 'tv'
    ids = source_match.tmdb_get('/%s/%s/external_ids' % (kind, values['tmdb']), {}, key, get) or {}
    return dict(values, imdb=ids['imdb_id']) if ids.get('imdb_id') else values


def order(folder, provider, label, fixed, trending=None, now=None):
    """The titles to try, best first. `fixed`: the built-in ones of this kind. `trending()`: this week's."""
    now = time.time() if now is None else now
    rows = [r for r in title_log.load(folder).get(provider, []) if r[1] == label] if folder else []
    absent = {r[0] for r in rows if not r[3] and now - r[2] < SOON}
    lately = {r[0] for r in rows if now - r[2] < SOON}
    names = known(folder) if folder else {}
    built_in = {str(v.get('tmdb')): v for v in fixed}
    out = []
    for row in sorted((r for r in rows if r[3]), key=lambda r: -r[2]):
        values = built_in.get(row[0]) or names.get('%s:%s' % (label, row[0]))
        if values:
            out.append(values)
            break
    for values in (trending() if trending else []):
        if values['tmdb'] not in lately and values['tmdb'] not in {v.get('tmdb') for v in out}:
            out.append(values)
            break
    out += [v for v in fixed if v.get('tmdb') not in {x.get('tmdb') for x in out}]
    return [v for v in out if str(v.get('tmdb')) not in absent] or list(fixed)


def choose(folder, provider, label, fixed):
    """order() with this week's list, the IMDb id filled in. Never raises: the fixed titles are always there."""
    try:
        def trending():
            return [with_imdb(v) for v in popular(label)[:3]]
        return order(folder, provider, label, fixed, trending)
    except Exception:      # noqa: BLE001
        return list(fixed)


def clear(folder):
    """The Clear button: the titles and what each provider gave for them."""
    for where in (path(folder), title_log.path(folder)):
        try:
            os.remove(where)
        except OSError:
            pass
