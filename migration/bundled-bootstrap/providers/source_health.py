"""Bounded local health of each source (roadmap step 11). Plain Python, no Kodi imports.

Records only a source name, an outcome kind and times: never a link, title, header or token. A confirmed failure puts a source in a
cooldown that grows with repeats and expires by itself; a refusal or rate limit (403/429/451) cools longest and is never hammered. A
cancel is never recorded, so cancelling can never penalise or advance a source. A success clears the cooldown and is remembered for a day,
so recent winners are tried first; a source never tried stays `unknown` (never called healthy). `retry(source)` is the deliberate
"try again now". The file is small, bounded and written atomically.
"""
import json
import os
import tempfile
import time
import threading

import source_contract
from reimagined_words import t

COOLDOWN = {                      # seconds for the 1st, 2nd, 3rd+ consecutive failure of that kind
    source_contract.OFFLINE: (120, 600, 1800),
    source_contract.TIMEOUT: (120, 600, 1800),
    source_contract.REFUSED: (900, 3600, 21600),
    source_contract.ACCOUNT_REQUIRED: (3600, 3600, 21600),
    source_contract.UNSUPPORTED: (21600, 21600, 86400),     # layout changed or unusable result
}
NO_PENALTY = (source_contract.EMPTY, source_contract.EXPIRED, source_contract.CANCELED, source_contract.OK)
RECENT = 24 * 3600
KEEP = 7 * 86400
MAX_ENTRIES = 64
NAME = 'source-health.json'
_STATE_LOCK = threading.RLock()


SAVE_SECONDS = 1.0      # how long record() waits for another writer before it gives up saving
MIN_WAIT = 30
MAX_WAIT = 24 * 3600
SWARM_MAX_WAIT = 24 * 3600      # one torrent version that delivered damaged pieces (p2p_rules)


def retry_after(error):
    """Retry-After seconds or HTTP date, including requests-style HTTP errors."""
    try:
        headers = getattr(error, 'headers', None) or getattr(getattr(error, 'response', None), 'headers', None) or {}
        value = str(headers.get('Retry-After') or headers.get('retry-after') or '').strip()
        if not value: return 0
        if value.isdigit(): return min(86400, int(value))
        import email.utils
        when = email.utils.parsedate_to_datetime(value)
        if when.tzinfo is None: return 0
        return max(0, min(86400, int(when.timestamp() - time.time())))
    except (AttributeError, ValueError, TypeError, OverflowError):
        return 0


