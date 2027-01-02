"""The player part YouTube needs for the trailers: Kodi's own archive (migration/android/youtube.json), checked and unaltered. Kodi's iOS app brings it, its Android app does not.
YouTube itself comes with the shared assembly (android_payload.inputs).

add(assets)       the player part in the app's files, and in the list of add-ons Kodi switches on by itself; YouTube must be there already (android_payload.py)
library(abi)      the player part's native file, which Android wants in the APK's lib folder (android_rig.portrait), or None where Kodi makes none"""
import hashlib
import io
import json
from pathlib import Path
import time
import urllib.request
import xml.etree.ElementTree as ET
import zipfile

import source_mirror

SPEC = json.loads((Path(__file__).resolve().parents[1] / 'migration/android/youtube.json').read_text(encoding='utf-8'))
PLAYER = SPEC['player']
YOUTUBE = 'plugin.video.youtube'
_got = {}


def _pinned(spec, url):
    for attempt in range(4):      # as the other parts: a short dropout, or a mirror that is busy, does not stop a build
        try:
            with urllib.request.urlopen(url, timeout=60) as source:
                data = source.read()
            break
        except OSError:
            if attempt == 3:
                raise
            time.sleep(5 * (attempt + 1))
    if hashlib.sha256(data).hexdigest() != spec['sha256']:
        raise ValueError('%s is not the pinned file' % spec['id'])
    return data


def fetch(spec):
    """Kodi's mirror first. When it fails or gives another file: our kept copy in the release third-party-sources-1, under a name of its own ("kept"), since Windows' and Android's
    archives have the same name at Kodi. The checksum decides for both; when neither is right, the mirror's error comes out."""
    if spec['id'] not in _got:
        try:
            _got[spec['id']] = _pinned(spec, spec['url'])
        except (OSError, ValueError) as error:
            if not spec.get('kept'):
                raise
            print('%s: the mirror failed (%s); trying the kept copy' % (spec['id'], type(error).__name__))
            try:
                _got[spec['id']] = _pinned(spec, source_mirror.BASE + '/' + spec['kept'])
            except (OSError, ValueError) as second:
                print('%s: the kept copy failed too (%s)' % (spec['id'], type(second).__name__))
                raise error
    return _got[spec['id']]


def add(assets):
    assets, spec = Path(assets), PLAYER
    path = assets / 'system/addon-manifest.xml'
    tree = ET.parse(path)
    listed = {node.text for node in tree.getroot()}
    if YOUTUBE not in listed or not (assets / 'addons' / YOUTUBE / 'addon.xml').is_file():
        raise ValueError('YouTube is not in the app: the trailers would not play')
    if (assets / 'addons' / spec['id']).exists():
        raise ValueError('%s is already in the app' % spec['id'])
    with zipfile.ZipFile(io.BytesIO(fetch(spec))) as archive:
        for item in archive.infolist():
            parts = item.filename.split('/')
            if parts[0] != spec['id'] or '..' in parts or '\\' in item.filename:
                raise ValueError('A file outside %s: %s' % (spec['id'], item.filename[:80]))
            if item.is_dir() or parts[-1] == spec['library']:
                continue
            target = assets.joinpath('addons', *parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(item))
    found = ET.parse(assets / 'addons' / spec['id'] / 'addon.xml').getroot()
    if (found.get('id'), found.get('version')) != (spec['id'], spec['version']):
        raise ValueError('%s: another add-on or version in the archive' % spec['id'])
    if spec['id'] not in listed:         # Kodi's own list may name it already
        # optional: Kodi starts without it too (x86 has no player part)
        ET.SubElement(tree.getroot(), 'addon', {'optional': 'true'}).text = spec['id']
    ET.indent(tree.getroot())
    tree.write(path, encoding='utf-8', xml_declaration=True)


def library(abi):
    """(name in the APK, bytes) or None."""
    if abi != PLAYER['abi']:
        return None
    with zipfile.ZipFile(io.BytesIO(fetch(PLAYER))) as archive:
        return 'lib/%s/%s' % (abi, PLAYER['library']), archive.read('%s/%s' % (PLAYER['id'], PLAYER['library']))
