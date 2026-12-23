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
