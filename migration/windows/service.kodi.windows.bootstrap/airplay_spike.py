"""AirPlay sending, a spike (not the finished feature): can the Windows edition send a video to an Apple TV or another AirPlay TV?

Runs from Settings > Tools and help > AirPlay test (RunScript(service.kodi.windows.bootstrap,airplayspike)). It uses pyatv, unpacked by scripts/windows_airplay_libs.py into lib_airplay
(Windows wheels for the add-on's own Python 3.11, lib_airplay/python311; see airplay_client.py). Steps: load the library, look for AirPlay devices on the network, let the person pick one, pair with a PIN if the TV asks (the key is kept
in this add-on's data folder, never logged), then send either Apple's public sample stream or a video file from this PC (served over the local network with byte ranges). Every step
writes one log line ("Kodi Windows airplay spike: ...") with counts, timings and error names only: no device names, addresses or keys. Compatible with Kodi's embedded Python 3.8.
"""
import json
import os
import socket
import sys
import threading
import time

SAMPLE = 'https://devstreaming-cdn.apple.com/videos/streaming/examples/bipbop_4x3/bipbop_4x3_variant.m3u8'
PLAY_SECONDS = 20
SCAN_SECONDS = 6


TVS = {}        # the TVs of the last search: id -> address. Never logged.
MADE = set()    # this PC's addresses that stand in links already made (a link can be older than the choice of a TV)
NO_TV = '10.255.255.255'
CABLE, WIFI = 6, 71      # Windows' numbers for the two kinds of card a home network has; WireGuard, Wintun and the others have their own
TUNNELS = ('tap-', 'vpn', 'wireguard', 'wintun', 'tunnel')      # an OpenVPN card says it is Ethernet: its name tells


def cards():
    """[(address, kind, description, has a gateway, metric)] of this PC's network cards that are up, from Windows itself. [] when it cannot be read, and everywhere but on Windows."""
    if os.name != 'nt':
        return []
    try:
        return _cards()
    except Exception:   # noqa: BLE001
        return []


def _cards():
    import ctypes
    from ctypes import wintypes

    class SocketAddress(ctypes.Structure):
        _fields_ = [('place', ctypes.c_void_p), ('length', ctypes.c_int)]

    class Unicast(ctypes.Structure):
        pass
    Unicast._fields_ = [('length', wintypes.ULONG), ('flags', wintypes.DWORD), ('next', ctypes.POINTER(Unicast)), ('address', SocketAddress)]

    class Adapter(ctypes.Structure):      # IP_ADAPTER_ADDRESSES_LH as far as the metric
        pass
    Adapter._fields_ = [('length', wintypes.ULONG), ('index', wintypes.DWORD), ('next', ctypes.POINTER(Adapter)), ('name', ctypes.c_char_p), ('unicast', ctypes.POINTER(Unicast)),
                        ('anycast', ctypes.c_void_p), ('multicast', ctypes.c_void_p), ('dns', ctypes.c_void_p), ('suffix', ctypes.c_wchar_p), ('description', ctypes.c_wchar_p),
                        ('friendly', ctypes.c_wchar_p), ('mac', ctypes.c_ubyte * 8), ('mac_length', wintypes.DWORD), ('flags', wintypes.DWORD), ('mtu', wintypes.DWORD),
                        ('kind', wintypes.DWORD), ('status', ctypes.c_int), ('index6', wintypes.DWORD), ('zones', wintypes.DWORD * 16), ('prefix', ctypes.c_void_p),
                        ('sending', ctypes.c_uint64), ('receiving', ctypes.c_uint64), ('wins', ctypes.c_void_p), ('gateway', ctypes.c_void_p), ('metric', wintypes.ULONG)]
    size = wintypes.ULONG(32768)
    for _ in range(3):
        memory = ctypes.create_string_buffer(size.value)
        answer = ctypes.windll.iphlpapi.GetAdaptersAddresses(socket.AF_INET, 0x80 | 0x2 | 0x4 | 0x8, None, memory, ctypes.byref(size))      # with the gateways, without the lists not used
        if answer != 111:      # 111: more room is needed, and size says how much
            break
    if answer:
        return []
    out, entry = [], ctypes.cast(memory, ctypes.POINTER(Adapter))
    while entry:
        card = entry.contents
        own = card.unicast
        while own and card.status == 1:
            out.append((socket.inet_ntoa(ctypes.string_at(own.contents.address.place, 8)[4:8]), card.kind, card.description or '', bool(card.gateway), card.metric))
            own = own.contents.next
        entry = card.next
    return out


def _way(target):
    """This PC's address on the way to `target`, or '' without a way (a UDP 'connect' sends nothing)."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect((target, 1))
        return probe.getsockname()[0]
    except OSError:
        return ''
    finally:
        probe.close()


def _home(card):
    return card[1] in (CABLE, WIFI) and not any(word in card[2].lower() for word in TUNNELS)


def _tunnel(address, known):
    return any(card[0] == address and not _home(card) for card in known)


def vpn_on():
    """True when this PC's general way out is a tunnel."""
    return _tunnel(_way(NO_TV), cards())


