"""Subtitles for every movie and episode (owner, 2026-11-12: "Ensure we have a system for all shows and movies").

Podnapisi (the only source until build 280) stopped resolving: owner log 94605e4b asked Cloudflare (1.1.1.1, 1.0.0.1)
and Google (8.8.8.8) over HTTPS for www.podnapisi.net, IPv4 and IPv6, and none had an address. The reliable services
today need a free key, so the app asks, in order:

- SubDL (subdl.com; free key: 2,000 searches and 50 downloads a day): GET https://api.subdl.com/api/v1/subtitles with
  api_key, film_name or tmdb_id, type movie|tv, season_number/episode_number, year, languages (EN, ES...); the answer
  has subtitles[] {release_name, name, lang, url, season, episode, hi}; the file is the zip at https://dl.subdl.com<url>.
- OpenSubtitles (opensubtitles.com; free API key, 5 downloads a day, 20 with a free account): GET
  https://api.opensubtitles.com/api/v1/subtitles (Api-Key and User-Agent headers; query parameters in alphabetical
  order, lower case, or the API redirects) with query or tmdb_id/parent_tmdb_id, season_number, episode_number, year,
  languages; data[].attributes {release, language, hearing_impaired, files[{file_id, file_name}]}; POST /download
  {file_id} answers {link, remaining}; the link is the subtitle file itself.
- Podnapisi is no longer asked (it does not resolve; each search waited 32 s for it, owner log 20b1ca76).

With no key at all (the PC since Version 1.3, Sir 2026-12-24: "no account would be sick"; the phones since 1.5, Sir 2026-12-28) one more source is asked: the public OpenSubtitles server of a
Stremio add-on (the one a4kSubtitles calls "OpenSubtitles Quick"): GET <FREE>movie/<tt>.json or series/<tt>:<season>:<episode>.json answers
subtitles[] {id, url, lang (three letters)}. It is not OpenSubtitles' own service and names no owner: it may stop at any time. It knows titles by IMDb
id only, so TMDb is asked for that first; it matches the title or episode, never the exact file.

Keys live only on the phone (profile/addon_data/service.kodi.ios.bootstrap/subtitle-keys.json), never in Git. A
search runs every source that has a key, ranks all results together against the playing file (track_menu.rank) and
the best one is downloaded; when it fails, the next one is tried. These API shapes come from the services' public
documentation; this sandbox cannot reach either site, so the phone's log ('Kodi iOS subtitles' lines) is the check.
"""
import json
import os
import re
import urllib.parse

import subtitle_match
import track_menu as tm

SUBDL = 'https://api.subdl.com/api/v1/subtitles'
SUBDL_FILES = 'https://dl.subdl.com'
OPENSUBS = 'https://api.opensubtitles.com/api/v1'
UA = 'KodiIOS v1.0'
FREE = 'https://opensubtitles-v3.strem.io/subtitles/'
FREE_HOST = '.strem.io'     # a download is only taken from the same place
FREE_LIMIT = 30
TMDB = 'https://api.themoviedb.org/3'
KEYS_FILE = 'subtitle-keys.json'
KEY_NAMES = ('subdl', 'opensubtitles', 'opensubtitles_user', 'opensubtitles_password')


def load_keys(folder):
    try:
        with open(os.path.join(folder, KEYS_FILE), encoding='utf-8') as f:
            data = json.load(f)
        return {k: str(data.get(k) or '').strip() for k in KEY_NAMES}
    except (OSError, ValueError, AttributeError):
        return {k: '' for k in KEY_NAMES}


def save_keys(folder, keys):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, KEYS_FILE)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump({k: str(keys.get(k) or '').strip() for k in KEY_NAMES}, f)
    os.replace(tmp, path)
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def sources(keys):
    """The sources a search uses, best first."""
    out = []
    if keys.get('subdl'):
        out.append('subdl')
    if keys.get('opensubtitles'):
        out.append('opensubtitles')
    # Podnapisi is no longer asked: its name does not resolve anywhere, and each search waited 32 s for it to fail
    # (owner log 20b1ca76).
    if not out:
        out.append('free')
    return out


