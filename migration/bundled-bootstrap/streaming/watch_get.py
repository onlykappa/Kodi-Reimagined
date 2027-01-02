"""How would you like to get it? (owner-approved board 1 of docs/design/watch-and-live-now-redesign-mockups.html, 2026-12-08).

One page for Stream and Download in the quality picker's own layout: the title's poster, name and year in the same places, and a card holding Stream (the one primary
action), Download and Cancel. The foot line says whether the sources are still being found ("Finding sources..." with a spinner, then "12 sources ready" with a tick), so
by the time Stream is pressed the picker usually opens at once. The card then swaps for the quality picker's (IOSStreamQuality.xml, same page), and nothing else moves.

spec = {'title', 'sub' (year, or 'S01 · E01'), 'poster', 'labels': ['Download', 'Stream', ...] (the rows the watch add-on offers), 'status': callable -> (count or None)}
choose(spec) -> the index in spec['labels'] of the label tapped, or -1 for Cancel / Back. A label that is neither Stream nor Download makes the page unsuitable (None from
`usable`): the watch add-on keeps its older sheet for those.
"""
import os
import threading
import time
from reimagined_words import t

WINDOW = 'IOSWatchGet.xml'
STREAM, DOWNLOAD, CANCEL, OUTSIDE = 9821, 9822, 9811, 9812
BACK_KEYS = (9, 10, 92, 216, 247, 257, 275, 61467, 61448)
HEAD = 'How would you like to get it?'
HINT = 'Stream it now, or keep it to watch any time'
FINDING = 'Finding sources…'
EVERY = 0.5      # seconds between looks at the search


def usable(labels):
    """True when every offered row is Stream or Download (a downloaded copy, a local file or a not-available row needs the older sheet)."""
    names = [str(label).split(' — ')[0] for label in labels]
    return bool(names) and all(name in ('Stream', 'Download') for name in names) and 'Stream' in names


def foot(count):
    """(text, state): "Finding sources..." while nothing is known, "12 sources ready" / "1 source ready" once the search has results."""
    if count:
        return t('%d source ready' if count == 1 else '%d sources ready') % count, 'ready'
    return t(FINDING), 'busy'


def glow_of(poster, warm=None):
    """The poster's colour glow file when it is known (poster_glow); else '' and it is worked out in the background (the page sets it when ready)."""
    try:
        import poster_glow
        return poster_glow.cached_path(str(poster or ''))
    except Exception:
        return ''


def props(spec, count=None):
    text, state = foot(count)
    return {'title': str(spec.get('title') or ''), 'sub': str(spec.get('sub') or ''), 'poster': str(spec.get('poster') or ''), 'head': t(HEAD), 'hint': t(HINT),
            'foot': text, 'foot_state': state, 'glow': glow_of(spec.get('poster'))}


def result(control, labels):
    """The index of the tapped row in `labels`, or -1 (Cancel, outside the card, anything else)."""
    names = [str(label).split(' — ')[0] for label in labels]
    want = {STREAM: 'Stream', DOWNLOAD: 'Download'}.get(control)
    return names.index(want) if want in names else -1


def keep_page(spec, window):
    """Stream or Download was pressed: leave the page's picture, title and year where the loading dialog can draw them (pages.busy_dialog), so the hand-over to the quality card shows
    no other page. The flag goes last; busy_hold.release takes all of it away."""
    for key, value in (('Title', spec.get('title')), ('Sub', spec.get('sub')), ('Poster', spec.get('poster'))):
        window.setProperty('KodiIOS.WatchHold.' + key, str(value or ''))
    window.setProperty('KodiIOS.WatchHold.Glow', glow_of(spec.get('poster')))
    window.setProperty('KodiIOS.SheetHolds', '')      # a new Stream press starts with no quality sheet holding the screen yet
    window.setProperty('KodiIOS.WatchHold', '1')


HAND_OVER_SECONDS = 1.5
VISIBLE = 'Window.IsVisible(busydialognocancel) | Window.IsVisible(busydialog)'


