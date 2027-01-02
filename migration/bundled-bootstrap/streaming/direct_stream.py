"""Peer-to-peer stream route for when debrid is unavailable (roadmap step 18). Plain Python; Kodi pieces are injected.

The app normally sends a chosen torrent to AllDebrid and Google Drive (elementum_cloud.route intercepts Elementum's /play). Here the person
may instead stream it straight from peers with the bundled Elementum engine, but only when: the candidate is a verified torrent, debrid is
unavailable (debrid_account) or the person asks for it, and they accept the existing torrent prompt (vpn hint, Cancel by default). Nothing
starts silently, a Stream is never turned into a Drive download, and no VPN or network setting is touched. Approval is a one-time, short-lived
grant on the Home window for exactly that info hash; elementum_cloud.route lets that one request through to Elementum's own player.
"""
import json
import time
import urllib.parse

import backup_playback
import debrid_account
import source_contract

PROPERTY = 'KodiIOS.DirectStream'
GRANT_TTL = 120
ELEMENTUM = 'plugin://plugin.video.elementum/play?uri='
WAIT = 90                      # seconds to wait for the first picture from peers (step 19 refines this)


def grant(home, info_hash, now=None):
    now = time.time() if now is None else now
    home.setProperty(PROPERTY, json.dumps({'hash': str(info_hash).lower(), 'until': now + GRANT_TTL}))


def revoke(home):
    try:
        home.clearProperty(PROPERTY)
    except Exception:
        pass


def consume(home, info_hash, now=None):
    """True exactly once for the hash that was approved, within its short life; anything else (or no home window) is False."""
    if home is None:
        return False
    now = time.time() if now is None else now
    try:
        record = json.loads(home.getProperty(PROPERTY) or '{}')
    except (ValueError, TypeError):
        return False
    revoke(home)                                 # one use: a retry must ask again
    return bool(record) and record.get('hash') == str(info_hash).lower() and record.get('until', 0) >= now


def magnet_with_trackers(found, candidate=None):
    """The magnet Elementum is given. A bare hash makes the engine look the swarm up through DHT alone, which a freshly started engine needs 30 s or more to do (owner log, iPhone 7: 10 peers known,
    none connected, four tries timed out although the tracker scan had found peers). The same trackers the peer check asks (and any the source named) go in as `tr=`, so peers arrive at once."""
    try:
        import swarm_scan
        trackers = swarm_scan.trackers_of([candidate or {}])
    except Exception:
        trackers = ()
    peers = ()
    try:      # Windows: who our own DHT look (after the torrent question) just saw in this swarm, so the engine need not find them again (BEP 9 x.pe; written raw)
        import p2p_switch
        if p2p_switch.windows():
            import dht_peers
            peers = dht_peers.hints(found)
    except Exception:
        peers = ()
    return 'magnet:?xt=urn:btih:' + found + ''.join('&tr=' + urllib.parse.quote(t, safe='') for t in trackers) + ''.join('&x.pe=' + peer for peer in peers)


def plan(candidate, request, health=None, force=False):
    """-> the info hash to stream. Raises Outcome: unsupported (not a torrent, wrong match, debrid is fine and the person did not ask)."""
    if backup_playback.route_of(candidate) != 'torrent':
        raise source_contract.Outcome(source_contract.UNSUPPORTED)
    import flow_trace as trace
    found = backup_playback.verify_torrent(candidate)
    trace.mark('p2p', 'plan: hash verified')
    # The saved expiry is not used here: a torrent named by its verified hash is no handle that goes stale (the swarm is looked at just before), and a saved search is used
    # for 48 h while its rows carry 30 min (2026-12-25: every version ended 'expired' in 0 s, shown as 'No peers answered'). Links and debrid handles keep their 30 min.
    source_contract.check_usable(dict(candidate, capabilities=candidate.get('capabilities') or source_contract.capabilities(candidate),
                                      expires_at=source_contract.expiry({})), dict(request, purpose='download'))
    trace.mark('p2p', 'plan: usable')
    import debrid_pick
    if not (force or not debrid_pick.usable(health=health)):
        raise source_contract.Outcome(source_contract.UNSUPPORTED)      # debrid works: use it, not peers
    return found


def stream(candidate, request, playback, home, gate, health=None, force=False, cancel=None, wait=WAIT, now=None, tick=None, files=None):
    """Ask, approve, hand Elementum's play URL to the player. Returns 'playing' / 'duplicate' or raises Outcome (refused if declined, canceled, timeout...).
    files (Windows, p2p_direct): opens the film from its first pieces; when that way cannot be used, the engine's play URL follows once with the same torrent."""
    import flow_trace as trace
    trace.mark('p2p', 'plan')
    found = plan(candidate, request, health, force)
    trace.mark('p2p', 'planned', hash=str(found)[:8])
    try:
        gate()                                    # the existing torrent prompt; raises when the person declines
    except Exception as error:
        if type(error).__name__ in ('Canceled', 'Cancelled'):
            raise source_contract.Outcome(source_contract.REFUSED)
        raise
    if cancel and cancel():
        raise source_contract.Outcome(source_contract.CANCELED)
    trace.mark('p2p', 'gate passed')
    magnet = magnet_with_trackers(found, candidate)
    if files is not None:
        import p2p_direct
        try:
            return files(candidate, found, magnet, playback, cancel, wait, tick)
        except p2p_direct.NotThisWay as error:
            trace.mark('p2p', 'not from its first pieces, the engine plays it', why=str(error))
            if getattr(wait, 'lost', False):
                raise source_contract.Outcome(source_contract.TIMEOUT)
            if getattr(wait, 'restart', None):
                wait.restart()
    grant(home, found, now)
    url = ELEMENTUM + urllib.parse.quote(magnet, safe='')

    def resolve():
        import fresh_resolve
        return fresh_resolve.Resolved(url, {}, time.time(), ttl=GRANT_TTL)
    try:
        return playback.start_resolved(('direct', found), resolve, cancel=cancel, wait=wait, tick=tick)
    except BaseException:
        revoke(home)
        raise
