"""Simkl sync (Version 1.1, "Simkl alongside Trakt"): marks what the person finishes, scrobbles while it plays, keeps resume points and imports their Simkl history.

Pure logic over injected pieces so host tests need no Kodi and no network:
  api    the simkl_api module (or a fake): signed_in, add_history, scrobble, playback, watched, and Problem (its `kind` says what went wrong)
  store  ContinueStore below: the app's own Continue Watching file (ios_continue.py's continue.json), the only resume / watched record the phone keeps
  log, notify, clock   as named
Trakt is not touched here at all: it keeps running through TMDb Helper exactly as before, and each service is updated on its own, so a Simkl failure never reaches Trakt
(and the reverse). Every failure is quiet: an unset client id (simkl_api.SIMKL_CLIENT_ID is empty until the app is registered) does nothing and queues nothing.
Tokens and ids are never put in a log line. Plain Python 3.8."""
import calendar
import contextlib
import json
import os
import re
import tempfile
import threading
import time
from file_lock import exclusive, replace as atomic_replace

import simkl_settings
from reimagined_words import t

WATCHED_AT = 80                  # percent: a stop at or past this marks the title watched (Simkl's own rule)
QUEUE = 'simkl-queue.json'
QUEUE_MAX = 5000
CANNOT_BE_TOLD = ('retry', 'network', 'sign_in_again', 'other_account')      # not now: kept and told later, by whoever it belongs to
PACE = 1.1                       # seconds between two things told one after the other: Simkl takes one write a second (resources/rate-limits, read 2026-12-30)
FRESH = 30                       # seconds Simkl's places are good for while a list of kept ones is told
_rest, _tick = time.sleep, time.monotonic      # tests replace them
OVERLAP = 600                    # seconds: the history pull starts this long before the last sync, so nothing slips between two syncs (re-marking is harmless)
RESUME_MIN_GAIN = 30             # seconds: a pulled resume point must differ by this much (and, with no time from Simkl, be further on) to replace the device's own
NEWER_BY = 60                    # seconds: Simkl's time must be this much after this device's last play of the title before its place wins
SHORTEST = 60                    # a place under a minute is no place (own_pipeline.resume_offset): it never replaces one and no title is taken in with it
TAKEN_IN = 20                    # only Simkl's newest places bring in titles this device does not know, so years of old ones do not fill the row
DONE_KEEP = 2000                 # finished films remembered, so an older place cannot bring one back


def _quiet(log, text):
    try:
        log(text)
    except Exception:
        pass


def _kind_of(error):
    return getattr(error, 'kind', 'other')


def retryable(error):
    return _kind_of(error) in ('retry', 'network')


def _for(api, profile, mark):
    """What is asked inside is for the account `mark` stands for, or not asked at all (simkl_api.bound)."""
    bound = getattr(api, 'bound', None)
    return bound(profile, mark) if bound else contextlib.nullcontext()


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
    """Seconds of an ISO time, with or without an offset (none: UTC); 0 when it is none."""
    found = re.match(r'(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d+)?\s*(?:([+-])(\d\d):?(\d\d))?', str(text or ''))
    try:
        at = calendar.timegm(time.strptime(found.group(1), '%Y-%m-%dT%H:%M:%S')) if found else 0
    except ValueError:
        return 0
    off = (int(found.group(3)) * 60 + int(found.group(4))) * 60 if found and found.group(2) else 0
    return at + off if off and found.group(2) == '-' else at - off


def _ahead(api, profile=None):
    """Seconds this device's clock is ahead of Simkl's (simkl_api.clock_ahead). What this device keeps is in its own time, what goes to Simkl in Simkl's."""
    ask = getattr(api, 'clock_ahead', None)
    return ask(profile) if ask else 0


def _in_our_time(rows, api, name):
    """Simkl's rows with the time called `name` as this device's clock had it, so it compares with what was played here."""
    off = _ahead(api)
    return [dict(row, **{name: _iso(_epoch(row[name]) + off)}) if off and _epoch(row.get(name)) else row for row in rows]


