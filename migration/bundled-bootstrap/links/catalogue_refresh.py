"""Bounded direct UIndex list refreshes, independent of Chrome. Python 3.8 stdlib."""
import json
import os
import tempfile
import threading
import time

import catalogue_drive_sync as storage
from file_lock import exclusive, replace

FILE = 'catalogue-refresh.json'
PATHS = tuple('/top.php?c=%s%s' % (category, '&t=' + period if period else '')
              for period in ('24h', '', '30d', '3m', '6m', '1y', 'all')
              for category in ('1', '2', '7'))
DEFAULTS = {'enabled': False, 'requested': 0, 'handled': 0, 'stop': 0,
            'cursor': 0, 'next_at': 0, 'not_before': 0, 'interval': 900}


def state(profile):
    value = dict(DEFAULTS, **storage.read(profile, FILE))
    value['enabled'] = value.get('enabled') is True
    for key in DEFAULTS:
        if key != 'enabled' and (type(value[key]) not in (int, float) or not 0 <= value[key] <= 10 ** 12):
            value[key] = DEFAULTS[key]
    return value


def update(profile, change, name=FILE):
    folder = storage.folder(profile)
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, name)
    with exclusive(target + '.lock'):
        value = storage.read(profile, name)
        change(value)
        descriptor, temporary = tempfile.mkstemp(prefix='.refresh-', dir=folder)
        try:
            with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
                json.dump(value, handle, allow_nan=False)
            replace(temporary, target)
        finally:
            if os.path.exists(temporary):
                os.remove(temporary)
        return value


def configure(profile, enabled=None, interval=None):
    def change(value):
        if enabled is not None:
            value['enabled'] = bool(enabled)
            if not enabled:
                value['stop'] = state(profile)['stop'] + 1
        if interval is not None:
            value['interval'] = min(86400, max(300, int(interval)))
    update(profile, change)
    return state(profile)


def request(profile):
    return update(profile, lambda value: value.update(requested=state(profile)['requested'] + 1))


def stop(profile):
    return update(profile, lambda value: value.update(stop=state(profile)['stop'] + 1))


def run_round(profile, fetch=None, cancel=lambda: False, permitted=None,
              clock=time.monotonic, wall=time.time, sleep=time.sleep, progress=lambda value: None):
    import hosted_sources as transport
    import provider_candidate_uindex as reader
    import shared_link_catalog as catalogue
    import source_contract
    import stream_providers
    import torrent_gate
    import stremio_source
    os.makedirs(storage.folder(profile), exist_ok=True)
    try:
        with exclusive(os.path.join(storage.folder(profile), 'catalogue-refresh-job.lock'), blocking=False):
            options = state(profile)
            if wall() < options.get('not_before', 0):
                return {'status': 'waiting', 'requests': 0}
            cursor = int(options.get('cursor', 0)) % len(PATHS)
            generation = options.get('stop', 0)
            end = clock() + 20
            result = {'status': 'refreshed', 'requests': 0, 'rows': 0, 'added': 0, 'pages': 0,
                      'page_cap': 4, 'unique_hashes': 0, 'cursor': cursor, 'http': 0}
            seen = set()
            def stopped():
                return cancel() or state(profile).get('stop', 0) != generation
            def allowed():
                return ('uindex' not in stream_providers.off_keys(profile)
                        and (permitted(profile) if permitted else torrent_gate.may_search(profile)))
            update(profile, lambda value: value.update(running=True, status='refreshing',
                last_attempt=wall(), handled=options.get('requested', 0)))
            wait = 60
            try:
                with torrent_gate.search(profile=profile) as gate:
                    bounded = transport.bounded_fetch(gate.guard(fetch or transport.default_fetch), stopped, end, clock)
                    for index in range(4):
                        if stopped():
                            result['status'] = 'stopped'
                            break
                        if not allowed() or not gate.ok():
                            result['status'] = 'not-allowed'
                            break
                        if index:
                            until = clock() + 2
                            while clock() < until and not stopped():
                                sleep(min(.1, until - clock()))
                        if stopped():
                            result['status'] = 'stopped'
                            break
                        if clock() >= end:
                            result['status'] = 'time-limit'
                            break
                        if not allowed() or not gate.ok():
                            result['status'] = 'not-allowed'
                            break
                        # Never route these list reads through a configured Chrome bridge.
                        result['requests'] += 1
                        reply = bounded(reader.UIndex.host + PATHS[cursor], timeout=min(8, end - clock()))
                        result['http'] = reply.get('status', 0)
                        if stopped() or not allowed() or not gate.ok():
                            result['status'] = 'stopped' if stopped() else 'not-allowed'
                            break
                        code = reply.get('status', 0)
                        if code in (401, 403, 429):
                            result['status'] = 'refused'
                            wait = max(60, stremio_source.retry_after(reply.get('headers')) or 900)
                            break
                        if code != 200:
                            result['status'] = 'no-answer'
                            wait = 300
                            break
                        try:
                            rows = reader.UIndex().parse(reply.get('body', ''), {})
                        except (ValueError, TypeError):
                            result['status'] = 'site-changed'
                            wait = 900
                            break
                        # Observation dates do not export current peer/cache proof.
                        merged = catalogue.observe(profile, rows, source='uindex', at=wall(), cancel=stopped)
                        if merged.get('canceled'):
                            result['status'] = 'stopped'
                            break
                        seen.update(row['torrent_hash'] for row in rows)
                        result.update(rows=result['rows'] + len(rows), added=result['added'] + merged['added'],
                                      pages=result['pages'] + 1, unique_hashes=len(seen))
                        cursor = (cursor + 1) % len(PATHS)
                        result['cursor'] = cursor
                        update(profile, lambda value: value.update(cursor=cursor))
                        progress(dict(result))
            except transport.Stop:
                result['status'] = 'stopped' if stopped() else 'time-limit'
            except source_contract.Outcome:
                result['status'] = 'not-allowed'
            except Exception:
                result['status'] = 'refresh-unavailable'
                wait = 300
            finally:
                now = wall()
                interval = min(86400, max(300, int(options.get('interval', 900))))
                update(profile, lambda value: value.update(running=False, status=result['status'],
                    last_result=dict(result), last_finished=now, not_before=now + wait,
                    next_at=now + max(interval, wait),
                    last_success=now if result['pages'] else value.get('last_success', 0)))
            return result
    except BlockingIOError:
        return {'status': 'already-running', 'requests': 0}


class Worker:
    def __init__(self, profile, abort=lambda: False, wall=time.time):
        self.profile, self.abort, self.wall = profile, abort, wall
        self.thread = None

    def step(self):
        if self.abort() or (self.thread and self.thread.is_alive()):
            return 3
        options = state(self.profile)
        manual = options.get('requested', 0) > options.get('handled', 0)
        now = self.wall()
        if now < options.get('not_before', 0) or not (manual or options.get('enabled') is True and now >= options.get('next_at', 0)):
            return 3
        self.thread = threading.Thread(target=lambda: run_round(self.profile, cancel=self.abort),
                                       name='saved-sources-direct-refresh', daemon=True)
        self.thread.start()
        return 3
