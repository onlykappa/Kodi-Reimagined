"""Merge per-device metadata snapshots through the existing Drive client.

Python 3.8 stdlib. No new OAuth scopes, credentials, media or public shares.
Each device updates its own file, so concurrent devices never replace each other.
"""
import hashlib
import json
import os
import re
import tempfile
import time
import urllib.parse
import uuid

import shared_link_catalog as catalogue

API = 'https://www.googleapis.com/drive/v3/files'
UPLOAD = 'https://www.googleapis.com/upload/drive/v3/files'
MARKER = 'kodi_shared_catalogue'
CHUNK = 1024 * 1024


class Stopped(Exception):
    pass


class DriveError(Exception):
    def __init__(self, status):
        self.status = status
        super().__init__('Catalogue sync needs Google Drive attention (HTTP %s)' % status)


def folder(profile):
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap')


def read(profile, name):
    try:
        with open(os.path.join(folder(profile), name), encoding='utf-8') as handle:
            value = json.load(handle)
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def save(profile, name, value):
    from file_lock import replace
    os.makedirs(folder(profile), exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix='.catalogue-', dir=folder(profile))
    try:
        with os.fdopen(descriptor, 'w', encoding='utf-8') as handle:
            json.dump(value, handle, allow_nan=False)
        replace(temporary, os.path.join(folder(profile), name))
    finally:
        if os.path.exists(temporary):
            os.remove(temporary)


def device_id(profile):
    name = 'catalogue-device.json'
    value = read(profile, name).get('id')
    if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{32}', value):
        value = uuid.uuid4().hex
        save(profile, name, {'id': value})
    return value


def update(profile, name, change):
    from file_lock import exclusive
    os.makedirs(folder(profile), exist_ok=True)
    with exclusive(os.path.join(folder(profile), name) + '.lock'):
        value = read(profile, name)
        change(value)
        save(profile, name, value)
        return value


def settings(profile, **changes):
    """Two durable choices; legacy enabled mirrors effective automatic saving."""
    name = 'catalogue-sync-settings.json'
    current = read(profile, name)
    if (not changes and all(type(current.get(key)) is bool for key in ('save_to_drive', 'save_automatically'))
            and all(type(current.get(key)) in (int, float) for key in ('requested', 'handled', 'stop'))
            and current.get('enabled') is (current['save_to_drive'] and current['save_automatically'])):
        return current
    def migrate(value):
        legacy = value.get('enabled') is True
        upgrading = 'save_to_drive' not in value or 'save_automatically' not in value
        if upgrading and 'handled' not in value:
            # Legacy requested was a timestamp, not a durable unhandled job.
            # Do not replay an old button press when upgrading an opted-out user.
            previous = value.get('requested', 0)
            value['handled'] = previous if type(previous) in (int, float) else 0
        value.setdefault('save_to_drive', legacy)
        value.setdefault('save_automatically', legacy)
        for key in ('requested', 'handled', 'stop'):
            if type(value.get(key)) not in (int, float):
                value[key] = 0
        if 'enabled' in changes and not any(key in changes for key in ('save_to_drive', 'save_automatically')):
            value.update(save_to_drive=changes['enabled'] is True, save_automatically=changes['enabled'] is True)
        value.update(changes)
        value['save_to_drive'] = value['save_to_drive'] is True
        value['save_automatically'] = value['save_automatically'] is True
        value['enabled'] = value['save_to_drive'] and value['save_automatically']
    return update(profile, name, migrate)


def request_now(profile):
    """Explicit one-off save; never changes either saved choice."""
    settings(profile)  # finish legacy migration before creating the new request
    def request(value):
        old = value.get('requested', 0)
        value['requested'] = (old if type(old) in (int, float) else 0) + 1
    update(profile, 'catalogue-sync-settings.json', request)
    return settings(profile)


def stop(profile):
    settings(profile)
    def cancel(value):
        old = value.get('stop', 0)
        value['stop'] = (old if type(old) in (int, float) else 0) + 1
        requested = value.get('requested', 0)
        if type(requested) in (int, float):
            value['handled'] = requested
    update(profile, 'catalogue-sync-settings.json', cancel)
    return settings(profile)


def _file_id(value):
    if not isinstance(value, str) or not re.fullmatch('[A-Za-z0-9_-]{1,200}', value):
        raise ValueError('Invalid Drive file identity')
    return value


