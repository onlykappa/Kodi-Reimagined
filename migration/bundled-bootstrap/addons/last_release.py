"""The release group of the source that last played for a show (Windows ranking tiebreak, owner-approved recommendation work 2026-12-14).

The next episode of a show then prefers the same release group's file when two files are otherwise equal: the same encode keeps loudness, audio tracks, subtitle timing and
picture the same from one episode to the next. Kept in the profile as last-release.json: {tmdb id: [group, time]}, 90 days, 80 shows. Best effort everywhere: a missing or broken file
means no preference."""
import json
import os
import re
import time

FILE = 'last-release.json'
KEEP_SECONDS = 90 * 24 * 3600
MAX_SHOWS = 80
# not release groups: the tail of a format tag (WEB-DL, BluRay-Rip, HD-TV ...)
NOT_GROUPS = frozenset(('dl', 'rip', 'ray', 'hd', 'tv', 'web', 'dub', 'sub', 'subs', 'hdr', 'dv', 'cam', 'ts', 'sd', 'uhd', 'dts', 'ac3', 'aac', 'mkv', 'mp4', 'avi'))


def group_of(name):
    """'ntb' for 'Show.S01E01.1080p.WEB-DL.DDP5.1.H.264-NTb.mkv', 'subsplease' for '[SubsPlease] Show - 01 (1080p).mkv', '' when none can be told."""
    text = str(name or '').strip()
    text = re.sub(r'(?i)\.(mkv|mp4|avi|m4v|ts)$', '', text)
    lead = re.match(r'^\[([^\]]{2,24})\]', text)
    if lead:
        return lead.group(1).strip().lower()
    text = re.sub(r'(\s*[\[(][^\])]*[\])])+$', '', text).strip()
    tail = re.search(r'-([A-Za-z0-9]{2,14})$', text)
    if tail and tail.group(1).lower() not in NOT_GROUPS:
        return tail.group(1).lower()
    return ''


def _path(folder):
    return os.path.join(folder, FILE) if folder else ''


def _load(folder):
    path = _path(folder)
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            data = json.load(handle)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def get(folder, tmdb, now=time.time):
    """The group last played for this show ('' when unknown or older than 90 days)."""
    try:
        group, stamp = _load(folder).get(str(tmdb) or '', ['', 0])
        return str(group) if group and 0 <= now() - float(stamp) < KEEP_SECONDS else ''
    except Exception:
        return ''


def put(folder, tmdb, name, now=time.time):
    """Remember the group of the source that just played (nothing when its group cannot be told)."""
    group = group_of(name)
    if not folder or not tmdb or not group:
        return False
    try:
        data = _load(folder)
        data[str(tmdb)] = [group, now()]
        if len(data) > MAX_SHOWS:
            for old in sorted(data, key=lambda k: data[k][1])[:len(data) - MAX_SHOWS]:
                data.pop(old, None)
        path = _path(folder)
        temp = path + '.tmp'
        with open(temp, 'w', encoding='utf-8') as handle:
            json.dump(data, handle)
        os.replace(temp, path)
        return True
    except Exception:
        return False
