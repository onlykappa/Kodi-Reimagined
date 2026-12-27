"""A quick look at who is really in each swarm, before the engine is asked to start one (owner, iPhone 7 log 8b99f0e2, 2026-12-08: "it should scan the sources, find peers quickly
and if none are found move on" - three of five tries waited 30 s for nothing and the sites' counts (9, 8, 3 seeders) were stale).

UDP tracker scrape (BEP 15): one small packet per tracker asks for the seeders and peers of up to 70 torrents at once, and answers come back in well under a second. A tracker only
knows the peers that announced to it, so a zero is "nobody seen" (the source goes to the back of the line and gets a short wait), never "gone"; a torrent found only through
the DHT still starts. Plain Python (socket, select, struct), no Kodi."""
import os
import p2p_stop
import re
import selectors
import socket
import struct
import threading
import time
import urllib.parse

PROTOCOL = 0x41727101980
TRACKERS = ('udp://tracker.opentrackr.org:1337/announce', 'udp://open.stealth.si:80/announce', 'udp://tracker.torrent.eu.org:451/announce',
            'udp://exodus.desync.com:6969/announce', 'udp://explodie.org:6969/announce', 'udp://open.demonii.com:1337/announce')
MAX_TRACKERS = 8
MAX_HASHES = 60             # in one packet
MAX_PACKETS = 2             # a second packet for the rest (PC 2026-12-25: 7 of 67 versions were never counted)
TIMEOUT = 3.0
DNS_BUDGET = 2.5          # extra seconds a scan waits for slow name lookups; the reply window starts after the lookup (owner iPhone 16 logs c2d9ed2c, fb1bd16c: nobody answered)
DNS_KEEP = 900.0          # seconds a tracker's address is reused
_DNS = {}                 # host -> (when, address)
REMEMBER = 120.0          # seconds an answer is reused
_REMEMBERED = {}          # hash -> (when, (seeders, leechers))
_WHY = {}                 # tracker url -> what its last scrape came to: ok / dns / no reply / bad reply / error:<Type> (the peer-check log line says why nobody answered)
LAST = {}                 # the same, for the trackers the latest scan asked


def trackers_of(candidates, defaults=TRACKERS):
    """The UDP trackers named in the sources' own magnets first, then the well-known ones; at most MAX_TRACKERS, each once."""
    found = []
    for candidate in candidates:
        for text in re.findall(r'[?&]tr=([^&]+)', str(candidate.get('magnet') or '')):
            url = urllib.parse.unquote(text)
            if url.startswith('udp://') and url not in found:
                found.append(url)
    # the well-known ones lead: a source's own tracker list is long and mostly dead
    out = list(defaults) + [u for u in found if u not in defaults]
    return out[:MAX_TRACKERS]


def _address(url):
    parts = urllib.parse.urlsplit(url)
    return parts.hostname, parts.port or 80


def _resolve(host):
    """The tracker's address, kept for DNS_KEEP seconds: a slow name lookup is paid once, not on every scan."""
    got = _DNS.get(host)
    if got and time.monotonic() - got[0] < DNS_KEEP:
        return got[1]
    address = socket.gethostbyname(host)
    _DNS[host] = (time.monotonic(), address)
    return address