# ---- retry queue --------------------------------------------------------------------------------------------

def _rows(profile, change=False):
    """Everything that waits, oldest first: {'item', 'at', 'whose'} was finished, {'place', 'progress', 'at', 'whose'} is a place (100: finished once more). Before a change a list that
    cannot be read now is an OSError and a broken one is put aside: neither is written over with an empty one."""
    where = os.path.join(str(profile), QUEUE)
    try:
        with open(where, 'r', encoding='utf-8') as handle:
            data = json.loads(handle.read())
    except FileNotFoundError:
        return []
    except OSError:
        if change:
            raise
        return []
    except ValueError:
        data = None
    if not isinstance(data, list):
        if change:
            atomic_replace(where, where + '.broken')
        return []
    return [row for row in data if isinstance(row, dict) and isinstance(row.get('item') or row.get('place'), dict)]


def _change_queue(profile, change):
    """rows = change(rows), with nobody in between (a page and the service are Pythons of their own, the player's news comes on other threads). True when it is saved."""
    try:
        os.makedirs(str(profile), exist_ok=True)
        with exclusive(os.path.join(str(profile), QUEUE) + '.lock'):
            rows = _rows(profile, True)
            changed = change(list(rows))
            return changed == rows or _queue_save(profile, changed)
    except OSError:
        return False


def _fit(rows):
    """No more than QUEUE_MAX: the oldest place goes first, then the oldest of the account the newest one is of, never another's while there is a choice."""
    rows = list(rows)
    while len(rows) > QUEUE_MAX:
        mine = rows[-1].get('whose')
        rows.remove(next((r for r in rows[:-1] if r.get('place')), None) or next((r for r in rows[:-1] if r.get('whose') == mine), None) or rows[0])
    return rows


def queue_load(profile):
    return [row for row in _rows(profile) if row.get('item')]


def _queue_save(profile, rows):
    where = os.path.join(str(profile), QUEUE)
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(where), prefix='.simkl-')
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(json.dumps(_fit(rows)))
        atomic_replace(tmp, where)
        return True
    except OSError:
        return False


def _same(a, b):
    return (_kind(a), ids_of(a), a.get('season'), a.get('episode')) == (_kind(b), ids_of(b), b.get('season'), b.get('episode'))


def _whose(api, profile):
    ask = getattr(api, 'whose', None)
    return ask(profile) if ask else None


def _is_mine(api, profile, mark):
    """Marked for the account that is signed in now? What was kept for another one waits until that one is back."""
    ask = getattr(api, 'is_mine', None)
    return ask(profile, mark) if ask else True


def _kept(item):
    return dict((k, item.get(k)) for k in ('kind', 'tmdb', 'imdb', 'tvdb', 'season', 'episode'))


def _one_title(a, b):
    """The same film or show: Simkl keeps one place for each."""
    return (_kind(a), ids_of(a)) == (_kind(b), ids_of(b))


def queue_add(profile, item, now=None, whose=None):
    now = time.time() if now is None else now

    def change(rows):
        rows = [row for row in rows if not (row.get('place') and row.get('whose') == whose and _same(row['place'], item))]
        if not any(row.get('item') and row.get('whose') == whose and _same(row['item'], item) for row in rows):
            rows.append({'item': _kept(item), 'at': now})
            if whose:
                rows[-1]['whose'] = whose
        return rows
    return _change_queue(profile, change)


def queue_place(profile, item, progress, now=None, whose=None):
    """A place that could not be told. The last one of a title is kept; progress None only takes it away (a later one was told)."""
    at = time.time() if now is None else now

    def change(rows):
        rows = [row for row in rows if not (row.get('place') and row.get('whose') == whose and _one_title(row['place'], item))]
        if progress is not None:
            rows.append({'place': _kept(item), 'progress': progress, 'at': at})
            if whose:
                rows[-1]['whose'] = whose
        return rows
    if progress is None and not _rows(profile):      # nothing waits, the usual case
        return True
    return _change_queue(profile, change)


