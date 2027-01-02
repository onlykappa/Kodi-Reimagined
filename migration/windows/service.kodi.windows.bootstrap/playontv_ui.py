"""Play on TV, the pages and the flow (IOSWinPlayOnTV.xml and IOSWinPlayOnTVNow.xml, drawn by migration/windows/ui/playontv.py). Compatible with Kodi's embedded Python 3.8.

Flow: look for TVs (airplay_client.Helper, pyatv in the add-on's own Python 3.11) -> choose one -> PIN when the TV has none saved -> connecting (ring, three steps) -> the Now page that plays,
pauses and skips on the TV -> Stop or Watch on this PC. Window properties pt.* carry the text the skin shows; the card follows pt.state (search, choose, pin, connect, error).
Nothing is logged but counts, timings and error names (no TV names, addresses, PINs or keys). Unproven on a real TV until the PC tester confirms it (docs/ISSUES.md ISSUE-WIN-130).
"""
import json
import os
import re
import sys
import threading
import time
from shared import t

try:
    import queue
except ImportError:   # pragma: no cover (Python 2 names are never used by Kodi 21)
    import Queue as queue

SCAN_SECONDS = 6
CARD_FILE, NOW_FILE = 'IOSWinPlayOnTV.xml', 'IOSWinPlayOnTVNow.xml'
SEARCH_CANCEL, CHOOSE_CANCEL, ROWS, PIN_CANCEL, STOP, PRIMARY, SECONDARY = 9701, 9710, (9711, 9712, 9713, 9714, 9715), 9720, 9730, 9741, 9742
TRACK, THUMB = 9717, 9718      # the scroll bar of the TV list (migration/windows/ui/playontv.py)
TRACK_TOP, TRACK_HEIGHT, TRACK_X = 180, 5 * 96 - 8, 820 - 28
WHEEL_UP, WHEEL_DOWN, MOVE_UP, MOVE_DOWN = 104, 105, 3, 4
PAUSE, HIDE, WATCH, END = 9812, 9820, 9821, 9822
FILL = 9804
SUBS, SUB_LIST, SUB_ROWS = 9830, 9832, 5      # the Subtitles button and its list (boards airplay-02 and 02b)
NOTE_FOR = 6       # seconds "No English subtitles found" stays
BAR_LEFT, BAR_WIDTH = 820, 940   # migration/windows/ui/playontv.py RX, RW
CANCELS = (SEARCH_CANCEL, CHOOSE_CANCEL, PIN_CANCEL, STOP, SECONDARY)
NUMBER_0 = 58          # ACTION_NUMBER_0 .. ACTION_NUMBER_9
BACKSPACE = 80
ACTIONS_BACK = (9, 10, 92)
MOVE_LEFT, MOVE_RIGHT = 1, 2
ACTIONS_PAUSE = (12, 68, 79, 229)   # Pause (the Space key), Play, Player Play, PlayPause (media keys)
PIN_MODELS = ('appletv', 'audioaccessory', 'gen2', 'gen3', 'gen4', 'homepod')    # Apple TV and HomePod ask for a PIN the first time; the PIN is asked before a long preparation, not after it


SLOW_WHY = {
    'off': 'Outline bolt: the slow method. The fast method is switched off, so it prepares the whole file first.',
    'too_slow': 'Outline bolt: the slow method. This PC converts slower than the video plays, so it prepares the whole file first.',
    'prepared': 'Outline bolt: the slow method. This video was already being prepared in the background, so it finishes that file first.',
}
FAST_LINE = 'Green bolt: this is the fast method. The TV starts in seconds.'


def method_props(maker):
    """pt.bolt (fast | slow | '') and pt.why for the Preparing card (approved board v4, 2026-12-19): the green bolt while pieces feed the TV as they are made, the outline bolt and its real
    reason for the whole-file route. Nothing for a video sent as it is (no converter)."""
    if maker is None or not hasattr(maker, 'cancelled'):
        return {'pt_bolt': '', 'pt_why': ''}
    try:
        kind, why = maker.method() if callable(getattr(maker, 'method', None)) else ('slow', 'prepared' if getattr(maker, 'adopt', None) else 'off')
    except Exception:   # noqa: BLE001
        return {'pt_bolt': '', 'pt_why': ''}
    if kind == 'fast':
        return {'pt_bolt': 'fast', 'pt_why': t(FAST_LINE)}
    return {'pt_bolt': 'slow', 'pt_why': t(SLOW_WHY.get(why, SLOW_WHY['off']))}


def asks_pin(model):
    """True for an Apple TV or HomePod. The scan gives pyatv's model name ('DeviceModel.AppleTV4KGen3', 'DeviceModel.Gen4K'), not the raw 'AppleTV14,1': PC 2026-12-18, the
    check looked for 'AppleTV' at the start, never matched, and an unpaired Apple TV 4K was asked for its PIN only after 4.4 min of preparing (the send then failed)."""
    low = str(model or '').lower().replace(' ', '').replace('devicemodel.', '')
    return low.startswith(PIN_MODELS)
LIVE_HOURS = 4      # a live link has no end of its own: the page stops it after this long (the TV is told to stop, the PC goes back)
STOP_LIMIT = 3.0               # Stop closes when the TV confirms or after this long (board E)
SETTLE = 0.45                  # a drag is sent to the TV this long after the handle last moved
DEFAULT_TINT = 'FF3A2A10'

ERRORS = {
    'notv': ('No TV found', 'The TV must be on and on the same Wi-Fi as this PC (not a guest network). If Windows asks, choose Allow.', 'Search again', 'Close'),
    'badpin': ('That PIN did not work', 'Check the 4 digits on the TV and try again.', 'Enter PIN', 'Cancel'),
    'failed': ('Could not play on %s', 'The TV did not start the video. It keeps playing on this PC.', 'Try again', 'Close'),
    'source': ('Could not play on %s', "Can't play this source right now. Try another source.", 'Try again', 'Close'),      # it broke off: the TV was never asked
    'unsupported': ('This video cannot be sent yet', 'It comes through the app in a way a TV cannot reach. Videos downloaded to this PC and Drive movies can be sent.', 'Close', ''),
    'weblink': ('This web link cannot be sent yet', 'The TV asked this PC to fetch the link for it, which is not supported yet. Videos on this PC, Drive movies and Apple streams can be sent.', 'Close', ''),
    'nohelper': ('AirPlay is not ready', 'This build could not start its AirPlay part. Please tell the tester what it says in the log.', 'Close', ''),
}


def blamed(url):
    """Which of ERRORS a send that failed gets: 'source' when the converter (`url` is its start) lost the film's source and the TV was never asked."""
    return 'source' if getattr(getattr(url, '__self__', None), 'broke_off', False) else 'failed'


def clock(seconds):
    """'38:12', or '1:02:53' from an hour up; blank for an unknown time."""
    if seconds is None:
        return ''
    seconds = max(0, int(seconds))
    hours, rest = divmod(seconds, 3600)
    return '%d:%02d:%02d' % (hours, rest // 60, rest % 60) if hours else '%d:%02d' % (rest // 60, rest % 60)


def percent(position, total):
    try:
        return max(0.0, min(100.0, 100.0 * float(position) / float(total))) if total else 0.0
    except (TypeError, ValueError):
        return 0.0


PREPARING = 'Preparing the video for the TV'
HEARTBEAT = 30      # seconds between two heartbeat lines while a video plays


def begin_at(position, total=0):
    """Where the TV starts: where Kodi is (Sir, 2026-12-23: "if im 50% in the film on my laptop it seems to start from beginning"). 0 in the first seconds and at the very end."""
    try:
        position, total = float(position or 0), float(total or 0)
    except (TypeError, ValueError):
        return 0.0
    return 0.0 if position < 5 or (total > 0 and position > total - 20) else position


# The corner button while the TV plays and the page is hidden (board airplay-01-hide-and-pill; drawn on every page by migration/windows/ui/tvpill.py). All of it lives on Kodi's Home window.
PILL = 'kw.tv.'
PILL_TINT = {'playing': 'FF30D158', 'paused': 'FF8E8E93', 'finished': 'FF30D158', 'lost': 'FFFF9F0A', 'gone': 'FFFF453A'}
PILL_WORDS = {'playing': 'Playing on %s', 'paused': 'Paused on %s', 'finished': 'Finished on %s', 'lost': 'Reconnecting to %s', 'gone': 'Press to see why'}
ALIVE = 25          # seconds after its last sign a session counts as gone (a script Kodi ended leaves its properties behind)
PRESS_BEAT = 0.5    # seconds between two signs of a press that is being worked on (pressed_once)
LOST_AFTER, GONE_AFTER, FINISHED_FOR = 3, 60, 10


def pill_props(state, tv, name, position, total):
    """The corner button's properties for a state of PILL_TINT; all empty for ''."""
    if state not in PILL_TINT:
        return {PILL + key: '' for key in ('state', 'name', 'line', 'tint', 'ring')}
    step = 20 if state in ('finished', 'lost', 'gone') or not total or position is None else int(round(max(0.0, min(1.0, float(position) / float(total))) * 20))
    return {PILL + 'state': state, PILL + 'name': t('Lost %s') % tv if state == 'gone' else name or t('Video'), PILL + 'line': t(PILL_WORDS[state]).replace('%s', tv), PILL + 'tint': PILL_TINT[state],
            PILL + 'ring': 'special://skin/extras/portrait/ring_%02d.png' % step}


def film_props(name, tv, on=True):
    """What other pages may say about the film on the TV (the Exit card, the card when Play is pressed here); empty when it is over or the TV is gone."""
    return {PILL + 'film': (name or t('A video')) if on else '', PILL + 'tv': tv if on else ''}


def busy_words(film, tv, wanted=''):
    """Board screen 5: the card's title and text."""
    title = t('%s is playing on %s') % (film, tv)
    return (title if len(title) <= TITLE_FITS else t('Playing on %s') % tv,
            t('To play %s here, first stop %s on the TV. You do that on the Playing on TV page.') % (wanted or t('something'), film))


TITLE_FITS = 38


PILL_ID = 9890      # the corner button (tvpill.ID)


def pill_key():
    """V: to the corner button, and from it back to the page. Without a film on the TV the key does nothing."""
    import xbmc
    import xbmcgui
    home = xbmcgui.Window(10000)
    if not alive(home):
        return
    if xbmc.getCondVisibility('Control.HasFocus(%d)' % PILL_ID):
        xbmc.executebuiltin('Action(Back)')
        return
    home.setProperty(PILL + 'from', xbmc.getInfoLabel('System.CurrentControlID'))       # Up from the button goes back here
    xbmc.executebuiltin('SetFocus(%d)' % PILL_ID)


def ring_at(xbmc):
    """Where the ring is: the control, and the item of a list, so that a Down which moved anything can be told from one that had nowhere to go."""
    ident = xbmc.getInfoLabel('System.CurrentControlID')
    return (xbmc.getInfoLabel('System.CurrentWindow'), ident, xbmc.getInfoLabel('Container(%s).CurrentItem' % ident) if ident else '',
            xbmc.getInfoLabel('System.CurrentControl'))


def down_at_edge(xbmc, home, before):
    """Down was pressed with the ring at `before` and it has not moved: it goes to the corner button (board player-01: "Down from the bottom row of any page")."""
    if not before[1] or before[1] == str(PILL_ID) or ring_at(xbmc) != before:
        return False
    if not xbmc.getCondVisibility('Control.IsVisible(%d) + !System.HasActiveModalDialog + !Window.IsVisible(fullscreenvideo)' % PILL_ID):
        return False
    home.setProperty(PILL + 'from', before[1])
    xbmc.executebuiltin('SetFocus(%d)' % PILL_ID)
    return True


def down_key():
    """True while the Down arrow is held on this PC and Kodi is in front. Only that one key is looked at, and only while the corner button is drawn."""
    import ctypes
    from ctypes import wintypes
    try:
        user32 = ctypes.windll.user32
        user32.GetForegroundWindow.restype = wintypes.HWND
        owner = wintypes.DWORD()
        user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(owner))
        return owner.value == os.getpid() and bool(user32.GetAsyncKeyState(0x28) & 0x8000)
    except (AttributeError, OSError):
        return False


def watch_edges(xbmc, home, stop, pressed=down_key, settle=0.2):
    """While the corner button is drawn: a Down that moved nothing puts the ring on it. A page's lists and rows need no links of their own for this."""
    before, held = ring_at(xbmc), False
    while not stop.wait(0.03):
        now = ring_at(xbmc)                  # looked at before the key: a press seen now moved the ring, if at all, from `before`
        down = pressed()
        if down and not held:
            stop.wait(settle)
            down_at_edge(xbmc, home, before)
            now = ring_at(xbmc)
        before, held = now, down


