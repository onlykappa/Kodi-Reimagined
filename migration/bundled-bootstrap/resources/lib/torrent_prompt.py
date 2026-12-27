"""The question before a torrent starts on Elementum's own engine (owner-approved mockup docs/design/torrent-warning-mockup.html, 2026-11-23).

Almost everything goes through AllDebrid (elementum_cloud.route consumes every selected torrent), so this is a safety net at the one place this app's code hands a request
to the engine itself. It says what would happen, says whether a VPN looks active (a hint from vpn_hint, never a guarantee), and makes Cancel the default."""
import os
import time
import vpn_hint
from reimagined_words import t

REMEMBER = 90      # seconds a yes holds: one tap on Download reached this question twice, two seconds apart (owner log 3fcddd6f, iPhone 7)
_approved = {}
SHARED_STATE = 'KodiIOS.TorrentState.'   # the VPN state when that yes was said (a yes holds only while the state still does)
SHARED = 'KodiIOS.TorrentYes.'   # ISSUE-748: each plugin call is its own script with its own module state, so a yes is also kept on the Home window

HEADING = 'Download this torrent directly?'
HEAD = 'Not via AllDebrid. Downloads from other people over BitTorrent; they can see '
# Kodi's question box shows about three lines of body and clips the rest (seen on the desktop rig, 2026-11-26): the text is kept short and the button is one word.
STATUS = {
    'direct': ('No VPN detected', 'your IP address.', 'Download'),
    'unknown': ('Cannot tell if a VPN is on', 'your IP address.', 'Download'),
    'tunnel': ('A VPN looks active (not verified)', "your VPN's address.", 'Download'),
}
DECLINED = ('Not downloaded', 'Nothing was started. Pick another source to use AllDebrid.')
# The same question for a stream from peers (step 18): the wording says Stream, not Download.
STREAM_HEADING = 'Stream this torrent directly?'
STREAM_HEAD = 'This streams from other people over BitTorrent; they can see '
STREAM_TAIL = {'direct': 'your IP address.', 'unknown': 'your IP address.', 'tunnel': "your VPN's address."}   # short: Kodi\'s question box shows about three lines
STREAM_YES = {'direct': 'Stream', 'unknown': 'Stream', 'tunnel': 'Stream'}
STREAM_DECLINED = ('Not streamed', 'Nothing was started. Try again when AllDebrid answers.')


def _shared(stream, value=None):
    """Read (or, with a value, write) the yes on Kodi's Home window property; None when there is no Kodi (tests) or nothing is kept."""
    try:
        import xbmcgui
        window = xbmcgui.Window(10000)
        if value is not None:
            window.setProperty(SHARED + str(bool(stream)), repr(value))
            return value
        return float(window.getProperty(SHARED + str(bool(stream))) or 0) or None
    except Exception:
        return None


def _shared_state(stream, value=None):
    try:
        import xbmcgui
        window = xbmcgui.Window(10000)
        if value is not None:
            window.setProperty(SHARED_STATE + str(bool(stream)), value)
            return value
        return window.getProperty(SHARED_STATE + str(bool(stream))) or ''
    except Exception:
        return ''


def _holds(approved, now):
    """A yes said while the VPN was in state `approved` still holds when the state is the same, or is now a confirmed VPN (never less safe than when it was said)."""
    return approved == now or now in ('tunnel', 'on')


def _state_now(found):
    """The VPN state right now, looked at silently on every ask, so a remembered yes never skips the check: Windows runs the real check (vpn_flow, which also ties the engine to the
    VPN adapter); elsewhere vpn_hint's fresh answer in `found`."""
    return found.get('state') or 'unknown'


def said_yes(clock=None):
    """True when the person said yes to this question (stream or download) in the last REMEMBER seconds, here or in another script. Used by peer_permit."""
    now = (clock or time.monotonic)()
    if any(now - held[0] < REMEMBER for held in _approved.values()):
        return True
    for stream in (True, False):
        said = _shared(stream)
        if said and 0 <= time.time() - said < REMEMBER:
            return True
    return False


