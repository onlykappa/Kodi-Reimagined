"""A breadcrumb for runs that end without a clean stop (iPhone 7, 2026-12-07: the app vanished during a peer-to-peer try and kodi.log simply ended; iOS gives an app no log line when it
is killed for memory, and a crash writes nothing either). Every few seconds the service writes a tiny file: when, the app's peak memory, thread count, what was on screen and whether
a stream was opening or playing. A clean stop marks it done. The next start reads it: a file still marked running means the last run was cut off, and the line logged says when it was last seen
and what it was doing. Pure apart from the file."""
import json
import os
import time

NAME = 'last-run.json'


def peak_mb():
    """The app's peak resident memory so far in MB (ru_maxrss is bytes on iOS and macOS, kilobytes on Linux), or 0 when unknown."""
    try:
        import resource
        import sys
        value = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return int(value / 1048576) if sys.platform == 'darwin' else int(value / 1024)
    except Exception:
        return 0


def _path(folder):
    return os.path.join(folder, NAME)


def read(folder):
    try:
        with open(_path(folder), encoding='utf-8') as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def _write(folder, data):
    try:
        os.makedirs(folder, exist_ok=True)
        temp = _path(folder) + '.tmp'
        with open(temp, 'w', encoding='utf-8') as handle:
            json.dump(data, handle, separators=(',', ':'))
        os.replace(temp, _path(folder))
    except (OSError, TypeError, ValueError):
        pass


def beat(folder, clock=time.time, **facts):
    """Record that the app is running now, with what it was doing."""
    facts.update(at=int(clock()), clean=False, peak_mb=peak_mb())
    _write(folder, facts)


def stop(folder, clock=time.time):
    """Record a clean stop."""
    previous = read(folder) or {}
    previous.update(at=int(clock()), clean=True)
    _write(folder, previous)


def report(previous, clock=time.time):
    """One log line about the last run, or '' when it ended cleanly (or there was none)."""
    if not previous or previous.get('clean', True):
        return ''
    ago = max(0, int(clock()) - int(previous.get('at') or 0))
    facts = ', '.join('%s %s' % (key, previous[key]) for key in ('build', 'screen', 'doing', 'threads', 'peak_mb') if previous.get(key) not in (None, ''))
    return 'last run: ended without a clean stop; last seen %s ago (%s). A kill for memory or a crash leaves no other line.' % (_ago(ago), facts or 'no details')


def _ago(seconds):
    if seconds < 90:
        return '%d s' % seconds
    if seconds < 5400:
        return '%d min' % round(seconds / 60.0)
    return '%.1f h' % (seconds / 3600.0)
