"""May the app send a torrent's hash to trackers or the DHT right now? Sir's rule (2026-12-23): the app MUST check what others will see BEFORE any stream is ever sent.

swarm_scan (trackers) and dht_peers (DHT) ask `permit()` before they open a socket. The answer is yes only when
  * the VPN check says the traffic is in a tunnel (then the sockets are bound to the tunnel's address, so they cannot leave on another adapter), or
  * the person said yes to the torrent question in the last torrent_prompt.REMEMBER seconds (then nothing is bound: they chose to be seen).
Otherwise nothing is sent: the callers get an empty answer, as if no tracker replied. The look is cached for LOOK_KEEP seconds (a Windows look runs PowerShell and one online
address check); a tunnel that drops inside that time still sends nothing, because the bound address no longer exists.
Python 3.8, no Kodi needed (outside Kodi the look says 'unknown', so nothing is allowed)."""
import os
import time

LOOK_KEEP = 10
_cache = {'at': -1e9, 'look': None}
_reader = [None]      # tests put a function here: () -> {'state', 'tunnel': bool, 'address': ''}


def _read():
    """One silent look at the VPN: {'state': words for comparing two looks, 'tunnel': True when the traffic goes through a VPN that is confirmed, 'address': the tunnel's own
    address ('' when not known)}. Windows: the real check (vpn_flow, which also ties the engine to the adapter). Elsewhere: the phone's own hint (vpn_hint)."""
    if _reader[0]:
        return _reader[0]()
    try:
        if os.name == 'nt':
            import vpn_check as vc
            import vpn_flow
            found = vpn_flow.reading(vpn_flow.profile())
            return {'state': found['state'], 'tunnel': found['state'] == vc.ON, 'address': found.get('ip') or ''}
        import cache_tune
        import vpn_hint
        found = vpn_hint.current(cache_tune.local_address, cache_tune.interfaces)
        return {'state': found['state'], 'tunnel': found['state'] == 'tunnel', 'address': cache_tune.local_address() if found['state'] == 'tunnel' else ''}
    except Exception:
        return {'state': 'unknown', 'tunnel': False, 'address': ''}


def look(fresh=False, clock=time.monotonic):
    """The cached look, or a new one when `fresh` or older than LOOK_KEEP."""
    now = clock()
    if fresh or _cache['look'] is None or now - _cache['at'] >= LOOK_KEEP:
        _cache['look'] = _read()
        _cache['at'] = now
    return _cache['look']


def forget():
    _cache.update({'at': -1e9, 'look': None})


def permit(clock=time.monotonic):
    """-> (allowed, address to bind the socket to or ''). Never raises."""
    try:
        import p2p_switch
        if not p2p_switch.allowed():
            return False, ''
        found = look(clock=clock)
        if found.get('tunnel') and found.get('address'):
            return True, found['address']
        import torrent_prompt
        if torrent_prompt.said_yes():
            return True, ''
    except Exception:
        pass
    return False, ''


def make_socket(address):
    """A UDP socket bound to `address` ('' = not bound)."""
    import socket
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    if address:
        try:
            sock.bind((address, 0))
        except OSError:
            sock.close()
            raise
    return sock