def flush_queue(profile, api, log=lambda text: None, notify=None, now=None, stop=False):
    """Send what was kept while it could not be told. -> (sent, left). Each one leaves the list when Simkl took it (or refused that one); when Simkl cannot be told now (no network, busy,
    the sign-in ended) it and the rest stay, and with `stop` the caller hears why."""
    rows = [row for row in _rows(profile) if row.get('item') and _is_mine(api, profile, row.get('whose'))]
    sent = 0
    for index, row in enumerate(rows):
        if index:
            _rest(PACE)
        item = row['item']
        try:
            api.add_history(profile, _kind(item), ids_of(item), _iso((row.get('at') or (time.time() if now is None else now)) - _ahead(api, profile)), item.get('season'), item.get('episode'))
            sent += 1
        except api.Problem as problem:
            if _kind_of(problem) in CANNOT_BE_TOLD + ('not_set_up',):
                if stop:
                    raise
                if _kind_of(problem) == 'sign_in_again' and notify:
                    notify(t('Simkl'), t('Sign in to Simkl again to finish syncing.'))
                return sent, len(rows) - index
            _quiet(log, t('Simkl: one queued item was not accepted and was dropped'))
        _change_queue(profile, lambda every, row=row: [r for r in every if r != row])
    return sent, 0


def send_places(profile, api, store, log=lambda text: None):
    """Places made without a network. Simkl gives a place the time it is told, so one goes only when nothing newer is known: not when Simkl has a later place for the title,
    and not when it was played on, finished or taken away since. -> how many went."""
    rows = [row for row in _rows(profile) if row.get('place') and _is_mine(api, profile, row.get('whose'))]
    if not rows or not simkl_settings.get(profile, 'resume'):
        return 0
    sent, asked, theirs = 0, None, []
    for row in rows:
        if sent:
            _rest(PACE)
        if asked is None or _tick() - asked > FRESH:      # another device may have gone on meanwhile
            theirs, asked = _in_our_time(api.playback(profile), api, 'paused_at'), _tick()
        item, at = row['place'], float(row.get('at') or 0)
        newer = any(r['kind'] == _kind(item) and str((r.get('ids') or {}).get('tmdb')) == str(item.get('tmdb')) and _epoch(r.get('paused_at')) > at for r in theirs)
        try:
            if not newer and store.still(item, row.get('progress') or 0, at):
                api.scrobble(profile, 'pause', _kind(item), ids_of(item), row.get('progress') or 0, item.get('season'), item.get('episode'))
                sent += 1
        except api.Problem as problem:
            if _kind_of(problem) in CANNOT_BE_TOLD:
                raise
            _quiet(log, t('Simkl: scrobble %s not sent (%s)') % ('pause', _kind_of(problem)))
        _change_queue(profile, lambda every, row=row: [r for r in every if r != row])
    return sent


