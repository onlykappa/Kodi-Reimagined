"""Ask the BitTorrent DHT who is sharing a torrent (BEP 5 get_peers), for the swarms the trackers know nothing about (owner, 2026-12-08: "look for seeders live").

swarm_scan asks UDP trackers; a torrent that is only shared through the DHT looks "dead" there and went last. This walks the DHT the way any client does: start at the public
routers, ask the nodes closest to the info-hash, follow the closer nodes they name, and collect the peers they return. A few seconds at most, one UDP socket per torrent, no
library. It only counts people (the engine finds and connects to them itself); a count of 0 is "nobody found in time", never "gone".
Plain Python (socket, selectors, struct, os), no Kodi."""
import p2p_stop
import ipaddress
import os
import socket
import struct
import threading
import time

ROUTERS = (('router.bittorrent.com', 6881), ('dht.transmissionbt.com', 6881), ('router.utorrent.com', 6881))
TIMEOUT = 2.5
ENOUGH = 8            # peers that settle the question: the swarm is alive
ALPHA = 8             # nodes asked at once
MAX_ASKED = 60        # nodes asked at most, per torrent
KEEP = 600            # seconds the peers a look found are still worth handing to the engine
HINTS = 8             # at most so many per magnet
FOUND = {}            # {info hash: (when, [(ip, port)])} of this script's own looks


def bencode(value):
    if isinstance(value, int):
        return b'i%de' % value
    if isinstance(value, bytes):
        return b'%d:%s' % (len(value), value)
    if isinstance(value, str):
        return bencode(value.encode())
    if isinstance(value, (list, tuple)):
        return b'l' + b''.join(bencode(v) for v in value) + b'e'
    if isinstance(value, dict):
        return b'd' + b''.join(bencode(k) + bencode(v) for k, v in sorted((k if isinstance(k, bytes) else k.encode(), v) for k, v in value.items())) + b'e'
    raise TypeError(type(value).__name__)


def bdecode(data):
    """-> the decoded value; ValueError on anything malformed (a node may send rubbish)."""
    def one(at):
        c = data[at:at + 1]
        if c == b'i':
            end = data.index(b'e', at)
            return int(data[at + 1:end]), end + 1
        if c == b'l':
            at += 1
            out = []
            while data[at:at + 1] != b'e':
                item, at = one(at)
                out.append(item)
            return out, at + 1
        if c == b'd':
            at += 1
            out = {}
            while data[at:at + 1] != b'e':
                key, at = one(at)
                value, at = one(at)
                out[key] = value
            return out, at + 1
        if c.isdigit():
            colon = data.index(b':', at)
            size = int(data[at:colon])
            if colon + 1 + size > len(data):
                raise ValueError('short')
            return data[colon + 1:colon + 1 + size], colon + 1 + size
        raise ValueError('bad')
    try:
        value, _ = one(0)
        return value
    except (IndexError, ValueError) as error:
        raise ValueError(str(error))


def _compact_peers(values):
    out = set()
    for item in values or []:
        if isinstance(item, bytes) and len(item) == 6:
            out.add((socket.inet_ntoa(item[:4]), struct.unpack('>H', item[4:])[0]))
    return out


def _compact_nodes(blob):
    out = []
    blob = blob if isinstance(blob, bytes) else b''
    for at in range(0, len(blob) - 25, 26):
        out.append((blob[at:at + 20], socket.inet_ntoa(blob[at + 20:at + 24]), struct.unpack('>H', blob[at + 24:at + 26])[0]))
    return out


def _distance(a, b):
    return int.from_bytes(a, 'big') ^ int.from_bytes(b, 'big')