class Health:
    def __init__(self, path='', clock=time.time, post=None):
        self.path, self.clock, self.post = path, clock, post     # post(kind, title, text): the app's notice list (notices.note)
        self.data = self._load()
        self.last_notice = 0

    def _load(self, strict=False):
        try:
            import math
            with open(self.path, 'r', encoding='utf-8') as handle:
                raw = handle.read(128 * 1024 + 1)
            data = json.loads(raw) if len(raw) <= 128 * 1024 else {}
            clean = {}
            for key, value in (data.items() if isinstance(data, dict) else []):
                if not isinstance(key, str) or not isinstance(value, dict): continue
                entry = {}
                for field in ('ok', 'failed', 'until', 'asked'):
                    number = value.get(field, 0)
                    entry[field] = number if isinstance(number, (int, float)) and math.isfinite(number) else 0
                fails = value.get('fails', 0)
                entry['fails'] = max(0,min(1000,int(fails))) if isinstance(fails,(int,float)) and math.isfinite(fails) else 0
                entry['kind'] = value.get('kind') if value.get('kind') in source_contract.OUTCOMES else ''
                entry['said'] = 1 if value.get('said') == 1 else 0
                auth = value.get('auth')          # the account modules keep these here (debrid_account, torbox_account): the refusal code and the plan
                if isinstance(auth, str) and 0 < len(auth) <= 40 and auth.replace('_', '').isalnum():
                    entry['auth'] = auth
                for field in ('premium', 'paid_once'):
                    if isinstance(value.get(field), bool):
                        entry[field] = value[field]
                clean[key] = entry
            return clean
        except PermissionError:
            if strict:
                raise
            return {}
        except (OSError, ValueError, TypeError):
            return {}

    def _save(self, strict=False):
        if not self.path:
            return
        now = self.clock()
        live = {k: v for k, v in self.data.items() if now - max(v.get('ok', 0), v.get('failed', 0)) <= KEEP}
        for k in sorted(live, key=lambda k: max(live[k].get('ok', 0), live[k].get('failed', 0)))[:-MAX_ENTRIES]:
            live.pop(k)
        self.data = live
        tmp = None
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(self.path), prefix='.health-')
            with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                json.dump(live, handle)
            os.replace(tmp, self.path)
        except OSError:
            if strict:
                raise
        finally:
            if tmp and os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    def record(self, source, outcome, wait=0):
        """Merge concurrent interpreter outcomes without overwriting another source."""
        if outcome == source_contract.CANCELED or outcome not in source_contract.OUTCOMES:
            return
        if not self.path:
            self._record(source, outcome, wait)
            return self._history(source, outcome)
        from file_lock import exclusive
        deadline = time.monotonic() + SAVE_SECONDS
        while True:
            try:
                os.makedirs(os.path.dirname(self.path), exist_ok=True)
                with _STATE_LOCK, exclusive(str(self.path) + '.lock', blocking=False):
                    self.data = self._load(strict=True)
                    self._record(source, outcome, wait, strict=True)
                return self._history(source, outcome)
            except (BlockingIOError, PermissionError) as error:
                if time.monotonic() >= deadline:
                    return self._unsaved(source, outcome, wait, error)
                time.sleep(.005)
            except OSError as error:
                return self._unsaved(source, outcome, wait, error)

    def _unsaved(self, source, outcome, wait, error):
        """The file could not be written: this process still acts on the outcome (a wait the server asked for is kept), and the log says so. Only the kind of
        source is named: a key such as swarm:<hash> says which video was played."""
        import quiet
        quiet.note('source health not saved for ' + str(source).split(':')[0], error)
        self.data = self._load()
        self._record(source, outcome, wait, save=False)
        self._history(source, outcome)

    def _record(self, source, outcome, wait=0, strict=False, save=True):
        """Count an outcome for a source. Canceled, empty and expired change nothing; ok clears failures."""
        if outcome == source_contract.CANCELED or outcome not in source_contract.OUTCOMES:
            return
        now, entry = self.clock(), self.data.setdefault(str(source), {})
        if outcome == source_contract.OK:
            entry.update(ok=now, fails=0, until=0, kind='', asked=0)
        elif outcome in COOLDOWN:
            fails = int(entry.get('fails', 0)) + 1
            steps = COOLDOWN[outcome]
            span = steps[min(fails, len(steps)) - 1]
            if wait and outcome in (source_contract.REFUSED, source_contract.OFFLINE, source_contract.TIMEOUT):
                span = max(MIN_WAIT, min(SWARM_MAX_WAIT if str(source).startswith('swarm:') else MAX_WAIT, wait))        # the server said how long: honour that, not our table
                entry['asked'] = now + span
            entry.update(failed=now, fails=fails, kind=outcome, until=now + span, said=0)
        if save:
            # A Windows reader can briefly deny atomic replacement: record() then merges afresh and tries again.
            self._save(strict=strict)
            self.tell()                    # it saves too, so only where the file is ours to write

    def asked(self, source, now=None):
        """Until when the site itself asked us to wait; 0 when it did not."""
        now = self.clock() if now is None else now
        until = (self.data.get(str(source)) or {}).get('asked', 0)
        return until if until > now else 0

    def forget(self, source):
        """Repair: drop our own resting state for one source. A wait the site asked for stays. -> True when the source is free to be asked."""
        if not self.path:
            if self.asked(source):
                return False
            self.data.pop(str(source), None)
            return True
        from file_lock import exclusive
        deadline = time.monotonic() + SAVE_SECONDS
        while True:
            try:
                os.makedirs(os.path.dirname(self.path), exist_ok=True)
                with _STATE_LOCK, exclusive(str(self.path) + '.lock', blocking=False):
                    self.data = self._load(strict=True)
                    if self.asked(source):
                        return False
                    if self.data.pop(str(source), None) is not None:
                        self._save(strict=True)
                    return True
            except (BlockingIOError, PermissionError) as error:
                failed = error      # Python drops `error` when the block ends
                if time.monotonic() >= deadline:
                    break
                time.sleep(.005)
            except OSError as error:
                failed = error
                break
        import quiet
        quiet.note('source health not cleared', failed)
        return True

    def _history(self, source, outcome):
        """The same outcome for the page's history (provider_recovery keeps only the sources it knows by name)."""
        try:
            import provider_recovery
            journal = provider_recovery.Recovery(os.path.join(os.path.dirname(self.path), provider_recovery.FILE) if self.path else '', clock=self.clock)
            journal.outcome(str(source), outcome, (self.data.get(str(source)) or {}).get('until', 0))
        except Exception:
            pass

    def state(self, source, now=None):
        """'cooldown' (skip), 'recent' (worked in the last day), or 'unknown' (no news: still eligible, not called healthy)."""
        now = self.clock() if now is None else now
        entry = self.data.get(str(source)) or {}
        if entry.get('until', 0) > now:
            return 'cooldown'
        return 'recent' if entry.get('ok', 0) and now - entry['ok'] <= RECENT and not entry.get('fails') else 'unknown'

    def retry(self, source):
        """The deliberate retry: forget the cooldown now (the failure count stays, so a second failure cools longer)."""
        entry = self.data.get(str(source))
        if entry:
            entry['until'] = 0
            self._save()

    def order(self, sources, now=None, retry=()):
        """Eligible sources: not cooling down (unless asked again), recent winners first by recency, the rest in their given order."""
        now = self.clock() if now is None else now
        sources = [s for s in sources if s in retry or self.state(s, now) != 'cooldown']
        recent = sorted([s for s in sources if self.state(s, now) == 'recent'], key=lambda s: -self.data[str(s)]['ok'])
        return recent + [s for s in sources if s not in recent]

    NOTICE_EVERY = 1800

    def tell(self, now=None):
        """One calm line in the Notifications list when a source starts resting: once per cooldown, at most one every 30 minutes, never a popup,
        never a name list longer than three, no link or error text. Does nothing without a `post`."""
        if self.post is None:
            return None
        now = self.clock() if now is None else now
        new = sorted(k for k, v in self.data.items() if v.get('until', 0) > now and not v.get('said') and ':' not in k)
        if not new or now - self.last_notice < self.NOTICE_EVERY:
            return None
        names = [n.replace('-', ' ').title() if n.islower() else n for n in new]
        shown = ', '.join(names[:3]) + (t(' and %d more') % (len(names) - 3) if len(names) > 3 else '')
        minutes = max(1, int(min(self.data[k]['until'] for k in new) - now) // 60 + 1)
        title = t('A source is resting') if len(new) == 1 else t('Some sources are resting')
        text = t('%s did not answer. Others are used, and it is tried again in about %d min.') % (shown, minutes)
        for k in new:
            self.data[k]['said'] = 1
        self.last_notice = now
        self._save()
        try:
            self.post('info', title, text)
        except Exception:
            pass
        return title, text

    def report(self, now=None):
        """Names and states only, for a log line."""
        now = self.clock() if now is None else now
        return {k: self.state(k, now) for k in sorted(self.data)}


def default(profile=None):
    """The app's own store, or an in-memory one when there is no profile."""
    try:
        if profile is None:
            import xbmcvfs
            profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
        post = None
        try:
            import notices
            post = notices.note
        except Exception:
            post = None
        return Health(os.path.join(str(profile), NAME), post=post)
    except Exception:
        return Health('')


class FamilyHealth:
    """The Sports router's own per-stream health (sports_stream_health) plus a shared cooldown per source family ("Crew 720" -> family Crew):
    every ok/fail is also recorded as `sports:<family>`, and a family cooling down is tried after the others (never dropped: a live game
    may have few sources, and the person's own pick still leads)."""
    def __init__(self, inner, shared):
        self.inner, self.shared = inner, shared

    def __getattr__(self, name):
        return getattr(self.inner, name)

    @staticmethod
    def family(name):
        return 'sports:' + (str(name).split() or ['sports'])[0].lower()

    def ok(self, name, stats=None):
        self.inner.ok(name, stats)
        self.shared.record(self.family(name), source_contract.OK)

    def fail(self, name, reason=''):
        self.inner.fail(name, reason)
        kind = source_contract.TIMEOUT if 'no picture' in str(reason) else source_contract.OFFLINE
        self.shared.record(self.family(name), kind)

    def order(self, choices, key=None, quality=None, first=None):
        ranked = self.inner.order(choices, key=key, quality=quality, first=first)
        cooling = [c for c in ranked if c is not first and self.shared.state(self.family(key(c) if key else c)) == 'cooldown']
        return [c for c in ranked if c not in cooling] + cooling
