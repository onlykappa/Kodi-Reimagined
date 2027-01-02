"""The grey values of three Windows settings rows (Version 1.2 boards 2 and 3; beta 1 showed them empty): Media > Library status ("130 ready"), Media > Where downloads go
("Google Drive") and Live TV > Choose channels ("34 of 512 shown"). Read from the same places as the pages they open, never from the network; a value that
cannot be read is '' and never stops the page.
"""
import os
import sys

from shared import t
from reimagined_words import thousands


def _ios_lib():
    import xbmcaddon
    lib = os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib')
    if lib not in sys.path:
        sys.path.insert(0, lib)


def ready_words(counts):
    """Library status: the ready count of the Library index, as the status page counts it; 'Not checked yet' before the first check."""
    if not counts or not counts.get('total'):
        return t('Not checked yet')
    return t('%d ready') % counts.get('ready', 0)


def version_words(info):
    """The app's version for System information: 'Version 1.2 \u00b7 build 224' from the package's build.json; '' when it has none (Kodi's add-on
    version, 1.0.0, is not the app's and is never shown)."""
    info = info if isinstance(info, dict) else {}
    version, build = str(info.get('version') or '').strip(), info.get('build')
    parts = []
    if version:
        parts.append(t('Version %s') % version)
    if build:
        parts.append(t('build %s') % build)
    return ' \u00b7 '.join(parts)


def uptime_words(seconds):
    """How long the app has run: 'Just started', '12 min', '2 h 5 min', '1 day 3 h'; '' when the time could not be read (None), never a guess."""
    if seconds is None:
        return ''
    minutes = int((seconds or 0) // 60)
    if minutes < 1:
        return t('Just started')
    if minutes < 60:
        return t('%d min') % minutes
    hours, minutes = divmod(minutes, 60)
    if hours < 24:
        return t('%d h %d min') % (hours, minutes) if minutes else '%d h' % hours
    days, hours = divmod(hours, 24)
    if hours:
        return t('%d day %d h' if days == 1 else '%d days %d h') % (days, hours)
    return t('%d day' if days == 1 else '%d days') % days


def process_seconds():
    """Seconds since this process (Kodi) started, from Windows' own process clock; None when it cannot be read."""
    try:
        import ctypes
        from ctypes import wintypes
        kernel = ctypes.WinDLL('kernel32')          # our own handle: the types set here are not shared with other add-ons' ctypes.windll
        kernel.GetCurrentProcess.restype = wintypes.HANDLE
        # Without argtypes the 64-bit process handle overflowed a C int and every read failed (beta 2: always "Just started").
        kernel.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(wintypes.FILETIME)] * 4
        made, gone, kern, user = (wintypes.FILETIME() for _ in range(4))
        if not kernel.GetProcessTimes(kernel.GetCurrentProcess(), ctypes.byref(made), ctypes.byref(gone), ctypes.byref(kern), ctypes.byref(user)):
            return None
        started = ((made.dwHighDateTime << 32) | made.dwLowDateTime) / 1e7 - 11644473600     # FILETIME (1601, 100 ns) to Unix seconds
        import time
        return max(0, time.time() - started)
    except Exception:
        return None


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


RESOLUTION = 'videoscreen.resolution'
SKIP, ZOOM, UNWATCHED, SAVER = 'videoplayer.seeksteps', 'lookandfeel.skinzoom', 'videolibrary.showunwatchedplots', 'screensaver.mode'
CLOCK, REGION = 'locale.timeformat', 'locale.country'
NONE_WORDS = {'network.bandwidth': 'No limit', 'powermanagement.displaysoff': 'Never'}
AMOUNT = {'network.bandwidth': '%s KB/s', 'powermanagement.displaysoff': '%s min'}


def unit(setting):
    """What follows the number in the pop-up, the same as in the row: ' KB/s'."""
    return AMOUNT.get(setting, '').replace('%s', '')


def size_name(label):
    """'2880x1920p ' (Kodi's own name on Windows, a size only) -> '2880 \u00d7 1920'; '' when there is no size in it."""
    import re
    size = re.search(r'(\d{3,5})\s*[x\u00d7]\s*(\d{3,5})', label or '')
    return '%s \u00d7 %s' % size.groups() if size else ''


def rate_words(hertz):
    """144.0 -> '144 Hz', 59.94 -> '59.94 Hz'."""
    if abs(hertz - round(hertz)) < 0.005:
        return '%d Hz' % round(hertz)
    return ('%.2f' % hertz).rstrip('0').rstrip('.') + ' Hz'


