"""Simkl sync (Version 1.1, "Simkl alongside Trakt"): marks what the person finishes, scrobbles while it plays, keeps resume points and imports their Simkl history.

Pure logic over injected pieces so host tests need no Kodi and no network:
  api    the simkl_api module (or a fake): signed_in, add_history, scrobble, playback, watched, and Problem (its `kind` says what went wrong)
  store  ContinueStore below: the app's own Continue Watching file (ios_continue.py's continue.json), the only resume / watched record the phone keeps
  log, notify, clock   as named
Trakt is not touched here at all: it keeps running through TMDb Helper exactly as before, and each service is updated on its own, so a Simkl failure never reaches Trakt
(and the reverse). Every failure is quiet: an unset client id (simkl_api.SIMKL_CLIENT_ID is empty until the app is registered) does nothing and queues nothing.
Tokens and ids are never put in a log line. Plain Python 3.8."""
import calendar
import json
import os
import tempfile
import time

import simkl_settings
from reimagined_words import t

WATCHED_AT = 80                  # percent: a stop at or past this marks the title watched (Simkl's own rule)
QUEUE = 'simkl-queue.json'
QUEUE_MAX = 500
OVERLAP = 600                    # seconds: the history pull starts this long before the last sync, so nothing slips between two syncs (re-marking is harmless)
RESUME_MIN_GAIN = 30             # seconds: a pulled resume point must be this much further on than the phone's own to replace it


def _quiet(log, text):
    try:
        log(text)
    except Exception:
        pass


def _kind_of(error):
    return getattr(error, 'kind', 'other')


def retryable(error):
    return _kind_of(error) in ('retry', 'network')


def progress_of(item, progress=None):
    """Percent played (0-100) from an explicit progress, or the item's position and total seconds."""
    if progress is None:
        progress = item.get('progress')
    if progress is None:
        try:
            progress = 100.0 * float(item.get('position') or 0) / float(item.get('total') or 0)
        except (TypeError, ValueError, ZeroDivisionError):
            progress = 0.0
    try:
        return max(0.0, min(100.0, float(progress)))
    except (TypeError, ValueError):
        return 0.0


def ids_of(item):
    return {name: item.get(name) for name in ('tmdb', 'imdb', 'tvdb') if item.get(name) not in (None, '', 0, '0')}


def _kind(item):
    return 'movie' if item.get('kind') == 'movie' else 'episode'


def _iso(when):
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime(when))


def _epoch(text):
    try:
        return calendar.timegm(time.strptime(str(text)[:19], '%Y-%m-%dT%H:%M:%S'))
    except (ValueError, TypeError):
        return 0


# ---- retry queue --------------------------------------------------------------------------------------------

def queue_load(profile):
    try:
        with open(os.path.join(str(profile), QUEUE), 'r', encoding='utf-8') as handle:
            data = json.loads(handle.read())
    except (OSError, ValueError):
        return []
    return [row for row in data if isinstance(row, dict) and isinstance(row.get('item'), dict)] if isinstance(data, list) else []


def _queue_save(profile, rows):
    where = os.path.join(str(profile), QUEUE)
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(where), prefix='.simkl-')
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(json.dumps(rows[-QUEUE_MAX:]))
        os.replace(tmp, where)
        return True
    except OSError:
        return False


def _same(a, b):
    return (_kind(a), ids_of(a), a.get('season'), a.get('episode')) == (_kind(b), ids_of(b), b.get('season'), b.get('episode'))


def queue_add(profile, item, now=None):
    now = time.time() if now is None else now
    rows = queue_load(profile)
    if not any(_same(row['item'], item) for row in rows):
        rows.append({'item': dict((k, item.get(k)) for k in ('kind', 'tmdb', 'imdb', 'tvdb', 'season', 'episode')), 'at': now})
    return _queue_save(profile, rows)


def flush_queue(profile, api, log=lambda text: None, notify=None, now=None):
    """Send what was kept while offline. -> (sent, left). A retry/network problem keeps the rest; a refusal drops that one."""
    rows = queue_load(profile)
    if not rows:
        return 0, 0
    sent, keep, told = 0, [], False
    for index, row in enumerate(rows):
        item = row['item']
        try:
            api.add_history(profile, _kind(item), ids_of(item), _iso(row.get('at') or (time.time() if now is None else now)), item.get('season'), item.get('episode'))
            sent += 1
        except api.Problem as problem:
            if retryable(problem):
                keep = rows[index:]
                break
            if _kind_of(problem) == 'sign_in_again' and not told and notify:
                notify(t('Simkl'), t('Sign in to Simkl again to finish syncing.'))
                told = True
            if _kind_of(problem) == 'sign_in_again':
                keep = []
                _quiet(log, t('Simkl: queue dropped (sign in again)'))
                break
            if _kind_of(problem) == 'not_set_up':
                keep = []
                break
            _quiet(log, t('Simkl: one queued item was not accepted and was dropped'))
    _queue_save(profile, keep)
    return sent, len(keep)