def put_right(profile, api, store, now):
    """This device's clock was ahead and has been put right: what was played then carries a time that is still to come, and nothing would ever be newer. The last sync knew how far
    ahead the clock was; where that does not help, a place counts as made at that sync (a newer one wins) and a finished title as finished now."""
    late = now + NEWER_BY
    rows = _rows(profile)
    if not any(float(row.get('at') or 0) > late for row in rows) and not store.times(lambda kind, when: when, late):
        return False
    ask = getattr(api, 'clock_ahead_now', None)
    ahead = ask(profile) if ask else _ahead(api, profile)
    last, simkl = simkl_settings.last_sync(profile), simkl_settings.synced_at_simkl(profile)
    by = last - simkl - ahead if simkl else 0

    def right(kind, when):
        if by > NEWER_BY and when - by <= late:
            return min(now, when - by)
        return max(1, min(now, simkl + ahead)) if kind == 'place' else now
    store.times(right, late, True)
    _change_queue(profile, lambda every: [dict(row, at=right('place' if row.get('place') else 'item', float(row['at']))) if float(row.get('at') or 0) > late else row for row in every])
    return True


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
        api.add_history(profile, _kind(item), ids_of(item), _iso(now - _ahead(api, profile)), item.get('season'), item.get('episode'))
        return 'marked'
    except api.Problem as problem:
        kind = _kind_of(problem)
        if kind == 'sign_in_again' and notify:
            notify(t('Simkl'), t('Sign in to Simkl again to keep marking what you watch.'))
        if kind in CANNOT_BE_TOLD and queue_add(profile, item, now, _whose(api, profile)):
            _quiet(log, t('Simkl: offline, the watched mark is kept to send later'))
            return 'queued'
        _quiet(log, t('Simkl: not marked (%s)') % kind)
        return 'dropped'


def scrobble(profile, action, item, progress, api, log=lambda text: None, now=None):
    """start | pause | stop around a playing item. A place that cannot be told is kept (queue_place). 'mark' lets start/stop through; resume points (pause, and a stop below 80%) need 'resume'. -> 'ok' | 'skipped' | 'retry' | 'dropped'."""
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
        if action != 'start':
            queue_place(profile, item, None, whose=_whose(api, profile))
        return 'ok'
    except api.Problem as problem:
        later = _kind_of(problem) in CANNOT_BE_TOLD
        if later and percent > 0 and (action == 'pause' or action == 'stop' and percent < WATCHED_AT):
            queue_place(profile, item, percent, now, _whose(api, profile))
        _quiet(log, t('Simkl: scrobble %s not sent (%s)') % (action, _kind_of(problem)))
        return 'retry' if later else 'dropped'


def _once_more(profile, item, api, log, now):
    """Finished again: Simkl does nothing for a title that was watched before, so other devices are told by a place at 100% (saved "at any progress", also for a watched title)."""
    scrobble(profile, 'pause', item, 100, api, log, now)


def on_stop(profile, item, position, total, api, log=lambda text: None, notify=None, now=None, again=False):
    """Playback stopped: the scrobble stop pushes the resume point (or, at 80%+, lets Simkl mark it); if that could not be sent and the title was finished, it is marked/queued the plain way."""
    item = dict(item, position=position, total=total)
    percent = progress_of(item)
    result = scrobble(profile, 'stop', item, percent, api, log, now)
    if percent >= WATCHED_AT and result in ('skipped', 'retry'):
        result = on_finished(profile, item, api, percent, log, notify, now)
        if again and result in ('marked', 'queued'):
            _once_more(profile, item, api, log, now)
        return result
    if again and percent >= WATCHED_AT and result == 'ok':
        _once_more(profile, item, api, log, now)
    if result == 'dropped':
        return 'dropped'
    return 'ok' if result == 'ok' else result


# ---- the app's own store ------------------------------------------------------------------------------------

