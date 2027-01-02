"""Chrome native messaging host. Explicit profile/origin, no server or credentials."""
import argparse
import json
import os
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import browser_native_bridge as bridge
import browser_page_results

MAX_MESSAGE = 8 * 1024 * 1024


def read_message(stream):
    header = stream.read(4)
    if not header:
        return None
    if len(header) != 4:
        raise ValueError('Truncated native header')
    size = struct.unpack('=I', header)[0]
    if not 0 < size <= MAX_MESSAGE:
        raise ValueError('Native message limit')
    chunks, remaining = [], size
    while remaining:
        chunk = stream.read(remaining)
        if not chunk:
            raise ValueError('Truncated native message')
        chunks.append(chunk)
        remaining -= len(chunk)
    return json.loads(b''.join(chunks).decode('utf-8'))


def write_message(stream, value):
    data = json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(',', ':')).encode('utf-8')
    if len(data) > 1024 * 1024:
        raise ValueError('Native reply limit')
    stream.write(struct.pack('=I', len(data)) + data)
    stream.flush()


class Host:
    def __init__(self, profile):
        self.profile, self.store = profile, bridge.Store(profile)

    def handle(self, message):
        if not isinstance(message, dict):
            raise ValueError('Invalid message')
        kind = message.get('type')
        if kind == 'poll':
            return self.store.poll(message.get('ready') is True, message.get('active'))
        if kind == 'authorize':
            return {'allowed': self.store.allowed(str(message.get('job') or ''))}
        if kind == 'error':
            self.store.cancel(str(message.get('job') or ''))
            return {'accepted': True}
        if kind == 'result':
            job = str(message.get('job') or '')
            value = message.get('value')
            with self.store.db() as db:
                row = db.execute('SELECT url FROM jobs WHERE id=?', (job,)).fetchone()
            if not row or not self.store.allowed(job):
                return {'accepted': False}
            payload = bridge.page_payload(value, row['url'])
            # The queue stores only a bounded allowlist, never extra page data.
            clean = browser_page_results.validate(payload)
            safe = {k: value.get(k) for k in ('state', 'http', 'checked_at')}
            safe['retry_after_seconds'] = clean['retry_after_seconds']
            safe['rows'] = [dict(r, size_text=str(r['size']) + ' B') for r in clean['rows']]
            next_url = value.get('next_url')
            safe['next_url'] = next_url if bridge.approved(next_url) and bridge.query_signature(next_url) == bridge.query_signature(row['url']) else None
            safe['next_rejected'] = bool(next_url and not safe['next_url'])
            if clean['rows']:
                import shared_link_catalog
                captured = shared_link_catalog.observe(self.profile, clean['rows'], source='uindex', at=clean['at'], cancel=lambda: not self.store.allowed(job))
                if captured.get('canceled'):
                    return {'accepted': False}
            accepted = self.store.finish(job, safe)
            return {'accepted': accepted}
        if kind == 'snapshot':
            value = message.get('value')
            if value.get('kind') != 'uindex-browser-scan':
                url = 'https://uindex.org' + str(value.get('source_path') or '/')
                value = bridge.page_payload(value, url)
            imported = browser_page_results.import_scan(self.profile, value)
            return {'imported': imported, 'count': value.get('count', 0)}
        raise ValueError('Unknown native operation')


def serve(profile, incoming, outgoing):
    host = Host(profile)
    while True:
        message = read_message(incoming)
        if message is None:
            break
        try:
            answer = {'id': message.get('id'), 'ok': True, 'value': host.handle(message)}
        except Exception:
            if isinstance(message, dict) and message.get('type') == 'result':
                host.store.cancel(str(message.get('job') or ''))
            answer = {'id': message.get('id') if isinstance(message, dict) else None, 'ok': False,
                      'error': 'The metadata operation could not be completed'}
        write_message(outgoing, answer)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--parent-window', default=None)
    parser.add_argument('origin')
    parser.add_argument('extra', nargs='*')
    args = parser.parse_args()
    config = json.loads(Path(args.config).read_text(encoding='utf-8'))
    if args.origin != config['origin']:
        raise SystemExit(2)
    if os.name == 'nt':
        import msvcrt
        msvcrt.setmode(sys.stdin.fileno(), os.O_BINARY)
        msvcrt.setmode(sys.stdout.fileno(), os.O_BINARY)
    serve(config['profile'], sys.stdin.buffer, sys.stdout.buffer)
