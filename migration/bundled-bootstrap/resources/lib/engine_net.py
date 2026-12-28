"""What Elementum's own engine does on the network, kept shut until the torrent question has passed (Sir, 2026-12-23: "the app MUST check what others will see BEFORE any stream
is ever sent"). Windows.

Measured on the PC (test copy, VPN off, Kodi to Home, nothing played; log of 2026-12-23): with Elementum's defaults the engine, started by Elementum's own service about 25 s after
Kodi, logs "Starting LSD... Starting DHT... Starting UPNP...", listens on every adapter (0.0.0.0, TCP and UDP), opens 6771 (LSD multicast) and 1900 (UPnP), and 0.4 s later logs
"external_ip_alert: external IP received": the home address was already known to the outside. With the settings below the same start logs none of that and listens on 127.0.0.1 only.

Also measured (2026-12-25, a confirmed VPN): at every start and reload the engine sent look-ups past the VPN, to the DNS servers of the PC's adapters. It builds its own
look-up servers even with its own DNS off, and one in the default list has no fixed address, so its name had to be asked. Cloudflare alone has fixed addresses. The engine
compares the word exactly, so it is written as it is spelled in Elementum's settings.xml. Should a person turn the engine's own DNS on, it asks Cloudflare over the PC's route.

lock()            at the start of the app's service, before Elementum starts its daemon: DHT, LSD, UPnP and NAT-PMP off, nothing listens or connects except on 127.0.0.1, no torrent resumed.
open_after_gate() after the person said yes and the check passed: DHT on. With a confirmed VPN the engine is already tied to its adapter (vpn_flow.reading); with no VPN (the person
                  chose to be seen) the engine goes back to the system's own route. LSD, UPnP and NAT-PMP stay off for good (a PC behind a VPN has no use for them).
`get(id)` and `put(id, value)` read and write one Elementum setting (xbmcaddon). Python 3.8, no Kodi needed."""
import source_fence  # noqa: F401  from the source folder the engine on this PC is out of reach
import time

OPENED = 'KodiIOS.EngineOpened'      # Home window property: when a pass of the torrent question last opened the engine (time.time())
GRACE = 120                         # seconds after an opening in which the engine is not shut again (the first torrent is added a few seconds after the question)
EVERY = 20                          # seconds between looks at the engine's torrents
IDLE = ('paused', 'finished', 'seeding')      # a torrent in one of these states is not carrying a stream or a download
IDLE_CODES = (4, 5, 8)      # the same by number: the words are in Kodi's language
LOOPBACK = '127.0.0.1'
LOCKED_BINDING = '%s %s' % (LOOPBACK, LOOPBACK)      # what vpn_check.engine_binding reads back while locked
LOCK = (('disable_dht', 'true'), ('disable_lsd', 'true'), ('disable_upnp', 'true'), ('disable_natpmp', 'true'), ('autoload_torrents', 'false'),
        ('listen_autodetect_ip', 'false'), ('listen_interfaces', LOOPBACK), ('outgoing_interfaces', LOOPBACK),
        ('remote_host', 'localhost'),      # Elementum's HTTP control port: only when this is not '127.0.0.1' does the app pass -localHost, so it listened on every address (PC 2026-12-23: 'localhost' = 127.0.0.1 only)
        ('listen_autodetect_port', 'true'),      # a VPN's forwarded port set at an opening (forwarded_port) is not left behind
        ('internal_dns_server', 'Cloudflare'))      # nothing to look up while the engine builds its look-up servers (above)


def _is(get, key, want):
    return str(get(key) or '').strip().lower() == want.lower()


def lock(get, put):
    """-> the settings that were changed (empty when it was locked already)."""
    changed = []
    for key, want in LOCK:
        if not _is(get, key, want):
            put(key, want)
            changed.append(key)
    return changed


def idle(rows):
    """True when no torrent of the engine's list (peer_download.Engine.torrents) is doing anything: none, or all paused / finished / seeding."""
    def still(row):
        code = row.get('code')
        return int(code) in IDLE_CODES if code is not None else str(row.get('status') or '').lower() in IDLE
    return all(still(row) for row in rows)


