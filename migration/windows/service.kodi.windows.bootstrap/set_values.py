"""The grey values of three Windows settings rows (Version 1.2 boards 2 and 3; beta 1 showed them empty): Media > Library status ("130 ready"), Media > Where downloads go
("Google Drive") and Live TV > Choose channels ("34 of 512 shown"). Read from the same places as the pages they open, never from the network; a value that
cannot be read is '' and never stops the page.
"""
import os
import sys


def _ios_lib():
    import xbmcaddon
    lib = os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib')
    if lib not in sys.path:
        sys.path.insert(0, lib)


def ready_words(counts):
    """Library status: the ready count of the Library index, as the status page counts it; 'Not checked yet' before the first check."""
    if not counts or not counts.get('total'):
        return 'Not checked yet'
    return '%d ready' % counts.get('ready', 0)


def version_words(info):
    """The app's version for System information: 'Version 1.2 \u00b7 build 224' from the package's build.json; '' when it has none (Kodi's add-on
    version, 1.0.0, is not the app's and is never shown)."""
    info = info if isinstance(info, dict) else {}
    version, build = str(info.get('version') or '').strip(), info.get('build')
    parts = []
    if version:
        parts.append('Version ' + version)
    if build:
        parts.append('build %s' % build)
    return ' \u00b7 '.join(parts)


def uptime_words(seconds):
    """How long the app has run: 'Just started', '12 min', '2 h 5 min', '1 day 3 h'."""
    minutes = int((seconds or 0) // 60)
    if minutes < 1:
        return 'Just started'
    if minutes < 60:
        return '%d min' % minutes
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return '%d h %d min' % (hours, minutes) if minutes else '%d h' % hours
    days, hours = divmod(hours, 24)
    return '%d day%s %d h' % (days, '' if days == 1 else 's', hours) if hours else '%d day%s' % (days, '' if days == 1 else 's')


def process_seconds():
    """Seconds since this process (Kodi) started, from Windows' own process clock; 0 when it cannot be read."""
    try:
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.windll.kernel32
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        made, gone, kern, user = (wintypes.FILETIME() for _ in range(4))
        if not kernel.GetProcessTimes(kernel.GetCurrentProcess(), ctypes.byref(made), ctypes.byref(gone), ctypes.byref(kern), ctypes.byref(user)):
            return 0
        started = ((made.dwHighDateTime << 32) | made.dwLowDateTime) / 1e7 - 11644473600     # FILETIME (1601, 100 ns) to Unix seconds
        import time
        return max(0, time.time() - started)
    except Exception:
        return 0


def positions(headings):
    """Where each row sits in its card (boards: rounded cards with a gap between groups): 'first', 'mid', 'last' or 'only', one word per row of `headings`
    (True for a heading, which is no card row and gets ''). Rows between two headings are one card."""
    out = []
    for i, heading in enumerate(headings):
        if heading:
            out.append('')
            continue
        before = i > 0 and not headings[i - 1]
        after = i + 1 < len(headings) and not headings[i + 1]
        out.append('mid' if before and after else 'last' if before else 'first' if after else 'only')
    return out


RATE_SETTING = 'videoscreen.resolution'


def _mode(label):
    """(size, hertz) from one of Kodi's screen-mode names ('1920x1080 @ 144.00Hz - Full screen'), or None when the name has no size and rate."""
    import re
    size = re.search(r'(\d{3,5})\s*[x\u00d7]\s*(\d{3,5})', label or '')
    rate = re.search(r'(\d+(?:[.,]\d+)?)\s*hz', label or '', re.I)
    if not size or not rate:
        return None
    return '%sx%s' % size.groups(), float(rate.group(1).replace(',', '.'))


def rate_words(hertz):
    """144.0 -> '144 Hz', 59.94 -> '59.94 Hz'."""
    if abs(hertz - round(hertz)) < 0.005:
        return '%d Hz' % round(hertz)
    return ('%.2f' % hertz).rstrip('0').rstrip('.') + ' Hz'


def rate_choices(options, value):
    """Board 7, Refresh rate: Kodi's screen setting lists every size and rate together; the page asks only about the rate for the size in use.
    Returns (value, [(setting value, 'N Hz')], current index) or None when the names cannot be read (the page then keeps Kodi's list)."""
    modes = [(v, _mode(label)) for v, label in options]
    mine = next((m for v, m in modes if v == value and m), None)
    if mine is None:
        return None
    same = sorted(((m[1], v) for v, m in modes if m and m[0] == mine[0]))
    seen, rows = set(), []
    for hertz, v in same:
        words = rate_words(hertz)
        if words not in seen:
            seen.add(words)
            rows.append((v, words))
    return rows, [v for v, _ in rows].index(value) if value in [v for v, _ in rows] else -1


def refresh_words(options, value):
    """The grey value of the Refresh rate row: '144 Hz'; '' when Kodi's name for the mode has no rate."""
    mode = next((_mode(label) for v, label in options if v == value), None)
    return rate_words(mode[1]) if mode else ''


def shown_words(shown, total):
    if not total:
        return 'No channels yet'
    return '{:,} of {:,} shown'.format(shown, total)


def library(profile):
    _ios_lib()
    import library_index
    return ready_words(library_index.counts(library_index.load(profile)))


def where(profile):
    """The same words as the Reimagined page's Where downloads go (reimagined_values.refresh)."""
    _ios_lib()
    import download_route
    if download_route.per_type(profile):
        return 'Per type'
    drive, premiumize, pc = download_route.drive_signed(), download_route.premiumize_signed(profile), download_route.pc_available()
    return download_route.LABEL[download_route.current(profile, drive, premiumize, pc)]


def channels(profile, now=None):
    """Choose channels: the channels ticked of every channel, from the saved lists only (the Live page's own counting: live_view.build's shown and total)."""
    import time
    _ios_lib()
    import live_tv as lt
    import live_view as lv
    now = time.time() if now is None else now
    raw = []
    for source in lt.sources(profile):
        try:
            raw += lt.fetch(profile, source, lt.default_request, now, saved_ok=True)
        except OSError:
            pass                   # nothing saved for this source yet: not counted until the Live page reads it
    data = lt.load(profile)
    chans = lv.merge(raw, data.get('health'), now)
    keys = {lt.key_of(c) for c in chans}
    on = lv.chosen(profile, chans, lv.settings(profile).get('area', ''))
    return shown_words(len(on & keys), len(chans))


SOURCES = {'library': library, 'where': where, 'channels': channels}


def words(source, profile, log=lambda message: None):
    try:
        return SOURCES[source](profile)
    except Exception as error:
        log('[kodi-windows] settings value %s not read: %s' % (source, type(error).__name__))
        return ''