def busy_card():
    """Play was pressed on this PC while the TV plays. Nothing here ends the film: the card only leads to the page where Stop is."""
    import xbmc
    import xbmcgui
    import set_controls
    home = xbmcgui.Window(10000)
    wanted, film, tv = (home.getProperty(PILL + key) for key in ('wanted', 'film', 'tv'))
    if not film or not alive(home) or home.getProperty(PILL + 'asking'):
        return
    home.setProperty(PILL + 'asking', '1')
    try:
        until = time.monotonic() + 4
        while time.monotonic() < until and xbmc.getCondVisibility('Window.IsVisible(busydialog) | Window.IsVisible(busydialognocancel)'):
            xbmc.sleep(100)
        title, text = busy_words(film, tv, wanted)
        keep = set_controls.ask(title, text, t('Open Playing on TV'), t('Keep the TV playing'), top=True)
    finally:
        home.clearProperty(PILL + 'asking')
    if not keep:
        home.setProperty(PILL + 'open', '1')


def alive(home, now=None, sign='beat'):
    """True while a film is being played on a TV by another run of this script."""
    try:
        return 0 <= (now or time.time()) - float(home.getProperty(PILL + sign) or 0) < ALIVE
    except (TypeError, ValueError):
        return False


def heartbeat_line(since_playing, device_state, kind, now, last, seconds):
    """One line for the log every HEARTBEAT seconds while the TV plays: time since playing, state, the kind of source ('relay', 'file', 'url'; never a title, address or name), and for the
    relay the bytes served so far, the requests, where the last one started, the speed since the last line and the errors since then (counts and timings only)."""
    state = {'loading': 'buffering', 'playing': 'playing', 'paused': 'paused'}.get(str(device_state), str(device_state or 'unknown'))
    text = 'heartbeat: %d s since playing, %s, source %s' % (since_playing, state, kind or 'unknown')
    if now:
        last = last or {}
        text += ', relay served %.0f MB, %d requests, last range from byte %d, %.1f MB/s, %d errors since the last line' % (
            now['bytes'] / 1048576.0, now['requests'], now['last'], (now['bytes'] - last.get('bytes', 0)) / 1048576.0 / max(seconds, 1), now['errors'] - last.get('errors', 0))
    return text


LENGTH_UNKNOWN = 'Getting the length…'


def now_props(position, total, device_state, facts, live=False):
    """The Now page's text: pt.bar 1 with time played and '-time left' once the TV named the length (boards A-C); without a length the bar slides and only the time played shows
    (board F); 'Preparing the video for the TV' in place of the facts while it loads and nothing is known."""
    if live:      # a live link has no length (the TV names a short window as one): no bar, no times, the page says Live
        return {'pt.bar': '0', 'pt.live': '1', 'pt.at': '', 'pt.left': '', 'pt.facts': facts}
    known = bool(total) and position is not None
    loading = str(device_state or '') in ('loading', '')
    return {'pt.bar': '1' if known else '0', 'pt.at': clock(position) if position is not None else '',
            'pt.left': '-' + clock(max(0, total - position)) if known else '', 'pt.facts': t(PREPARING) if loading and position is None else facts}


def drag_props(target, total):
    """Board B: while the handle is dragged the bubble and the left time show where the TV will jump to, the right time what will be left."""
    return {'pt.drag': '1', 'pt.target': clock(target), 'pt.at': clock(target), 'pt.left': '-' + clock(max(0, total - target))}


def step(position, total, seconds):
    """The position 10 s on or back (never before 0, never past the end)."""
    position = float(position or 0) + seconds
    return max(0.0, min(position, float(total))) if total else max(0.0, position)


def bubble_x(left, width, bubble, target, total):
    """Where the time bubble goes so its middle sits over the handle (kept on the bar)."""
    fraction = max(0.0, min(1.0, float(target) / float(total))) if total else 0.0
    return int(round(left + fraction * width - bubble / 2.0))


def fill_width(position, total, width=BAR_WIDTH):
    """Pixels of the played part of the bar: the share of the length played, clamped to the track, 0 when the length or the position is not known."""
    if not total or position is None:
        return 0
    share = max(0.0, min(1.0, float(position) / float(total)))
    return 0 if share == 0 else max(6, int(round(share * width)))      # at least the two 3 px round ends of the 6 px track, so the cap never draws squashed


def scrolled(offset, step, total, size=5):
    """The first row shown after moving the list `step` rows (-1 up, +1 down): never before the first TV, never past the last one, and 0 when everything fits."""
    return max(0, min(offset + step, max(0, total - size)))


def thumb_box(offset, total, size=5, top=180, height=5 * 96 - 8, minimum=40):
    """(top, height) of the scroll bar's thumb inside the track: its size is the share of the list on screen, its place is how far down the list is."""
    if total <= size:
        return top, height
    thumb = max(minimum, int(height * size / float(total)))
    return top + int((height - thumb) * offset / float(total - size)), thumb


def device_props(devices, saved, offset=0, size=5):
    """The window properties of the choose list: the `size` TVs from row `offset` in pt.n1.. , 'ready' when a key is saved for the TV, else 'pin'; pt.more is 1 when the list scrolls."""
    props = {'pt.more': '1' if len(devices) > size else '0'}
    devices = devices[offset:offset + size]
    for k in range(1, size + 1):
        item = devices[k - 1] if k <= len(devices) else None
        props['pt.n%d' % k] = item['name'] if item else ''
        props['pt.s%d' % k] = ('ready' if item['id'] in saved else 'pin') if item else ''
    return props


def pin_step(digits, action):
    """The PIN so far after a key: ('digit', 0-9) adds one (at most four), ('back', None) removes the last one."""
    kind, value = action
    if kind == 'digit' and len(digits) < 4:
        return digits + str(value)
    if kind == 'back':
        return digits[:-1]
    return digits


def needs_pin(reply):
    name = str(reply.get('error') or '').lower()
    return not reply.get('ok') and ('auth' in name or 'credential' in name or 'pair' in name or 'pair' in str(reply.get('text')).lower())


def facts_line(year, quality):
    return ' · '.join(str(x) for x in (year, quality) if x)


H264_FILE = 'h264_receivers.json'     # device ids of receivers that did not play a copied HEVC picture (this PC only, never in Git)
NEVER_PLAYED = []                     # now_page notes here that the TV never started playing
PLACE_FILE = 'front_receivers.json'   # device ids of receivers that start every film at its front, wherever they are told to (this PC only, never in Git)
BEGAN_AT_FRONT = []                   # now_page notes here that the TV did so and could not be moved


def _h264_ids(profile, name=H264_FILE):
    try:
        with open(os.path.join(profile, name), encoding='utf-8') as handle:
            return list(json.load(handle))
    except (OSError, ValueError):
        return []


def wants_h264(profile, device):
    """This receiver gets an H.264 picture: a third-party model (airplay_convert.third_party) or one remembered after it did not play the copied picture."""
    if device.get('id') in _h264_ids(profile):
        return True
    try:
        import airplay_convert
        return airplay_convert.third_party(device.get('model'))
    except Exception:
        return False


def apple(device):
    """True when the TV says it is an Apple one: those start where they are told to. A Roku TV's model is only "Unknown" here, and it starts every film at its front (2026-12-31)."""
    return asks_pin(device.get('model')) or str(device.get('raw') or '').lower().startswith(('appletv', 'audioaccessory', 'mac', 'imac', 'iphone', 'ipad'))


FAR_IN = 20      # seconds: a film begun earlier than this starts at its front without anybody minding


def remember_h264(profile, device_id, log=None):
    ids = _h264_ids(profile)
    if device_id and device_id not in ids:
        ids.append(device_id)
        os.makedirs(profile, exist_ok=True)
        with open(os.path.join(profile, H264_FILE), 'w', encoding='utf-8') as handle:
            json.dump(ids, handle)
        if log:
            log('this TV did not play the copied picture: next time it gets H.264')


def remember_front(profile, device_id, log=None):
    ids = _h264_ids(profile, PLACE_FILE)
    if device_id and device_id not in ids:
        os.makedirs(profile, exist_ok=True)
        with open(os.path.join(profile, PLACE_FILE), 'w', encoding='utf-8') as handle:
            json.dump(ids + [device_id], handle)
        if log:
            log('this TV starts every film at its front: next time the stream itself begins at the right second')


def note_front(moved):
    """The answer to the move after a TV began at the front. Only a TV that was asked and stayed where it was counts, not one that did not answer."""
    if moved.get('error') == 'SeekRefused':
        BEGAN_AT_FRONT.append(True)


NAMES_FILE = 'airplay_names.json'     # the names of the TVs with a saved pairing, for Settings > Services (this PC only, never in Git)


def saved_tvs(profile):
    """[(id, name)] of the TVs this PC has a pairing for."""
    def load(name):
        try:
            with open(os.path.join(profile, name), encoding='utf-8') as handle:
                return json.load(handle)
        except (OSError, ValueError):
            return {}
    names = load(NAMES_FILE)
    return [(ident, names.get(ident) or 'TV') for ident in load('airplay_keys.json')]


def keep(path, data):
    """Writes a small file whole or not at all: Kodi can be ended at any moment on Quit, and a TV's pairing must not be half there."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + '.tmp', 'w', encoding='utf-8') as handle:
        json.dump(data, handle)
    os.replace(path + '.tmp', path)


def remember_name(profile, ident, name):
    path = os.path.join(profile, NAMES_FILE)
    try:
        with open(path, encoding='utf-8') as handle:
            names = json.load(handle)
    except (OSError, ValueError):
        names = {}
    names[ident] = name
    keep(path, names)


def forget_tv(profile, ident):
    """Forget a TV's pairing (its PIN is asked again next time) and its name."""
    for name in ('airplay_keys.json', NAMES_FILE):
        path = os.path.join(profile, name)
        try:
            with open(path, encoding='utf-8') as handle:
                data = json.load(handle)
        except (OSError, ValueError):
            continue
        data.pop(ident, None)
        keep(path, data)


def h264_count(profile):
    return len(_h264_ids(profile))


def clear_h264(profile):
    try:
        os.remove(os.path.join(profile, H264_FILE))
    except OSError:
        pass


