"""Backup links (repair system part 7, 1.4): the torrents found for a title before, tried when the normal search finds nothing. Python 3.8, no Kodi.

Kept in a small database in the app's data folder (backup-links.db): the title (TMDb id, season, episode), the torrent's hash, the file's name, size, quality,
seeders, the provider and the dates. Never a debrid link, a key, a token or a cookie: a fresh link is made each time, under the same debrid, P2P and VPN rules as
any search result. At most LIMIT links and MAX_BYTES; the longest unseen go first. One that failed is left out for a while. Never uploaded, never in the log.
Written after the results are in, on its own thread; every error is silent, so a search, a play and the closing of Kodi never wait on it."""
import os
import re
import threading
import time

FILE = 'backup-links.db'
LIMIT = 20000
MAX_BYTES = 10 * 1024 * 1024
PER_TITLE = 40                 # offered, and kept, for one film or episode
SKIP = 86400                   # seconds a backup that failed is left out
WAIT = 1                       # seconds for a busy database, then this write or read is given up
_HASH = re.compile(r'^(?:[0-9a-f]{40}|[a-z2-7]{32})$')
# Kept small so that LIMIT links with a few providers each stay well under MAX_BYTES: a torrent's hash is its 20 bytes, and `sources` names a link by its number.
TABLES = (
    'CREATE TABLE IF NOT EXISTS links (id INTEGER PRIMARY KEY, title TEXT, link BLOB, kind TEXT, name TEXT, size REAL, quality TEXT, seeders INTEGER, title_name TEXT, '
    'year TEXT, first INTEGER, last INTEGER, failed INTEGER DEFAULT 0, state TEXT, checked INTEGER, tried INTEGER DEFAULT 0, UNIQUE (title, link))',
    'CREATE TABLE IF NOT EXISTS sources (id INTEGER, provider TEXT, first INTEGER, last INTEGER, times INTEGER, PRIMARY KEY (id, provider)) WITHOUT ROWID',
    'CREATE INDEX IF NOT EXISTS links_last ON links (last)',
    'CREATE INDEX IF NOT EXISTS sources_provider ON sources (provider)')
WORKING, BROKEN, UNCHECKED = 'working', 'broken', ''          # part 10
PAGE = 50
CHECKING = 'checking_links'      # in a request: this search only looks whether a remembered link is still there (link_check), its other results are nobody's find
# A free file is kept only as an address without a passing token: the Internet Archive's plain download address. The other free sites hand out addresses made
# for one visit, so nothing of theirs is stored.
_FILE = re.compile(r'https://archive\.org/download/[^?#@\\\s]+')


def path(folder):
    return os.path.join(str(folder), FILE)


def folder_now():
    """The running app's data folder; '' outside Kodi."""
    import proven_addresses
    return proven_addresses.folder()


def title_key(request):
    """'movie:949' or 'episode:1396:1:1'; '' without a TMDb id."""
    import provider_fallback
    try:
        exp = provider_fallback.expected(request)
        ident = str(exp.get('tmdb') or '')
        if not ident.isdigit():
            return ''
        if request.get('media_type') == 'movie':
            return 'movie:' + ident
        return 'episode:%s:%d:%d' % (ident, int(exp['season']), int(exp['episode']))
    except (KeyError, TypeError, ValueError, AttributeError):
        return ''


def about(request):
    """(title, year) as the page lists them."""
    movie = request.get('media_type') == 'movie'
    name = request.get('title') if movie else request.get('show_title') or request.get('title')
    if not name:
        name = ((request.get('expected') or {}).get('titles') or [''])[0]
    return str(name or '')[:200], str(request.get('year') or '')[:4]


def _pack(link):
    """A torrent's 40-digit hash as 20 bytes; anything else as it is."""
    link = str(link or '')
    return bytes.fromhex(link) if re.fullmatch(r'[0-9a-f]{40}', link) else link


def _unpack(value):
    return value.hex() if isinstance(value, bytes) else value


