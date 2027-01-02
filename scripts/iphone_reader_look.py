"""The head start of an AirPlay send through the REAL sending code of KodiAirPlay (kodi_http_send, cut out of build-airplay.sh and compiled on a Mac), against a made-up film server on the
same machine. No look had gone through it: the simulator's app has no AirPlay library, so our reader used Python's own there, which streams and has no 8 MB limit (Sir's log of build 1410).

    python3 scripts/iphone_reader_look.py OUT.json            on a Mac with clang
    python3 scripts/iphone_reader_look.py OUT.json --pretend  anywhere: a pretend framework with the same limit, to try this file itself
"""
import argparse, ctypes, http.server, json, re, subprocess, sys, tempfile, threading, time, types, urllib.error, urllib.request
from pathlib import Path
import shared_files
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(shared_files.LIB))
import cast_cache, native_http, remote_media  # noqa: E402

MB = 1024 * 1024
SIZE, SECONDS = 942 * MB, 5400.0      # the third send of the log
DELAY, RATE = .7, 3 * MB              # its server: 0.7 s to the first byte, 1 to 6 MB/s


def piece(start, count):
    """Every 8 bytes name their own place, so a byte from a wrong place shows."""
    first = start // 8; raw = b''.join(b'%08x' % n for n in range(first, (start + count) // 8 + 2)); return raw[start - first * 8:start - first * 8 + count]


class Film(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'; asks = []
    def log_message(self, *rest): pass
    def do_GET(self):
        start, end = [int(x) for x in re.match(r'bytes=(\d+)-(\d+)$', self.headers['Range']).groups()]; end = min(end, SIZE - 1); Film.asks.append((start, end - start + 1)); time.sleep(DELAY)
        try:
            self.send_response(206); self.send_header('Content-Range', 'bytes %d-%d/%d' % (start, end, SIZE)); self.send_header('Content-Length', str(end - start + 1)); self.end_headers()
            while start <= end:
                part = piece(start, min(256 * 1024, end - start + 1)); self.wfile.write(part); start += len(part); time.sleep(len(part) / RATE)
        except OSError: self.close_connection = True      # refused by the reader: too large


def compiled(work):
    text = (ROOT / 'migration/airplay-ios/build-airplay.sh').read_text(encoding='utf-8')
    code = text[text.index('@interface KodiHTTPResult'):text.index('static NSString *httpField')]
    source = Path(work) / 'reader.m'; made = Path(work) / 'reader.dylib'
    source.write_text('#import <Foundation/Foundation.h>\n#import <math.h>\n%s\n__attribute__((visibility("default"))) int kodi_http_reads(void) { return 1; }\n' % code, encoding='utf-8')
    subprocess.run(['xcrun', 'clang', '-fobjc-arc', '-dynamiclib', '-framework', 'Foundation', str(source), '-o', str(made)], check=True)
    return ctypes.CDLL(str(made))


def pretend():
    def send(method, url, lines, data, length, timeout, out_h, hl, out_b, limit, used):
        headers = dict(l.split(': ', 1) for l in lines.decode().split('\n') if l)
        try:
            with urllib.request.urlopen(urllib.request.Request(url.decode(), headers=headers), timeout=timeout) as answer:
                if int(answer.headers['Content-Length']) > limit: ctypes.memmove(out_b, b'request failed (2)\0', 19); return -1
                body = answer.read(); head = ('Content-Range: %s\n' % answer.headers['Content-Range']).encode()
        except OSError: ctypes.memmove(out_b, b'request failed (-1005)\0', 23); return -1
        ctypes.memmove(out_h, head, len(head)); ctypes.memmove(out_b, body, len(body)); used._obj.value = len(body); return 206
    return types.SimpleNamespace(kodi_http_send=send, kodi_http_reads=lambda: 1)


def send(reader, address, position):
    """One send as tv/start/cast.py does it: the head start, then the converter's reads through the phone's own server."""
    Film.asks.clear(); source = remote_media.Foreground(address, open_url=reader); source.serial = True; source.for_tv(remote_media.CAST_AHEAD); source.others = lambda: None      # a debrid link is read this way
    card, measured, began = [], {}, time.monotonic()
    def show(answer): card.append((round(time.monotonic() - began, 1), round((answer.get('ahead') or 0) / MB, 1), round((answer.get('need') or 0) / MB, 1)))
    outcome = cast_cache.wait_for_lead(lambda: source.head_start(position, SECONDS), lambda s: time.sleep(s), print, measured=measured, show=show); took = time.monotonic() - began
    at = (source.start or {}).get('at', 0); right = []
    for start, count in ((0, 256 * 1024), (SIZE - 10927, 10927), (at + 64 * 1024, 12 * MB)):
        with urllib.request.urlopen(urllib.request.Request(source.media_url, headers={'Range': 'bytes=%d-%d' % (start, start + count - 1)}), timeout=20) as answer: right.append(answer.read() == piece(start, count))
    asks = list(Film.asks); source.close(); moved = next((t for t, ahead, need in card if ahead >= .3), None)
    return {'from': position, 'outcome': outcome, 'seconds': round(took, 1), 'card': card, 'first_move_s': moved, 'bytes_right': right, 'largest_ask_mb': max(n for _, n in asks) / MB, 'asks': len(asks),
            'passed': outcome in ('ready', 'fast enough', 'enough') and all(right) and moved is not None and moved <= 6 and max(n for _, n in asks) <= 8 * MB and not measured.get('slow')}


def main():
    p = argparse.ArgumentParser(); p.add_argument('out'); p.add_argument('--pretend', action='store_true'); a = p.parse_args()
    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Film); server.daemon_threads = True; threading.Thread(target=server.serve_forever, daemon=True).start()
    address = 'http://127.0.0.1:%d/film.mkv' % server.server_address[1]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as work:
        reader = native_http.opener(pretend() if a.pretend else compiled(work)); refused = None
        try: reader(urllib.request.Request(address, headers={'Range': 'bytes=0-%d' % (9 * MB - 1)}), 20)
        except ConnectionError as error: refused = str(error)
        result = {'real_framework_code': not a.pretend, 'nine_mb_refused': refused, 'sends': [send(reader, address, position) for position in (1.8, 2700.0)]}
    result['passed'] = bool(refused and '(2)' in refused) and all(s['passed'] for s in result['sends'])
    Path(a.out).write_text(json.dumps(result, indent=1), encoding='utf-8'); print(json.dumps(result, indent=1)); return 0 if result['passed'] else 1


if __name__ == '__main__': sys.exit(main())