def run(url, name, poster='', facts='', tint='', log=None, web=False, local='', length=0, stats=None, kind='', pressed=None, game=None, begin=None, from_here=None, subs=None, server=None):
    """subs: airplay_subs.Choice, the subtitles a film can have on the TV. begin: () -> the second Kodi is at, where the TV starts. from_here: () -> a StreamConverter for a film that is sent as it is, used for a TV that starts every film at its front. Open the card and walk the flow for one video address. Returns when the person is done (the video keeps playing on the TV only while the Now page is open)."""
    import xbmc
    import xbmcgui
    import xbmcaddon
    import xbmcvfs
    import airplay_client
    log = log or (lambda text: xbmc.log('Kodi Windows play on TV: ' + text, xbmc.LOGINFO))
    pressed = pressed or time.monotonic()
    stamp = lambda: t('+%.1f s') % (time.monotonic() - pressed)   # every timeline line says how long after the press it is (owner: the whole life of a send in the log)
    log('timeline %s: pressed, source %s' % (stamp(), kind or 'unknown'))
    here = xbmcvfs.translatePath(xbmcaddon.Addon('service.kodi.windows.bootstrap').getAddonInfo('path'))
    skin_path = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.windows.bootstrap/')
    keys_file = os.path.join(profile, 'airplay_keys.json')
    helper = airplay_client.Helper(here, log=lambda text: log(text))
    served = []
    here_now = begin
    del BEGAN_AT_FRONT[:]
    events = queue.Queue()
    shown = {}

    def keys():
        try:
            with open(keys_file, encoding='utf-8') as handle:
                return json.load(handle)
        except (OSError, ValueError):
            return {}

    def save_key(identifier, credentials):
        found = keys()
        found[identifier] = credentials
        keep(keys_file, found)

    class Card(xbmcgui.WindowXMLDialog):
        def onClick(self, control):
            events.put(('click', control))

        def onAction(self, action):
            aid = action.getId()
            if aid in (WHEEL_UP, WHEEL_DOWN):
                events.put(('scroll', 1 if aid == WHEEL_DOWN else -1))
            elif aid in (MOVE_UP, MOVE_DOWN) and self.getFocusId() == (ROWS[-1] if aid == MOVE_DOWN else ROWS[0]):
                events.put(('scroll', 1 if aid == MOVE_DOWN else -1))      # on the last or first row the list moves one TV (the focus is put back by the flow)
            if aid in ACTIONS_BACK:
                events.put(('cancel', None))
            elif NUMBER_0 <= aid <= NUMBER_0 + 9:
                events.put(('pin', ('digit', aid - NUMBER_0)))
            elif aid == BACKSPACE:
                events.put(('pin', ('back', None)))

    card = Card(CARD_FILE, skin_path, 'Default', '1080i')

    def say(**props):
        for key, value in props.items():
            card.setProperty(key.replace('_', '.'), str(value))

    def wait(match):
        """The next event for which match(kind, value) returns something; ('cancel', None) always wins."""
        while True:
            kind, value = events.get()
            if kind == 'cancel':
                return None
            found = match(kind, value)
            if found is not None:
                return found

    def error(kind, tv=''):
        title, text, primary, secondary = (t(word) if word else '' for word in ERRORS[kind])
        log('timeline %s: failed (%s)' % (stamp(), kind))
        say(pt_title=title % tv if '%s' in title else title, pt_text=text, pt_primary=primary, pt_secondary=secondary, pt_state='error')
        card.setFocusId(PRIMARY)
        return wait(lambda k, v: ('primary' if v == PRIMARY else 'secondary') if k == 'click' and v in (PRIMARY, SECONDARY) else None) == 'primary'

    def stage(number, title, text):
        say(pt_stage=number, pt_title=title, pt_text=text, pt_state='connect')
        card.setFocusId(STOP)

    def ask_pin(device):
        begun = helper.call({'cmd': 'pair_begin', 'id': device['id']})
        log('pair begin: %s' % ('ok' if begun.get('ok') else '%s' % begun.get('error')))
        if not begun.get('ok'):
            return False
        digits = ''
        say(pt_d1='', pt_d2='', pt_d3='', pt_d4='', pt_pos=0, pt_state='pin')
        card.setFocusId(PIN_CANCEL)
        began = time.monotonic()
        while len(digits) < 4:
            got = wait(lambda k, v: v if k == 'pin' else (('cancel', None) if k == 'click' and v == PIN_CANCEL else None))
            if got is None or got == ('cancel', None):
                helper.call({'cmd': 'pair_cancel'})
                return None
            digits = pin_step(digits, got)
            say(pt_d1=digits[0:1], pt_d2=digits[1:2], pt_d3=digits[2:3], pt_d4=digits[3:4], pt_pos=min(len(digits), 3))
        log('PIN entered after %.0f s' % (time.monotonic() - began))
        done = helper.call({'cmd': 'pair_pin', 'pin': digits})
        if done.get('paired'):
            save_key(device['id'], done.get('credentials'))
            remember_name(profile, device['id'], device.get('name', ''))   # Settings > Services > Play on TV lists the saved TVs by name (Version 1.2)
            log('pairing worked')
            return True
        log('pairing did not work: %s' % done.get('error'))
        return False

    cache = []
    sent_as = url
    making = threading.Lock()
    early = {}

    def link_for():
        """The address the TV gets: `url` itself, or what it returns (the relay starts only now, after a TV was chosen; one per play)."""
        if not callable(url):
            return url
        with making:      # the early start (begin_early) and the pick never make it twice
            if not cache:
                cache.append(url())
            return cache[0]

    def preparing(box):
        def make():
            try:
                box['link'] = link_for()
            except Exception as err:   # noqa: BLE001
                box['error'] = err
        worker = threading.Thread(target=make, name='kodi-windows-play-on-tv-prepare')
        worker.daemon = True
        worker.start()
        return worker

    def begin_early():
        """Owner 2026-12-18 ('could be quicker'): the TV search took 6-9 s and the video was only started after the pick. A converter whose picture does not depend on the TV (TS pieces:
        an HEVC picture is made H.264 for every TV) starts at the press, so the first pieces are made while the TVs are searched. Backing out stops it as before (start() -> stop())."""
        maker = getattr(url, '__self__', None)
        try:
            ok = kind == 'convert' and maker is not None and callable(getattr(maker, 'early', None)) and maker.early()
        except Exception:   # noqa: BLE001
            ok = False
        if ok:
            log('timeline %s: preparing the video while the TVs are searched' % stamp())
            early['box'] = {}
            early['worker'] = preparing(early['box'])

    def link_for_cancellable(maker):
        """link_for() on a worker thread, so Stop (or Back) on the card works while the video is being prepared (owner 2026-12-15, build 154: Stop did nothing for as long as the file took,
        because this thread was the one waiting for it). False when the person backed out: the converter is told to stop and its download and ffmpeg end."""
        if cache or not callable(url):
            return link_for()
        if early.get('worker') is not None:
            box, worker = early.pop('box'), early.pop('worker')      # the run started at the press: wait for that one (a later retry, after cache is cleared, makes a new one)
        else:
            box = {}
            worker = preparing(box)
        while worker.is_alive():
            show_method(maker)      # a run found too slow turns the bolt to the outline one while the card is up
            try:
                kind_, value = events.get(timeout=0.25)
            except queue.Empty:
                continue
            if kind_ == 'cancel' or (kind_ == 'click' and value in CANCELS):
                log('timeline %s: stopped while the video was being prepared' % stamp())
                if maker is not None and hasattr(maker, 'cancelled'):
                    maker.cancelled.set()
                    process = getattr(maker, 'process', None)
                    if process is not None and process.poll() is None:
                        try:
                            process.kill()
                        except Exception:   # noqa: BLE001
                            pass
                return False
        if 'error' in box:
            raise box['error']
        return box.get('link')

    def show_method(maker):
        props = method_props(maker)
        if props != shown.get('method'):
            shown['method'] = props
            say(**props)
            log('timeline %s: method %s%s' % (stamp(), props['pt_bolt'] or 'none', (' (%s)' % props['pt_why']) if props['pt_bolt'] == 'slow' else ''))

    def send(device, link, again=None, spot=None):
        """The TV starts where Kodi is now. A stream whose own time begins at that point (maker.offset) starts at its beginning and is counted from there.
        again, spot: another stream of the same film, sent from the second spot() on (the page's subtitles)."""
        maker = again or getattr(url, '__self__', None)
        begin = spot or here_now
        front = starts_at_front(device, begin)
        if front and callable(getattr(maker, 'begin_there', None)):
            maker.begin_there()
        offset = float(getattr(maker, 'offset', 0) or 0)
        at = max(0.0, begin_at(begin(), length) - offset) if begin and kind != 'live' and not (front and offset) else 0.0
        shown['offset'], shown['at'] = offset, at
        if again is None:
            shown['link'] = link
        if at or offset:
            log('timeline %s: the TV starts at %d s, where this PC is' % (stamp(), at + offset))
        return helper.call({'cmd': 'start', 'id': device['id'], 'url': link, 'link': again is None and web and link == getattr(getattr(url, '__self__', None), 'direct', link), 'length': max(0, length - offset) if length else length, 'position': at,
                            'since': time.monotonic() - pressed, 'credentials': keys().get(device['id'])}, wait=60)

    def starts_at_front(device, begin):
        return bool(begin) and kind != 'live' and (bool(BEGAN_AT_FRONT) or shown.get('assumed', 0) == device.get('id') or device.get('id') in _h264_ids(profile, PLACE_FILE)) and begin_at(begin(), length) > 0

    def made_from_here(device):
        """The address of a stream that begins where this PC is, for a film the TV reads as it is but would start at its front. None: the film goes as it is; False: the person backed out."""
        nonlocal url
        maker = from_here()
        if maker is None:
            return None
        stage(1, t('Preparing for your TV'), t('Making the video TV friendly. This can take a minute.'))
        url, maker.direct = maker.start, None
        cache[:] = []
        show_method(maker)
        maker.h264 = wants_h264(profile, device)
        link = None
        try:
            link = link_for_cancellable(maker)
        except Exception as err:   # noqa: BLE001
            log('stream from here: %s' % type(err).__name__)
        if link is None:
            url = sent_as
            cache[:] = []
            maker.stop()
            log('no stream from here: the film is sent as it is and starts at the front')
            shown['no_stream'] = True
        return link

    def start(device):
        """True when the TV started the video. Pairs first when the TV asks; None when the person backed out."""
        nonlocal url
        if kind == 'convert':
            stage(1, t('Preparing for your TV'), t('Making the video TV friendly. This can take a minute.'))
        else:
            stage(1, t('Connecting to your TV'), t('Please wait.'))
        log('timeline %s: TV picked, sending' % stamp())   # with the relay's and the helper's lines this is the whole way from the pick to the picture (PC #139)
        if kind == 'convert' and not keys().get(device['id']) and asks_pin(device.get('model')):
            # Owner 2026-12-15, build 154 (fresh data, no saved pairing): the movie was prepared for 25 minutes and only then did the Apple TV ask for its PIN. It is asked first now.
            log('timeline %s: this TV needs a PIN and none is saved: pairing before the video is prepared' % stamp())
            paired = ask_pin(device)
            while paired is False:
                if not error('badpin'):
                    return None
                paired = ask_pin(device)
            if paired is None:
                return None
            stage(1, t('Preparing for your TV'), t('Making the video TV friendly. This can take a minute.'))
        maker = getattr(url, '__self__', None)       # the converter's start: tell it what this receiver needs
        if kind == 'convert':
            show_method(maker)
        if maker is not None and hasattr(maker, 'h264'):
            maker.h264 = wants_h264(profile, device)
            if maker.h264:
                log('this TV gets an H.264 picture')
        link = None
        known = starts_at_front(device, begin)
        guessed = not known and bool(begin) and not apple(device) and begin_at(begin(), length) > FAR_IN      # the first send of every new TV showed the film's beginning (tester, 2026-12-31)
        if from_here and (known or guessed) and not cache:
            link = made_from_here(device)
            if link and guessed:
                shown['assumed'] = device.get('id')
                log('nobody knows yet where this TV starts a film: it gets a stream that begins at the right second')
        if link is None:
            link = link_for_cancellable(maker)
        if link is False:
            return None
        log('timeline %s: relay or address ready' % stamp())
        if link is None:
            log('start: no address to send')
            return False
        if guessed and not shown.get('assumed') and callable(getattr(maker, 'begin_there', None)) and getattr(maker, 'seekable', False):      # a film made ahead, while the TVs were searched
            shown['assumed'] = device.get('id')
            log('nobody knows yet where this TV starts a film: its list begins at the right second')
        reply = send(device, link)
        tried_pin = False
        while needs_pin(reply):
            if tried_pin and not error('badpin'):
                return None
            tried_pin = True
            paired = ask_pin(device)
            if paired is None:
                return None
            if not paired:
                continue
            stage(2, t('Sending to %s') % device['name'], t('Please wait.'))
            reply = send(device, link)
        if not reply.get('ok') and url is not sent_as:
            log('the stream from here did not start (%s): the film is sent as it is' % reply.get('error'))
            url = sent_as
            shown.pop('assumed', None)
            shown['no_stream'] = True
            cache[:] = []
            link = link_for_cancellable(getattr(url, '__self__', None))
            if link is False:
                return None
            reply = send(device, link)
        if not reply.get('ok'):
            log('start failed: %s' % reply.get('error'))
            if reply.get('error') == 'WebLink':
                error('weblink')
                return None
            if maker is not None and getattr(maker, 'copied_hevc', False):
                remember_h264(profile, device['id'], log)       # a copied HEVC picture did not start: "Try again" sends H.264
                cache[:] = []
            return False
        log('timeline %s: connected, the TV took the video' % stamp())
        stage(2, t('Sending to %s') % device['name'], t('Please wait.'))
        time.sleep(0.6)
        stage(3, t('Starting on %s') % device['name'], t('The picture is coming up.'))
        time.sleep(0.9)
        return True

    def flow():
        picked = None
        try:
            if url is None:
                log('not sendable (see the line before)')
                error('unsupported')
                return
            begin_early()
            if not helper.start():
                said = helper.ready or {}
                log('library did not load: %s' % said.get('error'))
                error('nohelper')
                return
            while picked is None:
                say(pt_state='search')
                card.setFocusId(SEARCH_CANCEL)
                scan = helper.call({'cmd': 'scan', 'timeout': SCAN_SECONDS}, wait=SCAN_SECONDS + 20)
                devices = (scan.get('devices') or []) if scan.get('ok') else []
                log('scan: %d TVs' % len(devices))
                log('timeline %s: TV found' % stamp()) if devices else None
                if not devices:
                    if error('notv'):
                        continue
                    return
                top = [0]

                def rows_shown():
                    say(pt_count=len(devices), **device_props(devices, keys(), top[0]))
                    if len(devices) > len(ROWS):
                        at, height = thumb_box(top[0], len(devices))
                        try:
                            card.getControl(THUMB).setPosition(TRACK_X, at)
                            card.getControl(THUMB).setHeight(height)
                        except Exception:
                            pass
                rows_shown()
                say(pt_state='choose')   # the names first, then the card: it never draws empty rows (PC #133 photo)
                xbmc.sleep(150)
                card.setFocusId(ROWS[0])

                def pick(k, v):
                    if k == 'scroll':
                        moved = scrolled(top[0], v, len(devices))
                        if moved != top[0]:
                            top[0] = moved
                            rows_shown()
                        card.setFocusId(ROWS[-1] if v > 0 else ROWS[0])
                        return None
                    if k == 'click' and v in ROWS and top[0] + ROWS.index(v) < len(devices):
                        return ('row', top[0] + ROWS.index(v))
                    return ('cancel', None) if k == 'click' and v == CHOOSE_CANCEL else None
                got = wait(pick)
                if got is None or got[0] == 'cancel':
                    return
                device = devices[got[1]]
                result = start(device)
                if result is None:
                    return
                if result:
                    picked = device
                elif not error(blamed(url), device['name']):
                    return
            shown['device'] = picked
        except Exception as err:
            log('failed: %s' % type(err).__name__)
        finally:
            card.close()

    thread = threading.Thread(target=flow, name='kodi-windows-play-on-tv')
    thread.daemon = True
    thread.start()
    card.doModal()
    events.put(('cancel', None))
    thread.join(5)
    del card
    device = shown.get('device')
    if device is None:
        helper.stop()
        return
    del NEVER_PLAYED[:]
    if url is not sent_as:      # the stream from here plays, not the film itself
        kind, stats = 'convert', None
    first = getattr(url, '__self__', None)
    makers = [first]

    def unreached():
        """True when the TV never asked this PC for anything; False when it did, or nobody here can know."""
        counts = [tv_asked(who, server if who is None else None) for who in makers]
        return all(count == 0 for count in counts)

    def whole_again(spot):
        """True when the film can be sent once more as it was: not a stream made from its place on, nor to a TV that would start it at its front."""
        return not callable(getattr(first, 'begin_there', None)) and not starts_at_front(device, spot)

    def resend(maker, spot):
        """The TV gets `maker`'s stream (None: the film as it was sent first). -> (its answer, the second the stream begins at, the second in it the TV was asked for)"""
        if maker is not None:
            makers.append(maker)
        reply = send(device, maker.link if maker is not None else shown['link'], maker, spot)
        return reply, shown['offset'], shown['at']

    def remade():
        """A stream of the film that begins where this PC is, for a TV that got the film as it is and began at its front. None: there is none (an HDR film, no graphics card)."""
        maker = from_here() if from_here and not shown.get('no_stream') else None
        if maker is None:
            return None
        maker.h264 = wants_h264(profile, device)
        maker.link = maker.start()
        if not maker.link:
            maker.stop()
            return None
        return maker

    def settled():
        """Another stream plays: the first one's maker ends, when it is one that makes pieces as the TV plays."""
        if callable(getattr(first, 'begin_there', None)):
            first.stop()

    def can_begin():
        """True when the stream that plays can be listed from any second on (begin_there)."""
        return callable(getattr(first, 'begin_there', None)) and bool(getattr(first, 'seekable', False))

    def asks_front(at):
        return can_begin() and first.asks_front(at)
    now_page(helper, device, name, poster, facts, tint, skin_path, log, local, stats, kind, stamp, game, shown.get('offset', 0), shown.get('at', 0), subs, whole_again, resend, settled, can_begin, asks_front, remade, unreached, lambda: blamed(getattr(makers[-1], 'start', None)) == 'source')
    if BEGAN_AT_FRONT:
        remember_front(profile, device.get('id'), log)
    maker = getattr(url, '__self__', None)
    if NEVER_PLAYED and maker is not None and getattr(maker, 'copied_hevc', False):
        remember_h264(profile, device.get('id'), log)
    helper.stop()


