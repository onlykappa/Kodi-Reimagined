"""Auto-play of the next episode, the Up Next card and the Still watching card on Windows; and the watch for a stream that stops half way.

The rules and the cards are the shared ones (binge.py, up_next.py, next_episode.py). The phone starts them from the shared background service, which the Windows build
switches off, so on a PC nothing happened when an episode ended although Settings shows the switch (found 2026-12-30). This starts that part of it and nothing else.
"""
import json
import sys
import threading
from pathlib import Path


def start(xbmc, xbmcgui, root, log):
    shared = Path(root) / 'addons/service.kodi.ios.bootstrap'
    for folder in (shared / 'resources/lib', shared):      # next_episode.py sits beside the add-on's own service.py: appended, so ours keeps its name
        if str(folder) not in sys.path:
            sys.path.append(str(folder))
    thread = threading.Thread(target=run, args=(xbmc, xbmcgui, log), name='kodi-windows-next-episode', daemon=True)
    thread.start()
    threading.Thread(target=watch_stream, args=(xbmc, xbmcgui, log), name='kodi-windows-lost-stream', daemon=True).start()
    try:
        import stuck_close
        stuck_close.start(xbmc, xbmc.Monitor(), lambda text: log('Kodi Windows ' + text))
    except Exception as error:      # noqa: BLE001  the next episode does not depend on it
        log('Kodi Windows stuck close: not started (%s)' % type(error).__name__)
    try:      # in this Python too: stuck_close asks it which server a film really comes from
        import film_index
        threading.Thread(target=film_index.run, args=(xbmc.Monitor(), xbmcgui.Window(10000), lambda text: log('Kodi Windows ' + text)), name='kodi-windows-film-index', daemon=True).start()
    except Exception as error:      # noqa: BLE001
        log('Kodi Windows film index: not started (%s)' % type(error).__name__)
    return thread


def watch_stream(xbmc, xbmcgui, log):
    """stream_recovery.py, as the phones run it from their own service. Its own thread: its card waits for the person."""
    import stream_recovery
    try:
        from reimagined_words import t
    except Exception:
        t = lambda text: text
    watch = stream_recovery.kodi_watch(xbmc, xbmcgui, log, t)
    while not watch.waitForAbort(watch.pace()):
        watch.tick()


def skip_intro_button(xbmc, xbmcgui, rpc, log):
    """skip_intro.py; no button while the film plays on a TV (the Playing on TV page writes its beat every second)."""
    import time

    import skip_intro
    import xbmcvfs
    home = xbmcgui.Window(10000)

    def on_tv():
        try:
            return time.time() - float(home.getProperty('kw.tv.beat') or 0) < 5
        except ValueError:
            return False
    return skip_intro.in_kodi(xbmc, xbmcgui, xbmcvfs, rpc, lambda text: log('Kodi Windows ' + text), on_tv)


def run(xbmc, xbmcgui, log):
    import binge
    import next_ahead
    import next_episode
    import up_next

    def rpc(method, params):
        return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))

    def play_next(item):
        threading.Thread(target=next_episode.play_after, args=(item,), daemon=True).start()

    cards = up_next.Cards(xbmcgui, xbmc)

    def still_watching(item):
        def ask():
            try:
                if cards.ask_still(item):
                    play_next(item)
            except Exception as error:
                log('Kodi Windows next episode: the Still watching card failed (%s)' % type(error).__name__)
        threading.Thread(target=ask, daemon=True).start()

    import stream_recovery
    binger = binge.Binge(rpc, xbmc.getCondVisibility, play_next, log, pause=still_watching, card=cards,
                         early=lambda: stream_recovery.ended_early(xbmcgui.Window(10000)), ahead=lambda item, total: next_ahead.start(item, total, log))

    try:
        intro = skip_intro_button(xbmc, xbmcgui, rpc, log)
    except Exception as error:
        intro = None
        log('Kodi Windows skip intro: not started (%s)' % type(error).__name__)

    class Watch(xbmc.Monitor):
        def onNotification(self, sender, method, data):
            if method == 'Player.OnAVStart':
                binger.started(data)
            elif method == 'Player.OnStop':
                binger.stopped(data)

    watch = Watch()      # made in this thread: Kodi calls a listener only in the thread that made it, while that thread waits
    while not watch.waitForAbort(1):
        try:
            binger.tick(xbmc.getCondVisibility('Window.IsActive(videoosd)'))
        except Exception as error:
            log('Kodi Windows next episode: the card was not drawn (%s)' % type(error).__name__)
        if intro:
            intro.tick()