# ---- only while Simkl is the service in use ---------------------------------------------------------------------

def _kodi_trakt_signed():
    """True when Trakt is signed in (asked of Kodi); False when that cannot be asked (host tests)."""
    try:
        import xbmc
        import xbmcaddon
        import setup_state
        return bool(setup_state.trakt_state(xbmc, xbmcaddon)[0])
    except Exception:
        return False


trakt_signed = _kodi_trakt_signed      # tests and the service may replace it


def active(profile, api):
    """Watch history is one service at a time (watch_history_choice): Simkl marks, scrobbles and syncs only while it is the one in use. While Trakt is in use (or both are off) nothing
    here sends or pulls anything; what was queued stays queued. If the choice cannot be read, Simkl keeps working as before."""
    try:
        import watch_history_choice as wc
        return wc.resolve(profile, trakt_signed(), bool(api.signed_in(profile))) in (wc.SIMKL, '')      # '' = nothing signed in: the api itself says so, as before
    except Exception:
        return True


# ---- marking and scrobbling ---------------------------------------------------------------------------------

def on_finished(profile, item, api, progress=None, log=lambda text: None, notify=None, now=None):
    """Playback ended: mark the film or episode watched when it got to 80% (and 'mark' is on). -> 'marked' | 'queued' | 'skipped' | 'dropped'."""
    if not simkl_settings.get(profile, 'mark') or progress_of(item, progress) < WATCHED_AT or not ids_of(item) or not active(profile, api):
        return 'skipped'
    now = time.time() if now is None else now
    try:
        api.add_history(profile, _kind(item), ids_of(item), _iso(now), item.get('season'), item.get('episode'))
        return 'marked'
    except api.Problem as problem:
        kind = _kind_of(problem)
        if retryable(problem):
            queue_add(profile, item, now)
            _quiet(log, t('Simkl: offline, the watched mark is kept to send later'))
            return 'queued'
        if kind == 'sign_in_again' and notify:
            notify(t('Simkl'), t('Sign in to Simkl again to keep marking what you watch.'))
        _quiet(log, t('Simkl: not marked (%s)') % kind)
        return 'dropped'


def scrobble(profile, action, item, progress, api, log=lambda text: None):
    """start | pause | stop around a playing item. 'mark' lets start/stop through; resume points (pause, and a stop below 80%) need 'resume'. -> 'ok' | 'skipped' | 'retry' | 'dropped'."""
    mark, resume = simkl_settings.get(profile, 'mark'), simkl_settings.get(profile, 'resume')
    percent = progress_of(item, progress)
    if not ids_of(item) or not active(profile, api):
        return 'skipped'
    if action == 'start':
        allowed = mark or resume
    elif action == 'pause':
        allowed = resume
    else:
        allowed = mark if percent >= WATCHED_AT else resume
    if not allowed:
        return 'skipped'
    try:
        api.scrobble(profile, action, _kind(item), ids_of(item), percent, item.get('season'), item.get('episode'))
        return 'ok'
    except api.Problem as problem:
        _quiet(log, t('Simkl: scrobble %s not sent (%s)') % (action, _kind_of(problem)))
        return 'retry' if retryable(problem) else 'dropped'


def on_stop(profile, item, position, total, api, log=lambda text: None, notify=None, now=None):
    """Playback stopped: the scrobble stop pushes the resume point (or, at 80%+, lets Simkl mark it); if that could not be sent and the title was finished, it is marked/queued the plain way."""
    item = dict(item, position=position, total=total)
    percent = progress_of(item)
    result = scrobble(profile, 'stop', item, percent, api, log)
    if percent >= WATCHED_AT and result in ('skipped', 'retry'):
        return on_finished(profile, item, api, percent, log, notify, now)
    if result == 'dropped':
        return 'dropped'
    return 'ok' if result == 'ok' else result


# ---- the app's own store ------------------------------------------------------------------------------------

