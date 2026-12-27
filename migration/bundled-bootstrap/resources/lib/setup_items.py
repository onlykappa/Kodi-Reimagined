"""Setup items on the Settings page (owner-approved mockup docs/design/setup-items-in-settings-mockups.html, 2026-11-29).

A card under "Master user" lists what the phone still needs: AllDebrid and Google Drive are REQUIRED (red) to stream and keep
downloads, Watch history (Trakt or Simkl) and Notifications are OPTIONAL (grey), and a service that was signed in and needs the person again shows
yellow ("SIGN IN NEEDED"). A finished item turns green with DONE for DONE_SECONDS, then the card drops it, and the rest of
Settings moves up. With nothing to do there is no card. Plain Python: the services' states are passed in, the clock is passed in.
"""
import os
from reimagined_words import t

DONE_SECONDS = 5
MAX_ROWS = 4
WINDOWS_ROWS = 6     # the PC lists every step of its Set up Kodi sheet (owner 2026-12-20: "in case someone installs and skips everything like the VPN and subtitles")
TODO, DONE, ATTENTION, SUBSCRIBE, UNKNOWN = 'todo', 'done', 'attention', 'subscribe', 'unknown'

OPEN = 'RunScript(service.kodi.ios.bootstrap,setup_open,%d)'
WATCH_HISTORY = 'RunScript(service.kodi.ios.bootstrap,watch_history_page)'
# key, name, what it is for, required?, glyph (icons/), tint, what tapping it opens
# Owner-approved 2026-12-06 (docs/design/streaming-first-run-open-mockups.html, screen 2): Google Drive first, "Streaming" (AllDebrid or TorBox) with a play tile, the two logos as full-colour tiles
# (brand_*.png, made by brand_icons.py), one short grey line each.
ITEMS = [
    ('drive', 'Google Drive', 'Your media library', False, 'brand_drive.png', 'FFFFFFFF', 'RunPlugin(plugin://plugin.googledrive/?action=_add_account&content_type=video)'),
    ('alldebrid', 'Debrid services', 'AllDebrid, TorBox, Real-Debrid, Premiumize', False, 'special://skin/extras/portrait/play.png', 'FFFF9F0A', 'RunScript(service.kodi.ios.bootstrap,debrid_choose_page)'),
    # Version 1.1 (board docs/design/simkl-mockups.html, screen 4): the Trakt step became Watch history. The key stays 'trakt' (saved state and snoozes use it); Choose opens the menu of both services.
    ('trakt', 'Watch history', 'Trakt or Simkl, or both', False, 'circle-check.png', 'FFFF453A', WATCH_HISTORY),
    ('notify', 'Notifications', 'Episodes and games', False, 'bell.png', 'FF30B0C7', 'RunScript(service.kodi.ios.bootstrap,notify_test)'),
]
# The PC: the same six steps, in the same order, as its Set up Kodi sheet (onboarding_page.KEYS_WINDOWS); Home network opens the same learn card.
WINDOWS_EXTRA = {
    'home': ('home', 'Home network', 'Lets the app confirm your VPN', False, 'house.png', 'FF0A84FF', 'RunScript(service.kodi.ios.bootstrap,setup_home)'),
    'subtitles': ('subtitles', 'Subtitles', 'Work without a key', False, 'closed-captioning.png', 'FF5E5CE6', 'RunScript(service.kodi.windows.bootstrap,subtitlekey)'),
}
WINDOWS_ORDER = ('drive', 'alldebrid', 'home', 'trakt', 'subtitles', 'notify')


def on_windows(windows=None):
    return os.name == 'nt' if windows is None else bool(windows)


def items(windows=None):
    """The rows this device lists: the phone's four, or the PC's six."""
    if not on_windows(windows):
        return ITEMS
    by_key = dict((item[0], item) for item in ITEMS)
    by_key.update(WINDOWS_EXTRA)
    return [by_key[key] for key in WINDOWS_ORDER]


def max_rows(windows=None):
    return WINDOWS_ROWS if on_windows(windows) else MAX_ROWS


ATTENTION_SUB = 'Google needs your sign-in'
ATTENTION_TEXT = {'alldebrid': 'Your streaming service refused the sign-in'}   # per item; others use ATTENTION_SUB
ATTENTION_ACTION = {'alldebrid': 'RunScript(service.kodi.ios.bootstrap,debrid_signin_page,again)'}
SUBSCRIBE_SUB = 'Signed in, but needs a subscription'
SUBSCRIBE_ACTION = 'RunScript(service.kodi.ios.bootstrap,debrid_signin_page,subscribe)'
DONE_SUB = 'Signed in. You are all set'