def now_page(helper, device, name, poster, facts, tint, skin_path, log, local='', stats=None, kind='', stamp=lambda: '', game=None, offset=0, at=0, subs=None, whole_again=None, resend=None, settled=None, can_begin=None, asks_front=None, remade=None, unreached=None, lost=None):
    """The Playing on TV page (round 2, boards A-F). Every press is put on a worker thread, so the page answers at once; Watch on this PC and Stop show their busy state before any
    call to the TV. The PC player is paused while the TV plays and resumed at the TV's position by Watch on this PC.
    Hide, Back and Esc only close the page (Sir, 2026-12-23): the TV plays on, the corner button (pill_props) opens the page again, and only Stop ends the session.
    offset: the second of the film the stream begins at; at: the second of the stream the TV was asked to start at.
    subs: airplay_subs.Choice, with the button under Pause; choosing sends the film again (whole_again, resend, settled: run()). None: no button, the page as it was.
    can_begin: () -> True when the film can be sent once more so that it begins where it was asked to, for a TV that began at the front and cannot be moved.
    asks_front: (second) -> True when what the TV loads already shows that it begins at the front.
    remade: () -> a stream of the film from this PC's place on, for a TV that got the film as it is and began at the front; None when there is none.
    unreached: () -> True when the TV never asked this PC for anything. lost: () -> True when the film's source broke off for good."""
    import xbmc
    import xbmcgui
    state = {'paused': False, 'run': True, 'position': None, 'total': None, 'drag_at': 0.0, 'target': None, 'busy': '', 'reason': 'page closed', 'hidden': False, 'over': False, 'pill': 'playing', 'toggled': 0.0, 'holds': True,
             'again': False, 'switch': False, 'turn': 0, 'pick': None, 'rows': [], 'note': 0.0, 'maker': None, 'trial': False, 'refused': False}
    jobs = queue.Queue()
    player = xbmc.Player()
    pc_paused = lambda: bool(xbmc.getCondVisibility('Player.Paused'))

    def cannot_pause():
        """This PC's player plays on (a live channel). One the TV reads from the web itself is stopped here, Watch on this PC opens it again; the app's own loopback stream has to go on: the TV is fed from it."""
        state['holds'] = False
        if kind == 'live' and classify(local)[0] == 'url':
            log('this PC cannot pause a live stream: stopped here, the TV goes on')
            if not _leave_p2p():      # Player.stop() on a web stream can freeze Kodi
                player.stop()
        else:
            log('this PC cannot pause this stream: it plays on here too')

    if player.isPlayingVideo() and not pc_paused():
        if hold(player, pc_paused):      # one picture at a time: the PC waits while the TV plays
            log('PC player paused while the TV plays')
        elif player.isPlayingVideo():
            cannot_pause()

    try:
        home = xbmcgui.Window(10000)
    except Exception:   # noqa: BLE001
        home = None
    pill = {}

    def corner(**props):
        for key, value in props.items():
            if home is not None and pill.get(key) != value:
                pill[key] = value
                home.setProperty(key, value)

    def beat_now():
        if home is not None:
            home.setProperty(PILL + 'beat', '%d' % time.time())

    def toggle():
        if state['again']:      # the film starts again in a moment
            return
        state['toggled'] = time.monotonic()
        jobs.put(('pause', None))

    class Now(xbmcgui.WindowXMLDialog):
        def onClick(self, control):
            if state['busy']:
                return
            if state['rows']:
                if control == SUB_LIST:
                    chosen(self.getControl(SUB_LIST).getSelectedPosition())
                return
            if control == SUBS:
                if subs is not None and not state['again']:
                    beside(open_list, 'list')
            elif control == HIDE:
                hide()
            elif control == PAUSE:
                toggle()
            elif control == WATCH:
                busy('watch', t('Opening at %s on this PC') % (clock(place()) if place() is not None else 'the same point'))
            elif control == END:
                busy('stop', t('Stopping on %s') % device['name'])

        def onAction(self, action):
            aid = action.getId()
            if state['busy']:
                return
            if aid in ACTIONS_BACK:
                close_list() if state['rows'] else hide()
            elif aid in ACTIONS_PAUSE:
                toggle()

    pages = [Now(NOW_FILE, skin_path, 'Default', '1080i')]
    shown_props = {}
    lock = threading.Lock()

    def show(props):
        with lock:
            for key, value in props.items():
                if shown_props.get(key) != value:   # a setProperty takes Kodi's graphics lock: write only what changed
                    shown_props[key] = value
                    if not state['hidden']:         # a page that closes is left alone; the next one gets everything kept here
                        for page in pages[:1]:      # none: the session has just ended
                            page.setProperty(key, value)

    def no_play():
        return t(ERRORS['source'][1]) if lost and lost() else t('This TV could not play the video. Press Stop to go back.')

    def unplayed():
        """The TV gave up before any picture: the page says why and stays until Stop or Back, and this PC's film goes on after that."""
        if state.get('unplayed'):
            return
        wall = bool(unreached and unreached())
        state['unplayed'], state['failed'], state['pill'] = 'wall' if wall else 'refused', True, 'gone'
        log('the TV never asked this PC for the video' if wall else 'the TV took the video but cannot play it')
        show({'pt.status': t('The TV could not reach this PC. Allow Kodi through Windows Firewall, then try again.') if wall else no_play()})

    def never_shown():
        """True when this send had no picture at all, and none before it on this page."""
        still = state['position'] is None or state['position'] == state.get('named')      # a place named while it loads, and never moved on from, is no picture
        return beat['since'] is None and still and not (state.get('played') or state['trial'] or state.get('resent'))

    def hide():
        if state.get('unplayed'):      # nothing plays on the TV: Back is the end, there is no corner button to leave behind
            busy('stop', t('Stopping on %s') % device['name'])
            return
        state['rows'] = []
        show({'pt.sublist': ''})
        state['hidden'] = True
        pages[0].close()

    def finish():
        """The session is over: the page closes, or the corner button leaves."""
        state['over'] = True
        pages[0].close()

    def same_film():
        """True while this PC still has the film open that went to the TV (after Hide something else may be playing here)."""
        if not player.isPlayingVideo():
            return False
        try:
            return not local or player.getPlayingFile() == local
        except Exception:   # noqa: BLE001
            return True

    show({'pt.tv': device['name'], 'pt.name': two_lines(name), 'pt.poster': poster, 'pt.facts': facts, 'pt.paused': '0', 'pt.at': '', 'pt.left': '', 'pt.bar': '0', 'pt.drag': '0',
          'pt.busy': '', 'pt.status': '', 'pt.target': '',
          'pt.tint': tint or xbmc.getInfoLabel('Window(Home).Property(Fanart_Color1)') or DEFAULT_TINT})

    def busy(kind, status):
        """Boards D and E: the busy face and its line at once (before anything is sent), then the work on the worker thread."""
        state['busy'] = kind
        state['reason'] = {'watch': 'Watch on this PC pressed', 'stop': 'Stop pressed'}.get(kind, kind)
        show({'pt.status': status, 'pt.busy': kind})
        jobs.put((kind, None))

    def beside(work, what, *args):
        thread = threading.Thread(target=work, args=args, name='kodi-windows-play-on-tv-' + what)
        thread.daemon = True
        thread.start()
        return thread

    def language(pick):
        code = 'eng' if pick == 'found' else dict(subs.tracks).get(pick, '')
        try:
            _shared_paths()
            import track_menu
            return track_menu.language_name('' if code == 'und' else code)
        except Exception:   # noqa: BLE001
            return code.upper()

    def subs_face():
        """The button: off, or on in green with its language."""
        on = state['pick'] is not None
        show({'pt.subs': 'on' if on else 'off', 'pt.subword': t('Subtitles: %s') % language(state['pick']) if on else t('Subtitles off')})

    def subs_note(head, line=''):
        state['note'] = time.monotonic() + NOTE_FOR
        show({'pt.subhead': head, 'pt.subline': line})

    def place():
        """The second of the film to go on from. A TV that began at the front although it was asked for a later second says nothing about where the person was (tester, 2026-12-31: sent at 2:34,
        stopped after a minute, and 1:06 was kept): until it has been there, that second counts."""
        position = state['position']
        return at + offset if position is not None and at and not state.get('there') and position < at + offset - 20 else position

    def spot():
        return place() if state['position'] is not None else offset + at

    def open_list():
        """Board B: Off and the film's text tracks; board E: none built in, with the search."""
        known = subs.ready()
        if state['busy'] or state['over'] or state['hidden'] or state['again'] or state['rows']:
            return
        picks = [None] + [index for index, _ in subs.tracks] + (['found'] if subs.found else [])
        picks += [] if subs.found or any(code == 'eng' for _, code in subs.tracks) else ['find']      # English is looked for also when the film has other languages
        try:
            box = pages[0].getControl(SUB_LIST)
            box.reset()
            for pick in picks:
                item = xbmcgui.ListItem(t('Off') if pick is None else t('Find English subtitles') if pick == 'find' else language(pick))
                item.setProperty('on', '1' if pick == state['pick'] else '')
                box.addItem(item)
            state['rows'] = picks
            show({'pt.sublist': str(min(len(picks), SUB_ROWS)), 'pt.subnone': '1' if known and not subs.tracks and not subs.found else ''})
            box.selectItem(picks.index(state['pick']) if state['pick'] is not None else 1)      # the ring starts on the first language when they are off
            time.sleep(0.1)
            pages[0].setFocusId(SUB_LIST)
        except Exception as err:   # noqa: BLE001
            log('subtitles: the list did not open (%s)' % type(err).__name__)
            close_list()

    def close_list():
        state['rows'] = []
        show({'pt.sublist': ''})
        try:
            pages[0].setFocusId(SUBS)
        except Exception:   # noqa: BLE001
            pass

    def chosen(row):
        picks = state['rows']
        close_list()
        if 0 <= row < len(picks) and picks[row] != state['pick'] and not state['again']:
            state['again'] = True
            state['sender'] = beside(start_again, 'again', picks[row])

    def left():
        return bool(state['busy'] or state['over'] or not state['run'])

    def taken(begins, asked):
        """The TV took another stream of the film: from here on it is counted from there. True when it plays; False when it gives an error first (Roku TV, 2026-12-31: -12927 after
        a second, not one piece fetched, and the same stream played at the next try)."""
        nonlocal offset, at
        offset, at = begins, asked
        beat['since'], state['paused'], state['resent'] = None, False, True
        for key in ('placed', 'there', 'silent', 'failed', 'unplayed'):
            state.pop(key, None)
        show({'pt.paused': '0', 'pt.status': ''})
        state['turn'] += 1
        state['trial'], state['refused'], state['switch'] = True, False, False
        end = time.monotonic() + 20
        while beat['since'] is None and not state['refused'] and not left() and time.monotonic() < end:
            time.sleep(0.1)
        state['trial'] = False
        return not state['refused']

    def hand_over(maker, where, tries=2):
        """The TV gets `maker`'s stream (None: the one it was sent first) from second where() on. True: it plays; False: it did not take it, also not the second time; None: the person ended it."""
        for n in range(tries):
            state['turn'] += 1
            state['switch'] = True
            helper.call({'cmd': 'end'}, wait=6)
            if left():
                return None
            reply, begins, asked = resend(maker, where)
            if left():      # Stop or Watch on this PC was pressed while the TV was being told to start
                helper.call({'cmd': 'end'}, wait=6)
                return None
            if reply.get('ok') and taken(begins, asked):
                return True
            if left():
                return None
            head = getattr(maker, 'list_head', None)
            log('the TV did not play the new stream (%s)%s%s' % (reply.get('error') or 'an error before the picture', ': once more' if n < tries - 1 else '', '; its list: ' + head() if callable(head) else ''))
        return False

    def cannot():
        state['failed'], state['pill'], state['reason'] = True, 'gone', 'the TV did not start the video again'
        show({'pt.status': no_play(), 'pt.subhead': '', 'pt.subline': ''})

    def begin_right(wanted):
        """The TV began at the front and cannot be moved: it gets the same stream once more, listed from the right second on; one that got the film as it is gets a stream made from there."""
        try:
            maker = None
            if can_begin is None or not can_begin():
                maker = remade()      # made while the TV shows the beginning
                if left():
                    return
                if maker is None:
                    moved = helper.call({'cmd': 'seek', 'position': wanted}, wait=20)      # now every way there is
                    state['there'] = bool(moved.get('ok'))
                    log('no stream from %d s: %s' % (wanted, 'the TV was moved' if moved.get('ok') else 'the TV plays on from the beginning, this PC keeps its place'))
                    return
            state['position'] = wanted
            took = hand_over(maker, lambda: wanted)
            if took:
                state['maker'] = maker
                log('the stream was sent again so that it begins at %d s' % wanted)
            elif took is False and (maker is None or hand_over(None, lambda: wanted, 1) is False):
                cannot()
        except Exception as err:   # noqa: BLE001
            log('begin at the place: %s' % type(err).__name__)
        finally:
            state['switch'] = state['again'] = False

    def may_restart():
        return not state['again'] and not state.get('resent') and not left()

    def loads_front():
        """The TV loads the film from its front: it is not tried to move it there first (13 s, and none of the ways worked), it gets the right list at once."""
        if not at or offset or asks_front is None or state.get('there') or state.get('placed') or not may_restart() or not asks_front(at):
            return
        state['again'] = state['placed'] = True
        BEGAN_AT_FRONT.append(True)
        log('the TV loads the film from its front instead of from %d s: it gets a list that begins there' % at)
        beside(begin_right, 'there', at)

    def follow_sound():
        """Another sound track was picked on this PC: the TV gets it too, from the same second on, with the subtitles it has."""
        sound = getattr(subs, 'sound', None)
        number = sound.changed() if sound is not None and beat['since'] is not None and not state['again'] and not state['rows'] and not left() and state['position'] is not None else None
        if number is None:
            return
        log('sound: track %d of %d was picked on this PC, the TV gets it too' % (number + 1, len(sound.tracks)))
        sound.handled = number
        state['again'] = True
        state['sender'] = beside(start_again, 'sound', state['pick'], number)

    def start_again(pick, track=None):
        """Boards C and D: the film is sent again with these subtitles (None: without). The new stream is made while the old one plays on; only then the TV changes over.
        track: the subtitles stay, the sound track is another one."""
        began, before = time.monotonic(), subs.maker or state['maker']
        sound = getattr(subs, 'sound', None)
        had = sound.want if sound is not None else 0
        if track is not None:
            sound.want = track
        moved = sound is not None and sound.want != sound.sent      # the film as it was sent first has the other sound
        try:
            if pick == 'find':
                show({'pt.subs': 'busy', 'pt.subword': t('Searching…')})
                got = subs.search()
                if got is not True:      # boards F and G
                    subs_note(t('Add a free subtitle key in Settings to find subtitles')) if got == 'no key' else subs_note(t('No English subtitles found'), t('The film keeps playing without them'))
                    return
                pick = 'found'
            state['note'] = 0.0
            show({'pt.subs': 'busy', 'pt.subword': t('Starting again…'), 'pt.subhead': '' if track is not None else t('Starting again with subtitles') if pick is not None else t('Starting again without subtitles'),
                  'pt.subline': t('A few seconds, then it goes on from %s') % clock(spot())})
            maker = None
            if pick is not None or moved or not whole_again(spot):
                maker = subs.stream(pick, lambda: begin_at(spot(), state['total'] or 0))
                if maker is None:
                    log('subtitles: the stream did not come, the TV plays on as before')
                    if track is not None:
                        sound.want = had
                    if not left():
                        subs_note(t('The film keeps playing without them')) if state['pick'] is None and track is None else show({'pt.subhead': '', 'pt.subline': ''})
                    return
            if left():
                return
            took = hand_over(maker, spot)
            if took is None:
                return
            if took:      # only now: the page said "Subtitles: English" over a TV that showed nothing (2026-12-31)
                state['pick'] = pick
                settled()
                subs.keep(maker)
                if state['maker'] is not None:
                    state['maker'].stop()
                    state['maker'] = None
                show({'pt.subhead': '', 'pt.subline': ''})
            else:
                log('subtitles: the one before is sent again')
                if track is not None:
                    sound.want = had
                subs.drop()
                took = hand_over(before, spot, 1)
                if took is None:
                    return
                if not took:
                    cannot()
                    return
                subs_note(t('The film keeps playing without them')) if state['pick'] is None and track is None else show({'pt.subhead': '', 'pt.subline': ''})
            log('subtitles: %s, the TV plays again after %.1f s' % ('off' if state['pick'] is None else 'on', time.monotonic() - began))
        except Exception as err:   # noqa: BLE001
            log('subtitles: %s' % type(err).__name__)
            show({'pt.subhead': '', 'pt.subline': ''})
        finally:
            subs.drop()
            state['switch'] = state['again'] = False
            subs_face()

    if subs is not None:
        show({'pt.subhead': '', 'pt.subline': '', 'pt.sublist': '', 'pt.subnone': ''})
        subs_face()
        subs.look()

    def watch_here():
        """Board D: the PC player opens at the TV's position while the TV is told to stop, in parallel."""
        began = time.monotonic()
        position = place()
        stopper = threading.Thread(target=lambda: helper.call({'cmd': 'end'}, wait=6), name='kodi-windows-play-on-tv-end')
        stopper.daemon = True
        stopper.start()
        try:
            if same_film():
                if position is not None and kind != 'live':      # a live channel goes on at now, not at the seconds it was on the TV
                    player.seekTime(float(position))
                if xbmc.getCondVisibility('Player.Paused'):
                    player.pause()
            elif local:
                item = xbmcgui.ListItem(name)
                if position and kind != 'live':
                    item.setProperty('StartOffset', str(int(position)))
                _leave_p2p()
                player.play(local, item)
            log('watch on this PC: the PC player resumed in %.1f s' % (time.monotonic() - began))
        except Exception as err:
            log('watch on this PC: %s' % type(err).__name__)
        finish()
        stopper.join(STOP_LIMIT)
        log('watch on this PC: the TV was told to stop (%.1f s)' % (time.monotonic() - began))

    def stop_here():
        """Board E: close when the TV confirms the stop, or after 3 s at the most."""
        began = time.monotonic()
        stopper = threading.Thread(target=lambda: helper.call({'cmd': 'end'}, wait=6), name='kodi-windows-play-on-tv-end')
        stopper.daemon = True
        stopper.start()
        stopper.join(STOP_LIMIT)
        log('stop: %s after %.1f s' % ('the TV confirmed' if not stopper.is_alive() else 'closed without the TV', time.monotonic() - began))
        keep_place()
        if state.get('unplayed') and not quitting():
            try:
                if same_film() and pc_paused():
                    player.pause()
                    log('no picture came on the TV: the film goes on here')
            except Exception as err:   # noqa: BLE001
                log('go on here: %s' % type(err).__name__)
        finish()

    def keep_place():
        """The paused film on this PC moves to where the TV was, so it goes on from there, here or on the TV, and Continue Watching keeps that place."""
        position = place()
        if kind == 'live' or not begin_at(position, state['total']):
            return
        try:
            if same_film() and xbmc.getCondVisibility('Player.Paused') and abs(player.getTime() - position) > 2:
                player.seekTime(float(position))
                log('this PC keeps the place the TV was at')
        except Exception as err:   # noqa: BLE001
            log('keep the place: %s' % type(err).__name__)

    def worker():
        while state['run']:
            try:
                kind, value = jobs.get(timeout=0.2)
            except queue.Empty:
                continue
            if kind == 'pause':
                reply = helper.call({'cmd': 'remote', 'action': 'toggle'}, wait=8)   # the helper decides from the TV's own state (PC #139: a stale button state sent 'pause' to a paused TV)
                if reply.get('ok'):
                    state['paused'] = reply.get('did') == 'pause'
                    show({'pt.paused': '1' if state['paused'] else '0'})
            elif kind == 'watch':
                watch_here()
                return
            elif kind == 'stop':
                stop_here()
                return

    def watch_this_pc():
        """Only the Playing on TV page ends the film. The film waits paused on this PC, so Kodi's Play/Pause key, pressed on any page, starts it here: it is paused again and the key goes to
        the TV instead. Anything else that begins to fill the screen here (an outside add-on, a file) is stopped, and the card says why; a trailer in a corner of a page is left alone."""
        began = time.monotonic()
        while state['run'] and not state['over']:
            time.sleep(0.15)
            try:
                if state['busy'] or state['over'] or time.monotonic() - began < 2 or not player.isPlayingVideo() or xbmc.getCondVisibility('Player.Paused'):
                    continue
                if not local or player.getPlayingFile() == local:
                    if state['busy'] or state['over'] or not state['holds']:
                        continue
                    if not hold(player, pc_paused):      # nobody pressed anything: the TV is left alone
                        if player.isPlayingVideo() and not state['busy'] and not state['over']:
                            cannot_pause()
                        continue
                    if time.monotonic() - state['toggled'] > 1.5:
                        log('Play/Pause was pressed: it goes to the TV')
                        toggle()
                    time.sleep(0.5)
                elif xbmc.getCondVisibility('Window.IsVisible(fullscreenvideo)') and state['pill'] not in ('gone', 'finished'):
                    wanted = xbmc.getInfoLabel('VideoPlayer.Title')
                    log('something else began to play on this PC: stopped, the TV goes on')
                    if not _leave_p2p():
                        player.stop()
                    home.setProperty(PILL + 'wanted', wanted)
                    xbmc.executebuiltin('RunScript(service.kodi.windows.bootstrap,tvbusy)')
                    time.sleep(1)
            except Exception as err:   # noqa: BLE001
                log('this PC: %s' % type(err).__name__)
                time.sleep(1)

    def quitting():
        return bool(home is not None and home.getProperty('KodiWindows.Quit'))      # quitter.py: Quit was pressed, and Kodi waits a moment for the TV to be told

    beat = {'since': None, 'last': 0.0, 'stats': stats() if stats else None}

    def poll():
        opened, taken = time.monotonic(), None
        if kind == 'relay' and stats:
            import airplay_relay
            taken = airplay_relay.TakenClock()
        while state['run']:
            if kind == 'live' and time.monotonic() - opened > LIVE_HOURS * 3600 and not state['busy']:
                state['reason'] = 'the live limit (%d hours) was reached' % LIVE_HOURS
                log('live: stopped after %d hours (the limit)' % LIVE_HOURS)
                stop_here()
                return
            if state['note'] and time.monotonic() > state['note']:
                state['note'] = 0.0
                show({'pt.subhead': '', 'pt.subline': ''})
            if not state['busy']:
                beat_now()
            if not state['busy'] and not state['switch']:
                turn = state['turn']
                corner(**film_props(name, device['name'], state['pill'] not in ('gone', 'finished')))
                reply = helper.call({'cmd': 'state'}, wait=10)
                if state['busy'] or turn != state['turn']:      # the answer is about the stream before
                    continue
                if reply.get('ok'):
                    if state.pop('silent', None) and str(shown_props.get('pt.status') or '').startswith('Reconnecting'):
                        show({'pt.status': ''})
                else:
                    first = state.setdefault('silent', time.monotonic())
                    quiet = time.monotonic() - first
                    if quiet > LOST_AFTER:
                        state['pill'] = 'gone' if quiet > GONE_AFTER else 'lost'
                        show({'pt.status': t('%s does not answer. Press Stop, then send the film again.') % device['name'] if quiet > GONE_AFTER else t('Reconnecting to %s') % device['name']})
                if reply.get('ok') and reply.get('ended') and (state.get('unplayed') or never_shown()):
                    unplayed()
                    state['tv_ended'], reply = True, {}
                elif reply.get('ok') and reply.get('ended') and state['trial'] and beat['since'] is None:      # the film sent again ended before its picture: hand_over() goes on from here
                    state['refused'] = True
                    time.sleep(0.2)
                    continue
                elif reply.get('ok') and reply.get('ended') and (state.get('failed') or (state.get('resent') and beat['since'] is None)):      # the page says why and stays until Stop
                    if not state.get('failed'):
                        cannot()
                    reply = {}
                if reply.get('ok') and reply.get('ended'):
                    state['reason'] = 'the TV ended the video'
                    log('the TV ended the video')
                    state['pill'] = 'finished'
                    if state['total']:      # ended in the middle (the TV's own remote, or the TV gave up): the place counts as after Stop; at the end of the film keep_place does nothing
                        keep_place()
                    finish()
                    return
                if reply.get('ok') and state['trial'] and str(reply.get('device_state')) == 'failed':
                    state['refused'] = True      # hand_over() goes on from here; the bar and the line stay as they are
                    time.sleep(0.2)
                    continue
                if reply.get('ok'):
                    position, total, said = reply.get('position'), reply.get('total'), reply.get('device_state')
                    if taken is not None:
                        seen = stats()
                        position = taken.second(position, str(said), time.monotonic(), seen)
                        if taken.runs:
                            said, total = 'playing', total or seen.get('length')
                            if not state.get('by_bytes'):
                                state['by_bytes'] = True
                                log('the TV says "loading" but takes the film: the time and the kept place follow the clock and the bytes it has taken')
                    if offset:      # the stream begins at this second of the film
                        position, total = None if position is None else position + offset, total + offset if total else total
                    if at and not state.get('placed') and beat['since'] is not None and time.monotonic() - beat['since'] > 4 and position is not None:
                        state['placed'] = True
                        if position < at + offset - 20:      # the TV began at the front all the same: moved once
                            again = may_restart() and ((can_begin is not None and can_begin()) or remade is not None)
                            moved = helper.call({'cmd': 'seek', 'position': at, 'quick': again}, wait=20)
                            log('the TV began at %d s instead of %d s: %s' % (position, at + offset, 'moved' if moved.get('ok') else 'it did not move'))
                            note_front(moved)
                            state['there'] = bool(moved.get('ok'))
                            if moved.get('error') == 'SeekRefused' and again and may_restart():
                                state['again'] = True
                                beside(begin_right, 'there', at + offset)
                            continue
                        state['there'] = True
                    if state.get('resent') and (position is None or str(said) in ('loading', '')):      # the film starts again: the bar stays where it was
                        position, total = state['position'], total or state['total']
                    state['total'] = None if kind == 'live' else (total or None)
                    state['position'] = position
                    if position is not None:
                        state.setdefault('named', position)
                    if state['again'] and shown_props.get('pt.subline'):
                        show({'pt.subline': t('A few seconds, then it goes on from %s') % clock(spot())})
                    show(now_props(position, total, said, facts, live=(kind == 'live')))
                    if total and position is not None and not state['hidden']:
                        try:
                            pages[0].getControl(FILL).setWidth(fill_width(position, total))
                        except Exception:
                            pass
                    now = time.monotonic()
                    if str(reply.get('device_state')) == 'failed' and not state.get('failed'):
                        state['reason'] = 'the TV could not play the video'
                        if never_shown():
                            unplayed()
                        else:
                            state['failed'] = True
                            log('the TV took the video but cannot play it')
                            show({'pt.status': no_play()})
                    if str(said) == 'playing' and beat['since'] is None:
                        beat['since'] = beat['last'] = now
                        state['played'] = True
                        log('timeline %s: playing' % stamp())
                    if beat['since'] is not None and now - beat['last'] >= HEARTBEAT:
                        seen = stats() if stats else None
                        log('timeline %s: %s' % (stamp(), heartbeat_line(now - beat['since'], reply.get('device_state'), kind, seen, beat['stats'], now - beat['last'])))
                        beat['last'], beat['stats'] = now, seen
                    if str(reply.get('device_state')) in ('paused', 'playing'):
                        paused = str(reply.get('device_state')) == 'paused'
                        if paused != state['paused']:
                            state['paused'] = paused
                            show({'pt.paused': '1' if paused else '0'})
                    if subs is not None:
                        follow_sound()
                    state['pill'] = 'gone' if state.get('failed') else 'paused' if state['paused'] else 'playing'
                if state['hidden'] and not state['over']:
                    corner(**pill_props(state['pill'], device['name'], name, state['position'], state['total']))
            for _ in range(10):
                if quitting() and state['run'] and not state['busy'] and not state['over']:
                    state['reason'] = t('Kodi is closing')
                    stop_here()
                    return
                loads_front()
                time.sleep(0.1)

    threads = [threading.Thread(target=worker, name='kodi-windows-play-on-tv-do'), threading.Thread(target=poll, name='kodi-windows-play-on-tv-now'),
               threading.Thread(target=watch_this_pc, name='kodi-windows-play-on-tv-pc')]
    if game:      # a live game: the teams, logos, score and clock on the page (sports_now; docs/design/windows-sports-now-mockups.html)
        import sports_now
        show(sports_now.static_props(game))

        def logos():
            try:
                import xbmcvfs
                sports_now.fetch_logos(game, xbmcvfs.translatePath('special://profile/'), lambda key, path: show({'pt.s.' + key: path}), log)
            except Exception as err:
                log('game card: logos failed (%s)' % type(err).__name__)
        threads.append(threading.Thread(target=logos, name='kodi-windows-play-on-tv-logos'))
        threads.append(threading.Thread(target=lambda: sports_now.loop(game, show, lambda: state['run'], log), name='kodi-windows-play-on-tv-score'))
    for thread in threads:
        thread.daemon = True
        thread.start()
    monitor = xbmc.Monitor() if hasattr(xbmc, 'Monitor') else None
    edges = []

    def away():
        """The page is hidden: wait here until the corner button is pressed (True) or the session is over (False)."""
        log('timeline %s: hidden, the TV plays on' % stamp())
        home.clearProperty(PILL + 'open')
        corner(**pill_props(state['pill'], device['name'], name, state['position'], state['total']))
        until, leave = None, time.monotonic() + 3
        while not monitor.waitForAbort(0.2):
            if not edges:              # the arrow keys can reach the corner button for as long as it is drawn
                edges.append(threading.Event())
                threading.Thread(target=watch_edges, args=(xbmc, home, edges[0]), name='kodi-windows-play-on-tv-edges', daemon=True).start()
            if leave:      # off the paused picture, straight to Home (Sir, 2026-12-23). Asked again until it is so: Kodi ignores it while this page still fades out
                if xbmc.getCondVisibility('Window.IsVisible(videoosd)'):
                    xbmc.executebuiltin('Dialog.Close(videoosd,true)', True)
                if time.monotonic() > leave or not xbmc.getCondVisibility('Window.IsVisible(fullscreenvideo)'):
                    leave = None
                elif not xbmc.getCondVisibility('System.HasActiveModalDialog'):
                    xbmc.executebuiltin('ActivateWindow(home)', True)
            if state['over']:
                if state['pill'] != 'finished' or state['busy']:
                    return False
                corner(**pill_props('finished', device['name'], name, state['position'], state['total']))
                until = until or time.monotonic() + FINISHED_FOR
                if time.monotonic() > until or home.getProperty(PILL + 'open'):
                    return False
            elif home.getProperty(PILL + 'open'):
                home.clearProperty(PILL + 'open')
                return True
        state['reason'] = t('Kodi is closing')
        return False

    while True:
        pages[0].doModal()
        if state['over'] or not state['hidden'] or home is None or monitor is None:
            break
        again = away()
        while edges:
            edges.pop().set()
        corner(**pill_props('', '', '', None, None))
        if not again:
            break
        state['hidden'] = False
        fresh = Now(NOW_FILE, skin_path, 'Default', '1080i')
        with lock:
            pages[0] = fresh
            for key, value in shown_props.items():
                fresh.setProperty(key, value)
        log('timeline %s: the page is open again' % stamp())
    state['run'] = False
    corner(**film_props('', '', False))
    if home is not None:
        home.clearProperty(PILL + 'beat')
    threads[0].join(STOP_LIMIT + 1)
    if state['switch'] and state.get('sender') is not None:      # the TV was just being given the film again: it is told to stop once it has answered
        state['sender'].join(4)
    if beat['since'] is None and not state.get('played') and state.get('unplayed') != 'wall' and (state.get('tv_ended') or 'ressed' not in str(state['reason'])):      # the person pressing Stop early is not the TV failing
        NEVER_PLAYED.append(1)
    log('timeline %s: ended after %s, reason: %s' % (stamp(), ('%d s of playing' % (time.monotonic() - beat['since'])) if beat['since'] is not None else 'never playing', state['reason']))   # the last line of every send
    del pages[:]


