"""The question before a torrent starts on Elementum's own engine (owner-approved mockup docs/design/torrent-warning-mockup.html, 2026-11-23).

Almost everything goes through AllDebrid (elementum_cloud.route consumes every selected torrent), so this is a safety net at the one place this app's code hands a request
to the engine itself. It says what would happen, says whether a VPN looks active (a hint from vpn_hint, never a guarantee), and makes Cancel the default."""
import os
import time
import vpn_hint

REMEMBER = 90      # seconds a yes holds: one tap on Download reached this question twice, two seconds apart (owner log 3fcddd6f, iPhone 7)
_approved = {}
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


def message(found, stream=False):
    """(text for the dialog, the button that goes on) for a vpn_hint look."""
    status, tail, yes = STATUS[found['state']]
    if stream:
        return '%s%s\n\n[B]%s[/B]' % (STREAM_HEAD, STREAM_TAIL[found['state']], status), STREAM_YES[found['state']]
    return '%s%s\n\n[B]%s[/B]' % (HEAD, tail, status), yes


def ask(found, dialog, log=lambda text: None, stream=False, clock=None):
    """True when the person chose to go on. `dialog` is xbmcgui.Dialog(): yesno(heading, message, nolabel, yeslabel). Cancel is the first, safe choice."""
    if stream and found.get('state') == 'tunnel':      # owner, 2026-12-06: a stream from peers with a VPN looking active just starts; the question stays for no VPN and for downloads
        log('torrent prompt: not asked; %s' % vpn_hint.line(found))
        return True
    now = (clock or time.monotonic)()
    if now - _approved.get(bool(stream), -1e9) < REMEMBER:
        log('torrent prompt: not asked again; the person said yes %d s ago' % (now - _approved[bool(stream)]))
        return True
    said = _shared(stream)
    if said and 0 <= time.time() - said < REMEMBER:   # owner log e2fe20d4 (iPhone 7): Download, then the same question 0.5 s later from the next script, and the second tap cancelled
        log('torrent prompt: not asked again; the person said yes %d s ago (another script)' % (time.time() - said))
        return True
    text, yes = message(found, stream)
    # On the PC the card runs the real VPN check, so the phone's hint line would only say 'cannot tell' (owner log 2026-12-20: the card said VPN on)
    log('torrent prompt: asked (%s)%s' % ('the PC card checks the VPN' if os.name == 'nt' else vpn_hint.line(found), ' to stream' if stream else ''))
    answer = None
    if os.name == 'nt':      # Windows: the app's own card (peer_window.py, board p2p-dialogs.png), for a stream and for a download; the words are the same ones
        import peer_window
        try:      # the real VPN check (board vpn-home-network.png): cards D, E, F; None when no card could be shown. It also ties the engine to the VPN adapter, so a download is bound too
            import vpn_flow
            answer = vpn_flow.question(vpn_flow.profile(), peer_window.info, stream=bool(stream))
        except Exception as error:
            __import__('quiet').note('vpn check card', error)
            answer = None
        if answer is None:
            answer = peer_window.ask(STREAM_HEADING if stream else HEADING, (STREAM_HEAD if stream else HEAD) + (STREAM_TAIL if stream else {k: v[1] for k, v in STATUS.items()})[found['state']], STATUS[found['state']][0], yes)
    if answer is None:
        answer = bool(dialog.yesno(STREAM_HEADING if stream else HEADING, text, nolabel='Cancel', yeslabel=yes))
    if answer:
        _approved[bool(stream)] = (clock or time.monotonic)()
        _shared(stream, time.time())
    log('torrent prompt: %s' % (('the person chose to %s directly' % ('stream' if stream else 'download')) if answer else 'cancelled; nothing started'))
    return answer
