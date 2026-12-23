"""What Elementum's own engine does on the network, kept shut until the torrent question has passed (Sir, 2026-12-23: "the app MUST check what others will see BEFORE any stream
is ever sent"). Windows.

Measured on the PC (test copy, VPN off, Kodi to Home, nothing played; log of 2026-12-23): with Elementum's defaults the engine, started by Elementum's own service about 25 s after
Kodi, logs "Starting LSD... Starting DHT... Starting UPNP...", listens on every adapter (0.0.0.0, TCP and UDP), opens 6771 (LSD multicast) and 1900 (UPnP), and 0.4 s later logs
"external_ip_alert: external IP received": the home address was already known to the outside. With the settings below the same start logs none of that and listens on 127.0.0.1 only.

lock()            at the start of the app's service, before Elementum starts its daemon: DHT, LSD, UPnP and NAT-PMP off, nothing listens or connects except on 127.0.0.1, no torrent resumed.
open_after_gate() after the person said yes and the check passed: DHT on. With a confirmed VPN the engine is already tied to its adapter (vpn_flow.reading); with no VPN (the person
                  chose to be seen) the engine goes back to the system's own route. LSD, UPnP and NAT-PMP stay off for good (a PC behind a VPN has no use for them).
`get(id)` and `put(id, value)` read and write one Elementum setting (xbmcaddon). Python 3.8, no Kodi needed."""
LOOPBACK = '127.0.0.1'
LOCKED_BINDING = '%s %s' % (LOOPBACK, LOOPBACK)      # what vpn_check.engine_binding reads back while locked
LOCK = (('disable_dht', 'true'), ('disable_lsd', 'true'), ('disable_upnp', 'true'), ('disable_natpmp', 'true'), ('autoload_torrents', 'false'),
        ('listen_autodetect_ip', 'false'), ('listen_interfaces', LOOPBACK), ('outgoing_interfaces', LOOPBACK))


def _is(get, key, want):
    return str(get(key) or '').strip().lower() == want


def lock(get, put):
    """-> the settings that were changed (empty when it was locked already)."""
    changed = []
    for key, want in LOCK:
        if not _is(get, key, want):
            put(key, want)
            changed.append(key)
    return changed


def locked(get):
    return all(_is(get, key, want) for key, want in LOCK)


def open_after_gate(get, put, tunnel):
    """-> the settings that were changed. `tunnel`: True when a confirmed VPN carries the traffic (the engine is then tied to its adapter already: only DHT is turned on)."""
    changed = []
    on_loopback = _is(get, 'listen_interfaces', LOOPBACK) and _is(get, 'outgoing_interfaces', LOOPBACK)
    if not tunnel and on_loopback:      # no VPN and the person said yes: the system's own route (never undo a binding the person or the VPN flow set: it is not the lock's)
        for key, want in (('listen_autodetect_ip', 'true'), ('listen_interfaces', ''), ('outgoing_interfaces', '')):
            if not _is(get, key, want):
                put(key, want)
                changed.append(key)
    if not _is(get, 'disable_dht', 'false'):
        put('disable_dht', 'false')
        changed.append('disable_dht')
    return changed
