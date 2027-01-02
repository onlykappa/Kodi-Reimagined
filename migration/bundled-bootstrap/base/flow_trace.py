"""One millisecond timeline for a play or a peer attempt (owner, 2026-12-07: "add everything ... so every ms can be tracked").

Every step writes one line: `Kodi iOS trace p2p +12345 ms (+210) step | key=value ...`. `+N ms` is the time since the flow began, `(+N)` since the last step written by
this interpreter. The flow's start time is kept on the Home window so the plugin script, the service and the player all count from the same moment. Links, tokens and
addresses never reach a line: anything that looks like one is replaced. Outside Kodi (tests) lines go to SINK."""
import re
import time

PROPERTY = 'KodiIOS.Trace.'
SINK = []
_last = {}
_local = {}
_LINK = re.compile(r'(?:https?|magnet|plugin)://?\S*|magnet:\?\S*', re.I)


def safe(value, limit=140):
    text = _LINK.sub('<link>', str(value)).replace('\n', ' ').replace('\r', ' ')
    return text if len(text) <= limit else text[:limit - 1] + '…'


def _home(home):
    if home is not None:
        return home
    try:
        import xbmcgui
        return xbmcgui.Window(10000)
    except Exception:
        return None


def _write(line):
    try:
        import xbmc
        xbmc.log(line, xbmc.LOGINFO)
    except Exception:
        SINK.append(line)


def begin(flow, home=None, now=time.time, **facts):
    """Start (or restart) the timeline of `flow` ('open', 'p2p')."""
    t0 = now()
    _local[flow] = t0
    _last[flow] = t0
    window = _home(home)
    try:
        if window is not None:
            window.setProperty(PROPERTY + flow, '%.3f' % t0)
    except Exception:
        pass
    mark(flow, 'begin', home=home, now=now, **facts)


def started(flow, home=None):
    """The flow's start (wall clock seconds), or None."""
    window = _home(home)
    try:
        value = window.getProperty(PROPERTY + flow) if window is not None else ''
        if value:
            return float(value)
    except Exception:
        pass
    return _local.get(flow)


def mark(flow, step, home=None, now=time.time, **facts):
    """One line. Never raises: a log line must not be able to break a play."""
    try:
        moment = now()
        t0 = started(flow, home)
        total = int((moment - t0) * 1000) if t0 is not None else -1
        gap = int((moment - _last.get(flow, moment)) * 1000)
        _last[flow] = moment
        rest = ' | ' + ' '.join('%s=%s' % (k, safe(v)) for k, v in facts.items()) if facts else ''
        _write('Kodi iOS trace %s +%d ms (+%d) %s%s' % (flow, total, gap, safe(step, 80), rest))
    except Exception:
        pass