def synchronize(profile, drive, account_id, keep_going=lambda: True, account_now=None, progress=lambda stage, done, total: None):
    """Explicit sync: union remote metadata first, update only this device's file.

    The caller supplies the existing downloads-account Drive client. Stop and an
    account switch are checked before/after every request and during local merges.
    """
    if not account_id:
        raise DriveError(401)
    device = device_id(profile)
    who = hashlib.sha256(str(account_id).encode('utf-8')).hexdigest()
    state = read(profile, 'catalogue-sync-state.json')
    if state.get('account') != who or not os.path.isfile(catalogue.browser_catalog.path(profile)):
        state = {'account': who, 'versions': {}}

    def guard():
        if not keep_going() or (account_now and account_now() != account_id):
            raise Stopped()

    def call(method, url, body=None, headers=None, expected=(200,)):
        guard()
        status, reply_headers, reply = drive.call(method, url, body, headers)
        guard()
        if status not in expected:
            raise DriveError(status)
        return status, reply_headers, reply

    files, page, visited = [], '', set()
    for _ in range(10):
        # File properties are visible across the Windows/mobile OAuth apps that
        # already have file access. They never change the file's private ACL.
        query = {'q': "trashed=false and (properties has { key='%s' and value='1' } or appProperties has { key='%s' and value='1' })" % (MARKER, MARKER),
                 'fields': 'nextPageToken,files(id,size,version,modifiedTime,properties,appProperties)', 'pageSize': 100, 'spaces': 'drive'}
        if page:
            query['pageToken'] = page
        _, _, body = call('GET', API + '?' + urllib.parse.urlencode(query))
        value = json.loads(body)
        files.extend(value.get('files') or [])
        page = value.get('nextPageToken') or ''
        if not page:
            break
        if page in visited:
            raise ValueError('Drive repeated a catalogue page')
        visited.add(page)
    else:
        raise ValueError('Too many catalogue devices for one sync')
    versions = dict(state.get('versions') or {})
    own, own_shared_marker, bad_files, imported = None, False, 0, 0
    for index, remote in enumerate(files):
        guard()
        progress('Reading saved sources', index, len(files) + 1)
        ident = _file_id(remote.get('id'))
        properties = dict(remote.get('appProperties') or {}, **(remote.get('properties') or {}))
        if properties.get(MARKER) != '1':
            continue
        if properties.get('device') == device:
            own = ident
            own_shared_marker = (remote.get('properties') or {}).get(MARKER) == '1'
        stamp = str(remote.get('version') or remote.get('modifiedTime') or '')
        if stamp and versions.get(ident) == stamp:
            continue
        try:
            size = int(remote.get('size', catalogue.MAX_BYTES + 1))
            if not 0 <= size <= catalogue.MAX_BYTES:
                raise ValueError('Remote catalogue exceeds limit')
            _, _, raw = call('GET', API + '/' + ident + '?alt=media')
            if len(raw) > catalogue.MAX_BYTES:
                raise ValueError('Remote catalogue exceeds limit')
            result = catalogue.merge(profile, json.loads(raw), cancel=lambda: not keep_going() or bool(account_now and account_now() != account_id))
            if result.get('canceled'):
                raise Stopped()
            imported += result['added']
            if stamp:
                versions[ident] = stamp
        except (ValueError, TypeError, KeyError):
            bad_files += 1
    guard()
    value = catalogue.snapshot(profile)
    data = json.dumps(value, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')
    if len(data) > catalogue.MAX_BYTES or value['count'] > catalogue.MAX_ROWS:
        raise ValueError('Local catalogue exceeds share limit')
    checksum = hashlib.sha256(data).hexdigest()
    uploaded = False
    if value['count'] and (not own or not own_shared_marker or checksum != state.get('uploaded_digest')):
        progress('Sharing saved sources', len(files), len(files) + 1)
        metadata = {'name': 'Kodi saved sources - ' + device + '.json', 'mimeType': 'application/json',
                    'properties': {MARKER: '1', 'device': device}}
        if not own:
            guard()
            metadata['parents'] = [drive.folder(('Kodi Reimagined', 'Saved sources'))]
            guard()
        endpoint = UPLOAD + ('/' + own if own else '') + '?uploadType=resumable&fields=id'
        _, headers, _ = call('PATCH' if own else 'POST', endpoint, json.dumps(metadata).encode('utf-8'),
                             {'Content-Type': 'application/json', 'X-Upload-Content-Length': str(len(data)),
                              'X-Upload-Content-Type': 'application/json'}, expected=(200, 201))
        session = headers.get('Location') or headers.get('location') or ''
        url = urllib.parse.urlsplit(session)
        if url.scheme != 'https' or url.hostname not in ('www.googleapis.com', 'content.googleapis.com') or url.username or url.password or url.port not in (None, 443):
            raise ValueError('Invalid Drive upload endpoint')
        for offset in range(0, len(data), CHUNK):
            progress('Sharing saved sources', offset, len(data))
            part = data[offset:offset + CHUNK]
            status, _, body = call('PUT', session, part,
                {'Content-Type': 'application/json', 'Content-Range': 'bytes %d-%d/%d' % (offset, offset + len(part) - 1, len(data))}, expected=(200, 201, 308))
            final = offset + len(part) == len(data)
            if final and status not in (200, 201):
                raise DriveError(status)
            if not final and status != 308:
                raise ValueError('Drive ended an upload before the final chunk')
        uploaded = True
    guard()
    state.update(account=who, versions=versions, uploaded_digest=checksum, last_sync=time.time(),
                 count=value['count'], status='partial' if bad_files else 'synced', imported=imported, bad_files=bad_files)
    save(profile, 'catalogue-sync-state.json', state)
    progress('Saved sources shared', len(files) + 1, len(files) + 1)
    return {'count': value['count'], 'added': imported, 'uploaded': uploaded, 'bad_files': bad_files}
