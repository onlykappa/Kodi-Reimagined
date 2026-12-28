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

    def read(location):
        source = xbmcvfs.File(location)
        try:
            return source.read()
        finally:
            source.close()

    def write(location, text):
        target = xbmcvfs.File(location, 'w')
        try:
            target.write(text)
        finally:
            target.close()
    return simkl_sync.ContinueStore(module, read, write)


def run(xbmc, xbmcvfs, xbmcaddon, monitor, state_dir, log, notify, failed, first=0, clock=time.time):
    """Until Kodi closes. monitor.waitForAbort is how it waits (and, in Kodi, how the player's news reaches this thread). first: seconds before the first timed sync."""
    import simkl_api
    import simkl_settings
    not_before = clock() + first
    while not monitor.waitForAbort(LOOK):
        try:
            if simkl_api.signed_in(state_dir):
                while_signed_in(xbmc, xbmcvfs, xbmcaddon, monitor, state_dir, log, notify, failed, not_before, clock)
            elif simkl_settings.sync_requested(state_dir):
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
        return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result') or {}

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
    retry_at = 0
    try:
        while not monitor.waitForAbort(LOOK):
            if not simkl_api.signed_in(state_dir):
                simkl_settings.clear_request(state_dir)
                return
            try:
                asked = simkl_settings.sync_requested(state_dir)
                if not asked and (clock() < retry_at or clock() < not_before or clock() - simkl_settings.last_sync(state_dir) < EVERY):
                    continue
                answer = simkl_sync.run_cycle(state_dir, simkl_api, store(), simkl_sync.library_marker(rpc), log, notify, playing=lambda: bool(xbmc.Player().isPlayingVideo()))
                if answer == 'busy':
                    continue
                simkl_settings.clear_request(state_dir)
                if answer not in ('done', 'paused'):      # paused: Trakt is the service in use (watch_history_choice), Simkl waits
                    retry_at = clock() + EVERY
            except Exception as error:      # noqa: BLE001
                retry_at = clock() + EVERY
                failed(error)
    finally:
        gone.set()
        del watcher