class ContinueStore(object):
    """The Continue Watching file (ios_continue.py): `ios_continue` is that module, `read`/`write` its text file helpers (the service's continue_store())."""
    def __init__(self, ios_continue, read, write):
        self.m, self.read, self.write = ios_continue, read, write
        self.changed = 0      # places taken from Simkl since the worker last had the row reload
        self.behind = self.missed = False      # this turn: the Library could not be told, a title could not be taken in (asked again next time)

    def _data(self):
        """The file to change, with nobody in between (ios_continue.changing)."""
        return self.m.changing(self.read, self.write)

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

    def finished_before(self, item):
        """A film that was watched to the end before (here, or as Simkl told)."""
        return bool(item) and item['kind'] == 'movie' and self._key('movie', item['tmdb'], '', '') in (self.m.load(self.read).get('done') or {})

    def still(self, item, progress, at):
        """Is a kept place (made at `at`) still this device's last word on the title?"""
        data = self.m.load(self.read)
        key = self._key(_kind(item), item.get('tmdb'), item.get('season'), item.get('episode'))
        if progress >= 100:
            return key not in data['items']      # not started again here
        entry, total = data['items'].get(key) or {}, float((data['items'].get(key) or {}).get('total') or 0)
        if float((data.get('hidden') or {}).get(key) or 0) > at:      # removed here since: told, it would come back as the newest
            return False
        if float(entry.get('played') or 0) > at + NEWER_BY and total and abs(float(entry.get('position') or 0) - total * progress / 100.0) >= RESUME_MIN_GAIN:
            return False      # played on since
        ended = (data.get('done') or {}).get(key) if _kind(item) == 'movie' else (data.get('show_done') or {}).get('tmdb:%s' % item.get('tmdb'))
        return key in data['items'] and not (ended and float(ended) > at)

    def times(self, right, late, write=False):
        """Every time in the file later than `late` becomes right('place' | 'mark', time). -> how many there are."""
        found = 0
        with self._data() if write else contextlib.nullcontext(self.m.load(self.read)) as data:
            for entry in data['items'].values():
                if float(entry.get('played') or 0) > late:
                    entry['played'], found = right('place', float(entry['played'])), found + 1
            for name in ('hidden', 'done', 'show_done'):
                for key, when in list((data.get(name) or {}).items()):
                    if isinstance(when, (int, float)) and when > late:
                        data[name][key], found = right('mark', float(when)), found + 1
        if write:
            self.changed += found
        return found

    def _ended(self, data, kind, key, tmdb):
        """When this title (of a show: its last finished episode) was finished, as far as this device knows."""
        return float(((data.get('done') or {}).get(key) if kind == 'movie' else (data.get('show_done') or {}).get('tmdb:%s' % tmdb)) or 0)

    def _key(self, kind, tmdb, season, episode):
        return self.m.key({'kind': kind, 'tmdb_id': str(tmdb), 'season': self.m.number(season), 'episode': self.m.number(episode)})

    def raise_resume(self, row):
        """Put Simkl's place on a title the Continue file has with a known length. The newer place wins: with Simkl's time it replaces the device's own when it is later
        than the last play here (forward or back), and an older one never does; with no time it only ever moves forward. True when changed."""
        tmdb = (row.get('ids') or {}).get('tmdb')
        if not tmdb:
            return False
        with self._data() as data:
            moved = self._raise(data, self._key(row['kind'], tmdb, row.get('season'), row.get('episode')), row)
        self.changed += 1 if moved else 0
        return moved

    def _raise(self, data, key, row):
        entry, theirs = data['items'].get(key), _epoch(row.get('paused_at'))
        total, played = float((entry or {}).get('total') or 0), float((entry or {}).get('played') or 0)
        if row['kind'] == 'movie' and row.get('progress', 0) >= 99.5:      # finished once more on another device (_once_more)
            ended = self._ended(data, 'movie', key, '')
            if not theirs or played > theirs + NEWER_BY or entry and ended and played > ended >= theirs - NEWER_BY or not entry and ended >= theirs:
                return False
            data['items'].pop(key, None)
            data.setdefault('done', {})[key] = max(theirs, ended)
            return True
        if not entry or total <= 0 or row.get('progress', 0) >= WATCHED_AT:
            return False
        position, mine = total * float(row['progress']) / 100.0, float(entry.get('position') or 0)
        if theirs:      # also over a place at the very start: started again from the beginning is newer too
            if theirs <= played + NEWER_BY or position < SHORTEST or abs(position - mine) < RESUME_MIN_GAIN:
                return False
        elif position < mine + RESUME_MIN_GAIN:
            return False
        entry['position'] = round(position)
        if theirs:      # when it was watched: the row's order, and a title removed here before that shows again
            entry['played'] = max(played, theirs)
        return True

    def unknown(self, row, data=None):
        """The key of a partly watched title to take in from Simkl, or ''. Not one that has a place or a length here, was watched to 80%, was removed from the row
        (or finished here) after Simkl's time, or is an episode from before the show's last finished one."""
        ids = row.get('ids') or {}
        if not ids.get('tmdb') or not 0 < float(row.get('progress') or 0) < WATCHED_AT:
            return ''
        if row['kind'] == 'episode' and (row.get('season') is None or row.get('episode') is None):
            return ''
        key = self._key(row['kind'], ids['tmdb'], row.get('season'), row.get('episode'))
        data = data or self.m.load(self.read)
        entry = data['items'].get(key)
        if entry and (float(entry.get('position') or 0) or float(entry.get('total') or 0)):
            return ''
        theirs = _epoch(row.get('paused_at'))
        for marks in (data.get('hidden') or {}, data.get('done') or {}):
            if marks.get(key) is not None and theirs <= float(marks[key]) + NEWER_BY:      # a PC clock a little behind Simkl's
                return ''
        if row['kind'] == 'episode':
            finished = (data.get('show_done') or {}).get('tmdb:%s' % ids['tmdb'])
            if finished and theirs <= float(finished) + NEWER_BY:
                return ''
        if not entry and theirs and len(data['items']) >= self.m.LIMIT and theirs < min(float(e.get('played') or 0) for e in data['items'].values()):
            return ''      # older than everything the file keeps: it would be dropped as it was written
        return key

    def take(self, row, found, now=None):
        """A title this device does not know, put into the Continue file with its name, pictures and place (`found`: simkl_titles). True when it was."""
        total = float((found or {}).get('total') or 0)
        position = total * float(row.get('progress') or 0) / 100.0
        if position < SHORTEST:
            return False
        with self._data() as data:
            key = self.unknown(row, data)
            if key:
                self._put(data, key, row, found, position, total, now)
        self.changed += 1 if key else 0
        return bool(key)

    def _put(self, data, key, row, found, position, total, now):
        entry = dict(data['items'].get(key) or {})      # a choice made here before (player, version) is kept
        entry.update(kind=row['kind'], tmdb_id=str(row['ids']['tmdb']), title=found.get('title') or '', tvshowtitle=found.get('tvshowtitle') or '',
                     year=found.get('year') or '', position=round(position), total=round(total),
                     played=_epoch(row.get('paused_at')) or (time.time() if now is None else now))
        entry['art'] = found.get('art') or entry.get('art') or {}
        if row['kind'] == 'episode':
            entry.update(season=str(row['season']), episode=str(row['episode']))
        data['items'][key] = entry

    def mark_watched(self, rows, now=None):
        """Finished titles leave the Continue row, but not one that was started again here after that; a show's later 'last finished' mark is set like ios_continue.stopped does. -> how many rows changed something."""
        now = time.time() if now is None else now
        with self._data() as data:
            changed = self._mark(data, rows, now)
        self.changed += changed
        return changed

    def _mark(self, data, rows, now):
        changed = 0
        for row in rows:
            tmdb = (row.get('ids') or {}).get('tmdb')
            if not tmdb:
                continue
            key = self._key(row['kind'], tmdb, row.get('season'), row.get('episode'))
            entry = data['items'].get(key) or {}
            stamp, played, ended = _epoch(row.get('watched_at')), float(entry.get('played') or 0), self._ended(data, row['kind'], key, tmdb)
            again = (stamp and played > stamp + NEWER_BY or played > ended > 0 and ended >= stamp - NEWER_BY) \
                and 0 < float(entry.get('position') or 0) < float(entry.get('total') or 0) * WATCHED_AT / 100
            touched = not again and data['items'].pop(key, None) is not None
            if row['kind'] == 'movie':
                done = data.setdefault('done', {})
                if stamp and stamp > float(done.get(key) or 0) and stamp <= now + 86400:
                    done[key] = stamp
                    touched = True
                    if len(done) > DONE_KEEP:
                        data['done'] = dict(sorted(done.items(), key=lambda kv: -kv[1])[:DONE_KEEP])
            if row['kind'] == 'episode':
                marks = data.setdefault('show_done', {})
                name = 'tmdb:%s' % tmdb
                if stamp and stamp > float(marks.get(name) or 0) and stamp <= now + 86400:
                    marks[name] = stamp
                    touched = True
            changed += 1 if touched else 0
        return changed