def tv_asked(who, server=None):
    """How often the TV asked this PC for what `who` serves (a converter, the relay, a live feed) or for the file `server` serves; None when nobody here can know (the TV reads the web itself)."""
    server = server or getattr(who, 'server', None)
    if server is None:
        return None
    activity, asked = getattr(who, 'activity', None), getattr(who, 'requests', None)
    if activity is not None:
        return activity.playlists + activity.segments
    if asked is None:
        asked = (getattr(getattr(server, 'RequestHandlerClass', None), 'count', None) or [None])[0]
    return asked


def classify(path):
    """What can be sent of the file Kodi is playing: ('file', path) a file on this PC, ('url', address) a web link a TV can reach, or ('none', '') anything else (the app's own loopback proxy,
    plugin routes, special:// and library addresses)."""
    path = str(path or '')
    low = path.lower()
    if low.startswith(('http://', 'https://')):
        host = low.split('/')[2].split('@')[-1].split(':')[0]
        if host in ('127.0.0.1', 'localhost', '::1', '[::1]'):
            return ('relay', path)      # the app's own loopback servers (the Drive proxy, the stream broker): the relay reads them with Range requests and the TV reads the relay
        return ('url', path)
    if '://' in path:
        return ('none', '')
    return ('file', path) if os.path.isfile(path) else ('none', '')


