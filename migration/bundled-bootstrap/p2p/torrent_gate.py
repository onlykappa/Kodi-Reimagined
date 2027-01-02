"""The gate in front of the torrent search (owner: "p2p gotta be on, and green for torrent search to work in the first place"). A phone has no P2P, so there the gate is
shut to every search that is not a debrid service's.

With no debrid service in use, no torrent site, tracker or DHT is asked unless P2P is on AND a look just made says a VPN carries the traffic and hides the home address
("green"). Anything else (P2P off, VPN off, home network not saved, address seen at home, the look failing) asks nothing. With a debrid service in use the gate is open and
makes no VPN look at all. The functions that start requests (independent_sites.search_all and _one, independent_search.search, swarm_scan.scan, dht_peers.lookup) go
through here themselves, so a new caller cannot forget it. The free hosted files and the debrid services' own requests do not pass here.

The look is read-only: the saved home address, one address check and the list of adapters. It never binds the torrent engine and changes no setting. A green answer is
used again for at most KEEP seconds and only while that VPN adapter is still the default way out; a not-green answer is never kept.

While a search runs the adapter is read again about every second. When the VPN is gone (or P2P is switched off) the search is cut: no new request starts and what had
been found is dropped. A request already on its way is NOT stopped by this: it waits for its answer or its own time limit (a few seconds), the answer is thrown away, and
whether its packets can still leave on another adapter is up to Windows and the VPN's kill switch. That also covers a redirect that urllib follows inside one request,
and a name lookup or connection that had only just begun.
Python 3.8, no Kodi needed."""
import contextlib
import os
import threading
import time

import p2p_switch

KEEP = 10.0       # seconds a green answer is used again
WATCH = 1.0       # seconds between adapter reads while a search runs
RECENT = 0.25     # an adapter read this fresh is not made again before the next request

clock = time.monotonic
_lock = threading.Lock()
_green = {'at': -1e9, 'adapter': '', 'folder': ''}
_cloud = threading.local()
_pressed = threading.local()


def debrid(profile=None):
    """True when this search is a debrid service's: one is in use (signed in and switched on), or the download queue is searching for a debrid cloud (for_debrid).
    A state that cannot be read is False, so the P2P gate applies."""
    if getattr(_cloud, 'depth', 0):
        return True
    try:
        return bool(p2p_switch.debrid_name(profile))
    except Exception:
        return False


def for_debrid(search_fn, profile=None):
    """`search_fn` marked as a search for a debrid cloud (own_download sending to Premiumize, whose pill may be off). The mark counts only while the app's own key stores
    show a signed-in service."""
    def search(*args, **kwargs):
        try:
            import debrid_pick
            signed = bool(debrid_pick.services(profile, keys=False, choose=False))
        except Exception:
            signed = False
        if not signed:
            return search_fn(*args, **kwargs)
        _cloud.depth = getattr(_cloud, 'depth', 0) + 1
        try:
            return search_fn(*args, **kwargs)
        finally:
            _cloud.depth -= 1
    return search


def needed(profile=None):
    """Does the P2P gate apply to a torrent search made now?"""
    return not debrid(profile)


def _folder(profile):
    where = p2p_switch.path(profile)
    return os.path.dirname(where) if where else ''


def _carries(name):
    """True while the VPN adapter `name` is still the default way out (a local read)."""
    try:
        import vpn_check as vc
        route = next((a for a in vc.adapters() if a.get('default')), None)
        return bool(route and vc.is_vpn(route) and route.get('name') == name)
    except Exception:
        return False


def _confirmed(folder):
    """vpn_check.assess() of one read-only look. The peer engine's binding is about the engine, not about this PC's own requests, so it is not asked."""
    import vpn_check as vc
    home = vc.load_home(folder)[0]
    if not home:
        return vc.assess('', '', vc.adapters(), '')
    return vc.assess(home, vc.public_address(), vc.adapters(), '')


def green(profile=None):
    """The VPN adapter's name when P2P is on and the VPN is confirmed right now, else ''. Never raises."""
    try:
        folder = _folder(profile)
        if not folder or not p2p_switch.on(profile):
            return ''
        import vpn_check as vc
        with _lock:
            held = _green['adapter']
            if held and _green['folder'] == folder and 0 <= clock() - _green['at'] <= KEEP and _carries(held):
                return held
            _green.update(at=-1e9, adapter='', folder='')
            began = clock()
            found = _confirmed(folder)
            name = found['adapter'] if found.get('vpn') and found['state'] in (vc.ON, vc.UNBOUND) else ''
            if not name or not _carries(name):
                return ''
            _green.update(at=began, adapter=name, folder=folder)
        _fresh_permit()
        return name
    except Exception:
        return ''