def _open(folder):
    import sqlite3
    db = sqlite3.connect(path(folder), timeout=WAIT)
    try:
        for statement in TABLES:
            db.execute(statement)
    except Exception:
        db.close()      # a file that is not a database: let go of it, so Clear can remove it
        raise
    return db


def _drop(db, where, values=()):
    db.execute('DELETE FROM links WHERE ' + where, values)


def _tidy(db):
    db.execute('DELETE FROM sources WHERE id NOT IN (SELECT id FROM links)')


def _put(folder, title, found, meta, now):
    """found: {link: (kind, name, size, quality, seeders, providers)}."""
    os.makedirs(str(folder), exist_ok=True)
    db = _open(folder)
    try:
        with db:
            known = {_unpack(row[0]) for row in db.execute('SELECT link FROM links WHERE title=?', (title,))}
            first = sorted(found.items(), key=lambda pair: pair[0] not in known)      # one we know already is counted before a new one takes a place
            for link, (kind, name, size, quality, seeds, providers) in first[:PER_TITLE]:
                values = (kind, name, size, quality, seeds) + meta + (now, WORKING, now)
                key = (title, _pack(link))
                row = db.execute('SELECT id FROM links WHERE title=? AND link=?', key).fetchone()
                if row:
                    db.execute('UPDATE links SET kind=?, name=?, size=?, quality=?, seeders=?, title_name=?, year=?, last=?, state=?, checked=?, failed=0 WHERE id=?',
                               values + row)
                    ident = row[0]
                else:
                    ident = db.execute('INSERT INTO links (kind, name, size, quality, seeders, title_name, year, last, state, checked, title, link, first) '
                                       'VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)', values + key + (now,)).lastrowid
                for provider in providers:
                    if not db.execute('UPDATE sources SET last=?, times=times+1 WHERE id=? AND provider=?', (now, ident, provider)).rowcount:
                        db.execute('INSERT INTO sources VALUES (?,?,?,?,1)', (ident, provider, now, now))
            _drop(db, 'title=? AND id NOT IN (SELECT id FROM links WHERE title=? ORDER BY last DESC, seeders DESC LIMIT ?)', (title, title, PER_TITLE))
            extra = db.execute('SELECT COUNT(*) FROM links').fetchone()[0] - LIMIT
            if extra > 0:
                _drop(db, 'id IN (SELECT id FROM links ORDER BY last LIMIT ?)', (extra,))
            _tidy(db)
        if os.path.getsize(path(folder)) > MAX_BYTES:      # long names: a tenth goes, and the file is made small again
            with db:
                _drop(db, 'id IN (SELECT id FROM links ORDER BY last LIMIT (SELECT COUNT(*)/10 + 1 FROM links))')
                _tidy(db)
            db.execute('VACUUM')
    finally:
        db.close()


def add(folder, title, rows, now=None, meta=('', '')):
    """Keep the torrents among `rows` under this title, with every provider that gave each one. Never raises."""
    try:
        now = int(time.time() if now is None else now)
        found = {}
        for row in rows or ():
            digest = str(row.get('torrent_hash') or '').strip().lower()
            name = str(row.get('name') or '').strip()
            if not (_HASH.match(digest) and name and '://' not in name):
                continue
            providers = {str(p)[:40] for p in (row.get('sites') or [row.get('site') or row.get('provider') or '1337x']) if p}
            found[digest] = ('torrent', name[:300], float(row.get('size') or 0), str(row.get('quality') or ''), int(row.get('seeders') or 0),
                             providers | (found[digest][5] if digest in found else set()))
        if folder and title and found:
            _put(folder, title, found, tuple(meta), now)
    except Exception:      # noqa: BLE001 - a memory never gets in anyone's way
        pass


