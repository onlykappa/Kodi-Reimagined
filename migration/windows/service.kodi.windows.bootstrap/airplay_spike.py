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


def local_address():
    """The address of this PC on the network the TV is on (a UDP 'connect' sends nothing)."""
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(('10.255.255.255', 1))
        return probe.getsockname()[0]
    except OSError:
        return '127.0.0.1'
    finally:
        probe.close()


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
