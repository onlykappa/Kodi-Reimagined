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