HOLD_WAIT = 1.5     # seconds a pause of this PC's player gets to show


def hold(player, paused, sleep=time.sleep):
    """Pauses this PC's player and says whether it stays paused. Kodi cannot pause a live channel: it plays on. (PC 2026-12-31, ABC News Live: the page took that for a press of Play/Pause and
    sent it on, 17 times in 34 s; the TV went playing, paused, playing and then ended the channel.)"""
    player.pause()
    for _ in range(int(HOLD_WAIT / 0.1)):
        if paused():
            return True
        sleep(0.1)
    return paused()


def _leave_p2p():
    """A P2P film of ours is stopped before this script stops or replaces it, without freezing Kodi (p2p_leave). True when one was."""
    try:
        _shared_paths()
        import p2p_leave
        import xbmc
        return p2p_leave.first(xbmc)
    except Exception:
        return False


def _shared_paths():
    """Puts the shared library folder and the add-on root on the path (a script run by RunScript does not have them): sports_hls_proxy, hls_bridge, tracks.py."""
    import xbmcvfs
    folder = ''
    for base in ('special://home/addons/service.kodi.ios.bootstrap/resources/lib', 'special://xbmc/addons/service.kodi.ios.bootstrap/resources/lib'):
        folder = xbmcvfs.translatePath(base)
        if os.path.isdir(folder) and folder not in sys.path:
            sys.path.insert(0, folder)
    root = os.path.dirname(folder)
    while root and os.path.basename(root) != 'service.kodi.ios.bootstrap' and os.path.dirname(root) != root:
        root = os.path.dirname(root)
    if os.path.isdir(root) and root not in sys.path:
        sys.path.insert(0, root)      # tracks.py (the subtitle downloads' HTTP) sits beside default.py