# ---- pulling from Simkl ---------------------------------------------------------------------------------------

def pull_resume(profile, api, store, log=lambda text: None, details=None, now=None):
    """Simkl's partly watched titles -> this device's resume points; with `details(row)` (simkl_titles) a title started elsewhere is added to Continue Watching too.
    -> how many moved or came. Needs 'resume'."""
    if not simkl_settings.get(profile, 'resume'):
        return 0
    moved = 0
    rows = _in_our_time(api.playback(profile), api, 'paused_at')
    store.places = len(rows)      # for the log only
    for row in rows:
        try:
            moved += 1 if store.raise_resume(row) else 0
        except Exception:
            store.missed = True
            _quiet(log, t('Simkl: one resume point could not be kept'))
    if details:
        for row in sorted(rows, key=lambda r: _epoch(r.get('paused_at')), reverse=True)[:TAKEN_IN]:
            try:
                if store.unknown(row):
                    if store.take(row, details(row), now):
                        moved += 1
                    else:
                        store.missed = True
            except Exception:
                store.missed = True
                _quiet(log, t('Simkl: one resume point could not be kept'))
    return moved


def import_history(profile, api, store, library=None, log=lambda text: None, now=None):
    """Simkl's watched list since the last sync -> watched on the phone (the Continue file, and the Library's play counts through `library(rows)` when given). Needs 'import'."""
    if not simkl_settings.get(profile, 'import'):
        return 0
    last = simkl_settings.history_from(profile, lambda mark: _is_mine(api, profile, mark))      # another account's says nothing about this one
    rows = api.watched(profile, _iso(max(0, last - OVERLAP)) if last else None)
    if not rows:
        return 0
    rows = _in_our_time(rows, api, 'watched_at')
    changed = store.mark_watched(rows, now)
    if library:
        try:
            library(rows)
        except Exception:
            store.behind = True
            _quiet(log, t('Simkl: the Library play counts were not updated'))
    return changed


