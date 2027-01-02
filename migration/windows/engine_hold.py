"""Windows: Elementum's engine is not started until something needs it, and ends when P2P is switched off (Sir, 2026-12-26).

Kodi starts an add-on's service by running its service.py. windows_payload.patch_engine_hold puts one call into Elementum's own copy of that file (and a few small ones where it
talks to the engine), so the service waits HERE, before Elementum itself is even imported, until engine_want.wanted(). Kodi still sees a normal, switched-on add-on: nothing is
enabled or disabled, so Home keeps its rows and no setting is written. Our copy of Elementum sits in the app's own folder and is never replaced online (windows_kept.py), so the
waiting stays through add-on updates, and an app update brings it to an existing install.

Starting is not permission: the engine always starts locked (engine_net.lock, checked) and only the gate opens it. If this file cannot do its part, the engine stays off.
Runs in Elementum's service (wait_first, run), in its plugin calls (plugin_may_run) and in the Elementum repository's service (wait_repo)."""
import threading
import time

import engine_want

LOCKED = 'KodiIOS.EngineLocked'      # set by our own service once it has cleared an old engine away and locked the settings
LOCK_WAIT = 30                       # seconds to wait for that; then it is locked here
TICK = 0.5
SETTLE = 0.7                         # seconds without another change before a changed setting is loaded
SLOW = 60                            # an engine that does not answer this long after its start is called broken, not "getting ready"
PLAYING = ('127.0.0.1:18220', 'localhost:18220')
SEARCH = ('providers_source', '2')      # "Search torrents with: Provider add-ons". Elementum's own search (0.1.122: the default) knows nothing of our title check and search card
REPO_LIST = 'String.StartsWith(Container.FolderPath,addons://repos/)'      # Kodi's list of repositories asks each of them

_stopping = threading.Event()


def _log(text, level=None):
    import xbmc
    xbmc.log('Kodi Windows Elementum: ' + text, xbmc.LOGINFO if level is None else level)


def _home():
    import xbmcgui
    return xbmcgui.Window(10000)


def stopping():
    """Asked by daemon.py: the engine was ended on purpose, so it is not started again and nothing is said."""
    return _stopping.is_set()


def off():
    """Asked by monitor.py before it talks to the engine."""
    return engine_want.off()


def gone():
    """Asked by daemon.py before it sends the request to end: an engine that is being stopped is still there and has to get it."""
    return engine_want.state() == engine_want.OFF


class Wanted:
    """engine_want.wanted(), and every few seconds while P2P is on p2p_switch.state(): a debrid service that came into use switches P2P off there."""
    def __init__(self, every=5.0, clock=time.monotonic):
        self.every, self.clock, self.at = every, clock, None

    def __call__(self):
        import p2p_switch
        if p2p_switch.on() and (self.at is None or self.clock() - self.at >= self.every):
            self.at = self.clock()
            p2p_switch.state()
        return engine_want.wanted()


def _wait(monitor, wanted):
    """-> True once wanted, False when Kodi closes."""
    while not monitor.abortRequested():
        if wanted():
            return True
        if monitor.waitForAbort(TICK):
            return False
    return False


def wait_first(monitor=None, wanted=None, home=None):
    """Elementum's service.py, before anything of Elementum is loaded."""
    wanted = wanted or Wanted()
    if monitor is None:
        import xbmc
        monitor = xbmc.Monitor()
    home = home or _home()
    if not wanted():
        home.setProperty(engine_want.STATE, engine_want.OFF)
        _log('the engine stays off until P2P is on')
    if _wait(monitor, wanted):
        home.setProperty(engine_want.STATE, engine_want.STARTING)
        return True
    home.clearProperty(engine_want.STATE)
    return False


def wait_repo(monitor=None, wanted=engine_want.wanted, listed=None):
    """The Elementum repository's own small web server: only its own updates use it, and those never apply here (our copies are kept). It comes up with the engine, or when
    Kodi's list of repositories is on screen, so that opening it there works as before."""
    import xbmc
    listed = listed or (lambda: xbmc.getCondVisibility(REPO_LIST))
    return _wait(monitor or xbmc.Monitor(), lambda: wanted() or listed())


def lock_settings():
    """-> True when the engine's settings are locked now (read back)."""
    import engine_net
    import engine_reload
    import xbmcaddon
    addon = xbmcaddon.Addon('plugin.video.elementum')
    engine_net.lock(addon.getSetting, addon.setSetting)
    if addon.getSetting(SEARCH[0]) != SEARCH[1]:
        addon.setSetting(*SEARCH)
    if not engine_net.locked(addon.getSetting):
        return False
    engine_reload.note()      # the engine that starts now reads these itself
    return True


