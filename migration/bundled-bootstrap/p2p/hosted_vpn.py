"""Windows: a free hosted source refused the VPN and nothing else turned up (board v1.2/popups-08-vpn-off-hosted, Sir 2026-12-26: "Approve it").

Screen 1 says to turn the VPN off; screen 2 is the same with "still seems to be on". P2P must never run without a VPN, so while P2P is on, or its engine is still up,
screen 3 (or screen 4 while a P2P download is going) comes first, and screen 1 is reached only once P2P is really off: the switch off, the engine gone, so nothing of
the race is left either. P2P then stays off until the person turns it on again. Downloads stopped this way are held by p2p_held and go on when P2P is on again.
Python 3.8; `ops` is everything that touches Kodi or the PC."""
import os
import sys
import time

from reimagined_words import t

RETRY = 'vpn_off'      # on the play address of "Try again": nothing found then is the approved No sources found card
OFF_TITLE = 'Turn your VPN off for this'
OFF_BODY = "Free hosted files don't work over a VPN. Turn it off, then try again."
HOME_LINE = 'With it off, the sites Kodi asks can see your home connection.'
P2P_LINE = 'P2P still needs your VPN on.'
STILL_ON = 'Your VPN still seems to be on.'
P2P_TITLE = 'Turn P2P off first'
NEVER_BODY = "Free hosted files don't work over a VPN, and P2P must never run without one."
STOP_TITLE = 'Stop your P2P download first'
GOING = 'A download is still going.'
STOP_WAIT = 20      # seconds for the engine to be gone after the switch
NOT_GOING = ('seeding', 'finished', 'paused')


class Ops(object):
    def __init__(self, log=lambda text: None, sheet=None, phone=False):
        self.log, self.sheet, self.phone = log, sheet, phone      # a phone says it on its quality card (`sheet` when one is open); the PC shows a window of its own
        self.clock, self.sleep = time.monotonic, time.sleep

    def _profile(self):
        import xbmcvfs
        return xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap')

    def p2p_on(self):
        import p2p_switch
        return p2p_switch.on(self._profile())

    def engine_up(self):
        """True while the engine is, or may be, running. It cannot be told: True. engine_hold says OFF only after the engine's own service has returned, so any
        other word of its (up, starting, stopping, failed) counts as still there; with no word at all the engine is asked."""
        try:
            import engine_want
            state = engine_want.state()
            if state:
                return state != engine_want.OFF
            import elementum_engine
            return bool(elementum_engine.running())
        except Exception as error:      # noqa: BLE001
            self.log('vpn card: engine state not read (%s)' % type(error).__name__)
            return True

    def downloads(self):
        """The ids of the P2P downloads that are going right now (streams, paused and finished ones are not)."""
        try:
            import engine_want
            if engine_want.off():
                return []
            import notices
            import p2p_streams
            import p2p_test
            folder = self._profile()
            streams = {h for h in p2p_streams.hashes(folder) if not p2p_streams.theirs(folder, h)}
            out = []
            for row in notices.torrent_list(ttl=0) or ():
                ident, status = str(row.get('id') or '').lower(), str(row.get('status') or '').lower()
                if len(ident) != 40 or ident in streams or ident == p2p_test.TEST_HASH or status in NOT_GOING or row.get('status_code') == 8:
                    continue
                if float(row.get('progress') or 0) >= 100 and status not in ('stalled', 'queued', 'checking', 'finding'):
                    continue
                out.append(ident)
            return out
        except Exception as error:      # noqa: BLE001
            self.log('vpn card: downloads not read (%s)' % type(error).__name__)
            return []

    def keep(self, idents):
        """Write the running downloads down before the engine ends -> True when every one of them is held."""
        import p2p_held
        p2p_held.save_now()
        return set(idents) <= set(p2p_held.load(self._profile()))

    def turn_off(self):
        """The P2P page's own switch: downloads held, all traffic stopped, the engine ended and locked."""
        import xbmc
        folder = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        if folder not in sys.path:
            sys.path.append(folder)
        import p2p_page
        p2p_page.Ops(xbmc, self._profile()).turn(False)

    def busy(self, on):
        import xbmc
        xbmc.executebuiltin('ActivateWindow(busydialognocancel)' if on else 'Dialog.Close(busydialognocancel)')

    def vpn_on(self):
        """True only when this device's network adapters show a VPN. Nothing is asked over the internet."""
        try:
            if self.phone:
                import cache_tune
                import vpn_hint
                return vpn_hint.current(cache_tune.local_address, cache_tune.interfaces)['state'] == 'tunnel'
            import vpn_check
            return vpn_check.assess('', '', vpn_check.adapters(), '')['vpn'] is True
        except Exception as error:      # noqa: BLE001
            self.log('vpn card: adapters not read (%s)' % type(error).__name__)
            return False

    def card(self, title, body, upper, lower, note='', status=''):
        """0 the upper pill, 1 the lower one, -1 Back. Focus starts on the upper pill."""
        if self.phone:      # board mobile-02, screens 4 and 5: the quality card says it
            own = self.sheet is None
            if own:
                import p2p_cards
                self.sheet = p2p_cards.Last().sheet(self.values)
            answer = self.sheet.message(title, '\n'.join(part for part in (status or body, note) if part), [upper, lower])
            if answer != 1 or own:      # leaving, or a card of our own: it goes; Try again keeps the card only when it was the play's
                if own:
                    self.sheet.close()
                    self.sheet = None
            return answer - 1
        import win_dialogs
        return win_dialogs.card(title, body, upper, lower, start=0, look='vpn', note=note, status=status, back=-1)

    def retry(self, values):
        import xbmc
        import p2p_waiting
        xbmc.executebuiltin('PlayMedia(%s)' % p2p_waiting.url(dict(values, **{RETRY: '1'})))