def scrape_one(url, hashes, timeout, make_socket=None, clock=time.monotonic, bind=''):
    """{hash: (seeders, leechers)} from one UDP tracker, {} when it does not answer in time. `bind`: the VPN adapter's address the socket must leave from."""
    try:
        sock = (make_socket or (lambda: __import__('peer_permit').make_socket(bind)))()
    except OSError:
        _WHY[url] = 'not sent: the VPN address is gone'     # the tunnel dropped: nothing leaves on another adapter
        return {}
    _WHY[url] = 'no reply'
    try:
        host, port = _address(url)
        try:
            target = (_resolve(host), port) if make_socket is None else (host, port)
        except OSError:
            _WHY[url] = 'dns'
            return {}
        deadline = clock() + timeout          # the reply window starts once the address is known
        number = int.from_bytes(os.urandom(4), 'big')
        if p2p_stop.HALTED.is_set():
            return {}
        sock.sendto(struct.pack('>QII', PROTOCOL, 0, number), target)
        reply = _read(sock, deadline, clock)
        if len(reply) < 16 or struct.unpack('>II', reply[:8]) != (0, number):
            _WHY[url] = 'bad reply' if reply else 'no reply'
            return {}
        connection = reply[8:16]
        number2 = (number + 1) & 0xFFFFFFFF
        raw = [bytes.fromhex(h) for h in hashes]
        if p2p_stop.HALTED.is_set():
            return {}
        sock.sendto(connection + struct.pack('>II', 2, number2) + b''.join(raw), target)
        reply = _read(sock, deadline, clock)
        if len(reply) < 8 or struct.unpack('>II', reply[:8]) != (2, number2):
            _WHY[url] = 'no scrape reply' if not reply else 'bad reply'
            return {}
        out = {}
        for n, h in enumerate(hashes):
            chunk = reply[8 + 12 * n:20 + 12 * n]
            if len(chunk) == 12:
                seeders, _done, leechers = struct.unpack('>III', chunk)
                out[h] = (seeders, leechers)
        _WHY[url] = 'ok'
        return out
    except Exception as error:
        _WHY[url] = 'error:' + type(error).__name__
        return {}
    finally:
        try:
            sock.close()
        except Exception:
            pass


def readable(sock, timeout):
    """True when `sock` has something to read within `timeout` seconds. Not select.select: that refuses any socket numbered 1024 or more (ValueError), and the service on a phone
    has well over a hundred threads with their own sockets (owner iPhone 16 log c2d9ed2c: every tracker "answered" nothing, 0 of 22). The selectors module uses kqueue/poll, no such limit."""
    selector = selectors.DefaultSelector()
    try:
        selector.register(sock, selectors.EVENT_READ)
        return bool(selector.select(max(0.0, timeout)))
    finally:
        selector.close()


def _read(sock, deadline, clock):
    left = deadline - clock()
    if left <= 0:
        return b''
    return sock.recv(4096) if readable(sock, left) else b''


