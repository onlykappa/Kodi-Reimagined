"""archive_sources: the Internet Archive as a free, no-account source (public-domain and openly shared films and shows). Written from archive.org's public search and
metadata JSON API (advancedsearch.php, /metadata/<id>, /download/<id>/<file>); no code taken from another project. Plain HTTP in Kodi's own Python 3.8: no key,
no cookie, no proxy, no browser.

archive_sources.scan(request) -> {url, headers, size, type, quality, name, site, subtitles} or None, the same shape hosted_sources.scan returns, so the hosted route in
own_play plays it unchanged. The file is checked with hosted_sources.check_file (a ranged read AND the open-ended read Kodi makes). Subtitles are the item's own
.srt/.vtt files. Content authorization: archive.org serves items its uploaders say they may share; an item can still be wrongly uploaded, and the app plays what
archive.org serves, exactly as its website does."""
import json
import re
import time
import urllib.parse

BASE = 'https://archive.org'
SEARCH_SECONDS = 8
STEP_SECONDS = 10
MAX_ITEMS = 6
MIN_BYTES = 50 * 1024 * 1024
MIN_FILM_BYTES = 200 * 1024 * 1024      # a trailer or a clip is not the film
VIDEO = ('.mp4', '.mkv', '.m4v', '.webm', '.avi', '.mov')
SUBS = ('.srt', '.vtt')
JUNK = re.compile(r'(?i)(sample|trailer|_512kb|\.ia\.mp4|preview|thumb|VIDEO_TS|VTS_|history/files/)')
SXXEYY = re.compile(r'(?i)\bS(\d{1,2})[ ._-]?E(\d{1,3})\b|\b(\d{1,2})x(\d{2,3})\b')
QUALITY = re.compile(r'(?i)(2160p|1080p|720p|480p)')
CURATED = 'collection:(feature_films OR moviesandfilms OR silent_films OR film_noir OR SciFi_Horror OR classic_tv OR prelinger OR classic_cinema OR comedy_films OR Film_Noir)'
EXCLUDE = 'mediatype:(audio OR texts OR image OR software OR collection OR account OR web OR etree) OR collection:(tvarchive OR tvnews OR movie_trailers OR movie_trailers_unsorted OR opensource_movies OR community)'


def norm(text):
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', str(text or '').lower()).split())


def search_url(title, series):
    words = norm(title)
    phrase = 'title:("%s")' % words.replace('"', '')
    return '%s/advancedsearch.php?%s' % (BASE, urllib.parse.urlencode(
        [('q', '%s AND mediatype:(movies) AND %s AND NOT (%s)' % (phrase, CURATED, EXCLUDE)), ('fl[]', 'identifier'), ('fl[]', 'title'), ('fl[]', 'year'), ('fl[]', 'downloads'),
         ('sort[]', 'downloads desc'), ('rows', '20'), ('output', 'json')]))


def pick_items(docs, titles, year, series):
    """Items whose title is exactly the wanted one (movies: the year within one, when the item has one), most downloaded first."""
    wanted = set(norm(t) for t in titles)
    out = []
    for doc in docs or []:
        if not isinstance(doc, dict) or not doc.get('identifier'):
            continue
        name = norm(doc.get('title'))
        if series:
            ok = any(name == w or name.startswith(w + ' ') for w in wanted)
        else:
            ok = name in wanted or any(name.startswith(w + ' ') and re.fullmatch(r'(19|20)\d\d', name[len(w) + 1:]) for w in wanted)
        if not ok:
            continue
        if not series and year:      # a film needs the item's own year, within one of the wanted: an item with no year is never guessed at
            try:
                seen = int(str(doc.get('year') or '')[:4])
            except ValueError:
                seen = 0
            if not seen or abs(seen - int(year)) > 1:
                continue
        out.append(doc)
    return out[:MAX_ITEMS]


def pick_files(files, series, season, episode):
    """-> (video, [subtitle files]) from an item's file list: the biggest sensible video (for an episode, the one naming it), plus .srt/.vtt of the item."""
    videos, subs = [], []
    for f in files or []:
        if not isinstance(f, dict):
            continue
        name = str(f.get('name') or '')
        low = name.lower()
        try:
            size = int(f.get('size') or 0)
        except (TypeError, ValueError):
            size = 0
        if low.endswith(SUBS) and size < 2 * 1024 * 1024:
            subs.append(name)
        elif low.endswith(VIDEO) and size >= (MIN_BYTES if series else MIN_FILM_BYTES) and not JUNK.search(name) and str(f.get('source') or 'original') != 'metadata':
            if series:
                hit = SXXEYY.search(name)
                if not hit or (int(hit.group(1) or hit.group(3)), int(hit.group(2) or hit.group(4))) != (season, episode):
                    continue
            videos.append((0 if f.get('source') == 'original' else 1, -size, name, size))
    videos.sort()
    return (videos[0][2], videos[0][3], subs[:8]) if videos else (None, 0, [])