_refused = threading.Event()


def _peer_folder():
    """peer_folder.py of the PC's own add-on, by its path: that folder has files named like Elementum's own."""
    import importlib.util
    import os
    import xbmcaddon
    path = os.path.join(xbmcaddon.Addon('service.kodi.windows.bootstrap').getAddonInfo('path'), 'peer_folder.py')
    spec = importlib.util.spec_from_file_location('kodi_windows_peer_folder', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def save_folder(addon=None, peer=None, log=_log):
    """With P2P on: Elementum gets a folder to save downloads in, if it has none (peer_folder.py). Every way P2P is turned on comes past here, because the engine then starts. No folder
    (Windows refuses it, or its drive is not there): P2P goes on, a stream needs no saved file, and the log says it once. -> False while P2P is off (a debrid search can have the engine up): asked again later."""
    import p2p_switch
    if not p2p_switch.on():
        return False
    try:
        if addon is None:
            import xbmcaddon
            addon = xbmcaddon.Addon('plugin.video.elementum')
        folder, why = (peer or _peer_folder()).apply(addon.getSetting, addon.setSetting)
        if folder:
            import download_route
            log('downloads from peers are saved to ' + download_route.short_path(folder))
    except Exception as error:
        why = type(error).__name__
    if why and not _refused.is_set():
        _refused.set()
        log('no folder for downloads from peers (%s): P2P goes on without it' % why)
    return True


def shut_running():
    import engine_reload
    import xbmcaddon
    addon = xbmcaddon.Addon('plugin.video.elementum')
    engine_reload.shut(addon.getSetting, addon.setSetting, _log)


def settings_changed(sleep=time.sleep, clock=time.monotonic, still=SETTLE, limit=5.0):
    """In place of Elementum's own answer to a changed setting. It waits until the settings have been the same for a moment (one change of ours is several writes, and each one calls
    this), then reloads the engine only when it does not have them already: what engine_reload.apply() has just given it is not loaded a second time, which would bind the
    engine's sockets anew under a running film. -> True when that is seen to; False: Elementum does it its own way."""
    import engine_reload
    last, since, until = engine_reload.signature(), clock(), clock() + limit
    if not last:
        return False
    while clock() - since < still and clock() < until:
        sleep(0.1)
        now = engine_reload.signature()
        if now != last:
            last, since = now, clock()
    while engine_reload.busy():      # it is being told right now
        sleep(0.1)
    if engine_reload.has():
        return True
    _log('the settings changed: the engine reloads them')
    if not engine_reload.apply():
        return False
    try:
        import urllib.request
        urllib.request.urlopen(engine_reload.URL.replace('/reload', '/cmd/clear_page_cache'), timeout=1).close()      # as Elementum does after its own reload
    except Exception:
        pass
    return True


def quiet_down():
    """All P2P traffic ends first, and what was still downloading is written down. Each step on its own: a failure of one never skips the next."""
    import p2p_engine_rest
    import p2p_held

    def picture():
        import xbmc
        import xbmcgui
        import p2p_guard
        player = xbmc.Player()
        if player.isPlaying():
            playing = player.getPlayingFile()      # a quick start plays from its own address, not the engine's (p2p_direct)
            if any(where in playing for where in PLAYING) or p2p_guard.from_engine(playing, xbmcgui.Window(10000)):
                if not __import__('p2p_leave').first(xbmc):      # player.stop() froze Kodi with a P2P film up
                    player.stop()
    for name, step in (('waiting downloads', p2p_held.save_now), ('pause', p2p_engine_rest.rest), ('picture', picture), ('lock', shut_running)):
        try:
            step()
        except Exception as error:
            _log('stopping: %s: %s' % (name, type(error).__name__))


def _clear_lockfile():
    """The ended engine's own note of its process number (Elementum cannot check it on Windows)."""
    import os
    import xbmcvfs
    try:
        os.remove(xbmcvfs.translatePath('special://profile/addon_data/plugin.video.elementum/.lockfile'))
    except OSError:
        pass


class Runner:
    """Starts the engine when wanted and ends it when not, for as long as Kodi runs. daemon(monitor) blocks while the engine lives (Elementum's own thread function, which also
    starts it again after a crash); shutdown() is Elementum's own request to end; closing is the event on which Elementum ends the process itself. folder: save_folder."""
    def __init__(self, monitor, daemon, shutdown, home, wanted=None, lock=lock_settings, quiet=quiet_down, running=None, clear=_clear_lockfile, clock=time.monotonic,
                 log=_log, retry=60.0, grace=5.0, folder=save_folder):
        self.folder, self.has_folder = folder, False
        self.monitor, self.daemon, self.shutdown, self.home, self.wanted, self.lock, self.quiet = monitor, daemon, shutdown, home, wanted or Wanted(), lock, quiet
        self.running, self.clear, self.clock, self.log, self.retry, self.grace = running or _running, clear, clock, log, retry, grace

    def say(self, state):
        self.home.setProperty(engine_want.STATE, state)

    def ready(self):
        """Our service first: it ends an engine a crashed Kodi left behind, locks the settings and removes a cut stream's files."""
        until = self.clock() + LOCK_WAIT
        while not self.home.getProperty(LOCKED) and self.clock() < until:
            if self.monitor.waitForAbort(TICK):
                return False
        self.has_folder = self.folder()      # before the lock, which notes the settings the engine starts with
        try:
            return bool(self.lock())
        except Exception as error:
            self.log('the engine could not be locked, so it is not started (%s)' % type(error).__name__)
            return False

    def look_after(self, ended):
        """Beside the running engine: says when it answers, and ends it when it is no longer wanted."""
        began, up, late = self.clock(), False, False
        while not ended.is_set() and not self.monitor.abortRequested():
            if not self.wanted():
                break
            if not self.has_folder:      # it came up for a debrid search; P2P may be turned on while it runs
                self.has_folder = self.folder()
            if not up and self.running():
                up = True
                self.say(engine_want.UP)
                self.log('the engine answers, %.1f s after its start (locked until the question)' % (self.clock() - began))
            if not up and not late and self.clock() - began > SLOW:
                late = True
                self.say(engine_want.FAILED)      # nobody waits any longer; it is still looked for
                self.log('the engine has not answered for %d s' % SLOW)
            ended.wait(TICK)
        if ended.is_set() or self.monitor.abortRequested():
            return
        _stopping.set()
        self.quiet()
        self.say(engine_want.STOPPING)
        while not ended.is_set() and not self.monitor.abortRequested():
            self.shutdown()
            if ended.wait(self.grace):
                break
            self.monitor.closing.set()      # wakes the thread that ends the process (daemon.wait_for_abortRequested)
            self.monitor.closing.clear()
            ended.wait(self.grace)

    def once(self):
        """-> 'stopped' (no longer wanted), 'failed' (it could not be started) or 'closing'."""
        self.say(engine_want.STARTING)
        if not self.ready():
            return 'closing' if self.monitor.abortRequested() else 'failed'
        if not self.wanted():
            return 'stopped'
        ended = threading.Event()
        _stopping.clear()
        side = threading.Thread(target=self.look_after, args=(ended,), name='kodi-windows-engine-hold', daemon=True)
        side.start()
        try:
            self.daemon(self.monitor)
        except Exception as error:
            self.log('the engine\'s own service ended (%s)' % type(error).__name__)
        ended.set()
        side.join(10)
        if self.monitor.abortRequested():
            return 'closing'
        if _stopping.is_set():
            self.clear()
            return 'stopped'
        return 'failed'

    def run(self):
        while not self.monitor.abortRequested():
            if not self.wanted():
                self.say(engine_want.OFF)
            if not _wait(self.monitor, self.wanted):
                break
            result = self.once()
            if result == 'stopped':
                self.log('the engine is off')
                self.say(engine_want.OFF)
            elif result == 'failed':      # not off on purpose: the page says it is not running, as before
                self.say(engine_want.FAILED)
                until = self.clock() + self.retry
                while self.wanted() and self.clock() < until and not self.monitor.waitForAbort(TICK):
                    pass
        self.home.clearProperty(engine_want.STATE)


def _running():
    import elementum_engine
    return elementum_engine.running()


def run(monitor, daemon, shutdown):
    """elementum/service.py's engine thread."""
    Runner(monitor, daemon, shutdown, _home()).run()


def plugin_may_run(argv, ensure=None, blocked=None):
    """A plugin:// call to Elementum while the engine is off or coming up. -> False when it must stay off: the call ends without retries and without an error. The P2P card
    comes only for something the person asked for: a play, a download, or Elementum's own first page."""
    if engine_want.state() not in (engine_want.OFF, engine_want.STARTING, engine_want.STOPPING):
        return True
    if ensure is None:
        import elementum_engine
        ensure = elementum_engine.ensure_here
    if ensure():
        return True
    if not engine_want.off():
        return True      # it should be there: Elementum says so itself, as before
    import urllib.parse
    path = urllib.parse.urlsplit(argv[0]).path.rstrip('/')
    last = path.rsplit('/', 1)[-1]
    if last in ('play', 'download') or not path:
        if blocked is None:
            import p2p_cards
            blocked = p2p_cards.blocked
        blocked(last != 'download')
    return False