def found(devices):
    """The TVs of a new search, as the helper lists them. Their addresses are kept here and taken out of the list."""
    TVS.clear()
    for device in devices:
        address = device.pop('address', None)
        if address:
            TVS[device.get('id')] = address


def local_address(tv=None):
    """This PC's address for the TV: the one on the way to it. Without `tv` it is the first TV of the last search, and before a search the PC's general way. Never a VPN's own address: no TV
    can reach that, and with Proton on an Apple TV took the video and then never asked for it (Sir, 2027-01-01). The home network card's address is given then."""
    address = _way(tv or next(iter(TVS.values()), NO_TV))
    if address:
        known = cards()
        if _tunnel(address, known):
            home = sorted((card for card in known if _home(card) and card[3]), key=lambda card: card[4])
            address = home[0][0] if home else address
    address = address or '127.0.0.1'
    MADE.add(address)
    return address


def for_tv(url, tv):
    """`url` with this PC's address as the TV `tv` (its id) reaches it, when it is a link to this PC."""
    from urllib.parse import urlsplit
    parts = urlsplit(url) if isinstance(url, str) else None
    if parts is None or parts.scheme != 'http' or parts.hostname not in MADE or tv not in TVS:
        return url
    return url.replace('//' + parts.hostname, '//' + local_address(TVS[tv]), 1)


def parse_range(header, size):
    """(start, end) from a 'bytes=a-b' header for a file of `size` bytes, or None when there is no usable range."""
    if not header or not header.startswith('bytes='):
        return None
    first, _, last = header[6:].split(',')[0].partition('-')
    try:
        if first == '':
            length = int(last)
            return max(0, size - length), size - 1
        start = int(first)
        end = int(last) if last else size - 1
    except ValueError:
        return None
    if start >= size or start > end:
        return None
    return start, min(end, size - 1)


