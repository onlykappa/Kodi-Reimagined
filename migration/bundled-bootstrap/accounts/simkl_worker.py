"""The thread that keeps Simkl in step (Version 1.1, "Simkl alongside Trakt", simkl_sync.py), for the phone's service and the PC's runtime.

While Simkl is signed in: a finished title is marked there, playback is scrobbled (resume points), and every 15 minutes, or when Sync now is pressed, the offline queue is sent and
Simkl's resume points and history are brought into Continue Watching and the Library. Signed out, only the sign-in file is looked at, and signing in or out starts and stops it
without a restart. Trakt's own path is not touched. Compatible with Kodi's embedded Python 3.8."""
import importlib.util
import json
import threading
import time

EVERY = 900
LOOK = 5


def _store(xbmcvfs, xbmcaddon):
    import simkl_sync
    path = xbmcvfs.translatePath(xbmcaddon.Addon('plugin.video.kodi.ios.watch').getAddonInfo('path')) + '/resources/lib/ios_continue.py'
    spec = importlib.util.spec_from_file_location('ios_continue', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return simkl_sync.ContinueStore(module, *module.files(xbmcvfs))


def _titles(row):
    """Name, pictures and length of a title started on another device (asked only for one this device does not know)."""
    import simkl_titles
    return simkl_titles.finder()(row)


def _reload_row(store, clock):
    """A place came from Simkl: every Continue Watching row loads again (ios_continue.STAMP is part of its path)."""
    if getattr(store, 'changed', 0):
        import xbmcgui
        xbmcgui.Window(10000).setProperty('KodiIOS.ContinueStamp', str(int(clock() * 1000)))
        store.changed = 0


def _sayer(log):
    """log, but the same words only once in a row: the worker looks every 5 seconds. An empty Continue Watching row could not be told apart before (Sir's iPhone, 2026-12-31)."""
    last = []

    def say(text):
        if last != [text]:
            last[:] = [text]
            log(text)
    return say


def run(xbmc, xbmcvfs, xbmcaddon, monitor, state_dir, log, notify, failed, first=0, clock=time.time):
    """Until Kodi closes. monitor.waitForAbort is how it waits (and, in Kodi, how the player's news reaches this thread). first: seconds before the first timed sync."""
    import simkl_api
    import simkl_settings
    not_before = clock() + first
    say = _sayer(log)
    while not monitor.waitForAbort(LOOK):
        try:
            if simkl_api.signed_in(state_dir):
                say('Simkl: signed in')
                while_signed_in(xbmc, xbmcvfs, xbmcaddon, monitor, state_dir, log, notify, failed, not_before, clock)
            else:
                say('Simkl: not signed in')
                if simkl_settings.sync_requested(state_dir):
                    simkl_settings.clear_request(state_dir)
        except Exception as error:      # noqa: BLE001 - tried again later, never a worker that stops
            failed(error)
            if monitor.waitForAbort(EVERY):
                return


def while_signed_in(xbmc, xbmcvfs, xbmcaddon, monitor, state_dir, log, notify, failed, not_before, clock):
    """From signing in to signing out (or Kodi closing): the player is followed and the syncs are made."""
    import simkl_api
    import simkl_settings
    import simkl_sync
    cache, gone = {}, threading.Event()

    def store():
        if 'store' not in cache:
            cache['store'] = _store(xbmcvfs, xbmcaddon)
        return cache['store']

    def rpc(method, params):
        answer = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
        if 'error' in answer and '.Get' in method:      # the Library could not be read: tried again at the next sync, not taken for an empty one
            raise RuntimeError('the Library did not answer')
        return answer.get('result') or {}

    def position():
        player = xbmc.Player()
        return (player.getTime(), player.getTotalTime()) if player.isPlayingVideo() else None

    def guarded(work):
        try:
            work()
        except Exception as error:      # noqa: BLE001
            failed(error)

    runtime = simkl_sync.Runtime(state_dir, simkl_api, None, position, lambda work: threading.Thread(target=guarded, args=(work,), daemon=True).start(), log, notify)

    class Watcher(xbmc.Monitor):
        def onNotification(self, sender, method, data):
            if gone.is_set() or not method.startswith('Player.On') or not (runtime.item is not None or simkl_api.signed_in(state_dir)):
                return
            try:
                if runtime.store is None:
                    runtime.store = store()
                runtime.event(method)      # signed_in() is a file check; the network work is spawned
            except Exception as error:      # noqa: BLE001
                failed(error)

    def ticks():
        while not monitor.waitForAbort(LOOK) and not gone.is_set():
            guarded(runtime.tick)

    watcher = Watcher()
    threading.Thread(target=ticks, daemon=True).start()
    retry_at, waits = 0, False
    try:
        while not monitor.waitForAbort(LOOK):
            if not simkl_api.signed_in(state_dir):
                simkl_settings.clear_request(state_dir)
                return
            try:
                asked = simkl_settings.sync_requested(state_dir)
                if not asked and (clock() < retry_at or clock() < not_before or 0 <= clock() - simkl_settings.last_sync(state_dir) < EVERY):
                    continue
                answer = simkl_sync.run_cycle(state_dir, simkl_api, store(), simkl_sync.library_marker(rpc), log, notify, playing=lambda: bool(xbmc.Player().isPlayingVideo()),
                                              details=_titles, everything=asked)
                _reload_row(store(), clock)
                if answer in ('busy', 'changed'):      # changed: somebody else signed in meanwhile, the next turn is theirs
                    continue
                if answer == 'paused' and not waits:      # once, not every 5 seconds
                    log('Simkl: waits, it is not the one in use for Watch history')
                waits = answer == 'paused'
                simkl_settings.clear_request(state_dir)
                if answer not in ('done', 'paused'):      # paused: Trakt is the service in use (watch_history_choice), Simkl waits
                    retry_at = clock() + EVERY
            except Exception as error:      # noqa: BLE001
                retry_at = clock() + EVERY
                failed(error)
    finally:
        gone.set()
        del watcher