class Tracker:
    """Remembers when each item was seen finishing, so DONE shows for DONE_SECONDS. update() returns the card as window properties."""

    def __init__(self, seconds=DONE_SECONDS, windows=None):
        self.seconds = seconds
        self.items, self.rows = items(windows), max_rows(windows)
        self.last = {}        # key -> the state seen last time
        self.finished = {}    # key -> clock time it turned done after having been todo or attention

    def update(self, states, now, snoozed=()):
        rows = []
        for key, name, sub, required, glyph, tint, action in self.items:
            state = states.get(key, UNKNOWN)
            if state == UNKNOWN:
                continue
            before = self.last.get(key)
            self.last[key] = state
            if state == DONE:
                if before in (TODO, ATTENTION, SUBSCRIBE):
                    self.finished[key] = now
                at = self.finished.get(key)
                if at is None or now - at >= self.seconds:
                    self.finished.pop(key, None)
                    continue
                rows.append({'key': key, 'name': t(name), 'sub': t(DONE_SUB), 'tag': t('DONE ✓'), 'kind': 'green', 'icon': glyph, 'tint': tint, 'action': ''})
                continue
            self.finished.pop(key, None)
            if state == SUBSCRIBE:
                rows.append({'key': key, 'name': t(name), 'sub': t(SUBSCRIBE_SUB), 'tag': t('SUBSCRIBE'), 'kind': 'yellow', 'icon': glyph, 'tint': tint, 'action': SUBSCRIBE_ACTION})
            elif state == ATTENTION:
                rows.append({'key': key, 'name': t(name), 'sub': t(ATTENTION_TEXT.get(key, ATTENTION_SUB)), 'tag': t('SIGN IN NEEDED'), 'kind': 'yellow', 'icon': glyph, 'tint': tint,
                             'action': ATTENTION_ACTION.get(key, action)})
            elif required:
                rows.append({'key': key, 'name': t(name), 'sub': t(sub), 'tag': t('REQUIRED'), 'kind': 'red', 'icon': glyph, 'tint': tint, 'action': action})
            elif key not in snoozed:
                rows.append({'key': key, 'name': t(name), 'sub': t(sub), 'tag': t('OPTIONAL'), 'kind': 'grey', 'icon': glyph, 'tint': tint, 'action': action})
        return properties(rows[:self.rows], self.rows)

    def waiting(self):
        """True while a DONE row is on screen, so the caller keeps ticking every second."""
        return bool(self.finished)


def variant(count, note):
    """'3' or '3n': which card the Settings page shows (settings_page.setup_card draws one per count, with or without the DONE note); '' for no card."""
    return '%d%s' % (count, 'n' if note else '') if count else ''


def properties(rows, slots=MAX_ROWS):
    """Window properties (Home) for settings_page.setup_card: KodiIOS.Setup.* ."""
    kinds = [r['kind'] for r in rows]
    open_items = [r for r in rows if r['kind'] in ('red', 'yellow')]
    if not rows:
        head, left, kind = '', '', ''
    elif all(k == 'green' for k in kinds):
        head, left, kind = t('All done'), t('hiding in %ds') % DONE_SECONDS, 'green'
    elif 'yellow' in kinds and 'red' not in kinds:
        head, left, kind = t('Sign in needed'), str(sum(1 for k in kinds if k == 'yellow')), 'yellow'
    else:
        todo = sum(1 for k in kinds if k != 'green')
        head, left, kind = t('Finish setting up'), t('%d left') % todo, 'red' if 'red' in kinds or 'yellow' in kinds else 'grey'
    props = {'KodiIOS.SetupCount': str(len(rows)), 'KodiIOS.SetupHead': head, 'KodiIOS.SetupLeft': left, 'KodiIOS.SetupKind': kind,
             'KodiIOS.SetupNote': 'true' if 'green' in kinds else '',
             'KodiIOS.SetupV': variant(len(rows), 'green' in kinds),
             'KodiIOS.SetupDot': 'true' if open_items else ''}
    for n in range(1, slots + 1):
        row = rows[n - 1] if n <= len(rows) else {}
        for field in ('key', 'name', 'sub', 'tag', 'kind', 'icon', 'tint', 'action'):
            props['KodiIOS.Setup.%d.%s' % (n, field)] = row.get(field, '')
    return props


def states_from(alldebrid_signed, drive, trakt_signed, notify_status, installed_trakt=True, alldebrid_refused=False, alldebrid_unpaid=False, simkl_signed=False, simkl_ready=False):
    """{key: state} from what the service gathered. drive is 'signed', 'refused' or 'none'; notify_status is native_notify's number or None.
    The Watch history step (key 'trakt') is done when Trakt or Simkl is signed in; it is never required."""
    import native_notify
    states = {'alldebrid': (ATTENTION if alldebrid_refused else SUBSCRIBE if alldebrid_unpaid else DONE) if alldebrid_signed else TODO,
              'drive': {'signed': DONE, 'refused': ATTENTION}.get(drive, TODO)}
    states['trakt'] = DONE if (trakt_signed or simkl_signed) else (TODO if (installed_trakt or simkl_ready) else UNKNOWN)
    if notify_status is None:
        states['notify'] = UNKNOWN
    else:
        states['notify'] = TODO if notify_status == native_notify.NOT_ASKED else DONE
    return states
