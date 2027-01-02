"""One log line per stream pick and per backup attempt, so a run that fails says why (ISSUE-623 pick traces, owner's Black Clover S02E09 log).

The line names the route, the provider, the quality, the size in GB, the debrid service and whether the row was checked as cached, how many seconds went by and how it ended
(resolved / timeout / error:<ExceptionType> / no_link / canceled / fallback_started). Never a link, a token, a magnet or hash, a Drive id or a release name. Kodi-free: `log` and `now`
are injected, and the pick time is kept in a Home window property so the Umbrella script and the fallback (different threads) share it."""
import time

PICKED = 'KodiIOS.Pick.At'
ROUTE = 'KodiIOS.Pick.Route'


def _word(value, limit=40):
    """A short plain word for the log: letters, digits and a few separators only."""
    text = ''.join(c for c in str(value or '') if c.isalnum() or c in ' .,_-|')[:limit].strip()
    return text or '?'


def describe(item):
    """'provider=torrentio quality=1080p size=1.72GB debrid=AllDebrid state=unchecked' from a source dict (Umbrella's or a backup candidate)."""
    item = item if isinstance(item, dict) else {}
    try:
        size = float(item.get('size') or 0)
        size_text = '%.2fGB' % size if size else '?'
    except (TypeError, ValueError):
        size_text = '?'
    source = str(item.get('source') or '').upper()
    state = 'cached' if 'CACHED' in source or item.get('cached') else 'unchecked' if 'UNCHECKED' in source else 'uncached' if 'UNCACHED' in source else 'unknown'
    return 'provider=%s quality=%s size=%s debrid=%s state=%s' % (_word(item.get('provider') or item.get('scraper')), _word(item.get('quality')), size_text,
                                                                   _word(item.get('debrid')), state)


def picked(item, route='umbrella', home=None, log=None, now=time.time):
    """The person picked a row. Remembers when, so a later fallback can say how long Umbrella had."""
    _write(log, 'Kodi iOS pick: route=%s %s' % (route, describe(item)))
    if home is not None:
        try:
            home.setProperty(PICKED, '%.3f' % now())
            home.setProperty(ROUTE, route)
        except Exception:
            pass


def seconds_since_pick(home, now=time.time):
    try:
        return max(0.0, now() - float(home.getProperty(PICKED)))
    except Exception:
        return None


def fallback_started(home, why, log=None, now=time.time):
    """The backup search began; says after how many seconds of the pick's own resolve and why."""
    took = seconds_since_pick(home, now)
    _write(log, 'Kodi iOS pick: outcome=fallback_started after=%s why=%s' % ('%.1fs' % took if took is not None else '?', _word(why, 60)))


def outcome_name(error):
    """resolved / timeout / error:<ExceptionType> for one resolve attempt (error None means a link came back)."""
    if error is None:
        return 'resolved'
    if isinstance(error, TimeoutError):
        return 'timeout'
    return 'error:%s' % type(error).__name__


def attempt(item, outcome, seconds, route='backup', log=None):
    _write(log, 'Kodi iOS pick: route=%s %s outcome=%s took=%.1fs' % (route, describe(item), outcome, seconds))


def _write(log, text):
    try:
        if log is None:
            import xbmc
            xbmc.log(text, xbmc.LOGINFO)
        else:
            log(text)
    except Exception:
        pass