def scan(candidates, timeout=TIMEOUT, clock=time.monotonic, scrape=scrape_one, trackers=None, fresh=False):
    """{hash: (seeders, leechers)}: the best answer over every tracker, asked all at once. Hashes no tracker answered for are missing. `fresh`: ask again even for hashes answered in the
    last REMEMBER seconds (the re-check while a swarm is being waited for)."""
    hashes = []
    for candidate in candidates:
        h = str(candidate.get('torrent_hash') or '').lower()
        if re.fullmatch(r'[0-9a-f]{40}', h) and h not in hashes:
            hashes.append(h)
    hashes = hashes[:MAX_HASHES * MAX_PACKETS]
    if not hashes:
        return {}
    # What a scan already learned in the last REMEMBER seconds is reused (the prefetch scans while the "How would you like to get it?" card is open, so the check before the
    # quality sheet answers at once instead of taking 3 s of its own).
    now = clock()
    kept = {} if fresh else {h: _REMEMBERED[h][1] for h in hashes if h in _REMEMBERED and now - _REMEMBERED[h][0] < REMEMBER}
    hashes = [h for h in hashes if h not in kept]
    if not hashes:
        return kept
    bind, gate = '', None
    if scrape is scrape_one:
        import torrent_gate
        gate = torrent_gate.start()      # P2P on and a confirmed VPN (torrent_gate.py); a debrid search passes and peer_permit then says no, as before
        if not gate.ok():
            gate.close()
            LAST.clear()
            return kept
        # Sir's rule: what others will see is checked BEFORE anything is sent. Without a confirmed VPN or the person's yes, no tracker is asked (peer_permit); with a VPN the socket is
        # bound to its address.
        import peer_permit
        allowed, bind = peer_permit.permit()
        if not allowed:
            gate.close()
            LAST.clear()
            return kept
    answers, lock = [], threading.Lock()

    def ask(url, packet):
        if gate and not gate.ok():
            return
        got = scrape(url, packet, timeout) if not bind else scrape(url, packet, timeout, bind=bind)
        with lock:
            answers.append(got)
    asked_urls = list(trackers or trackers_of(candidates))
    packets = [hashes[n:n + MAX_HASHES] for n in range(0, len(hashes), MAX_HASHES)]
    threads = [threading.Thread(target=ask, args=(u, p), daemon=True) for u in asked_urls for p in packets]
    for t in threads:
        t.start()
    end = clock() + timeout + DNS_BUDGET + 0.5      # a thread that is done returns at once; only a slow name lookup uses the extra
    for t in threads:
        while gate and t.is_alive() and clock() < end and gate.ok():
            t.join(0.1)
        if gate is None:
            t.join(max(0.0, end - clock()))
    if gate:
        lost = not gate.ok()
        gate.close()
        if lost:      # the VPN went while asking: nothing is waited for and nothing is kept
            LAST.clear()
            return kept
    LAST.clear()
    LAST.update({u: _WHY.get(u, 'late') for u in asked_urls})
    best = {}
    with lock:
        taken = list(answers)
    for got in taken:
        for h, (seeders, leechers) in got.items():
            old = best.get(h, (0, 0))
            best[h] = (max(old[0], seeders), max(old[1], leechers))
    for h, value in best.items():
        _REMEMBERED[h] = (now, value)
    best.update(kept)
    return best


def report():
    """'ok 2, no reply 4' for the trackers the latest scan asked: why nobody answered, for the log."""
    counts = {}
    for why in LAST.values():
        counts[why] = counts.get(why, 0) + 1
    return ', '.join('%s %d' % (k, counts[k]) for k in sorted(counts))


def apply(candidates, found):
    """Write what the trackers said onto the sources: `live` (seeders, leechers); `seeders` becomes the live count when a tracker saw any; `dead` when trackers answered
    for the torrent and nobody was seen. Returns (answered, dead, with_peers) for one log line."""
    answered = dead = alive = 0
    for candidate in candidates:
        h = str(candidate.get('torrent_hash') or '').lower()
        if h not in found:
            continue
        seeders, leechers = found[h]
        answered += 1
        if os.name == 'nt' and candidate.get('dht') and not seeders:
            alive += 1      # Windows: the DHT named people the trackers do not know (p2p_offer, dht_peers); asking the trackers again does not take them away
            continue
        candidate['live'] = (seeders, leechers)
        if seeders or leechers:
            alive += 1
            candidate['dead'] = False
            if seeders:
                candidate['seeders'] = seeders
        else:
            dead += 1
            candidate['dead'] = True
    return answered, dead, alive


def rescue(candidates):
    """The sources the trackers saw nobody in are asked of the DHT too (dht_peers): a torrent shared only there is not dead. -> (asked, back). Never raises."""
    try:
        import dht_peers      # dht_peers asks peer_permit itself before it opens a socket
        return dht_peers.rescue(candidates)
    except Exception:
        return 0, 0


def known(candidates, clock=time.monotonic):
    """Put the counts a scan already learned (the last REMEMBER seconds) on the sources, without asking anyone: the quality card's seeders line for a mixed list, where a stored source
    plays at once and no check is made. Never marks anything dead. -> how many got a count."""
    now = clock()
    n = 0
    for candidate in candidates:
        h = str(candidate.get('torrent_hash') or '').lower()
        got = _REMEMBERED.get(h)
        if got and now - got[0] < REMEMBER:
            candidate['live'] = got[1]
            n += 1
    return n
