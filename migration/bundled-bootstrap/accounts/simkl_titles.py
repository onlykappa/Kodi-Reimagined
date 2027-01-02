"""A film's or an episode's name, pictures and length from TMDb, for a title Simkl knows and this device does not (it was started on another device).

Simkl keeps a place as a percentage, so without a length there is no place: a title TMDb gives no running time for is left out and asked again at a later
sync. The words come in the chosen language (reimagined_words), the requests carry the app's name (web_name). Plain Python 3.8."""
import json
import urllib.parse

SECONDS = 8      # one request
PICTURES = ('poster', 'fanart', 'clearlogo')


def finder(key=None, get=None):
    """-> details(row) for simkl_sync.pull_resume: {'title', 'tvshowtitle', 'year', 'art', 'total' (seconds)} or None. `key`, `get(url) -> text`: for tests."""
    import drivelibrary
    if key is None:
        import source_match
        key = source_match.tmdb_key() or ''
    if get is None:
        import web_name

        def get(url):
            with web_name.urlopen(url, timeout=SECONDS) as answer:
                return answer.read().decode('utf-8')

    def details(row):
        tmdb = str((row.get('ids') or {}).get('tmdb') or '')
        if not key or not tmdb.isdigit():
            return None
        seen = []

        def keep(url):
            text = get(url)
            seen.append(json.loads(text))
            return text

        def first(name):
            return next((data.get(name) for data in seen if isinstance(data, dict) and data.get(name)), None)

        if row.get('kind') == 'movie':
            found = drivelibrary.movie_details(tmdb, key, {}, keep)
            minutes, title, show = first('runtime'), found.get('name'), ''
            art = {name: found[name] for name in PICTURES if found.get(name)}
        else:
            found = drivelibrary.show_details(tmdb, key, {}, keep)
            if not found.get('name'):
                return None
            url = drivelibrary.TMDB + '/tv/%s/season/%d/episode/%d?' % (tmdb, int(row['season']), int(row['episode'])) + urllib.parse.urlencode({'api_key': key})
            episode = drivelibrary.words().tmdb(get, url)
            usual = first('episode_run_time')
            minutes = episode.get('runtime') or (usual[0] if isinstance(usual, list) else None)
            show = found['name']
            title = episode.get('name') or show
            art = {'tvshow.' + name: found[name] for name in PICTURES if found.get(name)}
        if not title or not minutes:
            return None
        return {'title': title, 'tvshowtitle': show, 'year': found.get('year') or '', 'art': art, 'total': float(minutes) * 60}

    return details