def run_cycle(profile, api, store, library=None, log=lambda text: None, notify=None, now=None, playing=lambda: False, details=None, everything=False):
    """One slow-loop turn: send the queue, pull resume points and history, then remember when. Nothing changed at Simkl since the last turn: only that is asked (`everything`: Sync now,
    asks all the same). -> 'done' | 'busy' | 'signed_out' | 'paused' | 'changed' (somebody else signed in meanwhile) | 'not_set_up' | 'retry' | 'sign_in_again'."""
    if playing():
        return 'busy'
    if not api.signed_in(profile):
        return 'signed_out'
    if not active(profile, api):      # Trakt is the service in use: nothing is sent or pulled, the queue waits
        return 'paused'
    began = time.time() if now is None else now
    try:
        try:
            getattr(api, 'know_account', lambda profile: None)(profile)
        except api.Problem as problem:
            if retryable(problem) or _kind_of(problem) in ('sign_in_again', 'not_set_up'):
                raise      # any other answer: the sign-in's own mark does
        mark = _whose(api, profile)
        with _for(api, profile, mark):
            more = _turn(profile, api, store, library, log, notify, began, details, everything, mark)
            simkl_settings.mark_synced(profile, began, began - _ahead(api), mark, **more)
    except api.Problem as problem:
        kind = _kind_of(problem)
        if kind == 'sign_in_again' and notify:
            notify(t('Simkl'), t('Sign in to Simkl again to keep syncing.'))
        _quiet(log, t('Simkl: sync stopped (%s)') % kind)
        return 'changed' if kind == 'other_account' else kind if kind in ('not_set_up', 'sign_in_again') else 'retry'
    _quiet(log, '%s, %s' % (t('Simkl: synced'), store.news))
    return 'done'