# --- SubDL -----------------------------------------------------------------------------------------------------------
# How the services write a language that is not its two letters.
SUBDL_CODES = {'pb': 'BR_PT,PT', 'pt': 'PT,BR_PT', 'zt': 'ZH_BG,ZH'}
OS_CODES = {'pb': 'pt-br,pt-pt', 'pt': 'pt-br,pt-pt', 'zh': 'zh-cn,zh-tw', 'zt': 'zh-cn,zh-tw'}


def _said(said, lang):
    """The language of a result: what the service says, the one asked for when it says nothing, '' when it is another."""
    code = subtitle_match.language(said) if said else lang
    return code if code and subtitle_match.base(code) == subtitle_match.base(lang) else ''


def _elsewhere(said, lang):
    """True when the service says the other country: the services have a code for each, so here 'PT' is Portugal's."""
    return bool(said) and subtitle_match.language(said) != subtitle_match.language(lang)


def subdl_url(key, lang, title, year=None, season=None, episode=None, tmdb_id=None):
    q = {'api_key': key, 'languages': SUBDL_CODES.get(lang, lang.upper()), 'subs_per_page': 30}
    if tmdb_id:
        q['tmdb_id'] = tmdb_id
    else:
        q['film_name'] = title
    if season is not None and episode:      # season 0: the specials
        q.update(type='tv', season_number=int(season), episode_number=int(episode))
    else:
        q['type'] = 'movie'
        if year:
            q['year'] = int(year)
    return SUBDL + '?' + urllib.parse.urlencode(q)


def subdl_parse(body, lang, season=None, episode=None):
    try:
        data = json.loads(body if isinstance(body, str) else body.decode('utf-8', 'replace'))
    except ValueError:
        return []
    if not isinstance(data, dict) or data.get('status') is False:
        return []
    out = []
    for s in data.get('subtitles') or []:
        url = s.get('url')
        if not url:
            continue
        said = _said(s.get('lang'), lang)
        if not said:
            continue
        number = s.get('season') if s.get('episode') not in (None, '', 0, '0') else None      # a pack's own numbers may be zeros
        if season is not None and episode and number not in (None, '') and str(number) != str(int(season)):
            continue
        # A season pack's zip has every episode; only take one that is this episode (or a whole-season pack).
        if season is not None and episode and s.get('episode') not in (None, '', 0, '0') and str(s.get('episode')) != str(int(episode)):
            continue
        releases = [str(r) for r in ([s.get('release_name')] + list(s.get('releases') or []) + [s.get('name')]) if r]
        out.append({'source': 'subdl', 'other_country': _elsewhere(s.get('lang'), lang), 'id': url, 'releases': releases, 'language': said, 'impaired': bool(s.get('hi')) or subtitle_match.impaired({'releases': releases}),
                    'forced': subtitle_match.forced({'releases': releases}),
                    'episode_match': bool(season is not None and episode and str(s.get('episode')) == str(int(episode)))})
    return out


def subdl_fetch(get, result, season=None, episode=None):
    return tm.subtitle_from_zip(get(SUBDL_FILES + result['id']), season, episode, loose=bool(result.get('episode_match')))


# --- OpenSubtitles ---------------------------------------------------------------------------------------------------
def os_headers(keys, token=''):
    h = {'Api-Key': keys['opensubtitles'], 'User-Agent': UA, 'Accept': 'application/json'}
    if token:
        h['Authorization'] = 'Bearer ' + token
    return h


def os_url(lang, title, year=None, season=None, episode=None, tmdb_id=None):
    q = {'languages': OS_CODES.get(lang, lang)}
    if season is not None and episode:
        q.update(season_number=int(season), episode_number=int(episode))
        if tmdb_id:
            q['parent_tmdb_id'] = tmdb_id
        else:
            q['query'] = title.lower()
        q['type'] = 'episode'
    else:
        if tmdb_id:
            q['tmdb_id'] = tmdb_id
        else:
            q['query'] = title.lower()
        q['type'] = 'movie'
        if year:
            q['year'] = int(year)
    # The API redirects unless the parameters are sorted and lower case.
    return OPENSUBS + '/subtitles?' + urllib.parse.urlencode(sorted(q.items()))