def message(found, stream=False):
    """(text for the dialog, the button that goes on) for a vpn_hint look."""
    status, tail, yes = STATUS[found['state']]
    if stream:
        return '%s%s\n\n[B]%s[/B]' % (t(STREAM_HEAD), t(STREAM_TAIL[found['state']]), t(status)), t(STREAM_YES[found['state']])
    return '%s%s\n\n[B]%s[/B]' % (t(HEAD), t(tail), t(status)), t(yes)


def ask_windows(dialog, log=lambda text: None, stream=False, read=None):
    """Windows (board v1.2/settings-14, screens 9 and 11): no question when the VPN is confirmed. Otherwise the VPN card, with no way to go on. Nothing is remembered: every ask
    looks again. `read` replaces the card's own look (torrent_gate: a read-only one). -> True only when the VPN is confirmed."""
    answer, card = None, None
    try:
        import peer_window
        import vpn_flow
        if stream:      # board settings-19, screen 5: a stream's VPN message stands on the quality card
            import p2p_cards
            card = p2p_cards.OnCard(peer_window.info)
        answer = vpn_flow.question(vpn_flow.profile(), card or peer_window.info, stream=bool(stream), **({'read': read} if read else {}))
    except Exception as error:
        __import__('quiet').note('vpn check card', error)
    finally:
        if card is not None:
            card.close()
    try:
        import peer_permit
        peer_permit.forget()
    except Exception:
        pass
    if answer is None:
        dialog.ok(t('Turn on your VPN'), t('Nothing has been sent. The app could not check your VPN.'))
    log('torrent prompt: %s' % ('VPN confirmed' if answer else 'VPN not confirmed; nothing started'))
    return bool(answer)


def ask(found, dialog, log=lambda text: None, stream=False, clock=None):
    """True when the person chose to go on. `dialog` is xbmcgui.Dialog(): yesno(heading, message, nolabel, yeslabel). Cancel is the first, safe choice."""
    if os.name == 'nt':
        return ask_windows(dialog, log, stream)
    if stream and found.get('state') == 'tunnel':      # owner, 2026-12-06: a stream from peers with a VPN looking active just starts; the question stays for no VPN and for downloads
        log('torrent prompt: not asked; %s' % vpn_hint.line(found))
        return True
    now = (clock or time.monotonic)()
    current = _state_now(found)      # every time, also inside REMEMBER: the memory may skip the question, never the check
    held = _approved.get(bool(stream))
    if held and now - held[0] < REMEMBER:
        if _holds(held[1], current):
            log('torrent prompt: not asked again; the person said yes %d s ago and the VPN check is the same (%s)' % (now - held[0], current))
            return True
        log('torrent prompt: the VPN check changed since the yes %d s ago (%s, now %s); asking again' % (now - held[0], held[1], current))
    else:
        said = _shared(stream)
        if said and 0 <= time.time() - said < REMEMBER:   # owner log e2fe20d4 (iPhone 7): Download, then the same question 0.5 s later from the next script, and the second tap cancelled
            if _holds(_shared_state(stream), current):
                log('torrent prompt: not asked again; the person said yes %d s ago (another script) and the VPN check is the same (%s)' % (time.time() - said, current))
                return True
            log('torrent prompt: the VPN check changed since the yes (another script) (now %s); asking again' % current)
    text, yes = message(found, stream)
    # On the PC the card runs the real VPN check, so the phone's hint line would only say 'cannot tell' (owner log 2026-12-20: the card said VPN on)
    log('torrent prompt: asked (%s)%s' % (vpn_hint.line(found), ' to stream' if stream else ''))
    answer = bool(dialog.yesno(t(STREAM_HEADING if stream else HEADING), text, nolabel=t('Cancel'), yeslabel=yes))
    if answer:
        _approved[bool(stream)] = ((clock or time.monotonic)(), current)
        _shared(stream, time.time())
        _shared_state(stream, current)
        try:
            import peer_permit
            peer_permit.forget()      # the next look is a new one: what the person was just asked about is what is checked
        except Exception:
            pass
    log('torrent prompt: %s' % (('the person chose to %s directly' % ('stream' if stream else 'download')) if answer else 'cancelled; nothing started'))
    return answer
