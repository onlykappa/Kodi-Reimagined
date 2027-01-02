"""Live TV, part 3: details for the film or episode on a channel, from TMDb through TMDb Helper (owner, 2026-12-04: "ensure meta data is pulled for tvs thru tmdb helper").
`rpc(directory) -> [item dicts]` is injected (Kodi: Files.GetDirectory on a TMDb Helper search); no Kodi imports here. A match is shown only when the title agrees exactly
(ignoring case and punctuation) and the year agrees for a film; a guide title that is vague gets no details rather than the wrong ones. Answers (also "no match") are
kept in live_cache/tmdb.json so a title is asked about once."""
import json
import os
import re
import urllib.parse

CACHE = os.path.join('live_cache', 'tmdb.json')
SEARCH = 'plugin://plugin.video.themoviedb.helper/?info=search&tmdb_type=%s&query=%s%s'
KEEP = 4000          # titles remembered


def norm(text):
    return re.sub(r'[^a-z0-9]+', ' ', str(text or '').lower()).strip()


def _year(item):
    value = item.get('year') or str(item.get('premiered') or item.get('firstaired') or '')[:4]
    return str(value or '')[:4]


def _pick(items, title, year, strict_year):
    for item in items:
        if norm(item.get('title') or item.get('label')) != norm(title):
            continue
        y = _year(item)
        if strict_year and year and y and y != str(year):
            continue
        return item
    return None


def _result(item, kind, hint):
    poster = (item.get('art') or {}).get('poster') or (item.get('art') or {}).get('thumb') or ''
    return {'kind': kind, 'title': item.get('title') or item.get('label') or hint[1], 'year': _year(item), 'rating': round(float(item.get('rating') or 0), 1),
            'plot': (item.get('plot') or '').strip(), 'poster': poster, 'genre': ', '.join(item.get('genre') or [])[:60],
            'runtime': int(item.get('runtime') or 0)}


def lookup(hint, rpc):
    """hint from live_playlist.match_hint -> a result dict, or None when TMDb has no confident match."""
    if not hint:
        return None
    kind, title, year = hint[0], hint[1], hint[2]
    kinds = ('movie', 'tv') if kind == 'either' else (kind,)
    for k in kinds:
        extra = ('&year=%s' % year) if (year and k == 'movie') else ''
        try:
            items = rpc(SEARCH % (k, urllib.parse.quote(title), extra)) or []
        except Exception:
            continue
        item = _pick(items, title, year, strict_year=(k == 'movie'))
        if item:
            return _result(item, k, hint)
    return None


def line(result, hint):
    """'2019 · ★ 7.2' for a film, 'S2 E5 · ★ 8.1' for an episode."""
    if not result:
        return ''
    star = ('★ %.1f' % result['rating']) if result.get('rating') else ''
    if result['kind'] == 'tv' and hint and hint[3]:
        lead = 'S%d E%d' % (hint[3], hint[4])
    else:
        lead = result.get('year') or ''
    return ' · '.join(x for x in (lead, star) if x)


def meta(result, hint):
    """The sheet's second line: '2019 · ★ 7.2 · 1 h 52 min · Drama'."""
    if not result:
        return ''
    out = [x for x in line(result, hint).split(' · ') if x]
    if result.get('runtime'):
        mins = result['runtime'] // 60 if result['runtime'] > 600 else result['runtime']   # Kodi gives seconds; some add-ons minutes
        out.append('%d h %02d min' % (mins // 60, mins % 60) if mins >= 60 else '%d min' % mins)
    if result.get('genre'):
        out.append(result['genre'].split(',')[0])
    return ' · '.join(out)


def load(profile):
    try:
        with open(os.path.join(profile, CACHE), encoding='utf-8') as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save(profile, data):
    os.makedirs(os.path.join(profile, 'live_cache'), exist_ok=True)
    if len(data) > KEEP:
        data = dict(list(data.items())[-KEEP:])
    tmp = os.path.join(profile, CACHE + '.tmp')
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f)
    os.replace(tmp, os.path.join(profile, CACHE))


def key_of(hint):
    return '|'.join(str(x) for x in hint[:3])


def cached(profile_cache, hint):
    """(known, result): `known` is False when this title was never asked about."""
    k = key_of(hint)
    return (k in profile_cache), profile_cache.get(k)


def fill(profile, hints, rpc, limit=30):
    """Ask TMDb about hints not in the cache yet (at most `limit` per call); returns how many were asked. Run from a thread, never from the page's main loop."""
    cache = load(profile)
    asked = 0
    for hint in hints:
        if hint and key_of(hint) not in cache and asked < limit:
            cache[key_of(hint)] = lookup(hint, rpc)
            asked += 1
    if asked:
        save(profile, cache)
    return asked