def file_url(identifier, name):
    return '%s/download/%s/%s' % (BASE, urllib.parse.quote(identifier, safe=''), '/'.join(urllib.parse.quote(p, safe='') for p in name.split('/')))


def scan(request, fetch=None, cancel=None, log=None, clock=time.monotonic, seconds=20.0, check=None, gate=None, profile=None, has_debrid=None):
    """Never raises. `fetch` is hosted_sources.default_fetch-shaped; tests pass fixtures.
    A direct entry point of the free HTTP pathway: not eligible (gate False, or None and free_http.check says no) means no request at all."""
    import free_http
    import hosted_sources as hs
    import hosted_providers
    if not free_http.allowed(gate, profile, has_debrid):
        return None
    if not hosted_providers.is_on('archive', profile):
        if log:
            log('archive: %s is off' % hosted_providers.NAMES['archive'])
        return None
    fetch = fetch or hs.default_fetch
    check = check or (lambda url, referer, fetcher: hs.check_file(url, referer, fetcher, gate=True))      # the pathway was checked just above
    say = (lambda text: log('archive: ' + text)) if log else (lambda text: None)
    want = hs.wanted(request or {})
    if not want:
        return None
    deadline = clock() + seconds

    def get(url, **kw):
        if cancel and cancel():
            raise hs.Stop()
        if clock() > deadline:
            raise hs.Stop()
        return fetch(url, timeout=max(1.0, min(STEP_SECONDS, deadline - clock())), **kw)
    try:
        body = get(search_url(want['titles'][0], want['series']), headers={'Accept': 'application/json'})
        docs = (json.loads(body['body'] if isinstance(body, dict) else body).get('response') or {}).get('docs') or []
        for doc in pick_items(docs, want['titles'], want['year'], want['series']):
            try:
                meta = json.loads(_text(get('%s/metadata/%s' % (BASE, urllib.parse.quote(doc['identifier'], safe='')), headers={'Accept': 'application/json'})))
            except ValueError:
                continue      # a very large item list is cut at the body cap: this item is skipped, the next is tried
            name, size, subs = pick_files(meta.get('files'), want['series'], want['season'], want['episode'])
            if not name:
                continue
            found = check(file_url(doc['identifier'], name), BASE + '/', fetch)
            if not found:
                say('a file was refused by the read check')
                continue
            quality = QUALITY.search(name)
            found.update({'quality': quality.group(1).lower() if quality else '', 'name': name, 'site': 'archive',
                          'subtitles': [{'url': file_url(doc['identifier'], s), 'lang': _lang(s)} for s in subs]})
            say('found a playable file (%d subtitle files)' % len(found['subtitles']))
            _remember(request, found)
            return found
    except hs.Stop:
        say('stopped')
        return None
    except Exception as error:      # noqa: BLE001
        say('error %s' % type(error).__name__)
    found = _backup(request, fetch, check, cancel, clock, deadline, say)
    if not found:
        say('nothing playable')
    return found


def _remember(request, found):
    try:
        import backup_links
        backup_links.note_file(request, found)
    except Exception:      # noqa: BLE001
        pass


def _backup(request, fetch, check, cancel, clock, deadline, say):
    """The search found nothing: a file it found for this title before (backup_links.py), through the same read check."""
    try:
        import backup_links
        for kept in backup_links.files(request):
            if (cancel and cancel()) or clock() > deadline:
                break
            found = check(kept['url'], BASE + '/', fetch)
            if found:
                found.update(quality=kept['quality'], name=kept['name'], site='archive', subtitles=[])
                say('found a playable file kept from before')
                return found
    except Exception as error:      # noqa: BLE001
        say('error %s' % type(error).__name__)
    return None


def _text(value):
    return value['body'] if isinstance(value, dict) else value


def _lang(name):
    found = re.search(r'(?i)[._-]([a-z]{2,3})\.(?:srt|vtt)$', name)
    return found.group(1).lower() if found else ''