def resolution_words(options, value, now=''):
    """The grey value of System > Display > Resolution (Sir, 2026-12-23): the size in use and the rate Kodi says it runs at now (its info label, '2880x1920 @ 60.00 Hz - Full
    screen'). The size alone when no rate can be read or the label is about another size: never a guess."""
    import re
    size = size_name(next((label for v, label in options if v == value), '')) or size_name(now)
    rate = re.search(r'(\d+(?:[.,]\d+)?)\s*hz', now or '', re.I)
    if size and rate and size_name(now) == size:
        return '%s \u00b7 %s' % (size, rate_words(float(rate.group(1).replace(',', '.'))))
    return size


def resolution_choices(options):
    """[(setting value, '2880 \u00d7 1920')], largest first. Two that would read the same keep what sets them apart in Kodi's own name, or a number."""
    rows = []
    for v, label in options:
        size = size_name(label)
        wide = [int(n) for n in size.split(' \u00d7 ')] if size else [0, 0]
        rows.append((-wide[0] * wide[1], -wide[0], v, size or (label or '').strip(), (label or '').strip()))
    rows.sort(key=lambda r: r[:2])
    names, used = [r[3] for r in rows], {}
    out = []
    for _, _, v, name, label in rows:
        if names.count(name) > 1:
            used[name] = used.get(name, 0) + 1
            rest = label.split('p', 1)[1].strip(' @-') if 'p' in label else ''
            name = '%s (%s)' % (name, rest or used[name])
        out.append((v, name))
    return out