def serve_file(path):
    """Serve one file over HTTP with byte ranges on a free port. Returns (server, url); server.shutdown() stops it."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    size = os.path.getsize(path)
    kind = 'video/mp4' if path.lower().endswith(('.mp4', '.m4v')) else 'video/x-matroska' if path.lower().endswith('.mkv') else 'application/octet-stream'

    class Handler(BaseHTTPRequestHandler):
        count = [0]

        def log_message(self, *args):
            pass

        def note(self, what):
            # Does the TV reach this PC at all? (PC #134: the TV spins after POST /play): the first 12 requests are logged, without the address.
            if self.count[0] < 60:
                self.count[0] += 1
                try:
                    import xbmc
                    xbmc.log('Kodi Windows airplay file server: %s range=%s' % (what, self.headers.get('Range')), xbmc.LOGINFO)
                except Exception:
                    pass

        def do_HEAD(self):
            self.note('HEAD')
            self.send_response(200)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(size))
            self.send_header('Accept-Ranges', 'bytes')
            self.end_headers()

        def do_GET(self):
            self.note('GET')
            span = parse_range(self.headers.get('Range'), size)
            start, end = span if span else (0, size - 1)
            self.send_response(206 if span else 200)
            self.send_header('Content-Type', kind)
            self.send_header('Accept-Ranges', 'bytes')
            self.send_header('Content-Length', str(end - start + 1))
            if span:
                self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, size))
            self.end_headers()
            began, sent, why = time.monotonic(), 0, 'whole'
            try:
                with open(path, 'rb') as handle:
                    handle.seek(start)
                    left = end - start + 1
                    while left > 0:
                        chunk = handle.read(min(65536, left))
                        if not chunk:
                            why = 'file ended'
                            break
                        self.wfile.write(chunk)
                        sent += len(chunk)
                        left -= len(chunk)
            except OSError as error:
                why = 'TV closed it (%s)' % type(error).__name__
            # PC 2026-12-18: the TV said 'playing' and showed nothing; the log had only the start of each request. How much each one got, and how it ended:
            self.note('done %d MB of %d MB in %.1f s, %s' % (sent // (1024 * 1024), (end - start + 1) // (1024 * 1024), time.monotonic() - began, why))

    server = ThreadingHTTPServer(('0.0.0.0', 0), Handler)
    threading.Thread(target=server.serve_forever, name='kodi-windows-airplay-file', daemon=True).start()
    return server, 'http://%s:%d/video' % (local_address(), server.server_address[1])


def run():
    import xbmc
    import xbmcgui
    import xbmcaddon
    import xbmcvfs
    import airplay_client
    from shared import t
    log = lambda text: xbmc.log('Kodi Windows airplay spike: ' + text, xbmc.LOGINFO)
    dialog = xbmcgui.Dialog()
    here = xbmcvfs.translatePath(xbmcaddon.Addon('service.kodi.windows.bootstrap').getAddonInfo('path'))
    helper = airplay_client.Helper(here, log=log)
    began = time.monotonic()
    if not helper.start():
        said = helper.ready or {}
        log('library did not load: %s %s' % (said.get('error'), str(said.get('text'))[:200]))
        dialog.ok(t('AirPlay test'), t('The AirPlay library did not load: %s %s') % (said.get('error'), str(said.get('text'))[:160]))
        return
    log('library loaded: pyatv %s in %.1f s, helper Python %s (Kodi Python %s)' % (helper.ready.get('pyatv'), time.monotonic() - began, helper.ready.get('python'), sys.version.split()[0]))
    profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.windows.bootstrap/')
    keys_file = os.path.join(profile, 'airplay_keys.json')

    def keys():
        try:
            with open(keys_file, encoding='utf-8') as handle:
                return json.load(handle)
        except (OSError, ValueError):
            return {}

    def save_key(identifier, credentials):
        found = keys()
        found[identifier] = credentials
        os.makedirs(profile, exist_ok=True)
        with open(keys_file, 'w', encoding='utf-8') as handle:
            json.dump(found, handle)

    server = None
    try:
        began = time.monotonic()
        scan = helper.call({'cmd': 'scan', 'timeout': SCAN_SECONDS}, wait=SCAN_SECONDS + 20)
        if not scan.get('ok'):
            log('scan failed: %s %s' % (scan.get('error'), str(scan.get('text'))[:160]))
            dialog.ok(t('AirPlay test'), t('Looking for TVs failed: %s') % scan.get('error'))
            return
        devices = scan.get('devices') or []
        log('scan: %d AirPlay devices in %.1f s, models %s' % (len(devices), time.monotonic() - began, ', '.join(d.get('model') or '?' for d in devices)))
        if not devices:
            dialog.ok(t('AirPlay test'), t('No AirPlay TV was found on this network. The TV and this PC must be on the same network (not a guest network).'))
            return
        picked = dialog.select(t('Send to which TV?'), [d['name'] for d in devices])
        if picked < 0:
            return
        device = devices[picked]
        what = dialog.select(t('What to send?'), [t('Apple sample stream (needs internet on the TV)'), t('A video file from this PC')])
        if what < 0:
            return
        if what == 0:
            url = SAMPLE
        else:
            path = dialog.browse(1, t('Choose a video (an .mp4 with H.264 video and AAC audio works best)'), 'video')
            if not path:
                return
            server, url = serve_file(path)
            log('serving a file of %.0f MB on this PC' % (os.path.getsize(path) / 1e6))

        def attempt():
            return helper.call({'cmd': 'play', 'id': device['id'], 'url': url, 'credentials': keys().get(device['id']), 'seconds': PLAY_SECONDS}, wait=PLAY_SECONDS + 60)

        reply = attempt()
        name = str(reply.get('error') or '')
        if not reply.get('ok') and ('auth' in name.lower() or 'credential' in name.lower() or 'pair' in name.lower() or 'pair' in str(reply.get('text')).lower()):
            log('first try failed: %s' % name)
            began = time.monotonic()
            begun = helper.call({'cmd': 'pair_begin', 'id': device['id']})
            log('pair begin: %s' % ('ok, the TV should show a PIN' if begun.get('ok') else '%s %s' % (begun.get('error'), str(begun.get('text'))[:160])))
            pin = dialog.numeric(0, t('PIN from the TV')) if begun.get('ok') else ''
            if pin:
                waited = time.monotonic() - began
                log('PIN entered after %.0f s (%d digits)' % (waited, len(str(pin))))
                done = helper.call({'cmd': 'pair_pin', 'pin': str(pin)})
                if done.get('paired'):
                    log('pairing worked')
                    save_key(device['id'], done.get('credentials'))
                    reply = attempt()
                else:
                    log('pairing did not work: %s %s' % (done.get('error'), str(done.get('text'))[:160]))
                    reply = done
            elif begun.get('ok'):
                helper.call({'cmd': 'pair_cancel'})
                log('PIN keypad closed without a PIN')
                reply = {'ok': False, 'error': t('Cancelled'), 'text': 'the PIN window was closed'}
        if reply.get('ok'):
            log('finished after %s s' % reply.get('seconds'))
            dialog.notification(t('AirPlay test'), t('Finished. Please tell the tester what the TV showed.'), xbmcgui.NOTIFICATION_INFO, 5000)
        else:
            log('failed: %s %s' % (reply.get('error'), str(reply.get('text'))[:160]))
            dialog.ok(t('AirPlay test'), t('Sending failed: %s') % reply.get('error'))
    except Exception as error:
        log('failed: %s %s' % (type(error).__name__, str(error)[:160]))
        dialog.ok(t('AirPlay test'), t('Sending failed: %s') % type(error).__name__)
    finally:
        if server is not None:
            server.shutdown()
        helper.stop()