def _fresh_permit():
    """A "no tunnel" that peer_permit kept from before the VPN came on must not hold the tracker look back."""
    try:
        import peer_permit
        held = peer_permit._cache.get('look')
        if held and not held.get('tunnel'):
            peer_permit.forget()
    except Exception:
        pass


def forget():
    with _lock:
        _green.update(at=-1e9, adapter='', folder='')


@contextlib.contextmanager
def pressed():
    """A check the person pressed (Check all, a section's check, Check again, Check links). While it runs, a torrent site's own search or list page may be asked without a
    debrid service, P2P or a VPN (Sir, 2026-12-28: "the provider list only shows if sources work not actually playing"). It counts for this thread, and for the worker
    threads that get this check's fetch (Session.guard), and ends with the check. start() and may_search() do not know it: trackers, DHT, the torrent engine, a normal
    search, Play and everything that runs by itself stay as they were."""
    _pressed.depth = getattr(_pressed, 'depth', 0) + 1
    try:
        yield
    finally:
        _pressed.depth -= 1


def may_ask_site(profile=None):
    """May a torrent site's own web page be asked now? may_search(), or a check the person pressed."""
    return bool(getattr(_pressed, 'depth', 0)) or may_search(profile)


def may_search(profile=None):
    """Silent: may a torrent search start now? (Pages, prefetch, automatic work.) Never raises."""
    try:
        return not needed(profile) or bool(green(profile))
    except Exception:
        return False


class Session(object):
    """One search's pass. `adapter` None: the gate does not apply (debrid). `adapter` '': refused."""
    def __init__(self, adapter, profile=None):
        self.adapter, self.profile = adapter, profile
        self.lost, self.closed = threading.Event(), threading.Event()
        self.read = clock()
        if adapter:
            threading.Thread(target=self._watch, daemon=True).start()
        elif adapter is not None:
            self.lost.set()

    def _look(self):
        try:
            gone = not p2p_switch.on(self.profile) or not _carries(self.adapter)
        except Exception:
            gone = True
        self.read = clock()
        if gone:
            self.lost.set()
            forget()

    def _watch(self):
        while not self.closed.wait(WATCH) and not self.lost.is_set():
            self._look()

    def ok(self):
        """May a new request start?"""
        if self.closed.is_set():
            return False
        if self.adapter and not self.lost.is_set() and clock() - self.read >= RECENT:
            self._look()
        return not self.lost.is_set()

    def guard(self, fetch):
        """`fetch(url, ...)` that starts nothing once the pass is lost, and hands the pass on to the functions called from other threads."""
        if getattr(fetch, 'gate_session', None) is self:
            return fetch

        def guarded(*args, **kwargs):
            if not self.ok():
                import source_contract
                raise source_contract.Outcome(source_contract.OFFLINE)
            return fetch(*args, **kwargs)
        guarded.gate_session = self
        return guarded

    def close(self):
        self.closed.set()


def start(profile=None):
    """A Session for one search; close() it afterwards. Never raises."""
    try:
        if not needed(profile):
            return Session(None, profile)
        return Session(green(profile), profile)
    except Exception:
        return Session('', profile)


@contextlib.contextmanager
def search(fetch=None, profile=None):
    """The pass for the site requests of a search or a check. A `fetch` already guarded by an outer search shares that search's pass."""
    held = getattr(fetch, 'gate_session', None)
    if isinstance(held, Session):
        yield held
        return
    session = Session(None, profile) if getattr(_pressed, 'depth', 0) else start(profile)
    try:
        yield session
    finally:
        session.close()


def card_reading(profile):
    """The VPN card's look, in place of vpn_flow.reading: the same read-only answer the gate goes by."""
    import vpn_check as vc
    try:
        found = _confirmed(profile)
        if found.get('vpn') and found['state'] == vc.UNBOUND:
            found = dict(found, state=vc.ON)
        return found
    except Exception:
        return {'state': vc.CANNOT, 'checks': []}


def ask(stream=False, log=None, profile=None):
    """For something the person just asked for: True when the search may go. Otherwise the card the app already has is shown (P2P off: "turn on P2P"; else the VPN card,
    whose Check again can confirm the VPN) and False means nothing is to be searched."""
    if may_search(profile):
        return True
    if not p2p_switch.windows():
        return False      # a phone: no P2P card and no VPN card, there is nothing to turn on
    try:
        if not p2p_switch.on(profile):
            import p2p_cards
            p2p_cards.blocked(stream)
            return False
        import xbmc
        import xbmcgui
        import torrent_prompt
        torrent_prompt.ask_windows(xbmcgui.Dialog(), log or (lambda text: xbmc.log('Kodi iOS ' + text, xbmc.LOGINFO)), stream, read=card_reading)
    except Exception as error:
        try:
            __import__('quiet').note('torrent gate card', error)
        except Exception:
            pass
    return may_search(profile)