class ContinueStore(object):
    """The Continue Watching file (ios_continue.py): `ios_continue` is that module, `read`/`write` its text file helpers (the service's continue_store())."""
    def __init__(self, ios_continue, read, write):
        self.m, self.read, self.write = ios_continue, read, write

    def current_item(self):
        """The title the chooser last started, as a Simkl item, or None (nothing recorded: e.g. a Library file played directly)."""
        data = self.m.load(self.read)
        entry = data['items'].get(data.get('current')) or {}
        tmdb = str(entry.get('tmdb_id') or '')
        if not tmdb:
            return None
        item = {'kind': 'movie' if entry.get('kind') == 'movie' else 'episode', 'tmdb': tmdb}
        if item['kind'] == 'episode':
            item.update(season=entry.get('season'), episode=entry.get('episode'))
        return item

    def _key(self, kind, tmdb, season, episode):
        return self.m.key({'kind': kind, 'tmdb_id': str(tmdb), 'season': str(season or ''), 'episode': str(episode or '')})

    def raise_resume(self, row):
        """Move this title's saved position forward to Simkl's percent (never back, and only if the title is in the Continue file with a known length). True when changed."""
        tmdb = (row.get('ids') or {}).get('tmdb')
        if not tmdb:
            return False
        key = self._key(row['kind'], tmdb, row.get('season'), row.get('episode'))
        entry = self.m.load(self.read)['items'].get(key)
        total = float((entry or {}).get('total') or 0)
        if not entry or total <= 0 or row.get('progress', 0) >= WATCHED_AT:
            return False
        position = total * float(row['progress']) / 100.0
        if position < float(entry.get('position') or 0) + RESUME_MIN_GAIN:
            return False
        return bool(self.m.keep_resume(self.read, self.write, key, position, total))

    def mark_watched(self, rows, now=None):
        """Finished titles leave the Continue row; a show's later 'last finished' mark is set like ios_continue.stopped does. -> how many rows changed something."""
        now = time.time() if now is None else now
        data = self.m.load(self.read)
        changed = 0
        for row in rows:
            tmdb = (row.get('ids') or {}).get('tmdb')
            if not tmdb:
                continue
            key = self._key(row['kind'], tmdb, row.get('season'), row.get('episode'))
            touched = data['items'].pop(key, None) is not None
            if row['kind'] == 'episode':
                stamp = _epoch(row.get('watched_at'))
                marks = data.setdefault('show_done', {})
                name = 'tmdb:%s' % tmdb
                if stamp and stamp > float(marks.get(name) or 0) and stamp <= now + 86400:
                    marks[name] = stamp
                    touched = True
            changed += 1 if touched else 0
        if changed:
            self.m.save(data, self.write)
        return changed


# ---- pulling from Simkl ---------------------------------------------------------------------------------------

def pull_resume(profile, api, store, log=lambda text: None):
    """Simkl's partly watched titles -> the phone's resume points. -> how many moved. Needs 'resume'."""
    if not simkl_settings.get(profile, 'resume'):
        return 0
    moved = 0
    for row in api.playback(profile):
        try:
            moved += 1 if store.raise_resume(row) else 0
        except Exception:
            _quiet(log, t('Simkl: one resume point could not be kept'))
    return moved


def import_history(profile, api, store, library=None, log=lambda text: None, now=None):
    """Simkl's watched list since the last sync -> watched on the phone (the Continue file, and the Library's play counts through `library(rows)` when given). Needs 'import'."""
    if not simkl_settings.get(profile, 'import'):
        return 0
    last = simkl_settings.last_sync(profile)
    rows = api.watched(profile, _iso(max(0, last - OVERLAP)) if last else None)
    if not rows:
        return 0
    changed = store.mark_watched(rows, now)
    if library:
        try:
            library(rows)
        except Exception:
            _quiet(log, t('Simkl: the Library play counts were not updated'))
    return changed


def run_cycle(profile, api, store, library=None, log=lambda text: None, notify=None, now=None, playing=lambda: False):
    """One slow-loop turn: send the queue, pull resume points and history, then remember when. -> 'done' | 'busy' | 'signed_out' | 'paused' | 'not_set_up' | 'retry' | 'sign_in_again'."""
    if playing():
        return 'busy'
    if not api.signed_in(profile):
        return 'signed_out'
    if not active(profile, api):      # Trakt is the service in use: nothing is sent or pulled, the queue waits
        return 'paused'
    began = time.time() if now is None else now
    try:
        flush_queue(profile, api, log, notify, began)
        pull_resume(profile, api, store, log)
        import_history(profile, api, store, library, log, began)
    except api.Problem as problem:
        kind = _kind_of(problem)
        if kind == 'sign_in_again' and notify:
            notify(t('Simkl'), t('Sign in to Simkl again to keep syncing.'))
        _quiet(log, t('Simkl: sync stopped (%s)') % kind)
        return 'retry' if retryable(problem) else kind if kind in ('not_set_up', 'sign_in_again') else 'retry'
    simkl_settings.mark_synced(profile, began)
    _quiet(log, t('Simkl: synced'))
    return 'done'