def _sound(playing):
    """The sound track this PC plays of the film `playing` (airplay_convert.Sound)."""
    import json
    import xbmc
    import airplay_convert

    def ask():
        said = xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Player.GetProperties', 'params': {'playerid': 1, 'properties': ['currentaudiostream', 'audiostreams']}}))
        return json.loads(said).get('result')
    return airplay_convert.Sound(ask, lambda: xbmc.Player().isPlayingVideo() and xbmc.Player().getPlayingFile() == playing)


def _converter(source, playing, pressed, background=False, from_here=False, subs=False, sound=None):
    """A Converter when the source is not an MP4 / MOV and the packaged ffmpeg is there, else None (the old direct route). A background run the service already started for this
    source (airplay_prewarm) is adopted: the tap only waits for the rest. With `background` True it returns a function that makes the Converter for a given folder (the service's run).
    from_here: the TV could read this film but starts it at its front: only the quick TS pieces, else None (an HDR film is left as it is, its colours would go).
    subs: a function that makes such a converter each time it is called, for any film (the subtitles are drawn into its picture); what Kodi knows of the film is read now.
    sound: the track the TV gets (Sound). A film the TV could read as it is, but with another track first, is made for it too."""
    import xbmc
    import xbmcvfs
    try:
        _shared_paths()
        import airplay_convert
        import airplay_prewarm
        from windows_convert import find
        exe = find(xbmcvfs.translatePath)
        sound = sound or _sound(playing)
        ready = None if background or from_here or subs else airplay_prewarm.existing(source, sound=sound.want)
        if exe and ready:
            xbmc.log('Kodi Windows play on TV: the video was already being prepared in the background', xbmc.LOGINFO)
        elif from_here or subs:
            if not exe:
                return None
        elif exe and not background and not airplay_convert.needs_convert(source) and not sound.plain():
            xbmc.log('Kodi Windows play on TV: this PC plays sound track %d of %d, the TV would take another: made for the TV' % (sound.want + 1, len(sound.tracks)), xbmc.LOGINFO)
        elif not exe or not airplay_convert.needs_convert(source):
            if not background:
                xbmc.log('Kodi Windows play on TV: container ok for the TV, sent as it is' if exe else 'Kodi Windows play on TV: no ffmpeg, sent as it is', xbmc.LOGINFO)
            return None
        elif not background:
            xbmc.log('Kodi Windows play on TV: container is not MP4, remuxing for the TV', xbmc.LOGINFO)
        video, sound_codec = (xbmc.getInfoLabel('VideoPlayer.VideoCodec') or '').lower(), (xbmc.getInfoLabel('VideoPlayer.AudioCodec') or '').lower()
        facts = {'streams': ([{'kind': 'video', 'codec': {'h265': 'hevc'}.get(video, video)}] if video else []) + ([{'kind': 'audio', 'codec': sound_codec}] if sound_codec else [])}   # Kodi already knows them: no second look at the file
        if len(sound.tracks) > 1:      # every track, so that the number is the film's own; the label above is the codec of the one that plays
            facts['streams'] = [x for x in facts['streams'] if x['kind'] != 'audio'] + [{'kind': 'audio', 'codec': sound_codec if n == sound.want and sound_codec else str(track.get('codec') or '').lower()}
                                                                                        for n, track in enumerate(sound.tracks)]
        try:      # the whole length: the TV is given every piece ahead with an end (airplay_stream.full_length). PC 2026-12-18: without it the TV said LIVE and offered 20 min of a 50 min episode
            facts['duration'] = float(xbmc.Player().getTotalTime() or 0)
        except Exception:   # noqa: BLE001
            facts['duration'] = 0.0
        facts['hdr'] = bool((xbmc.getInfoLabel('VideoPlayer.HdrType') or '').strip())      # hdr10 / dolbyvision / hlg: an H.264 picture gets normal colours (airplay_convert.hdr_video)

        own = 'action=own_play' in (xbmc.getInfoLabel('Player.Filenameandpath') or '')      # the app's own stream route (never a Drive library film): its loopback link takes several connections

        def make(folder=None):
            cls = airplay_convert.Converter
            live_kind = 'fmp4'
            try:
                import airplay_stream
                if subs:
                    cls = airplay_stream.StreamConverter
                elif not background and not ready and airplay_stream.enabled(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.windows.bootstrap/')):
                    cls = airplay_stream.StreamConverter      # the test switch is on: the TV starts after a few segments, the rest is made while it plays
                    live_kind = airplay_stream.mode(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.windows.bootstrap/'))
                    xbmc.log('Kodi Windows play on TV: live remux on (HLS), the TV starts in seconds', xbmc.LOGINFO)
            except Exception:   # noqa: BLE001
                cls = airplay_convert.Converter
            converter = cls(source, exe, english=lambda: _english_subtitle(xbmc, xbmcvfs), log=lambda text: xbmc.log('Kodi Windows play on TV: ' + text, xbmc.LOGINFO),
                                                  since=lambda: time.monotonic() - pressed, info=facts if video else None, folder=folder, adopt=ready)
            converter.parallel, converter.sound = own, sound.want
            if subs:
                converter.kind, converter.quick_only = 'ts', True
                return converter
            if from_here:
                if cls is airplay_convert.Converter or live_kind != 'ts' or facts['hdr'] or not facts['duration']:
                    xbmc.log('Kodi Windows play on TV: no stream from here (%s)' % ('HDR, kept as it is' if facts['hdr'] else 'the quick route is off or the length is not known'), xbmc.LOGINFO)
                    converter.stop()
                    return None
                converter.quick_only = True
            if cls is not airplay_convert.Converter:
                converter.kind = live_kind
            return converter
        return make if background or subs else make()
    except Exception as error:
        xbmc.log('Kodi Windows play on TV: convert not available (%s)' % type(error).__name__, xbmc.LOGWARNING)
        return None


SUB_LABELS = ('VideoPlayer.TVShowTitle', 'VideoPlayer.Title', 'VideoPlayer.Year', 'VideoPlayer.Season', 'VideoPlayer.Episode', 'VideoPlayer.UniqueID(tmdb)')


def _subtitles(where, playing, pressed, sound=None):
    """The subtitles this film can have on the TV (airplay_subs.Choice), or None without the packaged ffmpeg. What Kodi knows of the film is read now: later something else may play here."""
    import xbmc
    import xbmcvfs
    try:
        sound = sound or _sound(playing)
        make = _converter(where, playing, pressed, subs=True, sound=sound)
        if make is None:
            return None
        import airplay_convert
        import airplay_subs
        from windows_convert import find
        about = {name: xbmc.getInfoLabel(name) for name in SUB_LABELS}
        choice = airplay_subs.Choice(where, find(xbmcvfs.translatePath), make, lambda: _english_subtitle(xbmc, xbmcvfs, about.get), airplay_convert.TEXT_SUBS,
                                     log=lambda text: xbmc.log('Kodi Windows play on TV: ' + text, xbmc.LOGINFO))
        choice.sound = sound
        return choice
    except Exception as error:   # noqa: BLE001
        xbmc.log('Kodi Windows play on TV: no subtitles here (%s)' % type(error).__name__, xbmc.LOGWARNING)
        return None


def _english_subtitle(xbmc, xbmcvfs, label=None):
    """label: what Kodi said about the film when it was sent. (file name, bytes) of an English subtitle for the video playing, from the app's subtitle source; 'no key' when no source has a key; None when none was found."""
    import subtitle_sources as ss
    import tracks as net
    keys = ss.load_keys(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/'))
    if not ss.sources(keys):
        return 'no key'
    label = label or xbmc.getInfoLabel
    show = label('VideoPlayer.TVShowTitle')
    title = show or label('VideoPlayer.Title')
    year, season, episode = label('VideoPlayer.Year') or None, label('VideoPlayer.Season') or None, label('VideoPlayer.Episode') or None
    tmdb = label('VideoPlayer.UniqueID(tmdb)') or None
    if not show:
        season = episode = None
    found = ss.find(net.http_get, keys, 'en', title, year, season, episode, '', tmdb, log=lambda m: xbmc.log('Kodi Windows play on TV: subtitles ' + m, xbmc.LOGINFO))
    for result in found[:3]:
        got = ss.fetch(net.http_get, net.http_post, keys, result, season, episode)
        if got:
            return got
    return None


def live_link(address):
    """True for a link that is a stream, not a file: an HLS or DASH playlist has no size to relay, the TV reads it itself."""
    path = str(address or '').lower().split('?')[0]
    return path.endswith(('.m3u8', '.mpd')) or '.m3u8' in str(address or '').lower()


FILM_FILE = r'(?i)\.(?:mkv|mp4|m4v|avi|mov|webm|ts|m2ts|mts|wmv|mpe?g)$'
SWELL = 3      # [B] on a font that is bold already: Kodi thickens it and sets each letter that much wider (drawn and measured, 2026-12-31: 892 by the font, 970 on the page)
NAME_SIZE, NAME_ROOM = 64, 940      # the title on the Playing on TV page: bold, two lines of this width (windows/ui/playontv.py)


def two_lines(name):
    """The title as it fits its two lines, cut after a whole word with "…": a third line ran over "Playing on" and the picture size (tester, 2026-12-31)."""
    try:
        import p2p_view
        wide = lambda text: p2p_view.width(text, NAME_SIZE, True) + SWELL * len(text)
    except Exception:   # noqa: BLE001
        return name
    lines = ['']
    for word in name.split():
        longer = (lines[-1] + ' ' + word).strip()
        if not lines[-1] or wide(longer) <= NAME_ROOM:
            lines[-1] = longer
        else:
            lines.append(word)
    if len(lines) < 3:
        return name
    last = lines[1]
    while ' ' in last and wide(last + '…') > NAME_ROOM:
        last = last.rsplit(' ', 1)[0]
    return lines[0] + ' ' + last.rstrip(' ,:;-–') + '…'


def readable_title(name, live=False):
    """A stream's token (one long word of letters and digits, how a source names its file) is not a title: say 'Live game' for a live link, else nothing."""
    name = str(name or '').strip()
    file = bool(re.search(FILM_FILE, name))
    if file:      # Kodi has no title of its own for it: "Interstellar.mkv" is one word of 16 letters and was taken for such a token (tester, 2026-12-31)
        try:
            import drivelibrary
            name = drivelibrary.parse(name)['title'] or name
        except Exception:   # noqa: BLE001
            name = re.sub(FILM_FILE, '', name)
    if len(name) >= 16 and ' ' not in name and not (file and len(re.findall(r'(?<=[A-Za-z])\d+(?=[A-Za-z])', name)) < 2):
        # "NightOfTheLivingDead.mkv" is a film's own name and had no title (seen on the page, 2026-12-31); a file named by a token has numbers all through it
        return t('Live game') if live else ''
    return name


def start():
    """The player's Play on TV icon. One press counts: nothing shows for some seconds, and three presses were three sends at once (Sir, 2027-01-01)."""
    import xbmc
    import xbmcgui
    home = xbmcgui.Window(10000)
    if alive(home):      # a film is on the TV already: its page comes up again, never a second one
        home.setProperty(PILL + 'open', '1')
        return
    if alive(home, sign='press'):
        xbmc.log('Kodi Windows play on TV: pressed again, the first press is being worked on', xbmc.LOGINFO)
        return
    home.setProperty(PILL + 'press', '%d' % time.time())
    over = threading.Event()

    def signs():
        """The press stands until the film is on the TV (alive() says the rest) or its script is over. A script Kodi ended gives no more signs."""
        while not over.wait(PRESS_BEAT) and not alive(home):
            home.setProperty(PILL + 'press', '%d' % time.time())
        if not over.is_set():
            home.clearProperty(PILL + 'press')
    beating = threading.Thread(target=signs, name='kodi-windows-play-on-tv-press', daemon=True)
    beating.start()
    try:
        _start()
    finally:
        mine = beating.is_alive()      # not when the film was on the TV: the mark may be a newer press's by now
        over.set()
        beating.join(2)
        if mine:
            home.clearProperty(PILL + 'press')


def _start():
    """Send the video playing now. Without a video playing it is the AirPlay test."""
    import xbmc
    if not xbmc.Player().isPlayingVideo():
        test()
        return
    pressed = time.monotonic()
    playing = xbmc.Player().getPlayingFile()
    kind, where = classify(playing)
    try:
        length = float(xbmc.Player().getTotalTime())   # the TV names no length; Kodi's own player knows the film's
    except Exception:
        length = 0
    last = [0.0]

    def place():
        """The second Kodi is at in this film; the last one known when something else plays by then."""
        try:
            if xbmc.Player().getPlayingFile() == playing:
                last[0] = float(xbmc.Player().getTime())
        except Exception:   # noqa: BLE001
            pass
        return last[0]
    place()
    if kind == 'url' and not live_link(where) and '|' not in where:
        try:      # an ordinary web link goes through this PC when its host answers Range requests: the TV asks the sender to fetch a web link itself (PC #137), a relay it can read
            import airplay_relay
            size, _ = airplay_relay.upstream_head(where, timeout=8)
        except Exception:
            size = None
        if size and size < 1048576:      # no film: the debrid service's own page, most often "VPN not allowed" (PC 2026-12-23; the card only said "The TV did not start the video")
            try:
                _shared_paths()
                import link_page
                if link_page.blocked(where) == 'vpn':
                    xbmc.log('Kodi Windows play on TV: the streaming service refuses this VPN', xbmc.LOGINFO)
                    __import__('shared').dialog().ok(link_page.TITLE, link_page.TEXT)
                    return
            except Exception as err:   # noqa: BLE001
                xbmc.log('Kodi Windows play on TV: link page not read: %s' % type(err).__name__, xbmc.LOGINFO)
        if size:
            kind = 'relay'
            xbmc.log('Kodi Windows play on TV: web link answers ranges (%d MB): sent through this PC' % (size // 1048576), xbmc.LOGINFO)
    xbmc.log('Kodi Windows play on TV: stream kind=%s%s' % (kind, '' if kind != 'none' else ' (not sendable: ' + _why_not(xbmc.Player().getPlayingFile()) + ')'), xbmc.LOGINFO)
    name = xbmc.getInfoLabel('VideoPlayer.Title') or xbmc.getInfoLabel('Player.Title') or ''
    _shared_paths()
    name = readable_title(name, '|' in where)
    facts = ' · '.join(x for x in (xbmc.getInfoLabel('VideoPlayer.Year'), xbmc.getInfoLabel('VideoPlayer.VideoResolution')) if x)
    poster = xbmc.getInfoLabel('Player.Art(poster)') or xbmc.getInfoLabel('VideoPlayer.Cover')
    converter = sound = None
    if kind in ('relay', 'file'):      # a streamed link or a file the TV cannot read as it is (Matroska, AVI, TS) is remuxed into an MP4 first (airplay_convert)
        sound = _sound(playing)
        if len(sound.tracks) > 1:
            xbmc.log('Kodi Windows play on TV: this PC plays sound track %d of %d' % (sound.want + 1, len(sound.tracks)), xbmc.LOGINFO)
        converter = _converter(where, playing, pressed, sound=sound)
    subs = _subtitles(where, playing, pressed, sound) if kind in ('relay', 'file') and length and not ('|' in where or live_link(where)) else None      # films and episodes; never a game or a channel
    if converter is not None:
        converter.begin, converter.place = begin_at(last[0], length), lambda: begin_at(place(), length)
        try:
            run(converter.start, name, poster, facts, local=playing, length=length, kind='convert', pressed=pressed, begin=place, subs=subs)
        finally:
            converter.stop()
            if subs is not None:
                subs.stop()
        return
    game = None
    streaming = kind in ('url', 'relay') and ('|' in where or live_link(where))      # a live stream: a web playlist, one with headers, or the app's own loopback playlist
    if streaming:
        try:
            _shared_paths()
            import sports_now
            import xbmcgui
            game = sports_now.recent(xbmcgui.Window(10000).getProperty(sports_now.KEY))
        except Exception:
            game = None
    if streaming:      # a live game: this PC feeds it piece by piece, because the TV plays only what its first playlist names (airplay_stream.LiveFeed)
        bridge, feed = _live_feed(where, kind, pressed, _sound(playing))
        if feed is not None:
            try:
                run(feed.start, name, poster, facts, web=feed.direct is not None, local=playing, length=length, kind='live', pressed=pressed, game=game)
            finally:
                feed.stop()
                bridge.stop()
            return
    if streaming and (kind == 'relay' or '|' in where):      # a live playlist with web headers, or the app's own loopback playlist: through a bridge on this PC the TV can read (airplay_hls)
        _shared_paths()
        import airplay_hls
        if kind == 'relay' or airplay_hls.guarded(where):
            bridge = airplay_hls.Bridge(where, log=lambda text: xbmc.log('Kodi Windows play on TV: ' + text, xbmc.LOGINFO), since=lambda: time.monotonic() - pressed)
            try:
                run(bridge.start, name, poster, facts, local=playing, length=length, kind='live', pressed=pressed, game=game)
            finally:
                bridge.stop()
            return
    spare = []

    def from_here():
        maker = _converter(where, playing, pressed, from_here=True, sound=sound) if length else None
        if maker is not None:
            maker.begin, maker.place = begin_at(place(), length), lambda: begin_at(place(), length)
            spare.append(maker)
        return maker
    try:
        _send_whole(kind, where, name, poster, facts, playing, length, pressed, place, game, from_here, subs)
    finally:
        if subs is not None:
            subs.stop()
        for maker in spare:
            maker.stop()


def _send_whole(kind, where, name, poster, facts, playing, length, pressed, place, game, from_here, subs=None):
    """A film the TV reads as it is: from this PC's disk, through this PC (a link with headers), or the TV reads the web itself."""
    import xbmc
    if kind == 'file':
        from airplay_spike import serve_file
        server, url = serve_file(where)
        try:
            run(url, name, poster, facts, local=playing, length=length, kind='file', pressed=pressed, begin=place, from_here=from_here, subs=subs, server=server)
        finally:
            server.shutdown()
    elif kind == 'relay':
        import airplay_relay
        relay = airplay_relay.Relay(where, log=lambda text: xbmc.log('Kodi Windows play on TV: ' + text, xbmc.LOGINFO), since=lambda: time.monotonic() - pressed, length=length)
        threading.Thread(target=relay.prepare, name='kodi-windows-airplay-relay-early', daemon=True).start()      # beside the list of TVs
        try:
            run(relay.start, name, poster, facts, local=playing, length=length, stats=relay.stats, kind='relay', pressed=pressed, begin=place, from_here=from_here, subs=subs)
        finally:
            relay.stop()
    else:
        if kind == 'url' and live_link(where):
            _say_playlist(where)
        run(where if kind == 'url' else None, name, poster, facts, web=(kind == 'url'), local=playing, length=length, kind=('live' if live_link(where) else 'url') if kind == 'url' else 'unsupported', pressed=pressed, game=game if live_link(where) else None)


def _live_feed(where, kind, pressed, sound=None):
    """(bridge, feed) for a live game: the bridge reads the source with its headers, the feed hands it to the TV. feed.direct: the address the TV gets when the feed does not come and
    it can read the game by itself; None when only the bridge can. (None, None) without the packaged ffmpeg: the ways used before."""
    import xbmc
    import xbmcvfs
    say = lambda text: xbmc.log('Kodi Windows play on TV: ' + text, xbmc.LOGINFO)
    since = lambda: time.monotonic() - pressed
    try:
        _shared_paths()
        import airplay_hls
        import airplay_stream
        from windows_convert import find
        exe = find(xbmcvfs.translatePath)
        if not exe:
            return None, None
        bridge = airplay_hls.Bridge(where, log=say, since=since)
        direct = None if kind == 'relay' or airplay_hls.guarded(where) else where
        feed = airplay_stream.LiveFeed(bridge.start, exe, lambda: direct or (bridge.proxy.url if bridge.proxy is not None else None), log=say, since=since, sound=sound)
        feed.direct = direct
        return bridge, feed
    except Exception as error:   # noqa: BLE001
        say('live feed: not possible here (%s)' % type(error).__name__)
        return None, None


def _say_playlist(where):
    """One log line about the playlist a live link hands the TV (never the address): is it live, how many pieces, how long. A link that is not live, or lists only a minute, explains a TV that stops early."""
    import xbmc
    try:
        import urllib.request
        _shared_paths()
        import airplay_hls
        with urllib.request.urlopen(urllib.request.Request(where.split('|', 1)[0], headers={'User-Agent': 'Mozilla/5.0'}), timeout=6) as response:
            text = response.read(200000).decode('utf-8', 'replace')
        xbmc.log('Kodi Windows play on TV: the TV is given a playlist: ' + airplay_hls.describe(text), xbmc.LOGINFO)
    except Exception as error:
        xbmc.log('Kodi Windows play on TV: could not read the playlist the TV is given (%s)' % type(error).__name__, xbmc.LOGINFO)


def _why_not(path):
    """The reason a stream is not sendable, for the log: the kind only, never the address (it can carry ids)."""
    path = str(path or '').lower()
    if path.startswith(('http://', 'https://')):
        return 'loopback address that is not the Drive proxy'
    if '://' in path:
        return 'scheme %s' % path.split('://')[0][:20]
    return 'file not found on this PC'


def make_test_video():
    """A 20 s test picture with a tone made with the ffmpeg of this install (H.264 + AAC in an .mp4, the plainest thing a TV plays), or '' when ffmpeg or the encoder is missing."""
    import subprocess
    import tempfile
    import xbmcvfs
    import sys
    for base in ('special://home/addons/service.kodi.ios.bootstrap/resources/lib', 'special://xbmc/addons/service.kodi.ios.bootstrap/resources/lib'):   # PC #134: a script run by RunScript does not have the shared folder on its path
        try:
            folder = xbmcvfs.translatePath(base)
        except Exception:
            continue
        if os.path.isdir(folder) and folder not in sys.path:
            sys.path.insert(0, folder)
    from windows_convert import find
    exe = find(xbmcvfs.translatePath)
    if not exe:
        return ''
    packed = os.path.join(os.path.dirname(exe), 'test-pattern.mp4')   # made when the package was built (scripts/windows_ffmpeg.py)
    if os.path.isfile(packed) and os.path.getsize(packed) > 10000:
        return packed
    out = os.path.join(tempfile.gettempdir(), 'kodi-windows-test-pattern.mp4')
    source = ['-f', 'lavfi', '-i', 'testsrc=duration=20:size=1280x720:rate=30', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=20']
    for video in (['-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-profile:v', 'high'], ['-c:v', 'h264_mf', '-pix_fmt', 'yuv420p'], ['-c:v', 'mpeg4']):
        try:
            done = subprocess.run([exe, '-y', '-loglevel', 'error'] + source + video + ['-c:a', 'aac', '-shortest', '-movflags', '+faststart', out], capture_output=True, timeout=60,
                                  creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        except Exception:
            continue
        if done.returncode == 0 and os.path.isfile(out):
            return out
    return ''


PLAIN_MP4 = 'https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4'


def test():
    """Settings > Tools and help > AirPlay test through the real pages. Four things to send, so the tester can tell which one a TV starts (PC #134: the TV spins on Apple's HLS sample): a test picture made
    on this PC and served on this network, a video file from this PC, a plain .mp4 web link, Apple's sample stream."""
    import xbmcgui
    from airplay_spike import SAMPLE, serve_file
    picked = xbmcgui.Dialog().select(t('Send what?'), [t('Test picture made on this PC (served on this network)'), t('A video file from this PC (served on this network)'),
                                                    t('Plain .mp4 web link (needs internet on the TV)'), t('Apple sample stream (needs internet on the TV)')])
    if picked < 0:
        return
    if picked == 3:
        run(SAMPLE, t('Apple sample stream'), '', t('Test video'))
        return
    if picked == 2:
        run(PLAIN_MP4, t('Plain mp4 sample'), '', t('Test video'))
        return
    if picked == 0:
        path = make_test_video()
        if not path:
            xbmcgui.Dialog().ok(t('AirPlay test'), t('This PC could not make a test picture. Choose a video file instead.'))
            return
    else:
        path = xbmcgui.Dialog().browse(1, t('Choose a video (an .mp4 with H.264 video and AAC audio works best)'), 'video')
        if not path:
            return
    server, url = serve_file(path)
    try:
        run(url, os.path.splitext(os.path.basename(path))[0], '', t('From this PC'), local=path)
    finally:
        server.shutdown()