class Watch:
    """Shuts the engine again once the last peer stream or download is over (Advisor, 2026-12-23): the next use always goes through the gate. poll() -> True when it shut it.
    `torrents()` -> the engine's rows (raises when it does not answer: nothing is running then, so it is shut too); `opened_at()` -> when the gate last opened it."""
    def __init__(self, get, put, torrents, opened_at, clock=time.time, grace=GRACE, log=lambda text: None, shut=None, missed=lambda: False):
        self.shut, self.missed = shut or lock, missed
        self.get, self.put, self.torrents, self.opened_at, self.clock, self.grace, self.log = get, put, torrents, opened_at, clock, grace, log

    def poll(self):
        if locked(self.get):
            if self.missed():      # the lock is written, but the running engine has not taken it
                self.shut(self.get, self.put)
            return False
        if self.clock() - self.opened_at() < self.grace:
            return False
        try:
            rows = self.torrents()
        except Exception:
            rows = []
        if not idle(rows):
            return False
        changed = self.shut(self.get, self.put)
        self.log('engine: shut again, no stream or download is running (%s)' % ', '.join(changed))
        return bool(changed)


def run(xbmc, xbmcaddon, xbmcgui, monitor, log):
    """The service's thread: a look every EVERY seconds."""
    import engine_reload
    import engine_want
    import peer_download
    engine = xbmcaddon.Addon('plugin.video.elementum')
    rows = peer_download.Engine('http://127.0.0.1:18220')
    home = xbmcgui.Window(10000)

    def opened_at():
        try:
            return float(home.getProperty(OPENED) or 0)
        except ValueError:
            return 0.0
    watch = Watch(engine.getSetting, engine.setSetting, rows.torrents, opened_at, log=log, shut=lambda get, put: engine_reload.shut(get, put, log),
                  missed=lambda: engine_want.state() == engine_want.UP and not engine_reload.has())
    import p2p_guard      # here, not at the top: it imports this module
    guard = p2p_guard.build(xbmc, xbmcgui, engine.getSetting, engine.setSetting, rows.torrents, log)
    while not monitor.waitForAbort(EVERY):
        try:
            guard.poll()
            watch.poll()
        except Exception as error:
            log('engine: watch: %s' % type(error).__name__)


def locked(get):
    return all(_is(get, key, want) for key, want in LOCK)


def forwarded_port(get, put, port):
    """The port the engine listens on: the VPN's forwarded one, else its own pick again. Addresses are not touched. -> the settings that were changed."""
    # Every write reloads the engine. Max, then min, and automatic off LAST: between the writes the range is never empty (an empty one crashes the engine,
    # service.go calcInterfacePorts), and while it is still automatic neither number is read.
    want = (('listen_port_max', str(port)), ('listen_port_min', str(port)), ('listen_autodetect_port', 'false')) if port else (('listen_autodetect_port', 'true'),)
    changed = []
    for key, value in want:
        if not _is(get, key, value):
            put(key, value)
            changed.append(key)
    return changed


def open_after_gate(get, put, tunnel):
    """-> the settings that were changed. `tunnel`: True when a confirmed VPN carries the traffic (the engine is then tied to its adapter already: only DHT is turned on)."""
    changed = []
    on_loopback = _is(get, 'listen_interfaces', LOOPBACK) and _is(get, 'outgoing_interfaces', LOOPBACK)
    if not tunnel and on_loopback:      # no VPN and the person said yes: the system's own route (never undo a binding the person or the VPN flow set: it is not the lock's)
        for key, want in (('listen_autodetect_ip', 'true'), ('listen_interfaces', ''), ('outgoing_interfaces', '')):
            if not _is(get, key, want):
                put(key, want)
                changed.append(key)
    shut = not _is(get, 'disable_dht', 'false')      # only the opening of a shut engine touches the port: a change reconfigures it, never under a running film
    port = None
    if shut and tunnel:      # the person's typed number, else the one their VPN app forwards (vpn_port)
        try:
            import vpn_port
            port = vpn_port.choose(get('listen_interfaces'))[0]
        except Exception:
            port = None
    if shut:
        changed += forwarded_port(get, put, port)
    if not _is(get, 'disable_dht', 'false'):
        put('disable_dht', 'false')
        changed.append('disable_dht')
    return changed