def library_marker(rpc):
    """-> a function(rows) that sets play count 1 on the Library's own movies and episodes (matched by TMDb id) that Simkl says are watched. `rpc(method, params)` -> the result dict (service.py's JSON-RPC)."""
    def mark(rows):
        movies = set(str((r.get('ids') or {}).get('tmdb')) for r in rows if r.get('kind') == 'movie' and (r.get('ids') or {}).get('tmdb'))
        shows = {}
        for r in rows:
            if r.get('kind') == 'episode' and (r.get('ids') or {}).get('tmdb'):
                shows.setdefault(str(r['ids']['tmdb']), set()).add((int(r.get('season') or 0), int(r.get('episode') or 0)))
        if movies:
            for m in rpc('VideoLibrary.GetMovies', {'properties': ['uniqueid', 'playcount']}).get('movies') or []:
                if str((m.get('uniqueid') or {}).get('tmdb')) in movies and not m.get('playcount'):
                    rpc('VideoLibrary.SetMovieDetails', {'movieid': m['movieid'], 'playcount': 1})
        if shows:
            for s in rpc('VideoLibrary.GetTVShows', {'properties': ['uniqueid']}).get('tvshows') or []:
                wanted = shows.get(str((s.get('uniqueid') or {}).get('tmdb')))
                if not wanted:
                    continue
                for e in rpc('VideoLibrary.GetEpisodes', {'tvshowid': s['tvshowid'], 'properties': ['season', 'episode', 'playcount']}).get('episodes') or []:
                    if (e.get('season'), e.get('episode')) in wanted and not e.get('playcount'):
                        rpc('VideoLibrary.SetEpisodeDetails', {'episodeid': e['episodeid'], 'playcount': 1})
    return mark


# ---- Home rows ------------------------------------------------------------------------------------------------

ROWS = (('watching', 'Simkl \u00b7 Watching'), ('plantowatch', 'Simkl \u00b7 Plan to watch'))


def home_rows(profile, lists):
    """Row data for Home when 'home_lists' is on: [{'label', 'status', 'items'}] for each non-empty list in `lists` ({'watching': [...], 'plantowatch': [...]}).
    The Home screen has no hook for a service-made row yet (Trakt's rows are TMDb Helper paths, see trakt_rows.py) and simkl_api has no list call, so nothing shows these yet."""
    if not simkl_settings.get(profile, 'home_lists'):
        return []
    return [{'label': label, 'status': status, 'items': list(lists.get(status) or [])} for status, label in ROWS if lists.get(status)]


# ---- the player hook (service.py) -----------------------------------------------------------------------------

class Runtime(object):
    """Follows one playing title. `event(method)` is called from Kodi's Player.On* notifications; network work goes through `spawn(fn)` (a thread in the service) so the notification
    thread never waits on the network. `tick()` keeps the latest position, because Player.OnStop comes after the player has already gone."""
    def __init__(self, profile, api, store, position, spawn=lambda fn: fn(), log=lambda text: None, notify=None, clock=time.time):
        self.profile, self.api, self.store, self.position = profile, api, store, position
        self.spawn, self.log, self.notify, self.clock = spawn, log, notify, clock
        self.item, self.at, self.total = None, 0.0, 0.0

    def tick(self):
        if self.item is None:
            return
        found = self.position()
        if found and found[1] > 0:
            self.at, self.total = float(found[0]), float(found[1])

    def event(self, method):
        if method in ('Player.OnAVStart', 'Player.OnResume', 'Player.OnPlay'):
            if method == 'Player.OnAVStart' or self.item is None:
                if not self.api.signed_in(self.profile) or not active(self.profile, self.api):
                    return
                if method == 'Player.OnAVStart':
                    self.item = self.store.current_item()
                    self.at = self.total = 0.0
                    self.tick()
            self._send('start')
        elif method == 'Player.OnPause':
            self.tick()
            self._send('pause')
        elif method == 'Player.OnStop' and self.item is not None:
            item, at, total = self.item, self.at, self.total
            self.item = None
            if total > 0:
                self.spawn(lambda: on_stop(self.profile, item, at, total, self.api, self.log, self.notify, self.clock()))

    def _send(self, action):
        if self.item is None:
            return
        item = dict(self.item, position=self.at, total=self.total)
        self.spawn(lambda: scrobble(self.profile, action, item, progress_of(item), self.api, self.log))
