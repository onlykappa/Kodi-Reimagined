"""The phones' continue_guard on Windows (2026-12-30: Continue left its note here too, but nothing read it, so a remembered link that is gone ended in Kodi's "Playback failed" and no film).
A link that puts no picture up is stopped and the title is played the normal way, from the same place. The PC's own differences: only the box that says Playback failed counts, there is no
modal circle (the Play button and the cover show the wait), and a Back (held_back.py) or a Stop (Ended) during the start ends the note, so nothing starts by itself after it."""
import os
import time

FAILED = 16026      # Kodi's "Playback failed"
TAIL = 200000


def forget_start(home):
    """The person ended this start: no second try."""
    for name in ('KodiIOS.ContinueFast', 'KodiIOS.ContinueOpening'):      # continue_guard.MARK, OPENING
        home.clearProperty(name)


class Ended(object):
    """Stop while the link was still opening (laptop, 2026-12-31): the guard took it for a link that did not open, forgot a good one and played the title again. Kodi says "stopped" when
    somebody closed it. It says so too when the file did not open by itself, but then its box Playback failed comes first (21.3, CApplicationPlayerCallback::OnPlayBackError): that one is
    the guard's. It counts only for a start whose opening was seen or heard, so the end of the film before does not end this one.
    Heard: Kodi says "started" for every file it begins to open. Its answer to "is something playing" is renewed only with each picture it draws, and a Stop at once holds the drawing until
    the opening is over: no look saw it (HOME PC, 2026-12-31, 0.95 s), and the title was played again 10 s later."""
    LATE = 0.3      # seconds: Kodi tells about a stop a moment after its player is empty, and its box needs a picture to be seen
    OLD = 3.0       # seconds: a stop this long ago and a player at work: it was the film before

    def __init__(self, xbmc, home, monitor, log, failed=lambda: False):
        self.failed = failed
        self.home, self.monitor, self.log, self.mark, self.stopped = home, monitor, log, '', None      # stopped: when
        self.busy = lambda: bool(xbmc.getCondVisibility('Player.HasMedia'))
        ended = self

        class Ear(xbmc.Player):
            def onPlayBackStarted(self):
                ended.mark, ended.stopped = ended.note(), None

            def onPlayBackStopped(self):
                ended.stopped = time.monotonic()
        self.ear = Ear()      # Kodi calls it only while somebody holds it

    def note(self):
        return self.home.getProperty('KodiIOS.ContinueFast')      # continue_guard.MARK

    def wait(self, seconds):
        """The guard's pause between two looks."""
        closing = self.monitor.waitForAbort(seconds)
        mark = self.note()
        if not mark:
            return closing
        if self.busy():
            if mark != self.mark or self.stopped is not None and time.monotonic() - self.stopped > self.OLD:
                self.mark, self.stopped = mark, None
        elif mark == self.mark:
            closing = self.monitor.waitForAbort(self.LATE) or closing
            if self.stopped is not None and not self.failed() and mark == self.mark and not self.busy() and self.note() == mark:
                self.log('continue guard: stopped while it was being opened; its link is kept')
                forget_start(self.home)
        return closing


def log_tail(path):
    try:
        with open(path, 'rb') as handle:
            handle.seek(max(0, os.path.getsize(path) - TAIL))
            return handle.read().decode('utf-8', 'replace')
    except OSError:
        return ''


def run(xbmc, xbmcgui, xbmcvfs, monitor, store, log):
    """store: ios_continue.py, loaded."""
    import continue_guard
    import link_warm
    import p2p_leave
    home, player = xbmcgui.Window(10000), xbmc.Player()
    log_file = xbmcvfs.translatePath('special://logpath/kodi.log')

    read, write = store.files(xbmcvfs)      # the one door: locked, and swapped in whole

    def playing():
        try:
            return bool(player.isPlayingVideo() and player.getTime() > 0.5)
        except RuntimeError:      # it closed between the two questions
            return False

    def failed():
        return bool(xbmc.getCondVisibility('Window.IsActive(okdialog)')) and xbmc.getInfoLabel('Control.GetLabel(1)') == xbmc.getLocalizedString(FAILED)

    shows = lambda condition: lambda: bool(xbmc.getCondVisibility(condition))
    circle = continue_guard.Circle(home, playing, failed, lambda: True, lambda: None, lambda: None, log)      # it only takes OPENING away again
    continue_guard.watch(home, playing, failed, lambda: p2p_leave.first(xbmc) or player.stop(), lambda: xbmc.executebuiltin('Dialog.Close(okdialog,true)'),
                         lambda url: xbmc.executebuiltin('PlayMedia(%s)' % url), log, Ended(xbmc, home, monitor, log, failed).wait, opened=shows('Player.HasVideo'), circle=circle,
                         probe=continue_guard.Probe(link_warm.link_answers), forget=lambda key: store.forget_choice(read, write, key), has_media=shows('Player.HasMedia'),
                         demuxing=lambda since: continue_guard.demuxer_started(log_tail(log_file), since), resume=lambda key: store.resume_of(read, key),
                         restore=lambda key, held: store.keep_resume(read, write, key, held[0], held[1]))