def _turn(profile, api, store, library, log, notify, began, details, everything, mark):
    """-> what mark_synced is to remember besides the time."""
    store.behind = store.missed = False
    store.news, store.places = 'nothing new', None      # what the log says: numbers only, never a name or a title
    put_right(profile, api, store, began)
    flush_queue(profile, api, log, notify, began, stop=True)
    importing = simkl_settings.get(profile, 'import')
    changed = getattr(api, 'activities', lambda profile: '')(profile)      # before what it stands for is asked
    seen = [changed, importing, simkl_settings.get(profile, 'resume'), mark] if changed else None
    if seen and seen == simkl_settings.seen(profile) and not everything and not any(row.get('place') and _is_mine(api, profile, row.get('whose')) for row in _rows(profile)):
        return {}
    import_history(profile, api, store, library, log, began)      # first: what Simkl says is finished is marked before places bring titles in
    send_places(profile, api, store, log)      # after it: a place of what was finished elsewhere since is not told
    moved = pull_resume(profile, api, store, log, details, began)
    store.news = 'resume points are off' if store.places is None else '%d places at Simkl, %d taken over here' % (store.places, moved)
    more = {'seen': None if store.behind or store.missed else seen}
    if importing and not store.behind:
        more['history'] = began - _ahead(api)
    else:      # not brought in now: it goes on from where it was
        more['history'] = simkl_settings.history_from(profile, lambda mark: _is_mine(api, profile, mark)) if simkl_settings.synced_history(profile) else 0
    return more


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
        self.again, self.whose = False, None      # watched to the end before; the account it was started under
        self.turn, self.waiting, self.busy = threading.Lock(), [], False

    def _tell(self, item, work, finished=False):
        """One after the other, in the order it happened, on one thread. What waits of the same title is old once something later comes, but that it was finished is always told."""
        mark = self.whose
        with self.turn:
            self.waiting = [one for one in self.waiting if one[2] or not _same(one[0], item)] + [(item, lambda: self._as(mark, work), finished)]
            if self.busy:
                return
            self.busy = True
        try:
            self.spawn(self._run)
        except Exception:      # no thread to be had now: the next event tries again
            self.busy = False
            raise

    def _as(self, mark, work):
        with _for(self.api, self.profile, mark):
            work()

    def _run(self):
        failed = None
        while True:
            with self.turn:
                if not self.waiting:
                    self.busy = False
                    break
                work = self.waiting.pop(0)[1]
            try:
                work()
            except Exception as error:      # noqa: BLE001 - the next one is told all the same
                failed = error
        if failed:
            raise failed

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
                    self.again, self.whose = self.store.finished_before(self.item), _whose(self.api, self.profile)
                    self.at = self.total = 0.0
                    self.tick()
            self._send('start')
        elif method == 'Player.OnPause':
            self.tick()
            self._send('pause')
        elif method == 'Player.OnStop' and self.item is not None:
            item, at, total, again = self.item, self.at, self.total, self.again
            self.item = None
            if total > 0 and _is_mine(self.api, self.profile, self.whose):
                now = self.clock()      # when it happened, not when the thread gets to it
                self._tell(item, lambda: on_stop(self.profile, item, at, total, self.api, self.log, self.notify, now, again), 100.0 * at / total >= WATCHED_AT)

    def _send(self, action):
        if self.item is None or not _is_mine(self.api, self.profile, self.whose):
            return
        item = dict(self.item, position=self.at, total=self.total)
        now = self.clock()
        self._tell(item, lambda: scrobble(self.profile, action, item, progress_of(item), self.api, self.log, now))
