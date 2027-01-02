"""Is the screen answering, which window or dialog is on top, and does a finished peer attempt leave a dialog behind? (owner, build 1087 log 38a03872: after the last peer try
the page stopped answering touches while the service kept running; the log had nothing about the screen.)

step() runs on the service's housekeeping thread every 2 s:
 - asks Kodi for the current window; when that call takes more than SLOW_MS the screen thread was busy or stuck, and a line says for how long and what was on top;
 - writes one line whenever the window, the dialog on top or the set of open dialogs changes (a timeline of what the person could see and touch);
 - safety net: when a peer attempt ended (`KodiIOS.P2PEnded`) and, WAIT seconds later, no video is playing and the progress dialog is still open, it is closed, so an invisible
   dialog cannot swallow every tap. Only that: dialogs of other work are never closed here. Pure apart from the callables it is given."""
import time

SLOW_MS = 300
WAIT = 6.0
GRACE = 60.0
SILENT = 25.0     # seconds a running peer attempt may go without its heartbeat (KodiIOS.P2PBeat) before its progress dialog is closed for the person
DIALOGS = ('progressdialog', 'busydialog', 'busydialognocancel', 'yesnodialog', 'okdialog', 'selectdialog', 'contextmenu', 'textviewer')


class Probe:
    def __init__(self, info, cond, ids, run, home, log, clock=time.monotonic, now=time.time):
        self.info, self.cond, self.ids, self.run, self.home, self.log, self.clock, self.now = info, cond, ids, run, home, log, clock, now
        self.shape = None
        self.closed_for = None

    def _open(self):
        return [name for name in DIALOGS if self.cond('Window.IsActive(%s)' % name)]

    def step(self):
        began = self.clock()
        try:
            window = self.info('System.CurrentWindow')
        except Exception:
            window = '?'
        took = int((self.clock() - began) * 1000)
        try:
            current, dialog = self.ids()
            opened = self._open()
        except Exception:
            current, dialog, opened = -1, -1, []
        shape = (window, current, dialog, tuple(opened))
        if took > SLOW_MS:
            self.log('Kodi iOS ui probe: the screen thread took %d ms to answer (window %s id %s, dialog id %s, open: %s)' % (took, window, current, dialog, ','.join(opened) or 'none'))
        if shape != self.shape:
            self.shape = shape
            self.log('Kodi iOS ui probe: window %s id %s, dialog id %s, open: %s' % (window, current, dialog, ','.join(opened) or 'none'))
        self._leftover(opened)
        return 2

    def _leftover(self, opened):
        try:
            ended = float(self.home.getProperty('KodiIOS.P2PEnded') or 0)
        except ValueError:
            ended = 0.0
        if not ended or self.closed_for == ended:
            return
        age = self.now() - ended
        if age < WAIT or age > GRACE or self.home.getProperty('IOSTorrent.Owner') or self.cond('Player.HasVideo'):
            return
        if 'progressdialog' in opened:
            self.closed_for = ended
            self.run('Dialog.Close(progressdialog,true)')
            self.log('Kodi iOS ui probe: a peer attempt ended %d s ago and its progress dialog was still open: closed it' % int(age))

    def guard(self):
        """For a thread that does not share the housekeeping one (owner iPhone 7 log 18efd33f: the peer driver stopped mid-attempt, the housekeeping thread stopped with it and the progress dialog stayed
        up, swallowing every tap). While `KodiIOS.P2PActive` is set and its heartbeat `KodiIOS.P2PBeat` is older than SILENT seconds, the progress dialog is closed, once per attempt."""
        try:
            active = self.home.getProperty('KodiIOS.P2PActive')
            beat = float(self.home.getProperty('KodiIOS.P2PBeat') or active or 0)
        except ValueError:
            return
        if not active or getattr(self, 'guarded', None) == active:
            return
        silent = self.now() - beat
        if silent >= SILENT and self.cond('Window.IsActive(progressdialog)'):
            self.guarded = active
            self.run('Dialog.Close(progressdialog,true)')
            self.home.setProperty('KodiIOS.P2PActive', '')
            self.log('Kodi iOS ui probe: the peer attempt has been silent for %d s and its progress dialog was still open: closed it' % int(silent))