# Windows (owner clip 2026-12-21): 0.12 s after the loading dialog reported visible it had not drawn yet, so the episode page showed for about 0.25 s between the card and its
# held copy ("the card shows twice"). The PC waits longer before the page goes; the phone keeps its value.
SETTLE = 0.4 if os.name == 'nt' else 0.12


def hand_over(spec, window, visible, activate, sleep, clock=time.time, seconds=HAND_OVER_SECONDS, settle=SETTLE):
    """Stream was pressed: raise the loading dialog (it draws this very page, held) while this page is still on screen, and only then let this page go. Before, this page closed first and
    the next window needed ~0.3 s to appear, so the show page showed through (owner, build 1098). Returns True when the loading dialog came up in time."""
    keep_page(spec, window)
    window.setProperty('KodiIOS.BusyHold', str(clock() - 60))      # busy_hold.KEY, set back like ios_watch_dialog does
    if not visible(VISIBLE):
        activate('ActivateWindow(busydialognocancel)')
    end = clock() + seconds
    while clock() < end:
        if visible(VISIBLE):
            sleep(settle)      # one more moment for its first frame
            return True
        sleep(0.03)
    return False


def choose(spec, xbmcgui=None, path=None, every=EVERY):
    if xbmcgui is None:
        import xbmcgui
    try:
        xbmcgui.Window(10000).clearProperty('KodiIOS.WatchHold')
    except Exception:
        pass
    labels = list(spec.get('labels') or [])
    status = spec.get('status')
    start = props(spec, status() if status else None)

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.answer, self.stop = -1, threading.Event()
            for key, value in start.items():
                self.setProperty(key, value)
            try:      # this card is up: a loading sign under it goes (episode_open, Windows)
                if spec.get('shown'):
                    spec['shown']()
            except Exception:
                pass
            try:
                import poster_glow
                poster_glow.warm(str(spec.get('poster') or ''), lambda path: self.setProperty('glow', path))
            except Exception:
                pass
            if status:
                threading.Thread(target=self.watch, daemon=True).start()

        def watch(self):
            last = None
            while not self.stop.wait(every):
                try:
                    now = foot(status())
                except Exception:
                    continue
                if now != last:
                    last = now
                    self.setProperty('foot', now[0])
                    self.setProperty('foot_state', now[1])

        def onClick(self, control):
            if getattr(self, 'handing', False):
                return      # a second tap while the loading dialog is being raised
            if control in (STREAM, DOWNLOAD):
                self.answer = result(control, labels)
                self.setProperty('instant', '1')      # no fade-out: the loading dialog draws the same page at once
            if control == STREAM and self.answer >= 0:
                self.handing = True
                threading.Thread(target=self.hand_over, daemon=True).start()
                return
            self.close()

        def hand_over(self):
            try:
                import xbmc
                hand_over(spec, xbmcgui.Window(10000), xbmc.getCondVisibility, xbmc.executebuiltin, time.sleep)
            except Exception:
                pass
            self.close()

        def onAction(self, action):
            if action.getId() in BACK_KEYS:
                self.answer = -1
                self.close()

    home = path or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    try:
        page = Page(WINDOW, home, 'Default', '1080i')
    except RuntimeError:     # written while Kodi was running: its directory cache may not list it yet (as sports_live does)
        import xbmcvfs
        xbmcvfs.listdir(os.path.join(xbmcvfs.translatePath('special://skin/'), 'portrait') + '/')
        page = Page(WINDOW, home, 'Default', '1080i')
    try:
        page.doModal()
        answer = getattr(page, 'answer', -1)
        if answer >= 0:
            try:
                keep_page(spec, xbmcgui.Window(10000))
            except Exception:
                pass
        return answer
    finally:
        if hasattr(page, 'stop'):
            page.stop.set()
        del page


def load():
    """This module from another add-on (None when the bootstrap add-on or the page is not there)."""
    try:
        import importlib.util
        import xbmcaddon
        here = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
        source = os.path.join(here, 'resources', 'lib', 'watch_get.py')
        if not os.path.isfile(source):
            return None
        spec = importlib.util.spec_from_file_location('kodi_ios_watch_get', source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.HOME = here
        return module
    except Exception:
        return None