def lookup(info_hash, timeout=TIMEOUT, routers=ROUTERS, make_socket=None, clock=time.monotonic, enough=ENOUGH):
    """-> the set of (ip, port) peers the DHT named for this 40-hex info-hash within `timeout` seconds (empty when none, or on any network trouble)."""
    try:
        target = bytes.fromhex(info_hash)
    except (ValueError, TypeError):
        return set()
    if len(target) != 20:
        return set()
    gate = None
    try:
        if make_socket is None:
            # Sir's rule: nothing is asked of the DHT before the check of what others will see (peer_permit): no confirmed VPN and no yes from the person = no question; with a VPN the
            # socket is bound to its address.
            import torrent_gate
            gate = torrent_gate.start()      # P2P on and a confirmed VPN (torrent_gate.py)
            if not gate.ok():
                gate.close()
                return set()
            import peer_permit
            allowed, bind = peer_permit.permit()
            if not allowed:
                gate.close()
                return set()
            make_socket = lambda: peer_permit.make_socket(bind)
        sock = make_socket()
        sock.setblocking(False)
    except OSError:
        if gate:
            gate.close()
        return set()
    me = os.urandom(20)
    peers, seen, asked = set(), set(), set()
    frontier = []              # (distance, node id, ip, port)

    def ask(ip, port):
        if (ip, port) in asked or len(asked) >= MAX_ASKED or (gate and not gate.ok()):
            return
        asked.add((ip, port))
        try:
            if p2p_stop.HALTED.is_set():
                return
            sock.sendto(bencode({'t': b'gp', 'y': b'q', 'q': b'get_peers', 'a': {'id': me, 'info_hash': target}}), (ip, port))
        except OSError:
            pass
    try:
        for host, port in routers:
            try:
                ask(socket.gethostbyname(host), port)
            except OSError:
                continue
        end = clock() + timeout
        while clock() < end and len(peers) < enough and not (gate and not gate.ok()):
            ready = __import__('swarm_scan').readable(sock, min(0.2, max(0.0, end - clock())))
            if ready:
                try:
                    data, _addr = sock.recvfrom(4096)
                except (OSError, BlockingIOError):
                    data = b''
                if data:
                    try:
                        reply = bdecode(data)
                        body = reply.get(b'r') if isinstance(reply, dict) else None
                        if isinstance(body, dict):
                            peers |= _compact_peers(body.get(b'values'))
                            for node_id, ip, port in _compact_nodes(body.get(b'nodes')):
                                if (ip, port) not in seen and port:
                                    seen.add((ip, port))
                                    frontier.append((_distance(node_id, target), node_id, ip, port))
                    except (ValueError, TypeError, AttributeError):
                        pass
                    frontier.sort()
            if len(asked) < MAX_ASKED:
                for _, _, ip, port in frontier[:ALPHA]:
                    ask(ip, port)
                del frontier[:ALPHA]
    finally:
        lost = bool(gate and not gate.ok())
        if gate:
            gate.close()
        try:
            sock.close()
        except OSError:
            pass
    if lost:      # the gate was lost during the look (torrent_gate.py): nothing is returned or kept
        return set()
    # Only addresses out on the internet: a node may name anything, and nothing of the home network or of this PC is ever handed to the engine to connect to.
    public = sorted((ip, port) for ip, port in peers if port and _public(ip))
    if public:
        FOUND[target.hex()] = (time.monotonic(), public)
    return peers


def _public(ip):
    address = ipaddress.ip_address(ip)
    return address.is_global and not address.is_multicast


def hints(info_hash):
    """['ip:port', ...] the last look found for this torrent, for the magnet's x.pe; none when there was no look or it is old."""
    when, peers = FOUND.get(str(info_hash).lower(), (0.0, []))
    if not peers or time.monotonic() - when > KEEP:
        return []
    return ['%s:%d' % peer for peer in peers[:HINTS]]


def look(hashes, timeout=TIMEOUT, find=None):
    """{hash: number of peers found} for several torrents at once (one thread each, at most six), all inside one `timeout`."""
    find = find or lookup
    out, lock = {}, threading.Lock()

    def work(h):
        try:
            n = len(find(h, timeout))
        except Exception:
            n = 0
        with lock:
            out[h] = n
    threads = [threading.Thread(target=work, args=(h,), daemon=True) for h in list(dict.fromkeys(str(h).lower() for h in hashes))[:6]]
    for t in threads:
        t.start()
    end = time.monotonic() + timeout + 0.5
    for t in threads:
        t.join(max(0.0, end - time.monotonic()))
    with lock:
        return dict(out)


def apply(candidates, found):
    """For sources the trackers called dead: peers the DHT named bring them back (`live` = (peers, 0), `dead` False, `dht` = the count). -> how many came back."""
    back = 0
    for candidate in candidates:
        h = str(candidate.get('torrent_hash') or '').lower()
        n = found.get(h, 0)
        if n and candidate.get('dead'):
            candidate['dead'] = False
            candidate['live'] = (n, 0)
            candidate['dht'] = n
            back += 1
    return back


def rescue(candidates, limit=6, timeout=TIMEOUT, find=None):
    """The sources the trackers saw nobody in (`dead`), best first, asked of the DHT. -> (asked, back). Never raises."""
    try:
        dead = [c for c in candidates if c.get('dead') and c.get('torrent_hash')][:limit]
        if not dead:
            return 0, 0
        found = look([c['torrent_hash'] for c in dead], timeout, find=(lambda h, t: lookup(h, t)) if find is None else find)
        return len(dead), apply(dead, found)
    except Exception:
        return 0, 0