def seconds_words(seconds):
    seconds = abs(int(seconds))
    return t('%d min') % (seconds // 60) if seconds >= 60 and not seconds % 60 else t('%d sec') % seconds


def clock_words(pattern):
    """'h:mm:ss a' -> '12-hour', 'HH:mm:ss' -> '24-hour'; '' for anything else."""
    return t('12-hour') if 'h' in pattern else t('24-hour') if 'H' in pattern else ''


def _inside(label):
    """'Regional (h:mm:ss a)' -> 'h:mm:ss a'; None when the label is not Kodi's "as the region" choice."""
    import re
    found = re.match(r'\s*Regional\s*\((.*)\)\s*$', label or '')
    return found.group(1) if found else None


def option_name(setting, label):
    """One of Kodi's own choices in plain words, for the list a row opens."""
    import re
    if setting == REGION:
        return re.sub(r'\s*\((12|24)h\)\s*$', lambda m: ', ' + t('%s-hour') % m.group(1), label or '')
    inside = _inside(label)
    if setting == CLOCK:
        pattern = inside or label or ''                          # "9:05:11 PM (h:mm:ss a)": the time now, then the pattern
        found = re.findall(r'\(([^()]*)\)', pattern)
        pattern = found[-1] if found else pattern
        words = clock_words(pattern)
        if words:
            words = '%s, %s%s' % (words, '09:05' if 'hh' in pattern.lower() else '9:05', ' AM/PM' if re.search(r'a|x', pattern) else '')
            return t('As the region (%s)') % words if inside else words
    return t('As the region (%s)') % inside if inside else label


COMMON = {'locale.temperatureunit': ('regional', 'f', 'c'), 'locale.speedunit': ('regional', 'mph', 'kmh')}


def plain_choices(setting, options):
    """[(value, words)] of the list a row opens: what most people use first, and no two rows that read the same (Sir, beta 3: Clock and Region said things twice)."""
    first = COMMON.get(setting, ())
    ordered = [o for ident in first for o in options if o[0] == ident] + [o for o in options if o[0] not in first]
    rows = [(value, option_name(setting, label)) for value, label in ordered]
    names = [name for _, name in rows]
    return [(value, label if names.count(name) > 1 and label else name) for (value, name), (_, label) in zip(rows, ordered)]


def plain_words(setting, value, options):
    """The grey value of a Kodi setting whose own words a person cannot read ("0", "Regional (h:mm:ss a)", every skip step); None: Kodi's words are fine."""
    label = next((name for v, name in options if v == value), None) if not isinstance(value, (list, tuple)) else None
    if setting == SKIP and isinstance(value, (list, tuple)):
        ahead = sorted(v for v in value if isinstance(v, (int, float)) and v > 0)
        return t('%s up to %s') % (seconds_words(ahead[0]), seconds_words(ahead[-1])) if len(ahead) > 1 else seconds_words(ahead[0]) if ahead else None
    if setting == ZOOM and isinstance(value, (int, float)):
        return '%d%%' % (100 + value)
    if setting in NONE_WORDS:
        return NONE_WORDS[setting] if not value else label if label and not label.strip().isdigit() else AMOUNT[setting] % value
    if setting == REGION and label:
        import re
        return re.sub(r'\s*\((?:12|24)h\)\s*$', '', label)
    if setting == CLOCK and label:
        return clock_words(_inside(label) or label) or None
    if label and _inside(label):
        return _inside(label)
    return None


def saver_words(ident, title=lambda ident: ''):
    if not ident:
        return 'Off'
    return {'screensaver.xbmc.builtin.dim': 'Dim', 'screensaver.xbmc.builtin.black': 'Black screen'}.get(ident) or title(ident) or ident.replace('screensaver.', '')


def network_address(vpn_check):
    """This PC's address on the home network, its last two parts hidden. Windows' own list of network cards: Kodi names one card only, which was blank on a PC with several and the
    VPN's with a VPN on (2027-01-01). 'Not connected' only when no card is up with an address; '' when Windows does not say."""
    try:
        cards = [c for c in vpn_check._interfaces() if c['up'] and c['ip'] and c['type'] != 24 and not c['ip'].startswith('169.254.')]      # 24: this PC itself; 169.254: no address given
    except Exception:
        return ''
    if not cards:
        return t('Not connected')
    try:
        routes = vpn_check._default_routes()
    except Exception:
        routes = []
    cost = {}
    for index, metric in routes:
        cost[index] = min(metric, cost.get(index, metric))
    home = [c for c in cards if not vpn_check.is_vpn(c)]
    usable = [c for c in home if c['index'] in cost] or home
    if not usable:
        return ''      # only the VPN's card is known: its address is not the home network's
    best = min(usable, key=lambda c: cost.get(c['index'], 0) + c['metric'])
    return '.'.join(best['ip'].split('.')[:2] + ['x', 'x'])


def processor_name():
    """The processor's name as Windows shows it ('12th Gen Intel(R) Core(TM) i7-1265U'); '' when it cannot be read."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r'HARDWARE\DESCRIPTION\System\CentralProcessor\0') as key:
            return ' '.join(str(winreg.QueryValueEx(key, 'ProcessorNameString')[0]).split())
    except Exception:
        return ''


def graphics_name():
    """The graphics card behind the main screen, as Windows names it ('Intel(R) Iris(R) Xe Graphics'); '' when it cannot be read. Kodi 21 has no info label for it."""
    try:
        import ctypes
        from ctypes import wintypes

        class Adapter(ctypes.Structure):
            _fields_ = [('size', wintypes.DWORD), ('name', wintypes.WCHAR * 32), ('words', wintypes.WCHAR * 128), ('flags', wintypes.DWORD),
                        ('ident', wintypes.WCHAR * 128), ('key', wintypes.WCHAR * 128)]
        for number in range(64):
            found = Adapter()
            found.size = ctypes.sizeof(Adapter)
            if not ctypes.windll.user32.EnumDisplayDevicesW(None, number, ctypes.byref(found), 0):
                break
            if found.flags & 4:      # DISPLAY_DEVICE_PRIMARY_DEVICE
                return ' '.join(found.words.split())
    except Exception:
        pass
    return ''


def shown_words(shown, total):
    if not total:
        return t('No channels yet')
    return t('{:,} of {:,} shown').replace('{:,}', thousands(shown), 1).replace('{:,}', thousands(total), 1)


def library(profile):
    _ios_lib()
    import library_index
    return ready_words(library_index.counts(library_index.load(profile)))


def where(profile):
    """The same words as the Reimagined page's Where downloads go (reimagined_values.refresh)."""
    _ios_lib()
    import download_route
    if download_route.per_type(profile):
        return t('Per type')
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


def subtitles(profile):
    """Player > Subtitles > Subtitle service (board 1): whose key is saved, never the key."""
    _ios_lib()
    import subtitle_sources
    keys = subtitle_sources.load_keys(profile)
    have = [name for ident, name in (('subdl', 'SubDL'), ('opensubtitles', 'OpenSubtitles')) if keys.get(ident)]
    return t('%s \u00b7 key saved') % have[0] if len(have) == 1 else t('SubDL and OpenSubtitles') if have else t('No key yet')


SOURCES = {'library': library, 'where': where, 'channels': channels, 'subtitles': subtitles}


def words(source, profile, log=lambda message: None):
    try:
        return SOURCES[source](profile)
    except Exception as error:
        log('[kodi-windows] settings value %s not read: %s' % (source, type(error).__name__))
        return ''