def note(request, rows, folder=None):
    """After a search: remember, without holding anyone up. -> the writing thread, or None."""
    try:
        folder = folder_now() if folder is None else folder
        if request.get(CHECKING):
            return None
        title = title_key(request)
        rows = [dict(r) for r in rows or () if isinstance(r, dict) and r.get('torrent_hash') and not r.get('backup')]
        if not (folder and title and rows):
            return None
        thread = threading.Thread(target=add, args=(folder, title, rows, None, about(request)), name='backup-links')
        thread.start()
        return thread
    except Exception:      # noqa: BLE001
        return None


def _rows(folder, sql, values):
    if not (folder and os.path.isfile(path(folder))):
        return []
    db = _open(folder)
    try:
        return db.execute(sql, values).fetchall()
    finally:
        db.close()


def providers_of(folder, title, link):
    """[{name, first, last, times}] for one link."""
    return [{'name': p, 'first': f, 'last': l, 'times': n}
            for p, f, l, n in _rows(folder, 'SELECT s.provider, s.first, s.last, s.times FROM sources s JOIN links l ON l.id=s.id WHERE l.title=? AND l.link=? '
                                            'ORDER BY s.provider', (title, _pack(link)))]


def stored(folder, title, now=None, off=()):
    """Candidate rows for this title, those most shared first: only links that a provider which is on gave. [] on any trouble."""
    try:
        now = time.time() if now is None else now
        if not title:
            return []
        out = []
        for link, name, size, quality, seeds in _rows(folder, "SELECT link, name, size, quality, seeders FROM links WHERE title=? AND kind='torrent' AND failed<? "
                                                              'ORDER BY seeders DESC, last DESC LIMIT ?', (title, now - SKIP, PER_TITLE)):
            link = _unpack(link)
            on = [p['name'] for p in providers_of(folder, title, link) if p['name'] not in off]
            if on:
                out.append({'torrent_hash': link, 'magnet': 'magnet:?xt=urn:btih:' + link, 'name': name, 'size': size, 'quality': quality, 'seeders': seeds,
                            'site': on[0], 'backup': True})
        return out
    except Exception:      # noqa: BLE001
        return []


def candidates(request, folder=None, off=()):
    """What to try when the search found nothing: only files that still pass the same title check as any result."""
    import provider_fallback
    import independent_search
    try:
        folder = folder_now() if folder is None else folder
        return provider_fallback.verified(stored(folder, title_key(request), off=off), request, independent_search.PROVIDER)
    except Exception:      # noqa: BLE001
        return []


# What says something about this torrent itself. A key, an account, a limit, the VPN's address, the network, a timeout or an outage is never in here.
ABOUT_TORRENT = ('DOWNLOAD_NOT_CACHED',)


def about_torrent(error):
    """True only when the answer was about this very torrent: dead, no fitting file, not held by the service. When unsure, False."""
    return bool(getattr(error, 'about_torrent', False)) or getattr(error, 'code', None) in ABOUT_TORRENT


def failed(digest, folder=None, now=None):
    """This torrent gave no video: leave it out for a while. Never raises."""
    _change(folder, 'UPDATE links SET failed=? WHERE link=?', (int(time.time() if now is None else now), _pack(str(digest or '').lower())))


def _change(folder, sql, values):
    try:
        folder = folder_now() if folder is None else folder
        if not (folder and os.path.isfile(path(folder))):
            return False
        db = _open(folder)
        try:
            with db:
                db.execute(sql, values)
                _tidy(db)
        finally:
            db.close()
        return True
    except Exception:      # noqa: BLE001
        return False


_COLUMNS = ('title', 'link', 'kind', 'name', 'size', 'quality', 'seeders', 'title_name', 'year', 'first', 'last', 'state', 'checked')


def one(folder, title, link):
    """One link with its providers; None when it is not kept."""
    try:
        found = _rows(folder, 'SELECT %s FROM links WHERE title=? AND link=?' % ', '.join(_COLUMNS), (title, _pack(link)))
        return dict(zip(_COLUMNS, found[0]), link=link, providers=providers_of(folder, title, link)) if found else None
    except Exception:      # noqa: BLE001
        return None