def _os_file(files, season, episode):
    """The file of a result for this episode, or for the whole film; None when there are several and none of them says it."""
    files = [f for f in files if f.get('file_id')]
    if len(files) < 2:
        return files[0] if files else None
    if season is None or not episode:
        return None      # a film in parts
    return next((f for f in files if subtitle_match.episode_identity(f.get('file_name')) == (int(season), int(episode))), None)


def os_parse(body, lang, season=None, episode=None):
    try:
        data = json.loads(body if isinstance(body, str) else body.decode('utf-8', 'replace'))
    except ValueError:
        return []
    out = []
    for d in (data or {}).get('data') or []:
        a = d.get('attributes') or {}
        said = _said(a.get('language'), lang)
        if not said:
            continue
        file = _os_file(a.get('files') or [], season, episode)
        if not file:
            continue
        releases = [str(r) for r in (a.get('release'), file.get('file_name')) if r]
        out.append({'source': 'opensubtitles', 'other_country': _elsewhere(a.get('language'), lang), 'fps': a.get('fps') or 0, 'id': str(file['file_id']), 'releases': releases, 'language': said,
                    'impaired': bool(a.get('hearing_impaired')) or subtitle_match.impaired({'releases': releases}),
                    'forced': bool(a.get('foreign_parts_only')) or subtitle_match.forced({'releases': releases})})
    return out


def os_token(post, keys):
    """A user token when the owner saved an OpenSubtitles account (20 downloads a day instead of 5), else ''."""
    if not (keys.get('opensubtitles_user') and keys.get('opensubtitles_password')):
        return ''
    try:
        answer = json.loads(post(OPENSUBS + '/login', json.dumps({'username': keys['opensubtitles_user'],
                                                                   'password': keys['opensubtitles_password']}).encode(),
                                 dict(os_headers(keys), **{'Content-Type': 'application/json'})).decode('utf-8', 'replace'))
        return answer.get('token') or ''
    except Exception:
        return ''


def os_fetch(get, post, keys, result):
    token = os_token(post, keys)
    answer = json.loads(post(OPENSUBS + '/download', json.dumps({'file_id': int(result['id'])}).encode(),
                             dict(os_headers(keys, token), **{'Content-Type': 'application/json'})).decode('utf-8', 'replace'))
    link = answer.get('link')
    if not link:
        raise ValueError('OpenSubtitles gave no download link (%s left today)' % answer.get('remaining', '?'))
    data = get(link)
    name = urllib.parse.urlsplit(link).path.rsplit('/', 1)[-1] or 'subtitle.srt'
    if not name.lower().endswith(('.srt', '.ass', '.ssa', '.vtt', '.sub')):
        name += '.srt'
    return name, data


# --- no key (PC) ------------------------------------------------------------------------------------------------------
def _plain(text):
    return re.sub(r'\W+', '', str(text or '').lower())


def free_imdb(get, title, year=None, episode=None, tmdb_id=None):
    """The IMDb id ('tt...') of the movie, or of the episode's show; '' when TMDb does not know it for certain. An episode's `tmdb_id` is only
    believed when its name is the show's: some callers hold the episode's own number."""
    import reimagined_words
    import source_match
    key = source_match.tmdb_key()
    if not key:
        return ''
    kind = 'tv' if episode else 'movie'
    languages = [''] + [code for code in [reimagined_words.tmdb_language()] if code]      # Kodi's labels may be translated

    def ask(path, language='', **query):
        query['api_key'] = key
        if language:
            query['language'] = language
        try:
            return json.loads(get(TMDB + path + '?' + urllib.parse.urlencode(query), None).decode('utf-8', 'replace'))
        except Exception:
            return {}

    def named(item):
        return _plain(title) in {_plain(item.get(k)) for k in ('name', 'title', 'original_name', 'original_title')} - {''}

    def details(ident, language=''):
        return ask('/%s/%s' % (kind, ident), language, append_to_response='external_ids')

    found = {}
    if tmdb_id:
        for language in languages:
            found = details(tmdb_id, language)
            if found.get('external_ids') and (kind == 'movie' or named(found)):
                break
            found = {}
    if not found and title:
        extra = {'year': year} if year and kind == 'movie' else {}
        for language in languages:
            match = next((r for r in ask('/search/' + kind, language, query=title, **extra).get('results') or [] if named(r)), None)
            if match:
                found = details(match['id'])
                break
    imdb = str((found.get('external_ids') or {}).get('imdb_id') or '')
    return imdb if imdb.startswith('tt') else ''


