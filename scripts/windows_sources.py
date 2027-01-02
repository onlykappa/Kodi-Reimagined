"""Every file the Windows build takes from outside: the pinned address first, then the kept copy (release third-party-sources-1, source_mirror.py), and either one only with the pinned sha256.

2026-12-31: YouTube, Elementum, Burst, Python, the AirPlay libraries, ffmpeg and Kodi's installer had no second address, so one website that did not answer stopped the whole build.
A spec is {id, url, sha256}; `kept` is the copy's name where the address alone would not tell two files apart (Windows and Android both have an inputstream.adaptive-21.5.25.zip)."""
import json
import urllib.parse
from pathlib import Path

import build_import_review as review
import source_mirror as mirror

ROOT = Path(__file__).resolve().parents[1]
LOCK = ROOT / 'migration/windows/build-sources.json'


def lock():
    return json.loads(LOCK.read_text(encoding='utf-8'))


def kept_name(spec):
    return spec.get('kept') or mirror.asset_name(spec['url'])


def take(spec, get=None):
    """The verified bytes of `spec`. When both addresses fail the error names both reasons."""
    get = get or review.fetch
    name = kept_name(spec)

    def verified(url):
        data = get(url)
        if mirror.digest(data) != spec['sha256']:
            raise ValueError('checksum mismatch')
        return data
    try:
        data = verified(spec['url'])
    except Exception as upstream:
        first = '%s: %s' % (type(upstream).__name__, str(upstream)[:120])
        print('source %s: its own address failed (%s); trying the kept copy' % (name, first), flush=True)
        try:
            return verified(mirror.BASE + '/' + urllib.parse.quote(name))
        except Exception as kept:
            raise ValueError('%s: its own address failed (%s) and so did the kept copy (%s: %s)' % (name, first, type(kept).__name__, str(kept)[:120])) from kept
    mirror.keep(name, data)
    return data