def page(folder, offset=0, count=PAGE, provider=None, state=None):
    """(how many there are, one page of them, the last seen first), for the pages: never the whole list. A link is listed once per film or episode."""
    where, values = ['1'], []
    if provider:
        where.append('id IN (SELECT id FROM sources WHERE provider=?)')
        values.append(provider)
    if state is not None:
        where.append('state=?')
        values.append(state)
    where = ' AND '.join(where)
    try:
        total = _rows(folder, 'SELECT COUNT(*) FROM links WHERE ' + where, values)
        names = _COLUMNS
        found = _rows(folder, 'SELECT %s FROM links WHERE %s ORDER BY last DESC, link LIMIT ? OFFSET ?' % (', '.join(names), where), values + [count, max(0, offset)])
        rows = [dict(zip(names, row)) for row in found]
        for row in rows:
            row['link'] = _unpack(row['link'])
            row['providers'] = providers_of(folder, row['title'], row['link'])
        return (total[0][0] if total else 0), rows
    except Exception:      # noqa: BLE001
        return 0, []


def remove(folder, link):
    """Remove one link from history."""
    return _change(folder, 'DELETE FROM links WHERE link=?', (_pack(link),))


def size(folder):
    try:
        return os.path.getsize(path(folder))
    except OSError:
        return 0


def clear(folder):
    """The Clear button. -> True when nothing is kept now."""
    try:
        os.remove(path(folder))
    except FileNotFoundError:
        pass
    except OSError:
        return False
    return True


def note_file(request, found, folder=None, now=None):
    """A free file that just passed its read check. Never raises."""
    try:
        folder = folder_now() if folder is None else folder
        title, url = title_key(request), str(found.get('url') or '')
        if folder and title and _FILE.fullmatch(url):
            _put(folder, title, {url: ('file', str(found.get('name') or '')[:300], float(found.get('size') or 0) / float(1 << 30),
                                       str(found.get('quality') or ''), 0, {'archive'})}, about(request), int(time.time() if now is None else now))
    except Exception:      # noqa: BLE001
        pass


def files(request, folder=None):
    """[{url, name, quality}] kept for this title, the last seen first; [] on any trouble."""
    try:
        folder = folder_now() if folder is None else folder
        title = title_key(request)
        if not title:
            return []
        got = _rows(folder, "SELECT link, name, quality FROM links WHERE title=? AND kind='file' ORDER BY last DESC LIMIT 3", (title,))
        return [{'url': url, 'name': name, 'quality': quality} for url, name, quality in got if _FILE.fullmatch(_unpack(url))]
    except Exception:      # noqa: BLE001
        return []


def of_title(folder, title):
    """Every link of one film or episode, each with the names of its providers."""
    try:
        out = [{'link': _unpack(link), 'kind': kind, 'state': state, 'title_name': name, 'year': year}
               for link, kind, state, name, year in _rows(folder, 'SELECT link, kind, state, title_name, year FROM links WHERE title=?', (title,))]
        for row in out:
            row['providers'] = [p['name'] for p in providers_of(folder, title, row['link'])]
        return out
    except Exception:      # noqa: BLE001
        return []


def waiting(folder, before, provider=None):
    """The films and episodes with a link not checked since `before`: the longest since they were last tried first, so a silent site does not hold the front."""
    try:
        where, values = 'checked<?', [before]
        if provider:
            where += ' AND id IN (SELECT id FROM sources WHERE provider=?)'
            values.append(provider)
        return [row[0] for row in _rows(folder, 'SELECT title FROM links WHERE %s GROUP BY title ORDER BY MAX(tried), MIN(checked), title' % where, values)]
    except Exception:      # noqa: BLE001
        return []


def set_tried(folder, title, now):
    """Its sites were asked, whatever came of it; `checked` moves only when something could be told."""
    _change(folder, 'UPDATE links SET tried=? WHERE title=?', (int(now), title))


def set_state(folder, title, link, state, now):
    _change(folder, 'UPDATE links SET state=?, checked=? WHERE title=? AND link=?', (state, int(now), title, _pack(link)))