def free_url(imdb, season=None, episode=None):
    if season is not None and episode:
        return '%sseries/%s:%d:%d.json' % (FREE, imdb, int(season), int(episode))
    return '%smovie/%s.json' % (FREE, imdb)


def _free_link(url):
    parts = urllib.parse.urlsplit(str(url or ''))
    return parts.scheme == 'https' and str(parts.hostname or '').endswith(FREE_HOST)


def free_parse(body, lang):
    try:
        data = json.loads(body if isinstance(body, str) else body.decode('utf-8', 'replace'))
    except ValueError:
        return []
    exact, near = [], []      # Brazilian where Portuguese was asked for, and the other way round
    for s in (data.get('subtitles') if isinstance(data, dict) else None) or []:
        url, said = s.get('url'), _said(s.get('lang') or '?', lang)
        if not said or not _free_link(url):
            continue
        releases = [str(r) for r in (s.get('subtitleFileName'), s.get('movieReleaseName')) if r]
        (exact if said == lang else near).append({'source': 'free', 'other_country': _elsewhere(s.get('lang'), lang), 'id': url, 'releases': releases, 'language': said,
                                                     'impaired': subtitle_match.impaired({'releases': releases}), 'forced': subtitle_match.forced({'releases': releases})})
    return (exact + near)[:FREE_LIMIT]


def free_fetch(get, result):
    if not _free_link(result['id']):
        raise ValueError('not a link of this source')
    name = urllib.parse.urlsplit(result['id']).path.rsplit('/', 1)[-1] or 'subtitle'
    if not name.lower().endswith(('.srt', '.ass', '.ssa', '.vtt', '.sub')):
        name += '.srt'
    return name, get(result['id'])


# --- all together ----------------------------------------------------------------------------------------------------
def find(get, keys, lang, title, year=None, season=None, episode=None, filename='', tmdb_id=None, log=lambda m: None, dubbed=False):
    """Ranked results from every source with a key. get(url, headers) -> bytes. A source that fails is logged and
    skipped; raises only when every source failed (so the menu can say the sites did not answer)."""
    results, errors = [], []
    for source in sources(keys):
        try:
            if source == 'subdl':
                found = subdl_parse(get(subdl_url(keys['subdl'], lang, title, year, season, episode, tmdb_id), None), lang, season, episode)
                if not found and tmdb_id:
                    found = subdl_parse(get(subdl_url(keys['subdl'], lang, title, year, season, episode), None), lang, season, episode)
            elif source == 'opensubtitles':
                found = os_parse(get(os_url(lang, title, year, season, episode, tmdb_id), os_headers(keys)), lang, season, episode)
                if not found and tmdb_id:
                    found = os_parse(get(os_url(lang, title, year, season, episode), os_headers(keys)), lang, season, episode)
            elif source == 'free':
                imdb = free_imdb(get, title, year, episode, tmdb_id)
                found = free_parse(get(free_url(imdb, season, episode), None), lang) if imdb else []
            else:
                found = [dict(r, source='podnapisi') for r in tm.find(lambda url: get(url, None), lang, title, year, season, episode, filename)]
            log('%s: %d found' % (source, len(found)))
            results += found
        except Exception as error:
            log('%s: %s' % (source, type(error).__name__))
            errors.append(error)
    if not results and errors and len(errors) == len(sources(keys)):
        raise errors[0]
    return subtitle_match.distinct(tm.rank(results, filename, dubbed))


def fetch(get, post, keys, result, season=None, episode=None):
    """(file name, bytes) of one result, or None. Only SubRip or WebVTT comes back (ASS/SSA is converted; anything else is None)."""
    import subtitle_format
    if result.get('source') == 'subdl':
        got = subdl_fetch(lambda url: get(url, None), result, season, episode)
    elif result.get('source') == 'opensubtitles':
        got = os_fetch(lambda url: get(url, None), post, keys, result)
    elif result.get('source') == 'free':
        got = free_fetch(lambda url: get(url, None), result)
    else:
        got = tm.fetch(lambda url: get(url, None), result)
    return subtitle_format.usable(*got) if got else None
