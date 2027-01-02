"""Windows: the VPN drops while P2P is running (board v1.2/settings-14-p2p-mockups.html, screen 7). The engine is bound to the VPN adapter, so nothing leaves on another one;
this pauses it, shuts it, stops a picture that came from it, and says so. Asked by engine_net.run, only while a torrent is at work: looking costs a read of the adapters (PowerShell only when Windows' own answer is not clear) and one
online address check, about every engine_net.EVERY seconds."""
import engine_net
import engine_ready
import engine_reload
import p2p_cards
from reimagined_words import t
import vpn_check as vc

HEADING = 'Your VPN turned off'
BODY = 'P2P has stopped so your home address is not shown. Turn your VPN on, then try again.'
ENGINE = '127.0.0.1:18220'


def from_engine(playing, home):
    """Does the playing picture come from the torrent engine: straight from it, or through p2p_direct's own address?"""
    import p2p_direct
    return ENGINE in str(playing or '') or p2p_direct.is_ours(playing, home)


def dropped(found):
    """True unless vpn_flow.reading()'s answer says the VPN hides this PC. A state nobody can tell counts as no VPN."""
    return found.get('state') != vc.ON


class Guard:
    """poll() -> True when it stopped P2P. read() -> the VPN reading; torrents() -> the engine's rows; stop() pauses the engine and any picture from it; shut() locks it;
    ask() shows the card -> True for Try again; resume() opens the engine again."""
    def __init__(self, read, torrents, locked, stop, shut, ask, resume, log=lambda text: None, pause_one=None, resume_one=None):
        self.read, self.torrents, self.locked = read, torrents, locked
        self.stop, self.shut, self.ask, self.resume, self.log = stop, shut, ask, resume, log
        self.pause_one, self.resume_one, self.held = pause_one, resume_one, []

    def hold(self, rows):
        """Each torrent is paused on its own too. stop() pauses the whole session, and the next stream or download resumes the session: without this, what the VPN drop
        stopped would start again by itself. Torrents the person had paused are left alone, so Try again does not start them."""
        if not self.pause_one:
            return
        self.held = []      # each drop starts over: a torrent held at an earlier one may have been resumed since
        for row in rows:
            ident = row.get('id')
            paused = row.get('code') == 8 if row.get('code') is not None else str(row.get('status') or '').lower() == 'paused'
            if ident and not paused:
                self.pause_one(ident)
                self.held.append(ident)

    def release(self):
        """Try again, with the VPN back: what hold() paused goes on."""
        for ident in self.held:
            self.resume_one(ident)
        self.held = []

    def gone(self):
        try:
            return dropped(self.read())
        except Exception:
            return True

    def poll(self):
        if self.locked():
            return False
        try:
            rows = self.torrents()
        except Exception:
            return False
        if engine_net.idle(rows) or not self.gone():
            return False
        self.stop()
        self.hold(rows)
        self.shut()
        self.log('p2p: the VPN dropped; P2P stopped')
        while self.ask():
            if not self.gone():
                self.resume()
                self.release()
                self.log('p2p: the VPN is back; P2P started again')
                break
        return True


def build(xbmc, xbmcgui, get, put, torrents, log):
    """The guard as the service uses it."""
    import time

    import p2p_engine_rest

    def read():
        import vpn_flow
        return vpn_flow.reading(vpn_flow.profile())

    def stop():
        p2p_engine_rest.rest(log=log)
        try:
            player = xbmc.Player()
            if player.isPlaying() and from_engine(player.getPlayingFile(), xbmcgui.Window(10000)):
                xbmc.executebuiltin('PlayerControl(Stop)')      # not player.stop(): that froze Kodi with a P2P film up (p2p_leave)
        except Exception as error:
            __import__('quiet').note('p2p guard stop', error)

    def ask():
        answer = p2p_cards._show('choice', p2p_cards.card('red', t(HEADING), t(BODY), [t('Try again'), t('Close')]))
        if answer is None:
            xbmcgui.Dialog().ok(t(HEADING), t(BODY))
        return answer == 1

    def resume():
        try:
            before = engine_ready.mark()
        except Exception:      # no log to read: nothing can be proven
            before = {}
        changed = engine_net.open_after_gate(get, put, True)
        xbmcgui.Window(10000).setProperty(engine_net.OPENED, '%.3f' % time.time())
        port = get('listen_port_min') if get('listen_autodetect_port') == 'false' else ''
        missing = engine_reload.opened(before, port, 'disable_dht' in changed, xbmc.Monitor().waitForAbort)
        if missing is None:
            log('p2p: the engine did not answer the reload')
            xbmc.Monitor().waitForAbort(2)
        elif missing:
            log('p2p: the engine log does not show: %s' % ', '.join(missing))
        p2p_engine_rest.wake(log=log, confirmed=lambda: True)      # poll() has just read the VPN as on

    def one(route):
        return lambda ident: p2p_engine_rest.call('%s/%s' % (route, ident))      # no log line: it would carry the hash

    return Guard(read, torrents, lambda: engine_net.locked(get), stop, lambda: engine_reload.shut(get, put, log), ask, resume, log, pause_one=one('pause'), resume_one=one('resume'))