def p2p_off(ops):
    """Turn P2P off -> True only when it is really off."""
    try:
        going = ops.downloads()
        if going and not ops.keep(going):
            ops.log('vpn card: P2P left on, a running download could not be held')
            return False
        ops.busy(True)
        try:
            ops.turn_off()
            end = ops.clock() + STOP_WAIT
            while True:
                if not ops.p2p_on() and not ops.engine_up():
                    return True
                if ops.clock() >= end:
                    ops.log('vpn card: P2P or its engine is still up')
                    return False
                ops.sleep(0.5)
        finally:
            ops.busy(False)
    except Exception as error:      # noqa: BLE001 - not known to be off is not off
        ops.log('vpn card: P2P not turned off (%s)' % type(error).__name__)
        return False


def show(values, ops):
    """values: own_play.params() of the request that found nothing. Runs the screens until the person closes them or presses Try again with the VPN off."""
    phone = getattr(ops, 'phone', False)      # no P2P and no engine there: the one screen is "Turn your VPN off"
    ops.values = values
    screen, status = 'off', ''
    if not phone and (ops.p2p_on() or ops.engine_up()):
        screen = 'stop' if ops.downloads() else 'p2p'
    while True:
        if screen == 'off':
            ops.log('vpn card: turn the VPN off%s' % (' (still on)' if status else ''))
            if ops.card(t(OFF_TITLE), t(OFF_BODY), t('Try again'), t('Close'), note=t(HOME_LINE) if phone else t(HOME_LINE) + '\n' + t(P2P_LINE), status=status) != 0:
                return
            if ops.vpn_on():
                status = t(STILL_ON)
                continue
            ops.retry(values)
            return
        if screen == 'p2p':
            ops.log('vpn card: P2P has to go off first')
            if ops.card(t(P2P_TITLE), t(NEVER_BODY), t('Turn P2P off'), t('Close')) != 0:
                return
        else:
            ops.log('vpn card: a P2P download is going')
            if ops.card(t(STOP_TITLE), t(NEVER_BODY), t('Keep downloading'), t('Stop it and turn P2P off'), status=t(GOING)) != 1:
                return
        if p2p_off(ops):      # a failure leaves the same screen up: the VPN off words are never shown while P2P may be running
            screen = 'off'
